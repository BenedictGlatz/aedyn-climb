"""What a node's children are: the prior that ranks them, and the cut that keeps some.

Split out of `search.py` -- which is the beam itself, and was over the 300-line limit -- because
this is a separate question with its own answer. The beam decides how far to look and what to keep;
this decides what it is allowed to look AT, which is where every pruning bug this module has had
so far has lived.

Nothing here is a rule. `PolicyPrior` is a cost lever and `_expanded` overrides it in exactly one
place, and both only ever change what gets LOOKED at -- what gets chosen is still the critic's
ranking of real resulting positions.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .. import board, effective, game, state as st
from . import networks

State = dict[str, Any]
Action = dict[str, Any]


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
        self._encode = networks.encoder_for_model(model).encode

    def __call__(self, nodes: list[Node], player: int) -> list[list[Action]]:
        import torch

        from . import action_index as ai

        vectors = np.asarray([self._encode(game.view(node.state, player)) for node in nodes],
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


#: How many MOVEs the `expand` cut may not drop, on top of whatever it kept.
#: Two, because a Movement Step rarely offers more than that many destinations which put anything
#: new in range, and a cap is what stops a promotion rule from quietly becoming a wider beam.
PROMOTE_UNLOCKS = 2


def unlocking_moves(state: State, ranked: list[Action], player: int) -> list[Action]:
    """The MOVEs in `ranked` whose destination puts an enemy card inside the mover's own pattern.

    Geometry only -- `effective.covered_tiles_from`, one pattern read per candidate. No `apply`,
    no forward pass, and no opinion about whether the move is GOOD.
    """
    found: list[Action] = []
    for envelope in ranked:
        action = envelope["action"]
        if action["type"] != "MOVE":
            continue
        iid = action["iid"]
        covered = effective.covered_tiles_from(state, iid, action["path"][-1])
        if not covered:
            continue
        for other, inst in st.field(state):
            if inst["controller"] == player or inst.get("attached_to") is not None:
                continue
            if any(board.same_tile(tile, inst["tile"]) for tile in covered):
                found.append(envelope)
                break
    return found


def expanded(state: State, ranked: list[Action], cap: int | None, player: int,
             promote: bool) -> list[Action]:
    """The children of one node: the prior's top `cap`, plus -- optionally -- the unlocking MOVEs
    it dropped.

    **Off by default, because it was measured twice and did nothing.** The reasoning that built it
    still looks right on paper: `expand` trades breadth for depth by trusting the policy's ranking,
    and the ranking is worst exactly where the search should be most useful, since a sideways step
    that puts the enemy Harvester on a diagonal pays off two actions later and PPO was never
    rewarded for making one. At `expand=4` such a move is dropped at every node of every Movement
    Step, and `test_search_expansion.py` shows a forced win the cut loses and the promotion finds,
    at the production width of 16 and cut of 4.

    **In real games it changes nothing.** Against greedy over 144 games with `value3` scoring
    leaves: win rate 41.7% on against 41.0% off (one game), and on `analysis/reach.py`'s own
    metric -- the one this was built to move -- the enemy Harvester was struck on 8.2% of the turns
    it was reachable-only-by-moving **either way**, 293 of 319 missed against 281 of 306.

    **The reason is worth keeping, because it says where the real bottleneck is.** The root fix
    this was modelled on protects a TERMINAL win, and `CriticEvaluator` scores those exactly at
    +-1 -- so getting the action looked at is the whole problem there. A repositioning move has no
    terminal value: its worth is entirely the critic's estimate of the position it leads to, and
    `value3` was fitted on greedy-vs-greedy games where nobody repositions to attack. The beam is
    not failing to LOOK at these moves. It looks, scores them with an evaluator that cannot see
    what they bought, and ranks them below everything else. Widening what gets looked at cannot
    fix an evaluator, which is why this is off and why the roadmap's open item -- retrain the value
    net on the searcher's own games -- is the thing that would move this number.

    Kept rather than deleted so the hypothesis, its test and its refutation stay together, and so
    it can be switched on in one flag the day the critic can tell these positions apart.
    """
    if cap is None:
        return ranked
    kept = ranked[:cap]
    if not promote:
        return kept
    dropped = [envelope for envelope in unlocking_moves(state, ranked[cap:], player)]
    return kept + dropped[:PROMOTE_UNLOCKS]

