"""Turn-level beam search: does it find the line, and does it stay honest about cost?

These tests deliberately use `search.terminal_evaluator` rather than a checkpoint. A trained
critic would make every assertion here a statement about that checkpoint instead of about the
search, and it would drag a 170MB file and a GPU into the test suite. With the null evaluator the
only thing the beam can distinguish is *a game that has been won*, which is exactly the property
worth locking: **a forced win must be found, however many actions it takes to assemble.**

The boards are the ones `test_lethal.py` already uses, on purpose. If attack patterns change, that
file fails first, where the failure means something about combat rather than about search.
"""

from __future__ import annotations

from typing import Any

import boards
import pytest
from aedyn_climb import effective, game, state as st
from aedyn_climb.rl import search

State = dict[str, Any]

#: Reaches an adjacent Harvester for 4. Same card and same geometry as `test_lethal`.
ATTACKER = "razorback_boar"


def in_range(damage: int = 2, step: str = "strike") -> State:
    """Tharo on 3 HP with a boar already in range. One strike ends it."""
    state = boards.scenario(p0=[(ATTACKER, (2, 3))], harvesters=("ember", "tharo"),
                            harvester_tiles=((2, 5), (1, 4)), step=step)
    state["instances"][st.harvester(state, 1)]["damage"] = damage
    return state


def out_of_range(damage: int = 2) -> State:
    """The same kill, moved one tile away and the Movement Step still open.

    This is the position the whole module exists for: no single action wins, so a policy choosing
    one action at a time has nothing to reach for, and only a search that composes *move* with
    *strike* ever sees the win.
    """
    state = boards.scenario(p0=[(ATTACKER, (2, 2))], harvesters=("ember", "tharo"),
                            harvester_tiles=((2, 5), (1, 4)), step="movement")
    state["instances"][st.harvester(state, 1)]["damage"] = damage
    return state


def replay(state: State, line: list[dict[str, Any]]) -> State:
    """Play a plan back through the engine, asserting each step was genuinely offered.

    The plan is a promise that these actions are playable in this order. Checking it here is what
    stops the search returning a line the caller then has to discard.
    """
    for envelope in line:
        offers = game.legal_actions(state)
        assert any(envelope == offer for offer in offers), f"{envelope} was not legal"
        state = game.apply(state, envelope, check=False)
        settled = search.settle(state, 0)
        assert settled is not None
        state = settled.state
    return state


def test_finds_a_one_action_win() -> None:
    """The base case. The beam short-circuits a finished game to +1, so the winning line must
    score exactly 1.0 -- nothing else in the position can."""
    state = in_range()
    assert effective.remaining_hp(state, st.harvester(state, 1)) == 3

    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000)

    assert plan.value == pytest.approx(1.0)
    assert replay(state, plan.line)["winner"] == 0


def test_finds_a_win_that_takes_more_than_one_action() -> None:
    """The reason this module exists.

    From the Movement Step with the boar a tile short, no single action wins. The line has to
    close the distance, leave the Movement Step, enter the Strike Step and swing -- a conjunction
    a reactive policy has no way to reach for.
    """
    state = out_of_range()
    assert not _wins_in_one(state), "the position must not be winnable in a single action"

    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=12, budget=4000)

    assert plan.value == pytest.approx(1.0)
    assert len(plan.line) > 1, "a one-action line cannot win from here"
    assert replay(state, plan.line)["winner"] == 0


def test_a_position_with_no_win_scores_no_win() -> None:
    """The negative. With the Harvester on full HP nothing in the turn ends the game, so the null
    evaluator has nothing above zero to report -- and the search must not invent one."""
    state = in_range(damage=0)
    assert effective.remaining_hp(state, st.harvester(state, 1)) == 5

    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000)

    assert plan.value == pytest.approx(0.0)


def test_the_plan_is_playable_in_order() -> None:
    """Every action a plan names is legal at the moment it is reached. Asserted separately from
    the win, because a line that wins but cannot be played is worse than no line at all."""
    state = out_of_range()
    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=3000)
    replay(state, plan.line)


