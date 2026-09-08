"""The reach probe: what counts as a strike the policy could have walked to.

`lethal.py` counts the wins a policy walked past and `exposure.py` the losses it walked into. This
counts the third thing -- attacks it never repositioned to make -- and its whole value is the line
it draws, so these tests are about the line rather than the arithmetic:

* a strike that needs a move is kept **apart** from one already on offer, because the two have
  different causes and the interesting number is buried if they are added together;
* the engine decides what is reachable, not the geometry: a Harvester behind a **Taunt** creature
  was never a legal target and must not be counted as one;
* the cheap Chebyshev gate must reject far-away cards **without spending an `apply`**, since a
  probe that dominates the run it measures is worse than no probe;
* and a card that has already moved, or is exhausted, is not a candidate at all.

Hand-made boards throughout, for the reason `test_exposure.py` gives.
"""

from __future__ import annotations

from typing import Any

import boards
from aedyn_climb import legal, state as st
from aedyn_climb.analysis import approach, reach

#: Diagonals only, range 1, Movement 2. The card the probe exists because of: it cannot strike the
#: tile directly in front of it, so standing behind a Harvester it threatens nothing forever.
DIAGONAL = "crimson_nightstalker"
#: Straight ahead, range 2 -- an attacker that needs no sidestep.
FORWARD = "supersonic_beetle"
#: 2 Attack, 2 HP, 0 Movement, and TAUNT, which is what takes a Harvester off the target list.
TAUNTER = "chomper"


def _watch(state: dict[str, Any], *actions: dict[str, Any]) -> reach.ReachProbe:
    """Run the probe over a sequence of envelopes, without applying any of them.

    Nothing is applied because every assertion here is about the SURVEY -- what was on offer when
    the turn opened -- and the survey happens on the first envelope watched. Driving real turns
    would make each of these partly a test of the turn structure.
    """
    probe = reach.ReachProbe()
    offers = legal.legal_actions(state)
    for action in actions:
        probe.watch(state, offers, action)
    probe.finish()
    return probe


def _sidestep_board() -> dict[str, Any]:
    """The Crimson Nightstalker case, reduced. It stands directly below the enemy Harvester, whose
    tile its diagonal pattern cannot touch; one step sideways puts the Harvester on a diagonal."""
    return boards.scenario(p0=[(DIAGONAL, (2, 4))], harvester_tiles=((0, 0), (2, 5)), active=0)


# --- the case the probe was built for ----------------------------------------------------------


def test_a_sidestep_that_creates_a_diagonal_is_found() -> None:
    """The recorded game in one board. Nothing is in range, the engine is asked, and it offers the
    move -- so the turn goes in the denominator the agent was failing 89% of."""
    state = _sidestep_board()
    probe = _watch(state, boards.action(state, type="BEGIN_STEP", step="movement"))

    assert probe.in_range_at_start == 0, "a diagonal pattern cannot hit the tile in front of it"
    assert probe.reachable_by_moving == 1
    assert probe.reachable_struck == 0
    assert probe.first_miss["card"] == DIAGONAL
    assert probe.probe_applies > 0, "this one had to be verified against the engine"


def test_striking_the_harvester_clears_the_turn() -> None:
    """The verdict is deferred to the end of the turn, so a strike anywhere in it counts -- the
    same correction `LethalProbe` carries, and for the same reason."""
    state = _sidestep_board()
    harvester = st.harvester(state, 1)
    strike = {"player": 0, "action": {"type": "STRIKE", "attacker": "irrelevant",
                                      "target": harvester}}
    probe = _watch(state, boards.action(state, type="BEGIN_STEP", step="movement"), strike)

    assert probe.reachable_by_moving == 1
    assert probe.reachable_struck == 1
    assert probe.first_miss is None


def test_a_strike_already_on_offer_is_counted_separately() -> None:
    """A card that needs no move belongs in the other bucket. Adding the two together is what
    would hide an 89% miss rate inside a 53% one."""
    state = boards.scenario(p0=[(FORWARD, (2, 3))], harvester_tiles=((0, 0), (2, 5)), active=0)
    probe = _watch(state, boards.action(state, type="BEGIN_STEP", step="movement"))

    assert probe.in_range_at_start == 1
    assert probe.reachable_by_moving == 0
    assert probe.probe_applies == 0, "nothing to prove when the shot is already there"


# --- the line the probe draws ------------------------------------------------------------------


def test_a_taunt_creature_takes_the_harvester_off_the_list() -> None:
    """**Why `combat.legal_targets` and not raw geometry.** The Harvester is standing inside the
    Beetle's pattern and is still not a legal target, so a probe reading tiles would report a
    strike the engine would refuse."""
    clear = boards.scenario(p0=[(FORWARD, (2, 3))], harvester_tiles=((0, 0), (2, 5)), active=0)
    beetle = boards.find(clear, FORWARD, owner=0)
    assert approach.already_in_range(clear, 0, st.harvester(clear, 1)) == [beetle], \
        "the same board without the Taunt creature does offer the Harvester"

    state = boards.scenario(p0=[(FORWARD, (2, 3))], p1=[(TAUNTER, (2, 4))],
                            harvester_tiles=((0, 0), (2, 5)), active=0)
    assert approach.already_in_range(state, 0, st.harvester(state, 1)) == [], \
        "Taunt withdrew it, and only `combat.legal_targets` knows that"
    assert _watch(state, boards.action(state, type="BEGIN_STEP",
                                       step="movement")).in_range_at_start == 0


