"""The `expand` cut: what a node's children are, and what the cut may not silently drop.

`test_search.py` is about the beam -- does it find the line, does it stay honest about cost. This
is about `rl/expansion.py`, which decides what the beam is allowed to look AT, and which is where
every pruning bug this module has had has lived. Both bugs had the same shape: an action the
policy ranked low, dropped by a cut, that the critic would have loved if it had ever been scored.

`search.terminal_evaluator` throughout, for the reason `test_search.py` gives -- with a null
evaluator the only thing the beam can distinguish is a game that has been won, which is exactly
the property a pruning test wants to lock.
"""

from __future__ import annotations

import boards
import pytest
from aedyn_climb import game, state as st
from aedyn_climb.rl import search

ATTACKER = "razorback_boar"


def out_of_range(damage: int = 2) -> dict:
    """Tharo one tile out of the boar's reach, Movement Step open. The same board
    `test_search.py` uses: no single action wins, so the line has to close the distance, leave the
    Movement Step, enter the Strike Step and swing."""
    state = boards.scenario(p0=[(ATTACKER, (2, 2))], harvesters=("ember", "tharo"),
                            harvester_tiles=((2, 5), (1, 4)), step="movement")
    state["instances"][st.harvester(state, 1)]["damage"] = damage
    return state


def replay(state: dict, line: list) -> dict:
    """Play a plan back through the engine, asserting each step was genuinely offered."""
    for envelope in line:
        assert any(envelope == offer for offer in game.legal_actions(state)),             f"{envelope} was not legal"
        state = game.apply(state, envelope, check=False)
        assert search.settle(state, 0) is not None
    return state

# --- moves that create a strike ---------------------------------------------------------------


def _moves_last(nodes: list, player: int) -> list:
    """A prior that ranks every MOVE below everything else.

    Not an arbitrary adversary: it is the shape a trained policy actually has here. A sideways step
    that puts a Harvester on a diagonal pays off two actions later, the reward is sparse, and PPO
    was therefore never rewarded for it -- so the move that matters is exactly the one the policy
    rates worst, and the `expand` cut drops it at every node of every Movement Step.
    """
    ranked = []
    for node in nodes:
        moves = [e for e in node.legal if e["action"]["type"] == "MOVE"]
        ranked.append([e for e in node.legal if e["action"]["type"] != "MOVE"] + moves)
    return ranked


def test_a_move_that_creates_a_strike_survives_a_prior_that_ranks_it_last() -> None:
    """What the promotion does, at the width and cut the agent actually runs (16 and 4).

    **This works and still ships OFF**, which is the whole reason to read `expansion.expanded`
    before touching it: with `terminal_evaluator` the win is scored exactly, so getting the move
    looked at is the entire problem. With a real critic it is not -- the move's value is an
    estimate `value3` cannot make -- and the promotion then measures as a no-op. The mechanism is
    real; the bottleneck is elsewhere.

    The same guarantee the root already had, one level down: `expand` is allowed to trust the
    policy about which moves are good, and must not be allowed to hide the ones that change what
    is *reachable* -- because the leaf evaluator scores end-of-turn positions, where a strike that
    was never set up looks exactly like a strike that was never available.
    """
    state = out_of_range()

    kept = search.plan_turn(state, 0, search.terminal_evaluator, width=16, budget=6000,
                            prior=_moves_last, expand=4, promote_unlocks=True)
    dropped = search.plan_turn(state, 0, search.terminal_evaluator, width=16, budget=6000,
                               prior=_moves_last, expand=4)

    assert dropped.value < 1.0, "the default cut loses this win, which is what promotion is for"
    assert kept.value == pytest.approx(1.0)
    assert replay(state, kept.line)["winner"] == 0
    assert kept.nodes < 2 * dropped.nodes, "and it buys the win without doubling the search"


def test_only_moves_that_put_something_new_in_range_are_promoted() -> None:
    """It is a statement about reachability, not a taste in moves. Of fifteen offers on this
    board, three land the Harvester inside the boar's pattern and the rest do not."""
    state = out_of_range()
    offers = game.legal_actions(state)

    unlocking = search.unlocking_moves(state, offers, 0)
    assert 0 < len(unlocking) < len([e for e in offers if e["action"]["type"] == "MOVE"])
    for envelope in unlocking:
        assert envelope["action"]["type"] == "MOVE"


def test_the_promotion_is_capped() -> None:
    """A promotion rule with no cap is just a wider beam wearing a different name."""
    state = out_of_range()
    offers = game.legal_actions(state)

    children = search.expanded(state, offers, 1, 0, True)
    assert len(children) <= 1 + search.PROMOTE_UNLOCKS


def test_the_root_is_expanded_whole_either_way() -> None:
    """The root is unpruned already, so the two mechanisms must compose rather than double-count:
    with no cap there is nothing to promote back in."""
    state = out_of_range()
    offers = game.legal_actions(state)

    assert search.expanded(state, offers, None, 0, True) == offers


def test_the_ablation_switch_restores_the_old_child_set() -> None:
    """`promote_unlocks=False` exists so the fix can be MEASURED rather than believed, which means
    it has to be exactly the old behaviour and not merely a similar one."""
    state = out_of_range()
    offers = game.legal_actions(state)

    assert search.expanded(state, offers, 3, 0, False) == offers[:3]
