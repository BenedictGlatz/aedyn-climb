"""The margins a plan reports, and the gate that reads them.

`first_gap` and `policy_gap` are both "how much did this decision matter", asked of different
alternatives -- the search's own second choice, and the turn the policy wanted. The second is what
decides whether the beam is allowed to override the policy at all, so these tests are about what
each number is measured BETWEEN:

* both are differences between **finished turns**, not between positions one action deep. That was
  the bug in the old `first_gap`, which described a comparison the search had not made;
* `policy_gap` is `None` whenever no override is happening or none can be priced, and `None` never
  withholds a plan -- a gate that fires on missing information is a gate that fires at random;
* and the two ends of the knob are the two things already on the shelf: `trust=0` is the search,
  a large `trust` is the plain policy.
"""

from __future__ import annotations

from typing import Any

import boards
import pytest
from aedyn_climb import game, state as st
from aedyn_climb.rl import search

ATTACKER = "razorback_boar"


def in_range(damage: int = 2) -> dict[str, Any]:
    """Tharo on 3 HP with a boar already in range: one strike ends it, so the search has a line
    worth an exact +1 and every other line is worth whatever the null evaluator says, which is 0."""
    state = boards.scenario(p0=[(ATTACKER, (2, 3))], harvesters=("ember", "tharo"),
                            harvester_tiles=((2, 5), (1, 4)), step="strike")
    state["instances"][st.harvester(state, 1)]["damage"] = damage
    return state


def _prior(order):
    """A stub prior that ranks the root's offers by a key, so a test can say which action the
    policy 'wanted' without dragging a checkpoint into the suite."""
    def rank(nodes, player):
        return [sorted(node.legal, key=order) for node in nodes]
    return rank


def test_the_margins_are_measured_between_finished_turns() -> None:
    """The correction. A winning turn is worth +1 and every other finished turn 0, so the gap
    between the best line and the best line starting anywhere else is the whole range."""
    state = in_range()
    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000)

    assert plan.value == pytest.approx(1.0)
    assert plan.first_gap == pytest.approx(1.0), "a win against a non-win is the whole range"


def test_a_position_with_nothing_to_choose_between_reports_no_margin() -> None:
    """Every finished turn scores the same, so the decision did not matter and the number says so
    rather than reporting the noise between two equal things."""
    state = in_range(damage=0)
    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000)

    assert plan.value == pytest.approx(0.0)
    assert plan.first_gap == pytest.approx(0.0)


def test_policy_gap_is_none_when_the_search_agrees_with_the_policy() -> None:
    """Nothing is being overridden, so there is nothing to price -- and a gate must not fire on a
    turn where it has no opinion."""
    state = in_range()
    winning_first = _prior(lambda e: 0 if e["action"]["type"] == "STRIKE" else 1)
    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000,
                            prior=winning_first)

    assert plan.value == pytest.approx(1.0)
    assert plan.policy_gap is None


def test_policy_gap_prices_the_override_when_the_policy_wanted_something_else() -> None:
    """The number the trust region reads: the search's turn is worth a win and the best turn
    starting with what the policy wanted is worth nothing, so overriding buys the whole range."""
    state = in_range()
    strike_last = _prior(lambda e: 1 if e["action"]["type"] == "STRIKE" else 0)
    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000,
                            prior=strike_last)

    assert plan.value == pytest.approx(1.0)
    assert plan.policy_gap is not None
    assert plan.policy_gap == pytest.approx(1.0)


def test_without_a_prior_there_is_no_policy_to_compare_against() -> None:
    """`plan_turn` is handed an ordering, not a policy, so with no prior it cannot know what the
    policy wanted and says so instead of guessing that the first offer was it."""
    state = in_range()
    plan = search.plan_turn(state, 0, search.terminal_evaluator, width=8, budget=2000)

    assert plan.policy_gap is None


# --- the gate ------------------------------------------------------------------------------------


class _Plan:
    """Just the two fields `_worth_overriding` reads."""

    def __init__(self, policy_gap: float | None, value: float = 0.0) -> None:
        self.policy_gap = policy_gap
        self.value = value


def _gate(trust: float, gap: float | None) -> tuple[bool, int]:
    from aedyn_climb.rl.search_policy import SearchOpponent

    agent = SearchOpponent.__new__(SearchOpponent)
    agent._trust = trust
    agent.unpriced = agent.agreed = agent.unfinished = agent.cashed = 0
    return agent._worth_overriding(_Plan(gap)), agent.unpriced


def test_trust_zero_keeps_every_plan() -> None:
    """The old behaviour, and the default, so nothing changes until somebody asks for it."""
    assert _gate(0.0, None) == (True, 0)
    assert _gate(0.0, -5.0) == (True, 0), "not even a plan the policy beats"


def test_a_plan_that_does_not_clear_the_threshold_is_withheld() -> None:
    """The point. 0.07 is the critic's own within-position resolution, so a margin below it is a
    difference the critic cannot actually see."""
    assert _gate(0.07, 0.5)[0] is True, "a large margin is a real preference"
    assert _gate(0.07, 0.01)[0] is False, "a margin under the noise floor is not"
    assert _gate(0.07, 0.07)[0] is True, "the threshold itself passes"


def test_a_forced_win_clears_any_sane_threshold() -> None:
    """Why one number can keep what the search is good at and drop what it is bad at: a terminal
    position is scored exactly at +-1, orders of magnitude above the critic's resolution."""
    assert _gate(0.07, 1.0)[0] is True
    assert _gate(0.5, 1.0)[0] is True


def test_an_unpriced_plan_is_played_and_counted() -> None:
    """A gate that fires on missing information fires at random. The plan goes through, and the
    counter is what says whether the trust region was ever able to do its job."""
    kept, unpriced = _gate(0.07, None)
    assert kept is True
    assert unpriced == 1


def test_a_won_turn_is_never_withheld() -> None:
    """`policy_gap` compares against the best line STARTING with the policy's action -- a line the
    search found and the policy has no obligation to follow. When both win, the gap is zero and the
    plan would go to a policy that may not execute the win. Measured the moment the comparison
    started working: forced wins missed 0% -> 8.3%."""
    from aedyn_climb.rl.search_policy import SearchOpponent, WON

    agent = SearchOpponent.__new__(SearchOpponent)
    agent._trust, agent.unpriced, agent.agreed, agent.unfinished, agent.cashed = 0.5, 0, 0, 0, 0

    won = _Plan(0.0)
    won.value = WON
    assert agent._worth_overriding(won) is True
    assert agent.cashed == 1

    ordinary = _Plan(0.0)
    ordinary.value = 0.4
    assert agent._worth_overriding(ordinary) is False
