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
same thing to a `Session`, so the hotseat client and the network client are the same client. A
bot seat (`bot_seat.py`) is that again from the other side: it reaches the session through the
same `handle`, so nothing downstream can tell a policy from a person.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from typing import Any

from . import presence
from .bot_seat import BotSeat, policy_names, seats_for
from .session import SEATS, Session, envelope, error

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

    def __init__(self, session: Session, bots: dict[int, BotSeat] | None = None) -> None:
        self.session = session
        self.watchers: dict[int, Any] = {}
        #: Seats this server plays itself. A bot seat has no connection, so `deliver` skips it
        #: without being told to -- the only things this dict is consulted for are refusing a
        #: JOIN and asking whether anybody owes a move.
        self.bots: dict[int, BotSeat] = dict(bots or {})
        #: What was last announced, so an answer that has not changed is not sent again. A client
        #: re-JOINing a seat it already holds is a resync, not news. Read and written by
        #: `presence.py`, which is why it is not underscored.
        self.announced: list[str] | None = None

    def seats_of(self, connection: Any) -> list[int]:
        return [seat for seat, held in self.watchers.items() if held is connection]

    # --- who is sitting where -------------------------------------------------------------
    #
    # Thin wrappers over `presence.py`, which owns the words and the sending. Kept as methods
    # because a table is what everything else here holds a reference to.

    def seat_map(self) -> list[str]:
        return presence.seat_map(self)

    def presence_message(self) -> Message:
        return presence.message(self)

    async def announce_seats(self, force: bool = False) -> None:
        await presence.announce(self, force)

    async def run_bots(self, sender: Any) -> None:
        """Let every bot seat that has the move take it, and tell the humans where that leaves
        things.

        Called after every frame, because any frame can hand a bot the move -- an ACT that ends a
        turn, a NEW_GAME that starts one with the bot going first, or a SET_LOADOUT that re-deals
        into either.
        """
        for bot in list(self.bots.values()):
            if bot.owes_moves(self.session):
                await self.deliver(sender, bot.take_turns(self.session))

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
    # Unprompted, before anything is asked for: what this server can be asked FOR. The client's
    # menu is built from this rather than from a list in GDScript, which is what makes a policy
    # registered in Phase 6 an opponent without a line of the client changing.
    await connection.send(json.dumps(envelope({"type": "SERVER_INFO",
                                               "policies": policy_names()})))
    # And where everybody is sitting, addressed to this connection alone rather than announced --
    # nothing has changed yet, so `announce_seats` would correctly say nothing, and a host that
    # opened onto an empty table would have no answer to draw its waiting screen from.
    await connection.send(json.dumps(table.presence_message()))
    try:
        async for raw in connection:
            try:
                frame = json.loads(raw)
            except json.JSONDecodeError:
                await connection.send(json.dumps(error("error.bad_message")))
                continue

            seat = _speaking_seat(connection, table, frame)
            refusal = _refuse(table, seat, frame)
            if refusal is not None:
                await connection.send(json.dumps(refusal))
                continue
            outgoing = table.session.handle(seat, frame)
            _claim_joins(connection, table, frame, outgoing)
            _reseat_bots(table, seat, frame, outgoing)
            await table.deliver(connection, outgoing)
            # After the seats may have moved -- a JOIN that filled one, or a NEW_GAME that handed
            # one to a policy -- and after the STATE, so a client that is about to be told the game
            # changed hears who it changed for second rather than first.
            await table.announce_seats()
            await table.run_bots(connection)
    except ConnectionClosed:
        log.info("client left without a close frame; freeing its seats")
    finally:
        table.release(connection)
        # A seat going empty is news to whoever is left, and this is the only place that learns it.
        # `finally` in an `async def` may await; the leaving connection has just been released, so
        # it is skipped rather than written to.
        await table.announce_seats()


def _refuse(table: Table, seat: int | None, frame: Message) -> Message | None:
    """The refusals the TABLE owns, before a frame reaches the session.

    Two things are decided here and both are about who is sitting where rather than about a rule,
    which is the line this file has always drawn. A JOIN for a seat the server is playing is
    refused because the alternative is handing a person the bot's own view of the game; a
    NEW_GAME naming a policy this server does not have is refused here because the session has no
    way to tell that from a typo -- it has never heard of a bot.
    """
    message = frame.get("message") if isinstance(frame, dict) else None
    if not isinstance(message, dict):
        return None
    if message.get("type") == "JOIN" and message.get("seat") in table.bots:
        return error("error.seat_taken")
    if message.get("type") == "NEW_GAME":
        try:
            seats_for(message.get("opponent"), seat, 1)
        except KeyError:
            return error("error.unknown_policy")
    return None


def _reseat_bots(table: Table, seat: int | None, frame: Message,
                 outgoing: list[tuple[int | None, Message]]) -> None:
    """A NEW_GAME the session accepted decides who is in the other seat.

    Driven by what the session *replied*, exactly as `_claim_joins` is: a NEW_GAME refused with
    `error.game_begun` must not quietly reseat anybody. It runs after the session has taken the
    message rather than before, because the policy is seeded off the new game's seed.
    """
    if frame.get("message", {}).get("type") != "NEW_GAME":
        return
    if not any(message["message"]["type"] == "STATE" for _, message in outgoing):
        return
    table.bots = seats_for(frame["message"].get("opponent"), seat, table.session.seed)
    # A seat the server has taken over cannot still be watched by a person: whoever was there is
    # now looking at a game somebody else is playing for them.
    for taken in table.bots:
        table.watchers.pop(taken, None)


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
    # The bot as an opponent, so meeting one needs neither a second person nor the client's menu.
    # Roadmap step 11 put this here rather than in the client: the server acts for the empty
    # seat, and nothing on the wire says which kind of thing is sitting in it.
    parser.add_argument("--opponent", default="human",
                        help="human, or a policy name (greedy, random)")
    parser.add_argument("--opponent-seat", type=int, default=1, choices=(0, 1))
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    session = Session(args.seed, (args.harvesters[0], args.harvesters[1]), args.starting_player)
    request = (None if args.opponent == "human"
               else {"kind": "bot", "policy": args.opponent, "seat": args.opponent_seat})
    try:
        bots = seats_for(request, None, args.seed)
    except KeyError as unknown:
        parser.error(str(unknown))
    table = Table(session, bots)
    try:
        asyncio.run(serve(args.host, args.port, table))
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
