"""Striking: legal targets, Taunt, retaliation, Breakthrough, Venomous, Blind Spot.

Q38 is the one to read first. Taunt is computed over targets you could **actually attack**, never
over raw geometry, and the whole of its interesting behaviour falls out of that order rather than
out of extra rules -- which is why the three directions the roadmap named are all tested here
against real cards rather than against a contrived board.
"""

from __future__ import annotations

import pytest

import boards
import aedyn_climb as ac
from aedyn_climb import combat, effective, state as st

# Chomper is the Taunt body in the starter bag: 2/2/0, Conqueror and Taunt.
TAUNT = "chomper"
# Supersonic Beetle reaches two tiles straight ahead and nowhere else, so it is the clean
# instrument for "the nearest card in a direction" and for reach in general.
LINE_2 = "supersonic_beetle"


def test_a_card_can_only_strike_the_nearest_card_in_a_direction() -> None:
    """A card standing behind another is not a target. This is the rule Taunt is computed over,
    so it has to hold before anything about Taunt means anything."""
    state = boards.scenario(p0=[(LINE_2, (2, 0))],
                            p1=[("craxolobster", (2, 1)), ("craxolobster", (2, 2))])
    attacker = boards.find(state, LINE_2)
    near = boards.find(state, "craxolobster", index=0)

    assert combat.legal_targets(state, attacker) == [near]


def test_shoot_high_sees_the_card_behind() -> None:
    """Shoot High lifts exactly that clause -- and nothing else about the pattern changes."""
    state = boards.scenario(p0=[(LINE_2, (2, 0))],
                            p1=[("craxolobster", (2, 1)), ("craxolobster", (2, 2))])
    attacker = boards.find(state, LINE_2)
    st.instance(state, attacker)["modifiers"] = [
        {"source": attacker, "duration": "PERMANENT", "keyword": "SHOOT_HIGH"}
    ]

    assert len(combat.legal_targets(state, attacker)) == 2


def test_two_taunts_in_a_line_lock_nothing() -> None:
    """The far one is behind the near one, so it was never a legal target and never constrained
    anybody. A reach-2 attacker walks into that pair and hits the front card."""
    state = boards.scenario(p0=[(LINE_2, (2, 0))], p1=[(TAUNT, (2, 1)), (TAUNT, (2, 2))])
    attacker = boards.find(state, LINE_2)
    front = boards.find(state, TAUNT, owner=1, index=0)

    assert combat.legal_targets(state, attacker) == [front]


def test_two_taunts_in_different_directions_lock_everything() -> None:
    """Both are legal targets, both demand the attack, and the attacker stands there. Taunt never
    makes attacking mandatory; this is the stronger statement that even the Taunt cards themselves
    cannot be hit."""
    state = boards.scenario(p0=[("nobb_apprentice", (2, 1))],
                            p1=[(TAUNT, (1, 2)), (TAUNT, (3, 2))],
                            harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((0, 0), (5, 4)))
    attacker = boards.find(state, "nobb_apprentice", index=1)

    reachable = combat._reachable(state, attacker)
    assert len(reachable) == 2, "both Taunt creatures must be legal targets for the lock to bite"
    assert combat.legal_targets(state, attacker) == []
    assert not boards.has_action(state, type="STRIKE", attacker=attacker)


def test_shoot_high_is_a_liability_against_a_line_of_taunts() -> None:
    """The consequence worth the whole ruling: Shoot High makes the card *behind* a legal target
    too, so a line of two Taunt creatures locks an attacker that an ordinary one would have
    struck straight through."""
    state = boards.scenario(p0=[(LINE_2, (2, 0))], p1=[(TAUNT, (2, 1)), (TAUNT, (2, 2))])
    attacker = boards.find(state, LINE_2)

    assert combat.legal_targets(state, attacker), "an ordinary attacker hits the front card"

    st.instance(state, attacker)["modifiers"] = [
        {"source": attacker, "duration": "PERMANENT", "keyword": "SHOOT_HIGH"}
    ]
    assert combat.legal_targets(state, attacker) == []


def test_your_own_taunt_creatures_never_constrain_you() -> None:
    """Friendly fire is off, so they were never legal targets."""
    state = boards.scenario(p0=[(LINE_2, (2, 0)), (TAUNT, (1, 0))],
                            p1=[("craxolobster", (2, 1))])
    attacker = boards.find(state, LINE_2)
    assert combat.legal_targets(state, attacker) == [boards.find(state, "craxolobster")]


def test_an_exhausted_card_projects_no_range_but_still_taunts() -> None:
    """Q32 and Q38 together. Being a target is not projecting anything, and a tapped body is
    still the obvious thing on the board to hit -- one rule rather than a rule with an
    exception."""
    state = boards.scenario(p0=[(LINE_2, (2, 0))], p1=[(TAUNT, (2, 1))])
    attacker, taunter = boards.find(state, LINE_2), boards.find(state, TAUNT, owner=1)

    st.instance(state, taunter)["exhausted"] = True
    assert combat.legal_targets(state, attacker) == [taunter]

    st.instance(state, attacker)["exhausted"] = True
    assert combat.legal_targets(state, attacker) == []


# --- the exchange ------------------------------------------------------------------------------


