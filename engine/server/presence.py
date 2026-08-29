"""Who is sitting where, and telling everyone when that changes.

**Not in `session.py`, and that is the whole point.** A session has no sockets and cannot know a
client vanished -- `session.joined` is never cleared on a disconnect, so it is a record of who ever
arrived rather than of who is here. Presence is read off the table's watchers and its bots, which
are the only things that know.

Written as functions over a `Table` rather than as methods on one, the same shape as `pregame.py`
over a `Session`, so `app.py` stays the file that owns the socket loop and nothing else.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from .wire import SEATS, envelope

if TYPE_CHECKING:  # imported for the type alone; at runtime this would be a circular import
    from .app import Table

Message = dict[str, Any]

#: The `seat_occupant` vocabulary, spelled once. `keywords.json` is the registry and
#: `test_protocol_message.py` checks the schema against it.
EMPTY = "empty"
PLAYER = "player"
BOT = "bot"


def seat_map(table: Table) -> list[str]:
    """One word per seat.

    A bot is checked first: a seat the server has taken over has had its watcher popped, so asking
    about watchers alone would report it empty and a host would wait for somebody who is already
    playing.
    """
    return [BOT if seat in table.bots
            else PLAYER if seat in table.watchers
            else EMPTY
            for seat in SEATS]


def message(table: Table) -> Message:
    return envelope({"type": "SEATS", "seats": seat_map(table)})


async def announce(table: Table, force: bool = False) -> None:
    """Tell everyone still watching, if the answer has changed.

    Silent when it has not: a client re-JOINing a seat it already holds is a resync rather than
    news, and a lobby redrawing itself for that would flicker for no reason.

    Deduplicated by connection, because a hotseat socket holds two seats and must be told once.
    """
    from .app import ConnectionClosed  # the real exception, or the stand-in without `websockets`

    occupancy = seat_map(table)
    if not force and occupancy == table.announced:
        return
    table.announced = occupancy
    frame = json.dumps(message(table))
    sent: set[int] = set()
    for connection in table.watchers.values():
        if id(connection) in sent:
            continue
        sent.add(id(connection))
        try:
            await connection.send(frame)
        except ConnectionClosed:
            # Their own handler frees the seat; one leaving must not stop the others hearing.
            continue
