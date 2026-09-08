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
# Re-exported, not merely used: `search.CriticEvaluator` and `search.PolicyPrior` are the names
# three tools and the test suite already know, and a split that renamed them would be a refactor
# pretending to be a move.
from .evaluators import CriticEvaluator, terminal_evaluator  # noqa: F401
from .expansion import PROMOTE_UNLOCKS, PolicyPrior, expanded, unlocking_moves  # noqa: F401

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

    root: int = -1
    """Which of the root's offers this line began with. Inherited down the beam, so a finished
    line thirteen actions deep can still be attributed to the choice that started it -- which is
    what `Plan.first_gap` and `Plan.policy_gap` are both differences between."""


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

    A margin, in the sense `rl/teacher.py` means it: how much the decision mattered. Zero when the
    root offered nothing to compare against.

    **It used to be measured one action deep and is now measured between finished lines**, which
    is what this sentence always claimed. The old version took the gap between the two best
    depth-0 child scores, and the plan being returned is chosen from COMPLETED turns at any depth
    -- so the number described a comparison the search had not made, and could rank a first action
    the returned line did not even begin with. `Node.root` is what makes the honest version cheap:
    every finished line knows which root offer it descends from.
    """

    policy_note: str = "priced"
    """Why `policy_gap` is missing, when it is: `agreed` (the search chose the policy's action
    anyway), `unfinished` (the policy's action started no completed line, so the beam killed that
    subtree before it could be scored) or `no_prior`. Split out because the two say opposite things
    about a trust region -- `agreed` means there is nothing to withhold, `unfinished` means the
    measurement failed and the plan went through unchecked."""

    policy_gap: float | None = None
    """How much better the search's whole turn is than the best turn beginning with the action the
    POLICY would have taken -- or `None` when there is nothing to compare.

    **The number a caller needs to decide whether to trust the search at all**, and a different
    question from `first_gap`, which compares the search against its own second choice. This one
    asks what overriding the policy actually buys, which is the only reason to override it.

    `None` in three cases, all of them "no override is happening or none can be priced": there was
    no prior, so the policy's preference is unknown; the search chose the policy's action anyway;
    or the policy's action started no finished line, so the beam killed that subtree before it
    could be scored. The last is a real gap in the measurement and is left as `None` rather than
    guessed at -- comparing a finished turn against a one-action position would be comparing two
    different quantities.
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

def plan_turn(state: State, player: int, evaluate: Evaluator, *,
              width: int = 16, budget: int = 3000, max_depth: int = 40,
              prior: Any = None, expand: int | None = None,
              prune_root: bool = False, promote_unlocks: bool = False,
              keep_policy_line: bool = True) -> Plan:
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
    #: Best FINISHED-turn value seen under each of the root's offers, so both margins can be read
    #: off at the end. Keyed by `Node.root`, which is stable within a search.
    by_root: dict[int, float] = {}
    #: Which root offer the policy put first, or -1 without a prior to ask.
    policy_root = -1
    minted = 0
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
        # `promote_unlocks` keeps a MOVE that creates a strike out of the cut. **Off by
        # default: measured twice against `value3` and it changed neither the win rate nor the
        # reach metric it was built for.** See `expansion.expanded` for the numbers and for why
        # the bottleneck turned out to be the evaluator rather than the cut.
        cap = expand if (prune_root or depth > 0) else None
        for node, ranked in zip(frontier, offers):
            if nodes >= budget:
                truncated = True
                break
            for envelope in expanded(node.state, ranked, cap, player, promote_unlocks):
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
                    # The root's offers are walked in the prior's order, so the first one to
                    # survive `settle` is the policy's own choice. Recorded rather than assumed to
                    # be index 0, because a line the engine drops shifts everything after it.
                    landed.root = minted
                    if policy_root < 0 and prior is not None:
                        policy_root = minted
                    minted += 1
                else:
                    landed.root = node.root
                children.append(landed)
        if not children:
            break

        scores = evaluate([child.state for child in children], player)
        depth += 1

        # A line that has ended competes for the answer but is never expanded again.
        ongoing: list[tuple[float, Node]] = []
        for value, child in zip(scores, children):
            if child.over:
                # A finished turn competes for the answer AND for its root offer's best, which is
                # what makes both margins comparisons between whole turns rather than between
                # positions one action deep.
                by_root[child.root] = max(by_root.get(child.root, -np.inf), float(value))
                if value > best_value:
                    best_value, best = float(value), child
            else:
                ongoing.append((float(value), child))

        if truncated:
            # The budget ran out mid-expansion. Keep the best unfinished line as well: a partial
            # turn is still worth playing, and the caller replans when it runs out.
            for value, child in ongoing:
                by_root[child.root] = max(by_root.get(child.root, -np.inf), value)
                if value > best_value:
                    best_value, best = value, child
            break

        ongoing.sort(key=lambda pair: pair[0], reverse=True)
        frontier = [child for _value, child in ongoing[:width]]
        if keep_policy_line and policy_root >= 0:
            # **One slot reserved for the line the POLICY wanted -- and it turned out to be the
            # single biggest thing wrong with this search.** Built as a measurement device, so that
            # `policy_gap` would have something to be a difference FROM. Without it the beam prunes that line away and
            # the comparison silently does not exist: measured over 24 games, 248 of 341 searches
            # could not be priced for exactly this reason, against 29 where the search genuinely
            # agreed with the policy. A trust region reading that number was not deciding
            # anything -- it was reading a hole and letting every plan through.
            #
            # It is also worth 10 points on its own with no gate attached: over 144 games
            # against greedy the same searcher scored 41.0% without this slot and 51.4% with it,
            # matching the plain policy it had been losing to. A beam maximising over thousands of
            # turns with a noisy evaluator does not find the best line, it finds the line whose
            # error is most positive -- and pruning the policy's line leaves nothing sane in the
            # pool to lose to. Keeping it, the search departs only by outscoring it at every level.
            #
            # The worst survivor is dropped rather than the width widened, so this trades a
            # slot rather than buying one and the cost stays visible.
            if not any(node.root == policy_root for node in frontier):
                spare = next((node for _value, node in ongoing
                              if node.root == policy_root), None)
                if spare is not None and frontier:
                    frontier[-1] = spare

    if best is None:
        # Nothing ended a turn and nothing scored -- no legal action at all. Say so honestly
        # rather than inventing a line; the caller falls back to its policy.
        return Plan(line=[], value=0.0, nodes=nodes, depth=depth, truncated=truncated)
    others = [value for offer, value in by_root.items() if offer != best.root]
    gap = float(best_value - max(others)) if others else 0.0
    policy_gap, note = None, "priced"
    if policy_root < 0:
        note = "no_prior"
    elif policy_root == best.root:
        note = "agreed"
    elif policy_root not in by_root:
        note = "unfinished"
    else:
        policy_gap = float(best_value - by_root[policy_root])
    return Plan(line=best.line, value=best_value, nodes=nodes, depth=depth,
                truncated=truncated, first_gap=gap, policy_gap=policy_gap, policy_note=note)
