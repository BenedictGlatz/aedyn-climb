"""Planning a whole turn instead of choosing one action at a time.

**Why this exists.** PPO learns a reactive mapping from position to action. A forced win that
takes three coordinated actions -- reposition, buff, swing -- is a *conjunction*, and random
exploration has to stumble into all three in the right order often enough for the gradient to
notice. Unanswerable wins are about 0.13% of decisions, so it essentially never does: the 10M
checkpoint left 15.8% of its forced wins on the table while greedy left 0%. That is not something
more steps fixes, because it was never a representation problem -- it is a lookahead problem.

**Why searching here is legitimate when AlphaZero is not.** `CLAUDE.md` rules out AlphaZero
because the game has hidden hands and shuffled decks. That is right *across* turns. It is not
right *inside* one: while `active_player` is yours, every decision is yours, the engine is
deterministic (hard rule 3) and `apply` is a pure function over plain data (hard rule 4). Your own
turn is a perfect-information planning problem, and the objection does not reach it.

**The one approximation, stated plainly.** A strike opens a response window (Q56), so the opponent
can act during your turn. This assumes they PASS -- the same assumption `analysis/lethal.py` makes
to decide whether a line is *unanswerable*, and for the same reason: it is the engine's own answer
to "could they have done anything", rather than this module reading their hand and judging it. So
a plan is optimistic exactly where `lethal` would call a line answerable. The caller replans when
reality diverges, which is what `policies.SearchOpponent` does.

Nothing here is a rule and nothing here is fed back into training. `legal_actions` still decides
what may happen and `apply` still decides what does; this only chooses among them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np

from .. import game

State = dict[str, Any]
Action = dict[str, Any]

#: How many response windows to pass through before giving up on a line. Same value and same
#: reasoning as `analysis/lethal.PASS_CAP`: a chain still unresolved after this many passes is not
#: a line anybody could have planned around.
PASS_CAP = 32


class Evaluator(Protocol):
    """Scores leaf positions from one seat's point of view, in a batch.

    Batched rather than one at a time because the only implementation that matters is a neural
    critic, where a single forward pass over 200 positions costs about what one costs.
    """

    def __call__(self, states: list[State], player: int) -> np.ndarray: ...


@dataclass
class Node:
    """One reachable position and the line that reached it.

    `legal` is carried rather than re-derived. `legal_actions` costs about what `apply` does, and
    the same position was otherwise asked for its offers three times over: once to decide whether
    the turn had ended, once by `settle`, and once again when the node came to be expanded.
    """

    state: State
    line: list[Action] = field(default_factory=list)
    over: bool = False
    """The turn has ended here -- either it passed to the opponent or the game finished."""
    legal: list[Action] = field(default_factory=list)


@dataclass
class Plan:
    """The sequence the search settled on, and what it cost to find."""

    line: list[Action]
    value: float
    nodes: int
    """`apply` calls spent. The honest unit of cost -- everything else here is bookkeeping."""
    depth: int
    truncated: bool = False
    """The node budget ran out before the turn was fully explored, so `line` is the best prefix
    found rather than a complete turn. Not an error: a partial plan is still played, and the
    caller replans when it runs out."""

    first_gap: float = 0.0
    """How far the chosen FIRST action outscored the best line starting with any other one.

    A margin, in the sense `rl/teacher.py` means it: how much the decision mattered. Measured at
    the root rather than between whole lines, because the root is the only place the search is
    actually choosing -- everything deeper is a consequence of that choice. Zero when the root
    offered nothing to compare against.
    """


def settle(state: State, player: int) -> Node | None:
    """Pass every window the OPPONENT is offered, until it is `player`'s decision again.

    Returns the position that leaves, already carrying its offers and whether the turn has ended.
    `None` when a window cannot honestly be passed -- ordering simultaneous triggers, say. Such a
    line is dropped rather than guessed at, which is the same choice `lethal.would_win` makes when
    it refuses to call a line lethal.
    """
    for _ in range(PASS_CAP):
        if state["winner"] is not None or state["active_player"] != player:
            return Node(state=state, over=True)
        legal = game.legal_actions(state)
        if not legal:
            return Node(state=state, over=True)
        if legal[0]["player"] == player:
            # The next decision is the searcher's own -- and its own decisions are what the search
            # is FOR, so they are never auto-passed.
            return Node(state=state, over=False, legal=legal)
        passes = [entry for entry in legal if entry["action"]["type"] == "PASS"]
        if not passes:
            return None
        state = game.apply(state, passes[0], check=False)
    return None


class PolicyPrior:
    """Orders a node's legal actions by what the policy head thinks of them.

    **This is a cost lever, not a quality one, and the distinction matters.** The beam has to score
    every child it generates, and a child costs an `apply`, a `legal_actions`, a `view` and an
    `encode` -- measured at 1.65ms together, of which the observation side is 36%. Expanding all
    twelve-odd offers at every node therefore buys most of its width in moves nobody would play.
    Ranking first and expanding the top few costs one encode per FRONTIER node instead of one per
    child, which is roughly a twelvefold smaller tax for the same pruning.

    The prior only decides what gets *looked at*. What gets *chosen* is still the critic's ranking
    of real resulting positions, so a forced win the policy rates poorly is still found -- provided
    the winning action survives into the top `expand`. That is the failure mode to watch, and it is
    why `expand` defaults generously rather than to two or three.
    """

    def __init__(self, model: Any, device: str = "cpu") -> None:
        self._model = model
        self._device = device

    def __call__(self, nodes: list[Node], player: int) -> list[list[Action]]:
        import torch

        from . import action_index as ai, observation as obs

        vectors = np.asarray([obs.encode(game.view(node.state, player)) for node in nodes],
                             dtype=np.float32)
        masks = np.asarray([ai.mask(node.state, node.legal) for node in nodes], dtype=bool)
        with torch.no_grad():
            batch = torch.as_tensor(vectors, device=self._device)
            distribution = self._model.policy.get_distribution(
                batch, action_masks=torch.as_tensor(masks, device=self._device))
            logits = distribution.distribution.logits.cpu().numpy()

        ordered: list[list[Action]] = []
        for row, node in zip(logits, nodes):
            table = ai.lookup(node.state, node.legal)
            scored = sorted(table.items(), key=lambda pair: row[pair[0]], reverse=True)
            ordered.append([envelope for _index, envelope in scored])
        return ordered


def plan_turn(state: State, player: int, evaluate: Evaluator, *,
              width: int = 16, budget: int = 3000, max_depth: int = 40,
              prior: Any = None, expand: int | None = None,
              prune_root: bool = False) -> Plan:
    """Search this turn and return the best line of play found.

    A beam search: expand every node on the frontier over all of its legal actions, score the
    children in one batch, keep the best `width` of the ones whose turn is still going, and repeat.
    Lines that end the turn are set aside with their scores and compete at the end against whatever
    the frontier finished with.

    `width` and `budget` are the whole cost story. Measured on this card set a turn holds about
    12.8 decisions branching about 11.9 ways, so `width=16` costs roughly 2,500 `apply` calls --
    about two seconds. `budget` bounds the tail: a position offering 78 actions would otherwise
    cost six times that.
    """
    root = Node(state=state, line=[], over=False, legal=game.legal_actions(state))
    frontier = [root]
    best: Node | None = None
    best_value = -np.inf
    #: Best value seen for each distinct first action, so the root margin can be read off at the
    #: end. Keyed by the action's position in the root's offers, which is stable within a search.
    by_first: dict[int, float] = {}
    root_order: dict[int, int] = {}
    nodes = 0
    depth = 0
    truncated = False

    while frontier and depth < max_depth:
        children: list[Node] = []
        # One ranking call for the whole frontier, so the prior's own encodes batch too.
        offers = prior(frontier, player) if prior is not None else [n.legal for n in frontier]
        # **The root is never pruned.** `expand` trades breadth for depth, and at depth one there
        # is no depth to buy: the root is a single node, so expanding all of it costs at most a few
        # dozen applies. Pruning it, by contrast, throws away outcomes that are available RIGHT NOW
        # if the policy happens to rank them low -- measured on `seed 900000`, where an unanswerable
        # win sat outside the policy's top five and the beam therefore never looked at it.
        # `prune_root` restores the pre-fix behaviour and exists only so the fix can be
        # MEASURED rather than believed. Never turn it on outside an ablation: it is the bug
        # that let a win the policy ranked sixth fall out of the beam at depth one.
        cap = expand if (prune_root or depth > 0) else None
        for node, ranked in zip(frontier, offers):
            if nodes >= budget:
                truncated = True
                break
            for envelope in (ranked if cap is None else ranked[:cap]):
                if nodes >= budget:
                    truncated = True
                    break
                after = game.apply(node.state, envelope, check=False)
                nodes += 1
                landed = settle(after, player)
                if landed is None:
                    continue
                landed.line = node.line + [envelope]
                if depth == 0:
                    root_order[id(landed)] = len(root_order)
                children.append(landed)
        if not children:
            break

        scores = evaluate([child.state for child in children], player)
        if depth == 0:
            for child, value in zip(children, scores):
                by_first[root_order[id(child)]] = float(value)
        depth += 1

        # A line that has ended competes for the answer but is never expanded again.
        ongoing: list[tuple[float, Node]] = []
        for value, child in zip(scores, children):
            if child.over:
                if value > best_value:
                    best_value, best = float(value), child
            else:
                ongoing.append((float(value), child))

        if truncated:
            # The budget ran out mid-expansion. Keep the best unfinished line as well: a partial
            # turn is still worth playing, and the caller replans when it runs out.
            for value, child in ongoing:
                if value > best_value:
                    best_value, best = value, child
            break

        ongoing.sort(key=lambda pair: pair[0], reverse=True)
        frontier = [child for _value, child in ongoing[:width]]

    if best is None:
        # Nothing ended a turn and nothing scored -- no legal action at all. Say so honestly
        # rather than inventing a line; the caller falls back to its policy.
        return Plan(line=[], value=0.0, nodes=nodes, depth=depth, truncated=truncated)
    gap = 0.0
    if len(by_first) > 1:
        ranked = sorted(by_first.values(), reverse=True)
        gap = float(ranked[0] - ranked[1])
    return Plan(line=best.line, value=best_value, nodes=nodes, depth=depth,
                truncated=truncated, first_gap=gap)


class CriticEvaluator:
    """Leaf values from a trained checkpoint's value head.

    **A finished game is scored exactly, not estimated.** The critic is an approximation and a
    win is not, so short-circuiting terminal positions to +-1 is both cheaper and strictly more
    accurate -- and it is what makes the search reliably take a forced win, which is the whole
    reason this was built.

    **Known approximation:** at a leaf the turn has usually passed to the opponent, while the
    critic was trained on positions where the encoding seat was the one to act. The value is still
    read from `player`'s seat, so it answers "how do my prospects look", but it is being asked
    slightly off the distribution it was fitted on. Worth watching rather than assuming away.
    """

    def __init__(self, model: Any, device: str = "cpu") -> None:
        self._model = model
        self._device = device

    def __call__(self, states: list[State], player: int) -> np.ndarray:
        import torch

        from . import observation as obs

        out = np.zeros(len(states), dtype=np.float32)
        vectors: list[np.ndarray] = []
        where: list[int] = []
        for i, state in enumerate(states):
            winner = state["winner"]
            if winner is not None:
                out[i] = 1.0 if winner == player else -1.0
            else:
                vectors.append(obs.encode(game.view(state, player)))
                where.append(i)
        if vectors:
            with torch.no_grad():
                batch = torch.as_tensor(np.asarray(vectors, dtype=np.float32),
                                        device=self._device)
                values = self._model.policy.predict_values(batch)
            out[where] = values.cpu().numpy().reshape(-1)
        return out


def terminal_evaluator(states: list[State], player: int) -> np.ndarray:
    """An evaluator with no network: +-1 for a finished game, 0 otherwise.

    Useless as a player -- it cannot tell a good position from a bad one -- but it turns the beam
    into a pure forced-win finder, which is exactly what the tests need to assert that the search
    machinery works without dragging a checkpoint into the test suite.
    """
    out = np.zeros(len(states), dtype=np.float32)
    for i, state in enumerate(states):
        winner = state["winner"]
        if winner is not None:
            out[i] = 1.0 if winner == player else -1.0
    return out
