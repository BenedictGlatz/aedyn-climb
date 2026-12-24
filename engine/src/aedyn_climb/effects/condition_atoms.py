"""Atoms that change what a card *is in*: damaged, healed, exhausted, shielded, diving.

None of these move a card and none of them changes a zone. They are the states a card can be put
into and taken out of, which is why exhaustion sits here rather than with the movement atoms even
though its most visible consequence -- an exhausted card projects no range -- is geometric.
"""

from __future__ import annotations

from typing import Any

from .. import damage as dmg, markers, queries, state as st
from ..context import Context

State = dict[str, Any]
Answers = list[dict[str, Any]]


def damage(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
           context: Context) -> list[str]:
    """Damage from an **effect**, never combat damage -- which is what keeps Venomous out of it.
    The Harvester is the only thing damage accumulates on, since creature damage clears every
    turn (Q10), so this is the atom that actually advances the win condition."""
    amount = queries.number(atom["params"]["amount"], context)
    hit = []
    for iid in targets:
        if dmg.deal(state, iid, amount) > 0:
            hit.append(iid)
    return hit


def heal(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
         context: Context) -> list[str]:
    """Removing damage marks, never raising a counter -- there is no counter to raise. Aquagem
    healing a Harvester is the deliberate exception to `Harvesters never regenerate`."""
    amount = queries.number(atom["params"]["amount"], context)
    for iid in targets:
        dmg.heal(state, iid, amount)
    return list(targets)


def exhaust(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
            context: Context) -> list[str]:
    """Turning a card sideways.

    **A staple fires only when its controller exhausts the card** (Q31). The frame's turn-arrow
    glyph marks a move *you* make, so an opponent exhausting your card triggers nothing --
    otherwise every enemy-exhaust effect would pay its own victim. And since the End Phase only
    untaps the active player's creatures, exhausting an opponent's card costs them their *next*
    turn with it, which is the whole point of the atom.
    """
    from . import triggering

    for iid in targets:
        inst = st.find(state, iid)
        if inst is None or inst["zone"] != "field" or inst.get("exhausted"):
            continue
        inst["exhausted"] = True
        if inst["controller"] == context.resolver:
            triggering.fire_exhaust(state, iid)
    return list(targets)


def untap(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
          context: Context) -> list[str]:
    for iid in targets:
        inst = st.find(state, iid)
        if inst is not None and inst["zone"] == "field":
            inst["exhausted"] = False
    return list(targets)


def absorb(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
           context: Context) -> list[str]:
    """A damage shield. An omitted `amount` means all of it -- Granite Magora's *your creatures
    don't take damage this turn* -- and `times` is how many hits it eats, where Bulwark
    Shieldfruit prints one. Absorbed damage does not count as damage taken.

    `amount` is a pool that depletes as it soaks (Q66), so **each target gets its own copy of the
    record**. Sharing one dict was harmless while every shield was unlimited or single-target; the
    moment an amount depletes, one target's damage would spend the shield on everybody else's.
    """
    params = atom.get("params") or {}
    spec: dict[str, Any] = {"used": 0}
    if "amount" in params:
        spec["amount"] = queries.number(params["amount"], context)
    if "times" in params:
        spec["times"] = queries.number(params["times"], context)
    for iid in targets:
        _add_modifier(state, iid, context, params.get("duration", "END_OF_TURN"),
                      absorb=dict(spec))
    return list(targets)


def dive(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
         context: Context) -> list[str]:
    """*Deal X damage to your Harvester. This card becomes untargetable by attacks and effects
    this turn and cannot attack; if it had attacked, that attack is cancelled.* A Quick effect,
    so it can be the answer to the Strike it cancels.

    Timid Megalodon uses `Dive (0)`, so the self-damage genuinely reaches zero -- the parameter
    must not be validated as positive.
    """
    self_damage = queries.number(atom["params"]["self_damage"], context)
    dmg.deal(state, st.harvester(state, context.resolver), self_damage)
    diver = context.source
    if diver is not None and st.on_field(state, diver):
        _add_modifier(state, diver, context, "END_OF_TURN", keyword=markers.DIVING)
        # "If it had attacked, that attack is cancelled" -- the Strike is still on the chain and
        # will find its attacker untargetable and unable to swing when it resolves.
        st.instance(state, diver)["attacks_used"] = 0
    return [diver] if diver else []


def _add_modifier(state: State, iid: str, context: Context, duration: str, **slots: Any) -> None:
    inst = st.find(state, iid)
    if inst is None:
        return
    modifier = {"source": context.source or iid, "duration": duration}
    modifier.update(slots)
    inst.setdefault("modifiers", []).append(modifier)
