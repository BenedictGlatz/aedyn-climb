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
from aedyn_climb import combat, effective, legal, state as st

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


def test_a_taunted_attacker_is_told_which_targets_taunt_took_and_who_took_them() -> None:
    """**A board that quietly stops offering a move looks exactly like a bug**, and this is the
    position where it does: an all-round attacker with a Taunt card beside it may hit only that
    card, and nothing else on the wire said why. It was reported as broken range the first time
    somebody met it.

    The pairing with `legal_targets` is the property worth holding: both start from the same
    reachable set, so every target the geometry offered is in exactly one of the two lists.
    """
    state = boards.scenario(p0=[("razorback_boar", (2, 3))], p1=[(TAUNT, (3, 3))],
                            harvesters=("ember", "tharo"),
                            harvester_tiles=((2, 5), (1, 4)), step="strike")
    attacker = boards.find(state, "razorback_boar")
    chomper = boards.find(state, TAUNT, owner=1)
    tharo = boards.find(state, "tharo", owner=1)

    assert combat.legal_targets(state, attacker) == [chomper]
    assert combat.withheld_targets(state, attacker) == [
        (tharo, {"keyword": "TAUNT", "sources": [chomper]})
    ]
    allowed = set(combat.legal_targets(state, attacker))
    withheld = {iid for iid, _ in combat.withheld_targets(state, attacker)}
    assert allowed | withheld == set(combat._reachable(state, attacker))
    assert not (allowed & withheld), "a target is offered or withheld, never both"


def test_a_locked_attacker_blames_both_taunts_rather_than_either() -> None:
    """Two Taunts in different directions leave nothing strikeable at all -- including the Taunt
    cards themselves. There is no single culprit, which is why `sources` is a list: naming one of
    them would be a sentence that is not true."""
    state = boards.scenario(p0=[("nobb_apprentice", (2, 1))],
                            p1=[(TAUNT, (1, 2)), (TAUNT, (3, 2))],
                            harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((0, 0), (5, 4)), step="strike")
    attacker = boards.find(state, "nobb_apprentice", index=1)

    withheld = combat.withheld_targets(state, attacker)
    assert {iid for iid, _ in withheld} == set(combat._reachable(state, attacker))
    for _iid, reason in withheld:
        assert reason["keyword"] == "TAUNT"
        assert len(reason["sources"]) == 2, "both, because neither alone is the reason"


def test_nothing_is_blocked_when_no_rule_is_withholding_anything() -> None:
    """The list is the narrow case, not "every illegal action". An ordinary board offers a full
    set of targets and withholds none, and a client lighting a withheld marker there would be
    inventing a constraint."""
    state = boards.scenario(p0=[("razorback_boar", (2, 3))], p1=[("emberfox", (3, 3))],
                            harvesters=("ember", "tharo"),
                            harvester_tiles=((2, 5), (1, 4)), step="strike")
    assert combat.withheld_targets(state, boards.find(state, "razorback_boar")) == []
    assert legal.blocked_actions(state) == []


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


# --- Q66: an Absorb amount is a pool, not a per-hit cap ----------------------------------------


def _shield(state, iid: str, **spec) -> None:
    """Put an ABSORB modifier on a card by hand, the way the atom would."""
    st.instance(state, iid)["modifiers"] = [
        {"source": iid, "duration": "END_OF_TURN", "absorb": {"used": 0, **spec}}
    ]


def test_an_absorb_amount_depletes_across_hits() -> None:
    """Q66. `absorb 3` soaks three damage in TOTAL, however many hits that takes -- not three off
    every hit, which is what the first implementation did and what nothing in the set exercised.

    The difference is the whole card: three off every hit for a turn is a far stronger effect than
    a three-point barrier, and Adamant Pear is the first card to give an amount at all.
    """
    from aedyn_climb import damage as dmg

    state = boards.scenario(p0=[(TAUNT, (2, 1))], harvesters=("bronn", "bronn"))
    victim = st.harvester(state, 0)
    _shield(state, victim, amount=3)

    dmg.deal(state, victim, 2)
    assert boards.damage_on(state, victim) == 0, "the first two are soaked"

    dmg.deal(state, victim, 2)
    assert boards.damage_on(state, victim) == 1, "only one point of the pool was left"

    dmg.deal(state, victim, 2)
    assert boards.damage_on(state, victim) == 3, "the pool is spent; damage lands in full"


def test_an_absorb_without_an_amount_still_prevents_everything() -> None:
    """Granite Magora's reading, and it must not be touched by the pool rule."""
    from aedyn_climb import damage as dmg

    state = boards.scenario(p0=[(TAUNT, (2, 1))], harvesters=("bronn", "bronn"))
    victim = st.harvester(state, 0)
    _shield(state, victim)

    for _ in range(4):
        dmg.deal(state, victim, 3)
    assert boards.damage_on(state, victim) == 0


def test_times_still_counts_hits_rather_than_damage() -> None:
    """Bulwark Shieldfruit: the next HIT, however big. `times` and `amount` answer different
    questions, which is what keeps the two barrier Fruits distinct."""
    from aedyn_climb import damage as dmg

    state = boards.scenario(p0=[(TAUNT, (2, 1))], harvesters=("bronn", "bronn"))
    victim = st.harvester(state, 0)
    _shield(state, victim, times=1)

    dmg.deal(state, victim, 4)
    assert boards.damage_on(state, victim) == 0, "one whole hit, whatever its size"
    dmg.deal(state, victim, 1)
    assert boards.damage_on(state, victim) == 1, "and then it is spent"


def test_each_target_gets_its_own_pool() -> None:
    """A shield record shared between targets would let one card's damage spend everybody's.
    Harmless while every Absorb was unlimited or single-target; not harmless once it depletes."""
    from aedyn_climb import damage as dmg

    state = boards.scenario(p0=[(TAUNT, (2, 1))], harvesters=("bronn", "bronn"))
    first, second = st.harvester(state, 0), st.harvester(state, 1)
    _shield(state, first, amount=3)
    _shield(state, second, amount=3)

    dmg.deal(state, first, 3)
    dmg.deal(state, second, 3)
    assert boards.damage_on(state, first) == 0
    assert boards.damage_on(state, second) == 0, "the other shield was not spent by the first"


def test_adamant_pear_is_a_barrier_rather_than_a_temporary_maximum() -> None:
    """The card the rule was changed for. It must not raise the Consumer's maximum at all -- the
    point of Q66 is that the damage never lands, so a Harvester does not meet the bonus wearing
    off (Q65) a turn later."""
    from aedyn_climb import cards

    atoms = [atom for effect in cards.card("adamant_pear")["effects"]
             for atom in effect["atoms"]]
    kinds = [atom["effect"] for atom in atoms]
    assert "ABSORB" in kinds and "MODIFY_STATS" not in kinds
    shield = next(atom for atom in atoms if atom["effect"] == "ABSORB")
    assert shield["params"]["amount"] == 3
    assert shield["params"]["duration"] == "END_OF_TURN"
    assert shield["target"] == {"select": "consumer"}