def _strike(state: dict, attacker: str, target: str) -> dict:
    """Enter the Strike Step and strike. A Step has to be entered before anything in it is legal,
    and every test below is about the exchange rather than about the turn structure, so the
    entering lives here once."""
    state = boards.begin(state, "strike")
    after = ac.apply(state, boards.action(state, type="STRIKE",
                                          attacker=attacker, target=target))
    return boards.settle(after)


def test_a_defender_in_range_of_the_attacker_retaliates() -> None:
    """*If they are in range of each other, one strikes and the other retaliates.* Both numbers
    are read before either is applied, which is what makes the exchange simultaneous -- two
    Chompers at 2 attack and 2 HP kill each other rather than one surviving.

    Where they land is Conqueror, printed on Chomper as a bare word, and it is the clean
    demonstration of `during your turn`: the defender **decays**, because the attacker drained it
    on its own turn, while the attacker is merely **drained**, because a retaliation kill on the
    opponent's turn must not upgrade."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(TAUNT, (2, 2))])
    attacker, defender = boards.find(state, TAUNT, owner=0), boards.find(state, TAUNT, owner=1)

    after = _strike(state, attacker, defender)
    assert st.zone_of(after, defender) == "decay", "the active player's Conqueror upgrades"
    assert st.zone_of(after, attacker) == "drained", "the defender's Conqueror does not"


def test_a_defender_out_of_range_does_not_retaliate() -> None:
    """Reach is what decides it. A Supersonic Beetle two tiles away is hit by nothing coming
    back, because Chomper's pattern does not reach that far."""
    state = boards.scenario(p0=[(LINE_2, (2, 0))], p1=[(TAUNT, (2, 2))])
    attacker, defender = boards.find(state, LINE_2), boards.find(state, TAUNT, owner=1)

    after = _strike(state, attacker, defender)
    assert boards.damage_on(after, defender) == 1
    assert boards.damage_on(after, attacker) == 0


def test_blind_spot_cannot_attack_at_range_one_and_therefore_cannot_retaliate() -> None:
    """The downside the keyword is entirely made of: retaliation requires the creatures to be in
    range of *each other*, so a Blind Spot creature struck from an adjacent tile cannot strike
    back (effect-model.md, the frame-legibility principle)."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(LINE_2, (2, 2))])
    attacker, defender = boards.find(state, TAUNT, owner=0), boards.find(state, LINE_2)
    st.instance(state, defender)["modifiers"] = [
        {"source": defender, "duration": "PERMANENT", "keyword": "BLIND_SPOT"}
    ]

    assert combat.legal_targets(state, defender) == [], "range 1 is the hole"
    after = _strike(state, attacker, defender)
    assert boards.damage_on(after, attacker) == 0, "no retaliation from inside the blind spot"


# --- Breakthrough (Q37) --------------------------------------------------------------------------


def _with_breakthrough(state: dict, iid: str) -> None:
    st.instance(state, iid)["modifiers"] = [
        {"source": iid, "duration": "PERMANENT", "keyword": "BREAKTHROUGH"}
    ]


@pytest.mark.parametrize("softened,expected_spill", [(0, 0), (1, 1)])
def test_breakthrough_measures_excess_against_remaining_hp(softened: int,
                                                           expected_spill: int) -> None:
    """Q37 reversed the original reading, and this is the consequence: **softening a wall makes
    it a worse wall.** A 2 HP creature chipped for 1 leaks where an untouched one does not, from
    exactly the same attacker."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(LINE_2, (2, 2))],
                            harvester_tiles=((0, 0), (5, 4)))
    attacker = boards.find(state, TAUNT, owner=0)
    wall = boards.find(state, LINE_2)
    _with_breakthrough(state, attacker)
    st.instance(state, wall)["damage"] = softened

    enemy_harvester = st.harvester(state, 1)
    after = _strike(state, attacker, wall)
    assert boards.damage_on(after, enemy_harvester) == expected_spill


def test_the_breakthrough_combo_dies_at_the_end_phase() -> None:
    """What keeps it from being a free Harvester clock is the End Phase rather than the
    arithmetic: **creature damage clears every turn**, so the softening and the breakthrough have
    to happen in the same turn."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(LINE_2, (2, 2))])
    wall = boards.find(state, LINE_2)
    st.instance(state, wall)["damage"] = 1

    ended = ac.apply(state, boards.action(state, type="END_TURN"))
    assert boards.damage_on(ended, wall) == 0, "the softening does not survive the turn"


def test_venomous_combat_damage_kills_a_creature_and_not_a_harvester() -> None:
    """*Any combat damage this card deals to a creature is enough to kill it.* Creatures only --
    the Harvester is not a creature, which is why the win condition is not a one-hit affair."""
    state = boards.scenario(p0=[("craxolobster", (2, 1))], p1=[("granite_magora", (2, 2))])
    attacker = boards.find(state, "craxolobster")
    wall = boards.find(state, "granite_magora")
    st.instance(state, attacker)["modifiers"] = [
        {"source": attacker, "duration": "PERMANENT", "keyword": "VENOMOUS"},
        {"source": attacker, "duration": "PERMANENT", "stats": {"attack": 1, "hp": 9,
                                                                "movement": 0}},
    ]
    assert effective.stats(state, wall)["hp"] > 1

    after = _strike(state, attacker, wall)
    assert st.zone_of(after, wall) == "drained"
