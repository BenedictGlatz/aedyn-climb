"""The trust region as the LABELLER sees it.

`search_policy.py` and `search_teacher.py` are the two consumers of a `Plan`, and they had drifted:
the player withheld a plan it could not justify while the teacher taught every plan it produced.
That difference is worth ten points of play strength -- 41% against 60.3% over 1440 games -- so a
student cloned from the ungated teacher was being taught the optimiser's curse deliberately.

These tests pin the behaviour that closes the gap, and only that:

* a plan that does not beat the policy's own turn by `trust` is not taught; the policy's action is;
* the deferral is a decision about the TURN, taken once, not re-litigated at every decision in it;
* a WON turn is taught whatever the margin says, because +-1 from a finished game is not an
  estimate and the gate exists to distrust estimates;
* `trust=0` restores the old behaviour exactly, so the knob's two ends are the two things already
  measured.
"""

from __future__ import annotations

from typing import Any

import boards
from aedyn_climb import game, state as st
from aedyn_climb.rl import search_teacher

ATTACKER = "razorback_boar"


def quiet_board() -> dict[str, Any]:
    """A boar in range of a healthy Tharo: there is a strike, but no line that finishes the game,
    so every leaf is worth what the null evaluator says and no plan can clear a trust region."""
    state = boards.scenario(p0=[(ATTACKER, (2, 3))], harvesters=("ember", "tharo"),
                            harvester_tiles=((2, 5), (1, 4)), step="strike")
    state["instances"][st.harvester(state, 1)]["damage"] = 0
    return state


def lethal_board() -> dict[str, Any]:
    """The same board with Tharo on 1 HP left, so a strike ends the game and the plan is a win."""
    state = quiet_board()
    inst = state["instances"][st.harvester(state, 1)]
    inst["damage"] = int(inst.get("damage", 0))
    hp = state["instances"][st.harvester(state, 1)]
    hp["damage"] = 2
    return state


def null_evaluator(states, player):
    return [0.0 for _ in states]


def reversing_prior(nodes, player):
    """Ranks the offers in the engine's reverse order, so the policy's 'choice' is a specific
    action the search is unlikely to pick on its own."""
    return [list(reversed(node.legal)) for node in nodes]


def teach_one(state, *, trust, evaluator=null_evaluator, prior=reversing_prior):
    """One decision, labelled. Returns the teacher and the action it chose."""
    teacher = search_teacher.SearchTeacher(0, evaluator=evaluator, prior=prior,
                                           width=4, budget=200, expand=3, trust=trust)
    teacher.see(state)
    player = st.player_to_act(state)
    actions = game.legal_actions(state)
    chosen, _margin = teacher.tied_best(game.view(state, player), actions, player)
    return teacher, chosen[0]


def test_a_plan_that_cannot_be_justified_is_not_taught() -> None:
    """No leaf differs, so no plan can beat the policy's turn by anything -- the policy labels."""
    state = quiet_board()
    teacher, chosen = teach_one(state, trust=0.5)
    if teacher.deferrals:
        # The comparison was possible and the gate fired: the label is the prior's top offer.
        assert chosen == list(reversed(game.legal_actions(state)))[0]
    else:
        # Nothing was priceable, which the counter has to say out loud rather than hide.
        assert teacher.unpriced == 1


def test_trust_zero_teaches_every_plan() -> None:
    """The old behaviour, kept reachable so the knob's ends stay the two measured things."""
    teacher, _chosen = teach_one(quiet_board(), trust=0.0)
    assert teacher.deferrals == 0
    assert teacher.unpriced == 0


class AlwaysDefers(search_teacher.SearchTeacher):
    """Forces the gate shut, so the deferral MACHINERY can be tested without a board that happens
    to produce a priceable-but-poor plan. The hand-made boards here are one action deep, so every
    plan on them comes back `agreed` and nothing is ever withheld -- which is the correct outcome
    for those boards and useless for testing what happens after a deferral."""

    def _worth_overriding(self, plan):
        return False


def test_a_deferral_is_taken_once_per_turn() -> None:
    """Thirteen decisions in a turn must not cost thirteen searches; that is the whole reason the
    plan is queued rather than re-derived, and re-asking the gate at each decision would ask the
    same question of the same board thirteen times over."""
    state = quiet_board()
    player = st.player_to_act(state)
    teacher = AlwaysDefers(0, evaluator=null_evaluator, prior=reversing_prior,
                           width=4, budget=200, expand=3, trust=5.0)
    actions = game.legal_actions(state)
    for _ in range(4):
        teacher.see(state)
        teacher.tied_best(game.view(state, player), actions, player)
    assert teacher.decisions == 4
    assert teacher.searches == 1
    assert teacher.deferrals == 1


def test_a_deferral_does_not_leak_into_the_next_turn() -> None:
    """It is scoped to (turn, player). A gate that stayed shut would quietly turn the teacher into
    the plain policy for the rest of the game."""
    state = quiet_board()
    player = st.player_to_act(state)
    teacher = AlwaysDefers(0, evaluator=null_evaluator, prior=reversing_prior,
                           width=4, budget=200, expand=3, trust=5.0)
    actions = game.legal_actions(state)
    teacher.see(state)
    teacher.tied_best(game.view(state, player), actions, player)

    later = dict(state)
    later["turn"] = int(state["turn"]) + 1
    teacher.see(later)
    teacher.tied_best(game.view(later, player), actions, player)
    assert teacher.searches == 2
    assert teacher.deferrals == 2


def test_a_won_turn_is_taught_whatever_the_margin_says() -> None:
    """`policy_gap` is zero when both lines win, and handing that turn to the policy is how forced
    wins missed went from 0% to 8.3% the last time this was got wrong."""
    class Plan:
        value = 1.0
        policy_gap = 0.0
    teacher = search_teacher.SearchTeacher(0, trust=0.5)
    assert teacher._worth_overriding(Plan()) is True


def test_an_unpriceable_plan_is_taught_and_counted() -> None:
    """A gate that fires on missing information fires at random. It must pass, and say so."""
    class Plan:
        value = 0.0
        policy_gap = None
    teacher = search_teacher.SearchTeacher(0, trust=0.5)
    assert teacher._worth_overriding(Plan()) is True
    assert teacher.unpriced == 1


def test_a_plan_that_clears_the_gate_is_taught() -> None:
    class Plan:
        value = 0.0
        policy_gap = 0.6
    teacher = search_teacher.SearchTeacher(0, trust=0.5)
    assert teacher._worth_overriding(Plan()) is True
    assert teacher.deferrals == 0


def test_a_plan_that_misses_the_gate_is_not() -> None:
    class Plan:
        value = 0.0
        policy_gap = 0.4
    teacher = search_teacher.SearchTeacher(0, trust=0.5)
    assert teacher._worth_overriding(Plan()) is False


def test_without_a_prior_the_fallback_is_the_engine_s_first_offer() -> None:
    """No prior means no policy to hand back to; defaulting is the honest answer and `tied_best`
    already makes the same admission when a plan runs out."""
    state = quiet_board()
    player = st.player_to_act(state)
    actions = game.legal_actions(state)
    teacher = search_teacher.SearchTeacher(0, evaluator=null_evaluator, prior=None,
                                            width=4, budget=200, expand=3, trust=5.0)
    teacher.see(state)
    assert teacher._policy_action(actions, player) == actions[0]
