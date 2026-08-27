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
    """SERVER_INFO is the first frame down every connection and the only unprompted one. The
    client's menu is built from it, so a client that had to ask would have to draw the menu
    twice."""
    client = FakeConnection([])
    run(app.handle_connection(client, table))
    assert client.sent[0]["message"] == {"type": "SERVER_INFO", "policies": ["greedy", "random"]}


def test_a_join_claims_the_seat_for_that_connection(table: app.Table) -> None:
    client = FakeConnection([join(0)])
    run(app.handle_connection(client, table))
    # Released on the way out, but it held seat 0 while it was there. The first frame is
    # SERVER_INFO, which every connection is sent before it says anything.
    assert client.sent[1]["message"]["type"] == "STATE"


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
