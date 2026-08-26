"""Reading a state document.

The state is a plain dict shaped exactly like `shared/protocol/state.json` -- no parallel class
hierarchy, no serialisation layer. That is hard rule 4 taken literally, and it buys two things:
the protocol schema can validate any state the engine produces, and a future C# port inherits a
data shape rather than an object graph.

Everything here is a *read*. Writes live in the module that owns the rule doing the writing --
`zones` moves cards, `combat` marks damage -- so that finding what changed a field means finding
one file rather than grepping for a key.

The board is derived from the instances standing on tiles. There is deliberately no second 6x5
grid in the state that could disagree with them, so "what is on this tile" is a scan of the field
rather than a lookup. The field holds a dozen cards at most.
"""

from __future__ import annotations

from typing import Any, Iterator

from . import board

State = dict[str, Any]
Instance = dict[str, Any]

#: Zones that belong to a player. `field` and `aedyn` are shared and are not in this list --
#: the field is derived from instances, and the Aedyn is one pile at the top of the state.
PLAYER_ZONES = ("hand", "deck", "drained", "decay", "observation", "observation_decay")


def opponent(player: int) -> int:
    return 1 - player


def instance(state: State, iid: str) -> Instance:
    return state["instances"][iid]


def find(state: State, iid: str) -> Instance | None:
    return state["instances"].get(iid)


def exists(state: State, iid: str) -> bool:
    return iid in state["instances"]


def card_id(state: State, iid: str) -> str:
    return state["instances"][iid]["card_id"]


def on_field(state: State, iid: str) -> bool:
    inst = state["instances"].get(iid)
    return inst is not None and inst["zone"] == "field"


def field(state: State) -> Iterator[tuple[str, Instance]]:
    for iid, inst in state["instances"].items():
        if inst["zone"] == "field":
            yield iid, inst


def occupant(state: State, tile: board.Tile) -> str | None:
    """Who is standing here. A Fruit set on a card shares its Consumer's tile and is *not* an
    occupant: it does not block movement, is not summoned onto, and cannot be walked into. One
    card holds a tile; anything attached to it rides along."""
    for iid, inst in field(state):
        if inst.get("attached_to") is None and board.same_tile(inst["tile"], tile):
            return iid
    return None


def is_free(state: State, tile: board.Tile) -> bool:
    return board.in_bounds(tile) and occupant(state, tile) is None


def zone_of(state: State, iid: str) -> str:
    return state["instances"][iid]["zone"]


def pile(state: State, player: int, zone: str) -> list[str]:
    """The list backing one of a player's zones. Returned by reference so a caller can append or
    remove; every caller doing so is inside `zones`."""
    return state["players"][player][zone]


def in_zone(state: State, player: int, zone: str) -> list[str]:
    """Every instance a player owns in a zone, read off the instances rather than off the pile.

    The two agree, and this is the one that answers a card's `where: {zone: ...}` predicate --
    a selector asks about cards, and a pile is bookkeeping. `observation` is the exception worth
    knowing about: it has null slots, so its pile is not simply a list of ids.
    """
    return [
        iid
        for iid, inst in state["instances"].items()
        if inst["zone"] == zone and inst["owner"] == player
    ]


def harvester(state: State, player: int) -> str:
    return state["players"][player]["harvester"]


def harvester_instance(state: State, player: int) -> Instance:
    return state["instances"][state["players"][player]["harvester"]]


def controlled_by(state: State, iid: str) -> int:
    return state["instances"][iid]["controller"]


def attachments(state: State, iid: str) -> list[str]:
    """The Fruits set on a card. They leave the field with it (Q35): there is nothing left for
    them to sit on."""
    return [
        other
        for other, inst in state["instances"].items()
        if inst.get("attached_to") == iid and inst["zone"] == "field"
    ]


# --- whose move is it ----------------------------------------------------------------------


def player_to_act(state: State) -> int | None:
    """One player has the move at any moment, and it is not always the active one -- the chain
    gives the inactive player decisions too. `None` means the game is over.

    An open decision names its own player; otherwise it is the active player's turn to act.
    """
    if state["winner"] is not None:
        return None
    decision = state["pending"]["decision"]
    if decision is not None:
        return decision["player"]
    return state["active_player"]


def chain_is_open(state: State) -> bool:
    return bool(state["pending"]["chain"]) or bool(state["pending"]["triggers"])


def steps_used(state: State, player: int) -> dict[str, bool]:
    return state["players"][player]["steps_used"]


def open_step(state: State, player: int) -> str | None:
    """Which of the three Steps this player is currently in, or `None` in the Preparation Phase
    and after a Step has been left. Written down rather than derived: a Step is ENTERED, with
    `BEGIN_STEP`, and nothing else can say which one is open."""
    return state["players"][player].get("open_step")


def root(state: State, player: int) -> int:
    return state["players"][player]["root"]


# --- the event log -------------------------------------------------------------------------


def log_event(state: State, event_type: str, player: int, **fields: Any) -> None:
    """Appends a record `count_of_events` can count, and nothing else -- this is not the replay
    log, which is the action log kept beside the seed. Each record carries all four handles the
    card grammar can filter on, because a bare counter cannot serve a query that asks *whose*
    and *about what*."""
    event: dict[str, Any] = {
        "type": event_type,
        "turn": state["turn"],
        "player": player,
    }
    event.update({k: v for k, v in fields.items() if v is not None or k in ("by", "card_id")})
    state["event_log"].append(event)
