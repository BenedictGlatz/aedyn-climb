"""Moving a card from one zone to another, and the piles that feed each other.

Every zone is a list of instance ids and every card is described in exactly one place, so moving
a card between zones is one field plus one list membership. The field is the exception and is not
a pile: a card is on the field when its `zone` says so, and where it stands is its own `tile`.

The routing rules are the ones a table follows, and they are the reason this is a module rather
than a helper:

* **Drain** puts a card in its owner's Drained Zone -- soft, back on the next reshuffle.
* **Decay** puts it somewhere permanent, and *which* pile depends on where it decayed from
  (Q24). Off an Observation, from the refresh valve or from Scout, it goes to that side's
  **Observation Decay**; out of a hand, deck or field it goes to the owner's **Decay Zone**.
  The four piles never mix, and only the two Observation Decay piles ever feed the Aedyn back.
* **A token enters no zone at all** (Q20). It ceases to exist, which is why Bronn's Shieldog can
  be summoned every opponent turn for a whole game without filling a pile with cards nobody drew.
"""

from __future__ import annotations

from typing import Any

from . import board, cards, rng, state as st

State = dict[str, Any]

#: Which player-side pile a decayed card lands in, by the zone it decayed *from* (Q24).
_DECAY_DESTINATION = {
    "observation": "observation_decay",
    "observation_decay": "observation_decay",
    "aedyn": "observation_decay",
}

#: Properties that only mean something on the field, per state.json. Cleared on the way out so a
#: card in a Decay Zone cannot carry a tile that something downstream would eventually believe.
_FIELD_ONLY = ("tile", "facing", "exhausted", "damage", "moved_this_turn", "attacks_used")


def _unlist(state: State, iid: str) -> None:
    """Take an id out of whatever pile currently holds it. A card is in one place, so the first
    hit is the only one -- but the scan is exhaustive rather than early-exiting, because a
    duplicate listing is a bug worth erasing rather than half-fixing."""
    if isinstance(state["aedyn"], list) and iid in state["aedyn"]:
        state["aedyn"].remove(iid)
    for player in state["players"]:
        for zone in st.PLAYER_ZONES:
            if zone == "observation":
                player["observation"] = [None if s == iid else s for s in player["observation"]]
            elif iid in player[zone]:
                player[zone].remove(iid)


def to_zone(state: State, iid: str, zone: str, *, owner: int | None = None,
            to_top: bool = False) -> None:
    """The one mover. Everything else in this module is a rule about which zone to call it with.

    `to_top` is Mobilize: an acquired card goes on top of the deck instead of into the Drained
    Zone (Q42). `owner` is set only where ownership genuinely changes -- an Aedyn card has a
    placeholder owner until it is revealed into a row, and a cross-buy hands it to the buyer.
    """
    inst = st.instance(state, iid)
    _unlist(state, iid)
    for field in _FIELD_ONLY:
        inst.pop(field, None)
    if owner is not None:
        inst["owner"] = owner
        inst["controller"] = owner
    inst["zone"] = zone

    if zone == "field":
        return
    if zone == "aedyn":
        state["aedyn"].append(iid)
        return
    pile = st.pile(state, inst["owner"], zone)
    pile.insert(0, iid) if to_top else pile.append(iid)


def enter_field(state: State, iid: str, tile: board.Tile, facing: str, controller: int,
                *, exhausted: bool) -> None:
    """Put a card on the board. Creatures enter exhausted unless the card says otherwise (Swift),
    which is the caller's judgement -- this only writes down what it was told."""
    inst = st.instance(state, iid)
    _unlist(state, iid)
    inst["zone"] = "field"
    inst["controller"] = controller
    inst["tile"] = dict(tile)
    inst["facing"] = facing
    inst["exhausted"] = exhausted
    inst["damage"] = 0
    inst["moved_this_turn"] = False
    inst["attacks_used"] = 0
    # Q51: an effect-summon does **not** consume the Summon Step -- Bronn's fires in the
    # opponent's turn, where there is no Step at all. So arriving on the board does not by itself
    # mean a Step was taken; `movement.resolve_summon` is what says that, and it is the only
    # caller that sets this.
    inst.setdefault("summoned_this_turn", False)
    inst["moved_by_effect_this_turn"] = False
    inst.setdefault("effect_uses", {})
    inst.setdefault("modifiers", [])


def set_fruit_on(state: State, fruit: str, consumer: str) -> None:
    """Put a Fruit on its Consumer. Attaching happens when the Fruit is EATEN rather than when
    its effect resolves, so `{select: consumer}` has something to answer and so the Fruit goes
    with the Consumer if the Consumer dies first (Q35).

    That window -- eaten, not yet resolved -- is the only one in which a Fruit is on the board at
    all, since a spent one drains as soon as its link resolves (`turn.spend_fruit`).
    """
    inst = st.instance(state, fruit)
    seat = st.instance(state, consumer)
    to_zone(state, fruit, "field")
    inst["zone"] = "field"
    inst["attached_to"] = consumer
    inst["tile"] = dict(seat["tile"])
    inst["facing"] = seat["facing"]
    inst["exhausted"] = False
    inst["damage"] = 0
    inst["moved_this_turn"] = False
    inst["attacks_used"] = 0
    inst.setdefault("effect_uses", {})
    inst.setdefault("modifiers", [])


