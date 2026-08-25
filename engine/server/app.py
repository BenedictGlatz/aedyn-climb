"""The WebSocket adapter. Frames in, frames out, and no rules.

    python -m engine.server.app --seed 31 --harvesters ember tharo

Run it **from the repo root**: `engine` has no `__init__.py` and resolves as a namespace package,
so the module path only works from there. See `README.md` for the two-line install.

Everything about a *game* lives in `session.py`, which knows nothing about sockets; everything
about a *socket* lives here, and it knows nothing about the game beyond "hand this dict to the
session and send back whatever it returns". That split is what lets the whole protocol be tested
without a network, and it is why swapping `websockets` for anything else would touch one file.

`websockets` is an optional dependency (`pip install "websockets>=13"`, the `server` group in
`engine/pyproject.toml`). It is imported inside `serve` rather than at module scope so that the
tests -- which never open a socket -- do not need it installed, and so that `session.py` stays
importable anywhere. This is also why `--help` works without it.

**Hotseat is not a mode.** Two JOINs down one connection and one JOIN down each of two are the
same thing to a `Session`, so the hotseat client and the network client are the same client.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from typing import Any

from .session import SEATS, Session, error

try:
    from websockets.exceptions import ConnectionClosed
except ImportError:  # `websockets` is optional; nothing can raise this without it
    class ConnectionClosed(Exception):  # type: ignore[no-redef]
        """Stand-in so this module imports, and is testable, without the optional dependency."""

Message = dict[str, Any]

log = logging.getLogger("aedyn.server")

#: How many seats one connection may hold. Two is hotseat down a single socket; one is a network
#: player. Nothing else is meaningful, so nothing else is allowed.
MAX_SEATS_PER_CONNECTION = len(SEATS)


class Table:
    """A session, plus which connection is watching which seat.

    Kept apart from `Session` because it is the only part that knows a client can vanish. A seat
    with nobody behind it is a normal state -- the game is still there, and the same seat can be
    claimed again -- so a disconnect frees seats and nothing more.
    """

    def __init__(self, session: Session) -> None:
        self.session = session
        self.watchers: dict[int, Any] = {}

    def seats_of(self, connection: Any) -> list[int]:
        return [seat for seat, held in self.watchers.items() if held is connection]

    def claim(self, seat: int, connection: Any) -> None:
        self.watchers[seat] = connection

    def release(self, connection: Any) -> None:
        for seat in self.seats_of(connection):
            del self.watchers[seat]

    async def deliver(self, sender: Any, outgoing: list[tuple[int | None, Message]]) -> None:
        """Send each message to the seat it names. A `None` seat goes back to the sender, which
        is the only reply possible before anybody has joined."""
        for seat, message in outgoing:
            target = sender if seat is None else self.watchers.get(seat)
            if target is None:
                continue  # nobody is sitting there; the state is still true when they arrive
            try:
                await target.send(json.dumps(message))
            except ConnectionClosed:
                # One seat going away must not stop the other being told what happened. Their own
                # handler frees the seat; there is nothing to do here but carry on.
                continue


async def handle_connection(connection: Any, table: Table) -> None:
    """One client, until it goes away.

    **Going away rudely is the normal case, not an error.** A browser tab closed, a crashed client
    or a dropped network never sends a close frame, and `websockets` reports that by raising rather
    than ending the iteration. Letting it propagate takes the server down with the client, which is
    the opposite of what `Table.release` exists for: a seat with nobody behind it is a normal state
    and the game outlives it.
    """
    try:
        async for raw in connection:
            try:
                frame = json.loads(raw)
            except json.JSONDecodeError:
                await connection.send(json.dumps(error("error.bad_message")))
                continue

            seat = _speaking_seat(connection, table, frame)
            outgoing = table.session.handle(seat, frame)
            _claim_joins(connection, table, frame, outgoing)
            await table.deliver(connection, outgoing)
    except ConnectionClosed:
        log.info("client left without a close frame; freeing its seats")
    finally:
        table.release(connection)


def _speaking_seat(connection: Any, table: Table, frame: Message) -> int | None:
    """Which seat this connection is talking as.

    Read from the connection's claims, never from the frame -- a client that could name its own
    seat in the body could act for its opponent. A connection holding two seats (hotseat) is the
    one case where the body decides, and only because both seats are the same person.
    """
    held = table.seats_of(connection)
    if not held:
        return None
    if len(held) == 1:
        return held[0]
    claimed = frame.get("message", {}).get("seat")
    return claimed if claimed in held else _active_of(table, held)


def _active_of(table: Table, held: list[int]) -> int | None:
    """For a hotseat connection that did not say which seat it meant: whichever of its seats the
    engine is currently asking. There is only ever one."""
    from aedyn_climb import state as st

    acting = st.player_to_act(table.session.state)
    return acting if acting in held else None


def _claim_joins(connection: Any, table: Table, frame: Message,
                 outgoing: list[tuple[int | None, Message]]) -> None:
    """A JOIN that the session accepted claims that seat for this connection.

    Driven by what the session *replied*, not by what the client asked for: the session decides
    whether a seat exists, and reading its answer keeps that decision in one place.
    """
    if frame.get("message", {}).get("type") != "JOIN":
        return
    for seat, message in outgoing:
        if seat is not None and message["message"]["type"] == "STATE":
            if len(table.seats_of(connection)) < MAX_SEATS_PER_CONNECTION:
                table.claim(seat, connection)


async def serve(host: str, port: int, table: Table) -> None:
    import websockets  # imported here: an optional dependency the tests never need

    async with websockets.serve(lambda c: handle_connection(c, table), host, port):
        log.info("listening on ws://%s:%d", host, port)
        await asyncio.Future()  # run until cancelled


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--harvesters", nargs=2, default=["nobb_apprentice", "bronn"])
    parser.add_argument("--starting-player", type=int, default=0, choices=(0, 1))
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    table = Table(Session(args.seed, (args.harvesters[0], args.harvesters[1]),
                          args.starting_player))
    try:
        asyncio.run(serve(args.host, args.port, table))
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
