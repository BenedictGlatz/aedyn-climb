"""Striking: who may be hit, and what happens when they are.

**Work out legal targets first, then apply Taunt** (Q38). Taunt is a constraint on *which* of your
legal targets you must pick, computed over targets you could actually attack and never over raw
geometry. That order is what makes reach and position matter more than stats:

* two Taunt creatures in a line lock nothing -- the far one was never a legal target;
* two in different directions lock everything, and the attacker stands there;
* Shoot High is a liability, because it makes the card *behind* a legal target too;
* longer reach is easier to lock, and the narrow attacker keeps swinging.

Resolving a Strike runs in a fixed order (Q23): `ON_STRIKE` effects, then damage and retaliation
**simultaneously**, then `ON_KILL` and `ON_DAMAGE_DEALT` onto the new chain.
"""

from __future__ import annotations

from typing import Any

from . import board, cards, damage as dmg, effective, markers, state as st, zones
from .effects import triggering

State = dict[str, Any]


def legal_targets(state: State, attacker: str) -> list[str]:
    """Everything this card may strike, Taunt included. An empty list is a card that cannot
    attack -- which is what two Taunts in different directions produce, and is a real board
    state rather than an error."""
    reachable = _reachable(state, attacker)
    taunting = [iid for iid in reachable if effective.has_keyword(state, iid, "TAUNT")]
    if len(taunting) == 1:
        return taunting
    if len(taunting) > 1:
        # The constraints contradict each other: you can never satisfy both, so the attacker
        # cannot strike at all this turn. Taunt never makes attacking mandatory -- this is the
        # stronger statement that even the Taunt cards themselves cannot be hit.
        return []
    return reachable


def withheld_targets(state: State, attacker: str) -> list[tuple[str, dict[str, Any]]]:
    """The targets geometry offered that a rule then took away, each with the rule that took it.

    **The client cannot work either half of this out**, which is why it is here. Which cards a
    pattern reaches is geometry, and why one of them is not offered is this file's two-stage
    narrowing -- a client reconstructing "normally reachable" would be holding the rule (hard
    rule 1), and one guessing at the reason would be inventing it. A player who has just been
    told they cannot hit the card standing next to them reports it as a bug, and did.

    The pairing with `legal_targets` is exact by construction: both start from `_reachable`, so
    a target is in one list or the other and never in both or neither.

    `sources` is a LIST because the two Taunt cases are different rulings and one of them has no
    single culprit. One Taunt in range names it; two contradict each other and lock the attacker
    entirely (Q38), and blaming either one alone would be a sentence that is not true.
    """
    reachable = _reachable(state, attacker)
    allowed = set(legal_targets(state, attacker))
    taunting = [iid for iid in reachable if effective.has_keyword(state, iid, "TAUNT")]
    if not taunting:
        return []
    return [(iid, {"keyword": "TAUNT", "sources": list(taunting)})
            for iid in reachable if iid not in allowed]


def _reachable(state: State, attacker: str) -> list[str]:
    """Legal targets before Taunt: the printed pattern, the nearest card in each direction,
    friendly fire off, and an exhausted attacker projecting no range at all."""
    inst = st.find(state, attacker)
    if inst is None or inst["zone"] != "field":
        return []
    if effective.has_keyword(state, attacker, markers.DIVING):
        return []

    pattern = effective.attack_pattern(state, attacker)
    shoot_high = effective.has_keyword(state, attacker, "SHOOT_HIGH")
    blind_spot = effective.has_keyword(state, attacker, "BLIND_SPOT")
    side = inst["controller"]

    found: list[str] = []
    for direction in board.DIRECTIONS:
        for distance in range(1, pattern.get(direction, 0) + 1):
            tile = board.step(inst["tile"], direction, inst["facing"], distance)
            if not board.in_bounds(tile):
                break
            occupant = st.occupant(state, tile)
            if occupant is None:
                continue
            blocked_here = blind_spot and distance == 1
            if (st.controlled_by(state, occupant) != side and not blocked_here
                    and not effective.has_keyword(state, occupant, markers.DIVING)):
                found.append(occupant)
            if not shoot_high:
                # A card standing behind another is not a target. Shoot High is what lifts this,
                # and it is the same clause that makes Shoot High worse against a Taunt board.
                break
    return found


def can_strike(state: State, attacker: str) -> bool:
    """Has this card a swing left. One per turn plus whatever EXTRA_ATTACKS has granted it -- the
    existence of that keyword is what says the base is one."""
    inst = st.find(state, attacker)
    if inst is None or inst["zone"] != "field" or inst.get("exhausted"):
        return False
    if cards.card(st.card_id(state, attacker))["attack_pattern"] is None:
        return False
    allowed = 1 + effective.extra_attacks(state, attacker)
    return inst.get("attacks_used", 0) < allowed


