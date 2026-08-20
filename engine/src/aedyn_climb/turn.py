"""The turn: Preparation, the three Action steps, and the End Phase.

**Preparation** resets Root to 0, drains the whole hand and draws 5 -- and then leaves the player
free to exhaust cards and activate their exhaust effects. There is no action that ends it,
because there is nothing to end: the phase becomes ACTION the moment the player takes a step, and
activations and buys are legal on both sides of that line.

**The Action Phase** is three steps in any order, each once. `END_STEP` exists because nothing
else says a step is finished -- a player may move two cards and then a third, so the engine
cannot tell the Movement Step is over until they say so.

**The End Phase** is one simultaneous instant with no decisions inside it: untap your creatures,
clear all creature damage, expire the temporary things. Because it is simultaneous, **nothing
ever dies from the turn ending** -- a card that survived the turn survives the transition, even
if it loses temporary HP (Q9).
"""

from __future__ import annotations

from typing import Any

from . import cards, damage as dmg, markers, state as st, zones

State = dict[str, Any]

#: The Preparation Phase draw.
HAND_SIZE = 5


def begin_turn(state: State, player: int) -> None:
    """Everything in the Preparation Phase that is not a decision."""
    state["active_player"] = player
    state["phase"] = "PREPARATION"

    for iid, inst in st.field(state):
        if inst["controller"] == player:
            inst["moved_this_turn"] = False
            inst["attacks_used"] = 0
            inst["summoned_this_turn"] = False
        inst["moved_by_effect_this_turn"] = False

    side = state["players"][player]
    side["root"] = 0
    side["refresh_used"] = False
    side["steps_used"] = {"movement": False, "summon": False, "strike": False}
    for iid in list(side["hand"]):
        zones.drain(state, iid)
    for iid, inst in state["instances"].items():
        if inst["zone"] == "field" and inst["controller"] == player:
            inst["effect_uses"] = {}
    zones.draw(state, player, HAND_SIZE)


def enter_action_phase(state: State) -> None:
    state["phase"] = "ACTION"


def end_turn(state: State) -> None:
    """The End Phase, then the next player's Preparation.

    Order inside the instant does not matter to the outcome -- that is what *simultaneous* means
    -- but it matters to the code, so the damage clears **before** the expiries and the Q9 cap
    runs after them. A creature that survived the turn cannot be killed by a buff wearing off.
    """
    state["phase"] = "END"
    player = state["active_player"]

    for iid, inst in list(st.field(state)):
        if inst["controller"] == player:
            inst["exhausted"] = False
        if cards.is_creature(st.card_id(state, iid)):
            # Creatures regenerate, both players'. Tokens with them, being creatures (Q58).
            inst["damage"] = 0

    _expire(state, player)
    _spend_fruits(state)
    dmg.cap_all(state)

    state["turn"] += 1
    begin_turn(state, st.opponent(player))


def _expire(state: State, player: int) -> None:
    """Temporary things end. `END_OF_TURN` expires at the end of the turn it was made in;
    `UNTIL_YOUR_NEXT_TURN` survives one opponent turn and ends at the end of the granting
    player's own next one, which is what the phrase says out loud."""
    for iid, inst in list(st.field(state)):
        keeping = []
        for modifier in list(inst.get("modifiers", [])):
            if _survives(state, modifier, player):
                keeping.append(modifier)
                continue
            _undo(state, iid, modifier)
            if not st.exists(state, iid):
                # Undoing a temporary summon removes the card outright (Q20), so there is
                # nothing left to write a modifier list back onto.
                break
        if st.exists(state, iid):
            inst["modifiers"] = keeping

    state["pending_grants"] = [
        grant for grant in state["pending_grants"]
        if _survives(state, grant, player)
    ]


def _survives(state: State, modifier: dict[str, Any], player: int) -> bool:
    duration = modifier["duration"]
    if duration == "PERMANENT":
        return True
    owner = _modifier_owner(state, modifier, player)
    if duration == "END_OF_TURN":
        return False
    # UNTIL_YOUR_NEXT_TURN: ends at the end of the granting player's own next turn.
    return owner != player


def _modifier_owner(state: State, modifier: dict[str, Any], fallback: int) -> int:
    if "player" in modifier:
        return modifier["player"]
    source = st.find(state, modifier["source"])
    return source["controller"] if source else fallback


def _undo(state: State, iid: str, modifier: dict[str, Any]) -> None:
    """Two of the engine's markers have to be taken back rather than merely dropped: a whirled
    card turns around again, and a card summoned for one turn leaves the field."""
    keyword = modifier.get("keyword")
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field":
        return
    if keyword == markers.WHIRLED:
        inst["facing"] = "S" if inst["facing"] == "N" else "N"
    elif keyword == markers.TEMPORARY:
        zones.leave_field(state, iid, "decay")


def _spend_fruits(state: State) -> None:
    """Q19: a Fruit that has been eaten goes to its owner's **Drained Zone** at the end of the
    turn, like any other spent card. The `(Decay):` clause five cards print is an opt-in bought
    at activation, not the default -- if decaying were the default those clauses would be
    charging for something the player was going to get anyway."""
    for iid, inst in list(st.field(state)):
        if inst.get("attached_to") is None:
            continue
        inst["attached_to"] = None
        zones.drain(state, iid)
