"""Redacting a state down to what one player may see.

**One document is both the state and the view**, told apart by `perspective` -- two schemas would
let the view drift from the thing it redacts. What a view hides is what a physical table hides:
both deck orders, the Aedyn, and the opponent's hand. Everything else is public, because at a
table it is: both Drained and both Decay Zones are face up, both Observations are face up, the
field is public, and Root totals and deck counts are countable.

A hidden zone becomes a **count and nothing else**, deliberately with no ids in it. Listing them
would let a card be tracked from a hand through a drain and a reshuffle back into a deck by
watching one instance id move, which is information no physical table gives away -- so the
instances themselves are dropped from the map too.
"""

from __future__ import annotations

import copy
from typing import Any

from . import cards, effective, market, state as st

State = dict[str, Any]


def view(state: State, player: int) -> State:
    """The state as `player` may be shown it. The result validates against the same schema, with
    the perspective conditionals doing the checking -- a leaking view fails validation rather
    than failing review."""
    seen = copy.deepcopy(state)
    seen["perspective"] = player
    seen["prices"] = _prices(state, player)
    _add_effective(state, seen)

    hidden: set[str] = set()
    hidden |= _hide(seen, seen, "aedyn")
    for side in (0, 1):
        hidden |= _hide(seen, seen["players"][side], "deck")
        if side != player:
            hidden |= _hide(seen, seen["players"][side], "hand")

    for iid in hidden:
        seen["instances"].pop(iid, None)
    return seen


def _add_effective(state: State, seen: State) -> None:
    """What each card on the field is actually at right now: attack, movement, its current
    maximum HP and how much of it is left.

    **Phase 5 step 6 decided the other way and this reverses it**, for a reason that only turned
    up once a board was played on. The client shows the PRINTED face with `damage` drawn over the
    top, because summing base stats, every modifier and every aura in GDScript would be rules in
    the client (hard rule 1). That works for damage and fails for everything else: a creature
    under a +2/+0 aura prints 3, hits for 5, and nothing on the table says so -- and remaining HP,
    the number a player most wants, is exactly the sum the client may not do. So the engine
    answers, as it does for `prices`.

    **Derived, and therefore in the VIEW rather than in the state.** A view is rebuilt from the
    god document every time one is sent, so these cannot drift from what they are derived from.
    Written into the state proper they would be a second copy of the truth that every `apply` has
    to remember to update -- the mistake the board itself avoids by being derived from instances
    rather than stored beside them.

    Field cards only, and only those with stats: a Fruit set on a Consumer has none, and zeroes
    would be a claim rather than an absence.
    """
    for iid, inst in seen["instances"].items():
        if inst["zone"] != "field" or inst.get("card_id") is None:
            continue
        if cards.card(st.card_id(state, iid))["stats"] is None:
            continue
        current = effective.stats(state, iid)
        inst["effective"] = {
            "attack": current["attack"],
            "movement": current["movement"],
            "max_hp": current["hp"],
            "remaining_hp": effective.remaining_hp(state, iid),
        }


def _prices(state: State, buyer: int) -> list[list[int | None]]:
    """What this player would pay for each of the six Observation slots, `[row][slot]`.

    On the wire because the client cannot work it out any more, and could not be trusted to even
    before. Since Q33 the cross-buy surcharge is waived for a card of the buyer's own faction, so
    the number on a card and the number a player pays for it are different questions -- and which
    one applies is a rule (hard rule 1). The god document gets no `prices` at all: a price is a
    fact about a buyer and a slot, and the engine's own view has no buyer.
    """
    return [[market.price(state, buyer, row, slot) for slot in range(3)] for row in (0, 1)]


def _hide(state: State, holder: dict[str, Any], zone: str) -> set[str]:
    contents = holder[zone]
    if not isinstance(contents, list):
        return set()
    holder[zone] = {"hidden": True, "count": len(contents)}
    return set(contents)


def is_view(state: State) -> bool:
    return state["perspective"] != "god"
