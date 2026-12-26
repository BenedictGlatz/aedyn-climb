"""The turn: Preparation, the three Action steps, and the End Phase.

**Preparation** resets Root to 0, drains the whole hand and draws 5 -- and then leaves the player
free to exhaust cards and activate their exhaust effects. There is no action that ends it,
because there is nothing to end: the phase becomes ACTION the moment the player ENTERS a step, and
activations and buys are legal on both sides of that line.

**The Action Phase** is three steps in any order, each once, and each one is **entered** with
`BEGIN_STEP`. Nothing on the board is legal for a step until the player has said they are in it,
and a step is spent the moment it is entered -- a player may then move two cards and then a
third, because *once* counts having been in the step and not what was done there. Entering the
next step leaves the current one; there is no action for leaving one on its own.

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

#: Q78: what makes up for going first. **Both are switches because the question is open**, in the
#: way `market.CROSS_BUY_EXEMPTS_OWN_FACTION` is one: the defaults are the printed rules, and a
#: measurement changes one of them at a time (`eval_agent.py --first-turn-hand`,
#: `--second-player-root`).
#:
#: The first is how many cards the starting player draws in the very first turn of the game. The
#: second is how much Root the other player begins their own first turn with.
FIRST_TURN_HAND = HAND_SIZE
SECOND_PLAYER_ROOT = 0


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
    # Turn 1 is always the starting player's and turn 2 always the other's, so the turn counter
    # says whose opening turn this is without the state having to remember who began.
    side["root"] = SECOND_PLAYER_ROOT if state["turn"] == 2 else 0
    side["refresh_used"] = False
    side["steps_used"] = {"movement": False, "summon": False, "strike": False}
    side["open_step"] = None
    for iid in list(side["hand"]):
        zones.drain(state, iid)
    for iid, inst in state["instances"].items():
        if inst["zone"] == "field" and inst["controller"] == player:
            inst["effect_uses"] = {}
    zones.draw(state, player, FIRST_TURN_HAND if state["turn"] == 1 else HAND_SIZE)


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
    # No step is open once the turn is over. `steps_used` survives until this player's own next
    # Preparation and this does not, because "which step am I in" has no answer on somebody
    # else's turn while "which have I taken" still describes the turn just finished.
    state["players"][player]["open_step"] = None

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


def spend_fruit(state: State, iid: str) -> None:
    """Q19: a Fruit that has been eaten goes to its owner's **Drained Zone**, and it goes there
    **as soon as its own link has resolved** rather than waiting for the End Phase.

    The destination is Q19's and has not moved. Only the moment has: every Fruit in the set is a
    single `ACTIVATED` row that resolves once, so a spent one sat on its Consumer for the rest of
    the turn doing nothing, and a card doing nothing on a tile is a card a player reads as still
    meaning something. The `(Decay):` clause five cards print is still the opt-in -- it is paid at
    activation and sends the card somewhere a reshuffle cannot reach.

    Not a no-op for the rules, and the one thing it costs is worth stating: a spent Fruit is no
    longer on the field to leave with a dying Consumer (Q35). Nothing is lost by that, because a
    Fruit only reaches this function once its effect has already happened.
    """
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field" or inst.get("attached_to") is None:
        return
    if not cards.is_type(st.card_id(state, iid), "fruit"):
        return
    inst["attached_to"] = None
    zones.drain(state, iid)


def _spend_fruits(state: State) -> None:
    """The backstop. A Fruit normally leaves the moment its link resolves; this catches the one
    that never had a link to resolve -- an effect repeated zero times, or a Consumer that died
    before the chain reached it -- so no Fruit can be left standing on the board overnight."""
    for iid, inst in list(st.field(state)):
        if inst.get("attached_to") is None:
            continue
        inst["attached_to"] = None
        zones.drain(state, iid)
