"""Marking damage, absorbing it, and the one place HP is allowed to change.

**Damage is tracked, never subtracted** (Q10). A card has a maximum HP and a number of marks, and
nothing anywhere writes down a "current HP" -- because maximums change, and a marked-damage model
gives the right answer every time without anyone recomputing anything.

Two rules live here because both are easy to implement backwards:

* **Absorb prevents damage; it does not heal it.** Absorbed damage never counts as damage taken,
  so a shield that eats a hit fires nothing that watches for being hurt.
* **Losing a temporary +HP never kills** (Q9). If a card's maximum drops to or below its marked
  damage, the damage is reduced to leave it on 1 HP. This holds for *any* loss of a bonus, not
  only expiry in the End Phase -- walking out of an aura counts. On creatures it barely matters
  since their damage clears anyway; it exists for Harvesters, which keep theirs.
"""

from __future__ import annotations

from typing import Any

from . import cards, effective, state as st

State = dict[str, Any]


def _absorb(state: State, iid: str, amount: int) -> int:
    """Run the damage past every live shield on the card, spending it. Returns what is left to
    mark.

    **`amount` is a POOL and it depletes (Q66).** A shield printing *absorb 3* soaks three damage
    in total for its duration, across as many hits as that takes -- not three off every hit. The
    stored `amount` is therefore what is LEFT, which is the same kind of running record `used`
    already is, and it is why a depleted shield reads as `amount: 0` rather than needing a field
    of its own.

    The per-hit reading was what this did before, and no card exercised it: Granite Magora omits
    the amount (prevent everything) and Bulwark Shieldfruit prints `times: 1` (eat one whole hit).
    Adamant Pear is the first card to give an amount, and *absorb 3 off every hit for a turn* is a
    different and much stronger card than the one intended.

    `times` is untouched and answers a different question -- how many HITS a shield may intercept
    -- which is what keeps Bulwark ("the next hit, however big") distinct from the Pear ("three
    damage, however it arrives").
    """
    for shield in effective.absorbers(state, iid):
        if amount <= 0:
            break
        spec = shield["absorb"]
        times = spec.get("times")
        if times is not None and spec.get("used", 0) >= times:
            continue
        remaining = spec.get("amount")
        if remaining is not None and remaining <= 0:
            continue
        prevented = amount if remaining is None else min(amount, remaining)
        if remaining is not None:
            spec["amount"] = remaining - prevented
        amount -= prevented
        spec["used"] = spec.get("used", 0) + 1
    return amount


def deal(state: State, iid: str, amount: int, *, combat: bool = False,
         source: str | None = None) -> int:
    """Mark damage on a card and say how much actually landed.

    `combat` is what makes Venomous bite: any combat damage a Venomous card deals to a *creature*
    is enough to kill it, and the Harvester is not a creature. Damage from an effect is not
    combat damage, which is the whole reason the flag exists.
    """
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field" or amount <= 0:
        return 0

    landed = _absorb(state, iid, amount)
    if landed <= 0:
        return 0

    if (combat and source is not None
            and effective.has_keyword(state, source, "VENOMOUS")
            and cards.is_creature(st.card_id(state, iid))):
        landed = max(landed, effective.remaining_hp(state, iid))

    inst["damage"] = inst.get("damage", 0) + landed
    return landed


def excess_over_remaining(state: State, iid: str, amount: int) -> int:
    """Q37: what a Breakthrough hit spills. Measured against **remaining** HP -- the current
    maximum less the damage already marked -- so softening a wall makes it a worse wall. Called
    *before* the damage is dealt, because afterwards the remaining HP is already gone."""
    return max(0, amount - effective.remaining_hp(state, iid))


def heal(state: State, iid: str, amount: int) -> int:
    """Remove damage marks. Never raises a card above its maximum, because there is no counter
    to raise -- healing is the removal of marks and nothing else."""
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field":
        return 0
    removed = min(amount, inst.get("damage", 0))
    inst["damage"] = inst.get("damage", 0) - removed
    return removed


def cap_to_survive(state: State, iid: str) -> None:
    """Q9. Called wherever a maximum could have fallen: a buff expiring, an aura walked out of,
    a debuff landing. A **creature** that was alive stays alive on 1 HP.

    **A Harvester is never capped (Q65), and the reason is the reason Q9 gave in the first
    place.** Q9 rests on the End Phase being simultaneous: a creature's damage clearing and its
    buff expiring are one instant, so there is no lethal gap to die in. A Harvester never clears
    damage (Q10), so for a Harvester there is no simultaneity to appeal to -- the maximum falls
    and the damage is still there. It dies.

    Q9 originally extended the protection to Harvesters anyway and named the price: an Adamant
    Pear on your Harvester could "permanently erase damage above what its base HP could hold".
    That was the ruling's weakest consequence, and it is what this reverses. A temporary +HP on a
    Harvester is now a shield for the turn rather than a heal -- it postpones the death rather
    than cancelling it, and the damage has to be answered some other way.
    """
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field":
        return
    if cards.is_type(st.card_id(state, iid), "harvester"):
        return
    maximum = effective.max_hp(state, iid)
    if inst.get("damage", 0) >= maximum:
        inst["damage"] = max(0, maximum - 1)


def cap_all(state: State) -> None:
    """Q9 across the whole board, called wherever an **aura** could have changed hands: a card
    moving out of one, or the card granting it leaving play. Never called beside the death check
    -- a card with genuinely lethal damage marked on it must die, and only a fallen *maximum* is
    what this rule forgives."""
    for iid, _inst in list(st.field(state)):
        cap_to_survive(state, iid)


def is_dead(state: State, iid: str) -> bool:
    """Zero remaining HP. Read by the state-based check after a chain resolves, never mid-atom --
    a card is removed at a checkpoint, so an effect that kills and then reads the board sees the
    same board a player would."""
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field":
        return False
    if cards.card(st.card_id(state, iid))["stats"] is None:
        # A Fruit has no HP at all, which is not the same as having none left. It leaves the
        # field when its Consumer does (Q35) or when the turn ends (Q19), never by dying.
        return False
    return effective.remaining_hp(state, iid) <= 0