def test_a_tight_budget_truncates_rather_than_lying() -> None:
    """Cost is bounded, and the bound is reported.

    A truncated plan is still a plan -- the caller plays it and searches again -- but it must say
    so, because a caller that cannot tell a complete turn from an abandoned one has no way to
    decide whether widening the beam would buy anything.
    """
    state = out_of_range()

    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=12)

    assert plan.truncated
    assert plan.nodes <= 12 + 8, "the budget is a bound, not a suggestion"


def test_settle_passes_the_opponent_but_never_the_searcher() -> None:
    """`settle` closes the OPPONENT's windows and stops dead at the searcher's own decisions.

    That asymmetry is the whole contract: auto-passing the searcher would silently delete the
    decisions the search exists to make.
    """
    state = in_range()

    landed = search.settle(state, 0)

    assert landed is not None
    assert not landed.over
    assert landed.legal, "the searcher's own decisions are handed back, not consumed"
    assert all(entry["player"] == 0 for entry in landed.legal)


def test_the_turn_ending_is_what_stops_the_search() -> None:
    """A line that hands the turn over is finished and never expanded again -- otherwise the beam
    would plan the opponent's turn for them, which is exactly the hidden-information search
    `CLAUDE.md` rules out."""
    state = in_range(damage=0)

    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=6, budget=3000)
    final = replay(state, plan.line)

    assert final["winner"] is not None or final["active_player"] == 1


def _worst_first(nodes: list[Any], _player: int) -> list[list[dict[str, Any]]]:
    """A prior that ranks a winning strike LAST. Stands in for a policy that has not learnt to
    value the kill -- which is precisely the policy this search exists to compensate for."""
    ranked = []
    for node in nodes:
        strikes = [e for e in node.legal if e["action"]["type"] == "STRIKE"]
        others = [e for e in node.legal if e["action"]["type"] != "STRIKE"]
        ranked.append(others + strikes)
    return ranked


def test_a_prior_narrows_the_beam_without_changing_what_wins() -> None:
    """Ranking is allowed to decide what gets looked at. It must not decide what gets chosen: the
    critic still scores real resulting positions, so a generous `expand` finds the win even when
    the prior rates it last."""
    state = in_range()

    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000,
                            prior=_worst_first, expand=20)

    assert plan.value == pytest.approx(1.0)
    assert replay(state, plan.line)["winner"] == 0


def test_no_amount_of_pruning_hides_a_win_available_right_now() -> None:
    """The root is never pruned, so an immediate win is found however badly the prior rates it.

    This is the guarantee that makes `expand` safe to switch on. It was learnt the hard way: with
    the root pruned to the policy's top five, `seed 900000` walked past fourteen consecutive
    offers of an unanswerable win, because the kill sat sixth. Expanding one extra node costs a
    few dozen `apply` calls and buys back every outcome that is one action away.
    """
    state = in_range()

    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000,
                            prior=_worst_first, expand=1)

    assert plan.value == pytest.approx(1.0)
    assert replay(state, plan.line)["winner"] == 0


def test_pruning_can_still_hide_a_win_that_needs_setting_up() -> None:
    """The limit of that guarantee, stated as a test rather than left in a docstring.

    The root protects what is available *now*. It cannot protect a win that has to be assembled,
    because the actions building it are pruned at depth two and below. So `expand` remains a real
    trade -- which is why it defaults to off, and why the agent re-searches whenever a forced win
    appears that its plan is not going for.
    """
    state = out_of_range()

    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000,
                            prior=_worst_first, expand=1)

    assert plan.value < 1.0, "a multi-action win is not protected by expanding the root"


def test_expand_bounds_how_much_a_level_costs() -> None:
    """`expand` is the cost lever, so it has to actually bind."""
    state = out_of_range()

    wide = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=4000)
    narrow = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=4000,
                              prior=_worst_first, expand=2)

    assert narrow.nodes < wide.nodes


def _wins_in_one(state: State) -> bool:
    for envelope in game.legal_actions(state):
        after = game.apply(state, envelope, check=False)
        landed = search.settle(after, 0)
        if landed is not None and landed.state["winner"] == 0:
            return True
    return False