def test_the_cheap_gate_rejects_a_distant_card_without_spending_an_apply() -> None:
    """Movement 2 plus a range of 1 cannot cross five tiles, and finding that out must cost a
    subtraction rather than a simulation."""
    state = boards.scenario(p0=[(DIAGONAL, (2, 0))], harvester_tiles=((0, 0), (2, 5)), active=0)
    stalker = boards.find(state, DIAGONAL, owner=0)
    harvester_tile = st.instance(state, st.harvester(state, 1))["tile"]

    assert not approach.conceivably_reachable(state, stalker, harvester_tile)
    probe = _watch(state, boards.action(state, type="BEGIN_STEP", step="movement"))
    assert probe.probe_applies == 0
    assert probe.reachable_by_moving == 0


def test_a_card_with_no_move_left_is_not_a_candidate() -> None:
    """Exhausted, or already moved this turn. Either way the reposition is not available, and
    counting it would report a miss the player could not have avoided."""
    state = _sidestep_board()
    stalker = boards.find(state, DIAGONAL, owner=0)
    harvester = st.harvester(state, 1)

    st.instance(state, stalker)["exhausted"] = True
    assert approach.candidates(state, 0, harvester) == []

    st.instance(state, stalker)["exhausted"] = False
    st.instance(state, stalker)["moved_this_turn"] = True
    assert approach.candidates(state, 0, harvester) == []


def test_a_spent_movement_step_is_recorded_rather_than_guessed_at() -> None:
    """A Step already entered cannot be re-opened on a copy, so the engine cannot be asked. That
    turn is counted as unverifiable -- which is what makes verified reach a floor."""
    state = _sidestep_board()
    state["players"][0]["steps_used"]["movement"] = True
    probe = _watch(state, boards.action(state, type="BEGIN_STEP", step="strike"))

    assert probe.movement_step_already_spent == 1
    assert probe.reachable_by_moving == 0
    assert probe.probe_applies == 0


def test_the_step_the_turn_opened_with_is_recorded() -> None:
    """The precondition count. A turn that enters the Strike Step first cannot move-then-strike
    for the rest of it, since a Step is spent the moment it is entered."""
    state = _sidestep_board()
    first_strike = {"player": 0, "action": {"type": "BEGIN_STEP", "step": "strike"}}
    assert _watch(state, first_strike).strike_before_movement == 1

    first_move = boards.action(state, type="BEGIN_STEP", step="movement")
    assert _watch(state, first_move).strike_before_movement == 0


def test_answering_a_window_on_the_opponents_turn_is_not_a_turn() -> None:
    """There is no Movement Step to open and no strike to decline while it is not your turn, so
    those decisions must stay out of the denominator."""
    state = _sidestep_board()
    theirs = {"player": 1, "action": {"type": "PASS"}}

    assert _watch(state, theirs).turns_surveyed == 0


def test_the_summary_survives_the_round_trip_through_plain_dicts() -> None:
    """`merge` is fed dicts that have crossed a process boundary, so it must rebuild from them and
    keep the first worked example."""
    probe = _watch(_sidestep_board(),
                   boards.action(_sidestep_board(), type="BEGIN_STEP", step="movement"))

    total = reach.merge([probe.summary(), probe.summary(), None, {}])
    assert total.reachable_by_moving == 2
    assert total.first_miss["card"] == DIAGONAL
    assert "only after moving" in reach.report(total)
    assert "no turn was ever surveyed" in reach.report(reach.ReachProbe())


def test_a_miss_says_whether_it_swung_at_anything_at_all() -> None:
    """**The split that keeps the headline honest.** The probe is Harvester-scoped, so a policy
    that gets better at killing creatures reads as though it got worse -- which is exactly what
    happened when the greedy scoring fix landed. Only "swung at nothing" is unambiguous."""
    state = _sidestep_board()
    opening = boards.action(state, type="BEGIN_STEP", step="movement")
    elsewhere = {"player": 0, "action": {"type": "STRIKE", "attacker": "x", "target": "y"}}

    quiet = _watch(state, opening)
    assert quiet.reachable_by_moving == 1 and quiet.reachable_swung_elsewhere == 0

    busy = _watch(state, opening, elsewhere)
    assert busy.reachable_by_moving == 1 and busy.reachable_swung_elsewhere == 1
    assert busy.reachable_struck == 0, "it still never hit the Harvester"
    assert "swung at nothing at all" in reach.report(reach.merge([busy.summary()]))
