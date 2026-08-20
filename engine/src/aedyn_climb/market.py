"""Buying from the Observation, and the refresh valve.

**Buying is not a link** (Q23 ruling 5). It is not an effect, so nothing responds to it, it
starts no chain, and it cannot be done while a chain is open. That is why nothing in this module
touches `pending`.

Three numbers carry the whole economy, and the intent behind each is in `rules_in_depth.md`:

* **your own row** costs the printed price;
* **the cross-buy** costs +1, flat forever and deliberately not scaling -- early it makes your own
  row the safe buy, late it means nothing on either side of the table is safe;
* **the refresh valve** costs 1 Root once a turn and exists so a row of three unaffordable cards
  cannot freeze.

A bought card goes to your **Drained Zone** -- you get it on your next reshuffle, not this turn --
unless Mobilize puts it on top of your deck instead (Q42).
"""

from __future__ import annotations

from typing import Any

from . import cards, state as st, zones

State = dict[str, Any]

#: The cross-buy surcharge. Flat, and never scales with income.
CROSS_BUY_SURCHARGE = 1

#: The refresh valve's price.
REFRESH_COST = 1


def price(state: State, buyer: int, row: int, slot: int) -> int | None:
    """What this purchase costs the buyer, or `None` if the slot holds nothing."""
    iid = st.pile(state, row, "observation")[slot]
    if iid is None:
        return None
    cost = cards.card(st.card_id(state, iid))["cost"]
    if cost is None:
        return None
    return cost + (CROSS_BUY_SURCHARGE if row != buyer else 0)


def can_buy(state: State, buyer: int, row: int, slot: int) -> bool:
    due = price(state, buyer, row, slot)
    return due is not None and st.root(state, buyer) >= due


def buy(state: State, buyer: int, row: int, slot: int) -> str | None:
    """Pay and take. The Observation refills on demand, so the slot fills as soon as this
    empties it -- never on a timer."""
    due = price(state, buyer, row, slot)
    if due is None or st.root(state, buyer) < due:
        return None
    iid = st.pile(state, row, "observation")[slot]
    state["players"][buyer]["root"] -= due
    card_id = st.card_id(state, iid)
    acquire(state, buyer, iid)
    st.log_event(state, "buy_card", buyer, by=None, card_id=card_id)
    zones.refill_observation(state, row)
    return iid


def acquire(state: State, player: int, iid: str) -> None:
    """Taking a card out of an Observation, **bought or free**.

    One function for both because Q42's `next_acquired` names exactly this moment and does not
    care which it was -- Rayguard Beetle's Observe is free and still counts. A pending Mobilize
    grant is consumed here, which is what lets *put the next card you acquire on top of your
    deck* be an ordinary `GRANT_KEYWORD` rather than a new kind of pending effect.
    """
    grant = _take_grant(state, player, "MOBILIZE")
    to_top = grant is not None or "MOBILIZE" in cards.printed_keywords(st.card_id(state, iid))
    zones.to_zone(state, iid, "deck" if to_top else "drained", owner=player, to_top=to_top)


def _take_grant(state: State, player: int, keyword: str) -> dict[str, Any] | None:
    for index, grant in enumerate(state["pending_grants"]):
        if grant["player"] == player and grant["keyword"] == keyword:
            return state["pending_grants"].pop(index)
    return None


def can_refresh(state: State, player: int, slot: int) -> bool:
    if state["players"][player]["refresh_used"]:
        return False
    if st.root(state, player) < REFRESH_COST:
        return False
    return st.pile(state, player, "observation")[slot] is not None


def refresh(state: State, player: int, slot: int) -> None:
    """Pay 1 Root, decay one card in **your own** Observation, and refill. Never anyone else's
    row -- which is why the action carries no `row` at all."""
    if not can_refresh(state, player, slot):
        return
    iid = st.pile(state, player, "observation")[slot]
    state["players"][player]["root"] -= REFRESH_COST
    state["players"][player]["refresh_used"] = True
    zones.decay(state, iid)
    zones.refill_observation(state, player)