def declare(state: State, attacker: str, target: str, resolver: int) -> None:
    """Put the Strike on the chain, with its defender locked (Q23), and put any `ON_STRIKE`
    effects on top of it.

    Those go on **now** rather than into the trigger pool, because `rules_in_depth.md` puts them
    inside the Strike's own resolution: `Strike: +1/0/0` has to reach the damage step in time. The
    chain resolves from the back, so a link pushed above the Strike resolves before it -- and a
    Quick response pushed later still resolves before both.
    """
    from . import chain

    st.instance(state, attacker)["attacks_used"] = st.instance(state, attacker).get(
        "attacks_used", 0) + 1
    chain.push_action(state, "STRIKE", attacker, resolver=resolver, chosen_targets=[target])
    state["pending"]["priority"] = None

    event = {"defender": target, "attacker": attacker}
    for index, effect in _effects_of(state, attacker):
        if effect["trigger"] == "ON_STRIKE":
            chain.push_effect(state, attacker, index, resolver=resolver,
                              opens_window=False, event=event)
    chain.open_window(state)


def _effects_of(state: State, iid: str) -> list[tuple[int, dict[str, Any]]]:
    return effective.all_effects(state, iid)


def resolve_strike(state: State, frame: dict[str, Any]) -> None:
    """Damage and retaliation, simultaneously.

    Simultaneous is the whole content of the rule: a creature exhausted, pushed or moved **by the
    very attack it is defending against** still strikes back, which is why both sides' numbers are
    read before either is applied. A Strike is cancelled if the striker's HP reached 0 in the same
    chain, and a target that is gone -- or merely out of reach, after a Vortex Bloom -- is skipped
    with nothing refunded.
    """
    attacker = frame["source"]
    targets = frame.get("chosen_targets", [])
    if not targets or not st.on_field(state, attacker):
        return
    defender = targets[0]
    if not st.on_field(state, defender):
        return
    if effective.has_keyword(state, attacker, markers.DIVING):
        return
    if defender not in _reachable(state, attacker):
        return

    outgoing = effective.stats(state, attacker)["attack"]
    excess = dmg.excess_over_remaining(state, defender, outgoing)
    retaliation = _retaliation(state, attacker, defender)

    dealt = dmg.deal(state, defender, outgoing, combat=True, source=attacker)
    taken = dmg.deal(state, attacker, retaliation, combat=True, source=defender)

    _after_damage(state, attacker, defender, dealt, excess)
    _after_damage(state, defender, attacker, taken, 0)
    _resolve_deaths(state, [(attacker, defender), (defender, attacker)])


def _retaliation(state: State, attacker: str, defender: str) -> int:
    """*If they are in range of each other, one strikes and the other retaliates.*

    Retaliation is not a choice, so Taunt does not touch it -- a locked attacker still strikes
    back when it is attacked. An exhausted defender projects no range and cannot retaliate, and
    a Blind Spot defender struck from an adjacent tile cannot either, which is the downside that
    keyword is entirely made of.
    """
    if attacker not in _reachable(state, defender):
        return 0
    return effective.stats(state, defender)["attack"]


def _after_damage(state: State, dealer: str, victim: str, amount: int, excess: int) -> None:
    if amount <= 0:
        return
    event = {"defender": victim, "victim": victim, "attacker": dealer, "excess_damage": excess}
    triggering.fire_on(state, dealer, "ON_DAMAGE_DEALT", event)
    triggering.fire_on(state, victim, "ON_DAMAGED", {"attacker": dealer, "victim": victim})


def _resolve_deaths(state: State, exchanges: list[tuple[str, str]]) -> None:
    """A creature reduced to 0 HP is **drained**, not decayed -- which is exactly why Conqueror
    is written as an `ON_DRAIN` trigger that converts the drain into a decay and drags the killer
    onto the vacated tile.

    Both halves of the exchange are settled before either card leaves, so a mutual kill takes
    both cards rather than letting the one that resolves first survive.

    **A Harvester is the exception (Q63).** It is not drained, it does not vacate its tile, and
    neither `ON_DRAIN` nor `ON_KILL` fires for it -- both events are about a card leaving the
    field and a tile opening up, and neither happens. What happens is that the game ends, which
    `checks._winner` reads off the Harvester's HP where it stands.

    Before this, a struck Harvester went to its owner's Drained Zone and Conqueror's `ON_DRAIN`
    could upgrade that to a decay and drag the killer onto a tile nothing had vacated -- a keyword
    written for killing creatures, firing on the end of the game.
    """
    dying = [(killer, victim) for killer, victim in exchanges
             if dmg.is_dead(state, victim)
             and not cards.is_type(st.card_id(state, victim), "harvester")]
    for killer, victim in dying:
        vacated = dict(st.instance(state, victim)["tile"])
        event = {"victim": victim, "attacker": killer, "vacated_tile": vacated}
        zones.drain(state, victim)
        if st.on_field(state, killer):
            triggering.fire_on(state, killer, "ON_DRAIN", event)
            triggering.fire_on(state, killer, "ON_KILL", event)
