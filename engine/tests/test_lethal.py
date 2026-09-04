"""The missed-lethal probe: what counts as a one-action win, and what does not.

The probe exists because "the agent plays badly" is not a number. Its whole value depends on the
line between a win that was there for the taking and a win the opponent could have answered --
count them together and a policy that has learnt to respect a Fruit in the opponent's hand looks
exactly like one that cannot see a kill.

So these tests are about that line, and they are built from hand-made boards rather than from a
replay: a recording is a build product, and a test that needs one is a test that stops running the
day nobody regenerates it.
"""

from __future__ import annotations

from typing import Any

import boards
from aedyn_climb import effective, legal, state as st
from aedyn_climb.analysis import lethal

#: A 4-attack creature at (2,3) reaching Tharo at (1,4), the same geometry `test_engine_combat`
#: uses -- so a change to attack patterns fails there first, where it means something.
ATTACKER = "razorback_boar"

#: Quick, and an `ABSORB`, which is what makes it a real answer to a strike rather than a card
#: the opponent merely happens to be holding.
SHIELD = "bulwark_shieldfruit"

#: Not quick, so holding one is not an answer. The control for `SHIELD`.
NOT_AN_ANSWER = "provisions_valley"


def position(damage: int, p1_hand: tuple[str, ...] = ()) -> dict[str, Any]:
    """Tharo already damaged, with a boar in range and the Strike Step open."""
    state = boards.scenario(p0=[(ATTACKER, (2, 3))], harvesters=("ember", "tharo"),
                            harvester_tiles=((2, 5), (1, 4)), step="strike", p1_hand=p1_hand)
    state["instances"][st.harvester(state, 1)]["damage"] = damage
    return state


def strike(state: dict[str, Any]) -> dict[str, Any]:
    return boards.action(state, type="STRIKE", target=st.harvester(state, 1))


def something_else(state: dict[str, Any]) -> dict[str, Any]:
    """Any legal action that is not the kill -- what a policy plays when it walks past one."""
    for entry in legal.legal_actions(state):
        if entry["action"]["type"] != "STRIKE":
            return entry
    raise AssertionError("the position offers nothing but strikes")


def test_a_strike_that_ends_the_game_is_a_lethal_line() -> None:
    """The base case, and note what it does NOT do: nothing here adds attack up against HP. It
    plays the line through the engine and reads `winner`, so the probe cannot disagree with the
    combat maths."""
    state = position(damage=2)
    assert effective.remaining_hp(state, st.harvester(state, 1)) == 3

    lines = lethal.lethal_lines(state, 0)

    assert [entry["action"]["type"] for entry, _ in lines] == ["STRIKE"]
    assert [answerable for _, answerable in lines] == [False]


def test_a_strike_that_does_not_kill_is_not_a_lethal_line() -> None:
    """The probe is about wins, not about damage. A Harvester left standing is not a missed kill,
    and counting it as one would make the metric say the agent blunders every turn it attacks."""
    state = position(damage=0)
    assert effective.remaining_hp(state, st.harvester(state, 1)) == 5

    assert lethal.lethal_lines(state, 0) == []


def test_a_quick_absorb_in_the_opponents_hand_makes_the_line_contested() -> None:
    """**The distinction the whole probe turns on**, and the one the owner named: a Fruit they
    bought and have not played yet can absorb the damage, so declining to swing is a decision
    rather than a blunder. The probe asks the ENGINE whether they were offered anything -- it
    never reads their hand and judges it, which is the same reason `blocked` exists."""
    state = position(damage=2, p1_hand=(SHIELD,))

    lines = lethal.lethal_lines(state, 0)

    assert [answerable for _, answerable in lines] == [True]


def test_a_card_they_cannot_answer_with_leaves_the_line_unanswerable() -> None:
    """The control for the test above: holding a Fruit is not the same as holding an answer.
    Provisions is not quick, so the engine never offers them the window, and the win stands."""
    state = position(damage=2, p1_hand=(NOT_AN_ANSWER,))

    assert [answerable for _, answerable in lethal.lethal_lines(state, 0)] == [False]


