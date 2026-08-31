"""The socket adapter's own behaviour, with fake connections instead of sockets.

`app.py` had no tests at all, which is how a crash on an ordinary disconnect reached a running
server. `session.py` is the tested half because it is the half with the game in it -- but the
adapter owns seat claiming, delivery and the lifetime of a client, and those have failure modes a
session can never see.

Nothing here opens a port, and nothing here needs `websockets` installed: `app.ConnectionClosed`
is the real exception when the dependency is present and a stand-in when it is not, so raising it
tests the same code path either way.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine"))

from aedyn_climb import bots  # noqa: E402
from server import app  # noqa: E402
from server.session import Session, envelope  # noqa: E402


class FakeConnection:
    """A client that yields the frames it was given, then leaves -- politely or otherwise."""

    def __init__(self, frames: list[dict[str, Any]], vanish: bool = False) -> None:
        self._frames = [json.dumps(f) for f in frames]
        self._vanish = vanish
        self.sent: list[dict[str, Any]] = []
        self.dead = False

    async def __aiter__(self):
        for raw in self._frames:
            yield raw
        if self._vanish:
            # What `websockets` does when a client disappears without a close handshake.
            raise app.ConnectionClosed(None, None)

    async def send(self, text: str) -> None:
        if self.dead:
            raise app.ConnectionClosed(None, None)
        self.sent.append(json.loads(text))


def join(seat: int) -> dict[str, Any]:
    return envelope({"type": "JOIN", "seat": seat})


def run(coroutine) -> None:
    asyncio.run(coroutine)


@pytest.fixture
def table() -> app.Table:
    return app.Table(Session(31, ("ember", "tharo")))


def test_a_client_is_told_what_the_server_offers_before_it_asks(table: app.Table) -> None:
    """SERVER_INFO is the first frame down every connection. The client's menu is built from it, so
    a client that had to ask would have to draw the menu twice."""
    client = FakeConnection([])
    run(app.handle_connection(client, table))
    # The list is whatever `bots.POLICIES` holds, sorted -- asserted as such rather than spelled
    # out, so adding a bot is a one-line change here instead of a puzzling failure over there.
    assert client.sent[0]["message"] == {"type": "SERVER_INFO",
                                         "policies": sorted(bots.POLICIES)}
    assert "greedy" in client.sent[0]["message"]["policies"]


def test_a_client_is_told_where_everybody_is_sitting_before_it_asks(table: app.Table) -> None:
    """The second unprompted frame, added with 2.9. Addressed to this connection rather than
    announced: nothing has changed yet, so an announcement would correctly say nothing, and a host
    opening onto an empty table would have no answer to draw its waiting screen from."""
    client = FakeConnection([])
    run(app.handle_connection(client, table))
    assert client.sent[1]["message"] == {"type": "SEATS", "seats": ["empty", "empty"]}


def test_a_join_claims_the_seat_for_that_connection(table: app.Table) -> None:
    client = FakeConnection([join(0)])
    run(app.handle_connection(client, table))
    # Released on the way out, but it held seat 0 while it was there. The first two frames are
    # SERVER_INFO and SEATS, which every connection is sent before it says anything.
    assert client.sent[2]["message"]["type"] == "STATE"


def test_a_seat_is_freed_when_its_client_leaves(table: app.Table) -> None:
    client = FakeConnection([join(0)])
    run(app.handle_connection(client, table))
    assert table.watchers == {}
    assert table.session.state is not None  # the game outlives the client


def test_a_client_that_vanishes_does_not_take_the_server_with_it(table: app.Table) -> None:
    """The bug this file was written for: no close frame is a normal way to leave."""
    client = FakeConnection([join(0)], vanish=True)
    run(app.handle_connection(client, table))  # must not raise
    assert table.watchers == {}


def test_one_dead_seat_does_not_stop_the_other_being_told(table: app.Table) -> None:
    """A broadcast reaches the live seat even when the other socket has gone."""
    alive = FakeConnection([])
    gone = FakeConnection([])
    gone.dead = True
    table.claim(0, alive)
    table.claim(1, gone)

    run(table.deliver(alive, table.session.broadcast()))

    assert len(alive.sent) == 1
    assert alive.sent[0]["message"]["state"]["perspective"] == 0


def test_a_seat_nobody_holds_is_simply_skipped(table: app.Table) -> None:
    alive = FakeConnection([])
    table.claim(0, alive)
    run(table.deliver(alive, table.session.broadcast()))
    assert len(alive.sent) == 1  # seat 1's message had nowhere to go, and that is fine


def test_a_connection_may_not_hold_more_than_two_seats(table: app.Table) -> None:
    """Hotseat is two seats down one socket; three is not a thing."""
    client = FakeConnection([join(0), join(1), join(0)])
    run(app.handle_connection(client, table))
    assert app.MAX_SEATS_PER_CONNECTION == 2


# --- who is sitting where -------------------------------------------------------------------

def test_a_seat_filling_is_news_to_the_seat_already_there(table: app.Table) -> None:
    """The test this feature exists for: a host waiting on the lobby learns that somebody arrived,
    without deducing it from a board that looks the same either way."""
    host = FakeConnection([])
    table.claim(0, host)
    joiner = FakeConnection([join(1)])
    run(app.handle_connection(joiner, table))

    presence = [f["message"] for f in host.sent if f["message"]["type"] == "SEATS"]
    assert {"type": "SEATS", "seats": ["player", "player"]} in presence


def test_a_seat_going_empty_is_announced_to_whoever_is_left(table: app.Table) -> None:
    """Driven by a client that vanishes, so this exercises the `finally:` path -- the only place
    that learns a seat was freed."""
    host = FakeConnection([])
    table.claim(0, host)
    joiner = FakeConnection([join(1)], vanish=True)
    run(app.handle_connection(joiner, table))

    said = [f["message"]["seats"] for f in host.sent if f["message"]["type"] == "SEATS"]
    assert said[-1] == ["player", "empty"], said


def test_a_seat_the_server_plays_reads_as_a_bot_and_not_as_empty() -> None:
    """"Nobody is there yet" and "the server is playing that seat" are different sentences to a
    player who is waiting, which is why this is three words and not a flag."""
    from server.bot_seat import seats_for

    table = app.Table(Session(31, ("ember", "tharo")),
                      seats_for({"kind": "bot", "policy": "greedy", "seat": 1}, None, 31))
    assert table.seat_map() == ["empty", "bot"]


def test_a_hotseat_connection_is_told_once(table: app.Table) -> None:
    """One socket holding both seats must not be told twice about itself."""
    client = FakeConnection([])
    table.claim(0, client)
    table.claim(1, client)
    run(table.announce_seats())
    assert [f["message"]["type"] for f in client.sent] == ["SEATS"]


def test_an_answer_that_did_not_change_is_not_repeated(table: app.Table) -> None:
    """A client re-JOINing a seat it already holds is a resync, not news."""
    client = FakeConnection([])
    table.claim(0, client)
    run(table.announce_seats())
    run(table.announce_seats())
    assert len(client.sent) == 1
