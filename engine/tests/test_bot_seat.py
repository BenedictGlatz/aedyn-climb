"""A seat played by a policy, and the table that holds one.

The point of these tests is that **a bot reaches the engine by exactly one route**, the same one a
socket uses. If that ever stops being true, the interesting failures will be silent: a bot that
could act out of turn, or one that was handed the god state and quietly played better than a
person could. Both are checked here rather than assumed from the fact that `BotSeat` is short.

Nothing here opens a port. `BotSeat` talks to a `Session`, and a `Session` has never needed one.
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
from server.bot_seat import BotSeat, policy_named, policy_names, seats_for  # noqa: E402
from server.session import Session, envelope  # noqa: E402

from aedyn_climb import state as st  # noqa: E402

HARVESTERS = ("ember", "tharo")


@pytest.fixture
def session() -> Session:
    return Session(31, HARVESTERS)


def act(session: Session, seat: int) -> None:
    """Take the first action the engine offers that seat, so a test can hand the move over
    without caring what the move was."""
    offered = session.legal_for(seat)
    assert offered, "the seat under test has nothing to do"
    session.handle(seat, {"message": {"type": "ACT", "action": offered[0]}})


# --- the seat itself ----------------------------------------------------------------------

def test_a_bot_seat_plays_until_it_is_somebody_elses_move(session: Session) -> None:
    bot = BotSeat(1, policy_named("greedy", 7))
    # Seat 0 starts, so the bot owes nothing yet -- which is the first thing worth pinning: a
    # policy that acted whenever it was asked would play both sides.
    assert not bot.owes_moves(session)

    while st.player_to_act(session.state) == 0:
        act(session, 0)
    assert bot.owes_moves(session)

    bot.take_turns(session)
    assert not bot.owes_moves(session)
    assert st.player_to_act(session.state) in (0, None)


def test_a_bot_seat_reports_one_position_rather_than_every_step(session: Session) -> None:
    """One broadcast per turn, not one per action. The intermediate states would arrive in the
    same burst and flash past unread, so sending them would be traffic pretending to be
    animation."""
    while st.player_to_act(session.state) == 0:
        act(session, 0)
    replies = BotSeat(1, policy_named("greedy", 7)).take_turns(session)
    assert len(replies) == 2  # one STATE per seat
    assert {seat for seat, _ in replies} == {0, 1}
    assert all(message["message"]["type"] == "STATE" for _, message in replies)


def test_a_bot_seat_is_only_ever_shown_its_own_view(session: Session) -> None:
    """Hard rule 1's other half: a policy is handed `view(state, seat)`, so it physically cannot
    read the hand across the table. Checked by giving it a policy that looks."""
    seen: list[dict[str, Any]] = []

    def spy(view: dict[str, Any], actions: list[dict[str, Any]], player: int) -> dict[str, Any]:
        seen.append(view)
        return actions[0]

    while st.player_to_act(session.state) == 0:
        act(session, 0)
    BotSeat(1, spy).take_turns(session)

    assert seen, "the policy was never asked"
    for view in seen:
        assert view["perspective"] == 1
        # The other seat's hand is `{"hidden": true, "count": n}` rather than a list of cards,
        # which is what `game.view` does and what this asserts is still happening on the way to
        # a bot. Its own hand is still a list, because it is allowed to look at that.
        assert view["players"][0]["hand"]["hidden"] is True
        assert isinstance(view["players"][1]["hand"], list)


def test_a_policy_that_never_ends_its_turn_is_cut_off(session: Session) -> None:
    """A bot that cannot finish must look stuck rather than take the server with it. The game is
    left exactly where it stands and both seats are still told."""
    while st.player_to_act(session.state) == 0:
        act(session, 0)

    asked: list[int] = []

    def dithering(view, actions, player):
        asked.append(player)
        # Always the first offer, which for this position is not an action that ends the turn.
        return actions[0]

    replies = BotSeat(1, dithering, action_cap=3).take_turns(session)
    # Cut off at the cap rather than left to spin, and the seat still holds the move -- which is
    # the honest picture of a stuck bot.
    assert len(asked) == 3
    assert st.player_to_act(session.state) == 1
    assert len(replies) == 2
    assert all(message["message"]["type"] == "STATE" for _, message in replies)


def test_a_bot_and_a_person_play_a_game_to_the_end(session: Session) -> None:
    """The headline: the whole point of the step. Seat 0 plays anything legal, seat 1 is the
    greedy bot, and the game finishes without anybody looking at a rule outside the engine."""
    bot = BotSeat(1, policy_named("greedy", 7))
    while session.state["winner"] is None and session.state["turn"] <= 200:
        if bot.owes_moves(session):
            bot.take_turns(session)
        else:
            # `player_to_act` is only ever one of the two, and the bot has just said it is not
            # its own -- so a seat that is neither would be an engine bug rather than a stop.
            assert st.player_to_act(session.state) == 0
            act(session, 0)

    # The greedy bot beats a player who takes whatever is offered first, which is the least this
    # should manage; the number that matters is that the game ENDED, from the wire's side of the
    # engine, with nobody looking at a rule outside it.
    assert session.state["winner"] == 1
    assert {action["player"] for action in session.log} == {0, 1}


# --- naming a policy ----------------------------------------------------------------------

def test_the_policy_names_are_the_registry(session: Session) -> None:
    """What the client is told in SERVER_INFO comes from `bots.POLICIES`, so the Phase 6 agent
    becomes an opponent by being registered there and nothing else changing."""
    from aedyn_climb.bots import POLICIES

    assert policy_names() == sorted(POLICIES)


def test_an_unknown_policy_names_the_ones_that_exist() -> None:
    with pytest.raises(KeyError) as refused:
        policy_named("alphazero", 1)
    assert "greedy" in str(refused.value)


def test_a_human_opponent_seats_no_bot() -> None:
    assert seats_for(None, 0, 1) == {}
    assert seats_for({"kind": "human"}, 0, 1) == {}


def test_a_bot_takes_the_seat_the_asking_client_is_not_in() -> None:
    assert list(seats_for({"kind": "bot", "policy": "greedy"}, 0, 1)) == [1]
    assert list(seats_for({"kind": "bot", "policy": "greedy"}, 1, 1)) == [0]
    # Named explicitly, it goes where it was told -- a player may want to watch from the other
    # side, which is what `--seat=1` has always been for.
    assert list(seats_for({"kind": "bot", "policy": "greedy", "seat": 0}, 0, 1)) == [0]


def test_a_bot_is_seeded_off_the_games_own_seed() -> None:
    """Hard rule 3 applied to an opponent: a clock-seeded bot would make every game anybody
    played against it unreproducible, and `Session.reproduction()` would be writing down numbers
    that no longer describe what happened."""
    first = seats_for({"kind": "bot", "policy": "greedy"}, 0, 31)[1]
    again = seats_for({"kind": "bot", "policy": "greedy"}, 0, 31)[1]
    other = seats_for({"kind": "bot", "policy": "greedy"}, 0, 32)[1]
    assert first.policy.seed == again.policy.seed
    assert first.policy.seed != other.policy.seed


# --- the table's half ---------------------------------------------------------------------

class FakeConnection:
    def __init__(self, frames: list[dict[str, Any]]) -> None:
        self._frames = [json.dumps(f) for f in frames]
        self.sent: list[dict[str, Any]] = []

    async def __aiter__(self):
        for raw in self._frames:
            yield raw

    async def send(self, text: str) -> None:
        self.sent.append(json.loads(text))


def replies_of(client: FakeConnection, kind: str) -> list[dict[str, Any]]:
    return [frame["message"] for frame in client.sent if frame["message"]["type"] == kind]


def test_a_seat_the_server_is_playing_cannot_be_joined() -> None:
    """Otherwise a person is handed the bot's own view of the game -- which is not cheating so
    much as nonsense: two things would be answering for one seat."""
    table = app.Table(Session(31, HARVESTERS),
                      seats_for({"kind": "bot", "policy": "greedy"}, 0, 31))
    client = FakeConnection([envelope({"type": "JOIN", "seat": 1})])
    asyncio.run(app.handle_connection(client, table))
    assert replies_of(client, "ERROR") == [{"type": "ERROR", "reason": "error.seat_taken"}]
    assert table.watchers == {}


def test_the_bot_answers_a_human_move_without_being_asked() -> None:
    table = app.Table(Session(31, HARVESTERS),
                      seats_for({"kind": "bot", "policy": "greedy"}, 0, 31))
    session = table.session
    frames: list[dict[str, Any]] = [envelope({"type": "JOIN", "seat": 0})]
    # Play seat 0's whole turn down the socket, ending it, so the move lands with the bot.
    scratch = Session(31, HARVESTERS)
    while st.player_to_act(scratch.state) == 0:
        offered = scratch.legal_for(0)
        frames.append(envelope({"type": "ACT", "action": offered[0]}))
        scratch.handle(0, {"message": {"type": "ACT", "action": offered[0]}})

    client = FakeConnection(frames)
    asyncio.run(app.handle_connection(client, table))
    assert session.log, "the human's actions never landed"
    # The bot took its turn and the human was told: the last STATE the client saw is a position
    # where it is seat 0's move again (or the game is over).
    last = replies_of(client, "STATE")[-1]
    assert last["state"]["perspective"] == 0
    assert st.player_to_act(session.state) in (0, None)


def test_a_new_game_seats_the_opponent_it_names() -> None:
    table = app.Table(Session(31, HARVESTERS))
    client = FakeConnection([
        envelope({"type": "JOIN", "seat": 0}),
        envelope({"type": "NEW_GAME", "harvesters": ["ember", "tharo"], "seed": 7,
                  "opponent": {"kind": "bot", "policy": "random"}}),
    ])
    asyncio.run(app.handle_connection(client, table))
    assert list(table.bots) == [1]
    assert table.session.seed == 7


def test_a_new_game_naming_a_policy_this_server_lacks_is_refused() -> None:
    table = app.Table(Session(31, HARVESTERS))
    client = FakeConnection([
        envelope({"type": "JOIN", "seat": 0}),
        envelope({"type": "NEW_GAME", "harvesters": ["ember", "tharo"],
                  "opponent": {"kind": "bot", "policy": "alphazero"}}),
    ])
    asyncio.run(app.handle_connection(client, table))
    assert replies_of(client, "ERROR") == [{"type": "ERROR", "reason": "error.unknown_policy"}]
    assert table.bots == {}


def test_a_refused_new_game_reseats_nobody() -> None:
    """Driven by what the session replied, exactly as claiming a seat is: a NEW_GAME refused
    because the game has begun must not quietly hand the other seat to a bot."""
    table = app.Table(Session(31, HARVESTERS))
    table.session.log.append({"pretend": "somebody has acted"})
    client = FakeConnection([
        envelope({"type": "JOIN", "seat": 0}),
        envelope({"type": "NEW_GAME", "harvesters": ["ember", "tharo"],
                  "opponent": {"kind": "bot", "policy": "greedy"}}),
    ])
    asyncio.run(app.handle_connection(client, table))
    assert replies_of(client, "ERROR") == [{"type": "ERROR", "reason": "error.game_begun"}]
    assert table.bots == {}


def test_a_new_game_against_a_person_clears_a_bot_that_was_there() -> None:
    """The menu is the only way back out of a bot game, so this is the path a player takes when
    they finish one and want to play a friend."""
    table = app.Table(Session(31, HARVESTERS),
                      seats_for({"kind": "bot", "policy": "greedy"}, 0, 31))
    client = FakeConnection([
        envelope({"type": "JOIN", "seat": 0}),
        envelope({"type": "NEW_GAME", "harvesters": ["ember", "tharo"],
                  "opponent": {"kind": "human"}}),
    ])
    asyncio.run(app.handle_connection(client, table))
    assert table.bots == {}