def leave_field(state: State, iid: str, zone: str) -> None:
    """A card leaves the board, and everything set on it leaves too (Q35) -- a Fruit is set *on*
    a card, so when the Consumer goes there is nothing left for it to sit on. A spent Fruit
    drains (Q19); the `(Decay)` clause five cards print is an opt-in, paid at activation."""
    for fruit in st.attachments(state, iid):
        st.instance(state, fruit)["attached_to"] = None
        _dispose(state, fruit, "drained")
    _dispose(state, iid, zone)


def _dispose(state: State, iid: str, zone: str) -> None:
    """A token that leaves the field enters no zone at all (Q20) -- its instance is removed
    outright, so nothing afterwards can count it."""
    if cards.is_type(st.card_id(state, iid), "token"):
        _unlist(state, iid)
        del state["instances"][iid]
        return
    to_zone(state, iid, zone)


def drain(state: State, iid: str) -> None:
    """Soft removal: the card is back on the owner's next reshuffle."""
    if st.on_field(state, iid):
        leave_field(state, iid, "drained")
    else:
        to_zone(state, iid, "drained")


def decay(state: State, iid: str, *, refill: bool = True) -> None:
    """Permanent removal, into whichever of the four piles the card's current zone routes to.

    `refill=False` is for an effect that empties a slot in order to put something *into* it.
    Scout is the only one: it decays a card out of your Observation and then places the card it
    revealed in the hole. Refilling on the way past would fill that hole from the top of the
    Aedyn -- which is the very card Scout just revealed -- and the effect would then find no room
    for the card the player chose. Found in Phase 4 by the greedy bot, as an instance sitting in
    an Observation and in the Aedyn at the same time.
    """
    origin = st.zone_of(state, iid)
    destination = _DECAY_DESTINATION.get(origin, "decay")
    if origin == "field":
        leave_field(state, iid, destination)
    else:
        to_zone(state, iid, destination)
        if refill and destination == "observation_decay":
            refill_observation(state, st.instance(state, iid)["owner"])


# --- the shared deck and the two rows -------------------------------------------------------


def reshuffle_aedyn(state: State) -> None:
    """Q24: when the Aedyn runs out, both Observation Decay piles shuffle back into it -- so it
    can never run out permanently, and mill is a tempo attack rather than a clock. A player's own
    Decay Zone is never reshuffled into anything, which is by construction what stops a starter
    card ever entering the shared deck."""
    returning = []
    for player in (0, 1):
        pile = st.pile(state, player, "observation_decay")
        returning += pile
        pile.clear()
    for iid in returning:
        st.instance(state, iid)["zone"] = "aedyn"
    state["aedyn"] = rng.shuffled(state["rng"], state["aedyn"] + returning)


def draw_from_aedyn(state: State) -> str | None:
    """The top card, reshuffling first if the deck is out. `None` only if both Observation Decay
    piles were empty too, which means every Aedyn card is somewhere a reshuffle cannot reach."""
    if not state["aedyn"]:
        reshuffle_aedyn(state)
    if not state["aedyn"]:
        return None
    return state["aedyn"].pop(0)


def refill_observation(state: State, player: int) -> None:
    """Refill on demand: a slot fills only when a card has left it, never on a timer. Called
    after anything that empties one, and ordered *after* the decay so the replacement is turned
    over second -- which is the moment a null slot legitimately exists."""
    row = st.pile(state, player, "observation")
    for slot, occupant in enumerate(row):
        if occupant is not None:
            continue
        iid = draw_from_aedyn(state)
        if iid is None:
            return
        inst = st.instance(state, iid)
        inst["zone"] = "observation"
        inst["owner"] = player
        inst["controller"] = player
        row[slot] = iid


def reveal_from_aedyn(state: State, count: int) -> list[str]:
    """Turn cards face up off the Aedyn without giving them to anyone -- what Scout and Observe
    look through. The revealed cards stay in the `aedyn` zone until one is chosen, so a state
    snapshotted mid-Scout still says where every card is."""
    revealed = []
    for _ in range(count):
        iid = draw_from_aedyn(state)
        if iid is None:
            break
        revealed.append(iid)
    return revealed


def return_to_aedyn(state: State, iids: list[str]) -> None:
    """What Scout did not take goes back. On the bottom rather than the top: a player who scouts
    twice in a turn should not be re-reading the same three cards, and the alternative -- a
    shuffle -- would burn `rng.draws` for a decision nobody makes."""
    state["aedyn"].extend(iids)


# --- a player's own deck --------------------------------------------------------------------


def reshuffle_deck(state: State, player: int) -> None:
    """Your Drained Zone goes back into your deck. This is the only route back into a bag, which
    is the whole difference between Drain and Decay."""
    drained = st.pile(state, player, "drained")
    deck = st.pile(state, player, "deck")
    for iid in drained:
        st.instance(state, iid)["zone"] = "deck"
    state["players"][player]["deck"] = rng.shuffled(state["rng"], deck + drained)
    drained.clear()


def draw(state: State, player: int, count: int) -> list[str]:
    """Draw up to `count`, reshuffling the Drained Zone in when the deck runs dry. Returns what
    was actually drawn: with the whole bag in hand and nothing drained there is genuinely nothing
    left to take, and a draw that quietly comes up short is better than one that raises."""
    drawn = []
    for _ in range(count):
        deck = st.pile(state, player, "deck")
        if not deck:
            reshuffle_deck(state, player)
            deck = st.pile(state, player, "deck")
            if not deck:
                break
        iid = deck.pop(0)
        to_zone(state, iid, "hand")
        drawn.append(iid)
    return drawn