def test_the_probe_counts_a_declined_win_as_missed() -> None:
    """`finish()` closes the turn. Until it does the win is still on the table, because the player
    may take it later in the same Strike Step -- see the deferral tests below."""
    state = position(damage=2)
    probe = lethal.LethalProbe()

    probe.watch(state, legal.legal_actions(state), something_else(state))
    probe.finish()

    assert (probe.offered, probe.taken, probe.missed) == (1, 0, 1)
    assert probe.contested_offered == 0
    assert probe.first_miss is not None
    assert probe.first_miss["harvester_hp"] == 3
    assert probe.first_miss["win_with"]["type"] == "STRIKE"


def test_the_probe_counts_a_taken_win_as_taken() -> None:
    state = position(damage=2)
    probe = lethal.LethalProbe()

    probe.watch(state, legal.legal_actions(state), strike(state))

    assert (probe.offered, probe.taken, probe.missed) == (1, 1, 0)


def test_a_contested_win_is_never_counted_as_a_miss() -> None:
    """Declining here may be right, so it may not land in the number that says "blunder"."""
    state = position(damage=2, p1_hand=(SHIELD,))
    probe = lethal.LethalProbe()

    probe.watch(state, legal.legal_actions(state), something_else(state))

    assert (probe.offered, probe.missed) == (0, 0)
    assert (probe.contested_offered, probe.contested_taken) == (1, 0)
    assert probe.first_miss is None


def test_an_ordinary_position_costs_nothing_and_counts_nothing() -> None:
    """The reason this can be left switched on: the filter is the action list, so a position with
    no strike at a Harvester in it never plays a line at all."""
    state = position(damage=0)
    probe = lethal.LethalProbe()

    probe.watch(state, legal.legal_actions(state), strike(state))

    assert probe.summary() == {"offered": 0, "taken": 0, "taken_after_a_detour": 0,
                               "contested_offered": 0, "contested_taken": 0, "first_miss": None}


def test_summaries_merge_across_matches() -> None:
    """Games are played in worker processes, so the counts come back as plain dicts and are added
    up at the end. The first miss survives the merge -- it is the one thing worth opening a
    replay at."""
    state = position(damage=2)
    missed = lethal.LethalProbe()
    missed.watch(state, legal.legal_actions(state), something_else(state))
    taken = lethal.LethalProbe()
    taken.watch(state, legal.legal_actions(state), strike(state))

    total = lethal.merge([missed.summary(), taken.summary(), None])

    assert (total.offered, total.taken, total.missed) == (2, 1, 1)
    assert total.first_miss == missed.first_miss
    assert "1/2 taken" in lethal.report(total)


def test_taking_the_win_after_doing_something_else_first_is_not_a_miss() -> None:
    """The correction that changed the number from 35% to 4%.

    A player holding a winning strike may bank a Fruit or activate something and swing later in
    the same Strike Step. Nothing is lost -- it is frequently the better line -- but a probe that
    judges each decision on its own books it as a declined win. Measured against a 10M checkpoint,
    67 of 191 lethal decisions read as missed, 52 of which were won later that same turn.
    """
    state = position(damage=2)
    probe = lethal.LethalProbe()
    offers = legal.legal_actions(state)

    probe.watch(state, offers, something_else(state))
    assert probe.missed == 0, "still open -- the turn has not ended"
    probe.watch(state, offers, strike(state))
    probe.finish()

    assert (probe.offered, probe.taken, probe.taken_after_a_detour) == (1, 0, 1)
    assert probe.missed == 0
    assert probe.first_miss is None, "nothing to open a replay at; the game was won"


def test_a_win_left_on_the_table_when_the_turn_ends_is_a_miss() -> None:
    """The other half: deferring the verdict must not swallow a real blunder. A new turn closes
    the old one, so the count lands without anybody having to call `finish`."""
    state = position(damage=2)
    probe = lethal.LethalProbe()

    probe.watch(state, legal.legal_actions(state), something_else(state))
    later = position(damage=2)
    later["turn"] = state["turn"] + 1
    probe.watch(later, legal.legal_actions(later), strike(later))
    probe.finish()

    assert probe.missed == 1, "the first turn ended with the win still there"
    assert probe.taken == 1, "and the second turn took its own"
    assert probe.taken_after_a_detour == 0
    assert probe.first_miss is not None
