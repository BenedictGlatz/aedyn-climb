"""The session: a whole server, tested without opening a port.

That is the payoff of keeping sockets out of `session.py` -- everything here is a dict in and a
list of dicts out. The tests are about the three things the session is *for*, since it deliberately
does nothing else: it checks who is talking, it lets the engine decide legality, and it hands each
seat its own view.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine"))

from server.session import Session, envelope  # noqa: E402

from aedyn_climb import game  # noqa: E402

HARVESTERS = ("ember", "tharo")


def frame(message: dict[str, Any]) -> dict[str, Any]:
    return envelope(message)


def only(outgoing: list[tuple[int | None, dict[str, Any]]]) -> dict[str, Any]:
    assert len(outgoing) == 1, outgoing
    return outgoing[0][1]["message"]


@pytest.fixture()
def session() -> Session:
    return Session(31, HARVESTERS)


# --- joining ------------------------------------------------------------------------------

def test_joining_a_seat_returns_that_seat_a_state(session) -> None:
    body = only(session.handle(None, frame({"type": "JOIN", "seat": 0})))
    assert body["type"] == "STATE"
    assert body["state"]["perspective"] == 0
    assert body["legal"], "player 0 starts, so there is something to do"


def test_the_seat_that_may_not_act_is_told_so_with_an_empty_list(session) -> None:
    """An empty `legal` is information: it is how a client knows to wait, rather than deducing it
    from `active_player` and the state of the chain."""
    body = only(session.handle(None, frame({"type": "JOIN", "seat": 1})))
    assert body["legal"] == []


def test_joining_a_seat_you_already_hold_resyncs_it(session) -> None:
    """**A second JOIN is how a client asks where things stand**, and the client depends on it.

    A client learns only by being told, so one STATE lost in transit stops a game: the frame that
    says *it is your turn now* is exactly the one a hidden browser tab drops, and after it both
    seats wait for each other. The client's answer is to re-JOIN when its window is given focus
    back (`main.gd`), which needs joining twice to be a question rather than a claim -- it must
    return the CURRENT state, and it must not disturb the game to do it.

    Pinned here because it was an accident of `_join` before anything relied on it.
    """
    session.handle(None, frame({"type": "JOIN", "seat": 0}))
    chosen = session.legal_for(0)[0]
    session.handle(0, frame({"type": "ACT", "action": chosen}))
    moved = session.state

    body = only(session.handle(0, frame({"type": "JOIN", "seat": 0})))
    assert body["type"] == "STATE"
    assert body["state"]["perspective"] == 0
    assert body["state"]["turn"] == moved["turn"]
    assert session.state is moved, "asking where things stand must not move them"
    assert session.log == [chosen], "and it is not an action"


def test_a_seat_that_does_not_exist_is_refused(session) -> None:
    for seat in (2, -1, "0", None):
        body = only(session.handle(None, frame({"type": "JOIN", "seat": seat})))
        assert body == {"type": "ERROR", "reason": "error.unknown_seat"}


# --- acting -------------------------------------------------------------------------------

def test_a_legal_action_updates_the_game_and_tells_both_seats(session) -> None:
    chosen = session.legal_for(0)[0]
    outgoing = session.handle(0, frame({"type": "ACT", "action": chosen}))
    assert [seat for seat, _ in outgoing] == [0, 1], "both seats hear about it"
    for seat, message in outgoing:
        assert message["message"]["state"]["perspective"] == seat
    assert session.log == [chosen]


def test_acting_out_of_turn_is_refused_without_touching_the_game(session) -> None:
    before = session.state
    chosen = session.legal_for(0)[0]
    body = only(session.handle(1, frame({"type": "ACT", "action": chosen})))
    assert body == {"type": "ERROR", "reason": "error.not_your_turn"}
    assert session.state is before and session.log == []


def test_an_illegal_action_is_refused_by_the_engine_not_by_the_server(session) -> None:
    """The server restates no rule. It offers the action to `apply` and reports the refusal --
    which is why this is a caught exception rather than a check written here (hard rule 1)."""
    nonsense = {"protocol_version": "2.2", "player": 0,
                "action": {"type": "SUMMON", "iid": "p0_harvester", "tile": {"x": 4, "y": 5}}}
    body = only(session.handle(0, frame({"type": "ACT", "action": nonsense})))
    assert body == {"type": "ERROR", "reason": "error.illegal_action"}
    assert session.log == []


def test_an_action_the_engine_cannot_evaluate_leaves_the_game_standing(session) -> None:
    """`legal_actions` answers legality, not shape, so a well-formed-looking action with the
    wrong KIND of value reaches the engine and blows up inside it.

    A float seat is the case that found this: every number Godot parses out of JSON is a float,
    and Python thinks `0.0 == 0`, so the action passes the legality comparison and then indexes a
    list with it. The client now sends integers; this is the other half, because a server that
    dies on one client's frame ends a game the other player was in the middle of.
    """
    before = session.state
    chosen = session.legal_for(0)[0]
    misshapen = dict(chosen, player=float(chosen["player"]))

    body = only(session.handle(0, frame({"type": "ACT", "action": misshapen})))
    assert body == {"type": "ERROR", "reason": "error.bad_message"}
    assert session.state is before and session.log == []


def test_a_malformed_frame_is_refused_rather_than_crashing(session) -> None:
    for bad in ({}, {"message": "hello"}, {"protocol_version": "2.2"}, []):
        body = only(session.handle(0, bad))
        assert body == {"type": "ERROR", "reason": "error.bad_message"}


def test_a_client_sending_a_server_message_is_told_it_is_confused(session) -> None:
    body = only(session.handle(0, frame({"type": "STATE", "state": {}, "legal": []})))
    assert body == {"type": "ERROR", "reason": "error.bad_message"}


def test_an_act_with_no_action_is_refused(session) -> None:
    body = only(session.handle(0, frame({"type": "ACT"})))
    assert body == {"type": "ERROR", "reason": "error.bad_message"}


def test_a_frame_from_nobody_is_ignored_rather_than_answered(session) -> None:
    """Before a JOIN there is no seat to answer, and inventing one would let an unjoined client
    act. The one exception is JOIN itself, which is how a seat comes to exist."""
    assert session.handle(None, frame({"type": "ACT", "action": {}})) == []


# --- what a seat may see --------------------------------------------------------------------

def test_a_seat_is_never_shown_the_opponent_hand(session) -> None:
    """The same redaction the bots exercise, at the point where it is actually exposed to a
    network. A leak here would be a leak to a real opponent's machine."""
    session.handle(0, frame({"type": "ACT", "action": session.legal_for(0)[0]}))
    for seat in (0, 1):
        shown = session.state_message(seat)["message"]["state"]
        opponent = shown["players"][1 - seat]["hand"]
        assert isinstance(opponent, dict) and opponent["hidden"]
        assert shown["players"][seat]["hand"] == session.state["players"][seat]["hand"]


def test_legal_actions_are_only_ever_the_seat_own(session) -> None:
    for seat in (0, 1):
        assert all(action["player"] == seat for action in session.legal_for(seat))


# --- hard rule 3, through the server --------------------------------------------------------

def test_a_session_replays_from_its_reproduction(session) -> None:
    """The server stores a seed and an action log, never a board -- so a bug report is a
    reproduction rather than a symptom."""
    from aedyn_climb.bots import GreedyBot

    bot = GreedyBot(4)
    for _ in range(60):
        seat = 0 if session.legal_for(0) else 1
        options = session.legal_for(seat)
        if not options or session.state["winner"] is not None:
            break
        session.handle(seat, frame({"type": "ACT",
                                    "action": bot(session.state, options, seat)}))

    report = session.reproduction()
    rebuilt = game.replay(report["seed"], report["actions"],
                          tuple(report["harvesters"]), report["starting_player"],
                          (report["bags"][0], report["bags"][1]))
    assert rebuilt == session.state
    assert len(report["actions"]) > 10, "this should have played a real stretch of game"


# --- packing a bag ------------------------------------------------------------------------
#
# Ember is a Valley Harvester, so seat 0's pool is `emberfox` and `provisions_valley`. The pool is
# asked of the engine rather than written out here: Q27 widens it one day, and a test holding its
# own copy of the answer would then be checking last year's rule.

def _pool(session: Session, seat: int) -> list[str]:
    from aedyn_climb import cards, setup
    return setup.starter_pool(cards.card(session.harvesters[seat])["faction"])


def _bag(session: Session, seat: int, creatures: int) -> list[str]:
    """A ten-card bag with `creatures` of the faction's creature and the rest Provisions."""
    creature, provisions = _pool(session, seat)
    return [creature] * creatures + [provisions] * (10 - creatures)


def test_packing_a_bag_deals_the_game_again_and_tells_both_seats(session) -> None:
    """A bag is not edited into a shuffled deck -- the game is rebuilt from the same seed, which
    is exact precisely because nothing has happened yet."""
    before = session.state
    outgoing = session.handle(0, frame({"type": "SET_BAG", "bag": _bag(session, 0, 5)}))

    assert [seat for seat, _ in outgoing] == [0, 1], "both seats' deal changed"
    assert all(message["message"]["type"] == "STATE" for _, message in outgoing)
    assert session.state != before, "the bag did not reach the deal"
    assert session.bags[0] == _bag(session, 0, 5)
    assert session.bags[1] is None, "the opponent did not ask for anything"


def test_a_packed_bag_is_what_the_seat_is_dealt(session) -> None:
    """Five creatures rather than three, counted in the state the engine built."""
    session.handle(0, frame({"type": "SET_BAG", "bag": _bag(session, 0, 5)}))
    creature = _pool(session, 0)[0]
    held = [instance for instance in session.state["instances"].values()
            if instance["owner"] == 0 and instance["card_id"] == creature]
    assert len(held) == 5


def test_a_bag_is_refused_once_the_game_has_begun(session) -> None:
    """A bag is what you brought to the table. Refused rather than queued for a next game, since
    a session has no next game."""
    options = session.legal_for(0)
    session.handle(0, frame({"type": "ACT", "action": options[0]}))
    before = session.state

    body = only(session.handle(0, frame({"type": "SET_BAG", "bag": _bag(session, 0, 5)})))
    assert body == {"type": "ERROR", "reason": "error.game_begun"}
    assert session.state == before


def test_a_bag_of_the_wrong_size_or_the_wrong_cards_is_refused_by_the_engine(session) -> None:
    """Both refusals are `setup.check_bag`'s, relayed. The server does not know what a bag may
    hold, which is why there is no second copy of the rule beside the socket."""
    creature = _pool(session, 0)[0]
    short = only(session.handle(0, frame({"type": "SET_BAG", "bag": [creature] * 9})))
    assert short == {"type": "ERROR", "reason": "error.bag_size"}

    # Chomper is Mountain's starter creature, and seat 0 is Valley.
    foreign = only(session.handle(0, frame({"type": "SET_BAG", "bag": ["chomper"] * 10})))
    assert foreign == {"type": "ERROR", "reason": "error.bag_card"}

    malformed = only(session.handle(0, frame({"type": "SET_BAG", "bag": "emberfox"})))
    assert malformed == {"type": "ERROR", "reason": "error.bad_message"}
    assert session.bags == [None, None], "a refused bag must not be half-applied"


def test_both_seats_may_pack_and_neither_moves_the_other_s_choice(session) -> None:
    session.handle(0, frame({"type": "SET_BAG", "bag": _bag(session, 0, 4)}))
    session.handle(1, frame({"type": "SET_BAG", "bag": _bag(session, 1, 6)}))
    assert session.bags[0] == _bag(session, 0, 4)
    assert session.bags[1] == _bag(session, 1, 6)


def test_a_session_with_packed_bags_still_replays_from_its_reproduction(session) -> None:
    """The seed stopped describing the deal the moment a bag became a choice, so a reproduction
    that left the bags out would rebuild a different game."""
    session.handle(0, frame({"type": "SET_BAG", "bag": _bag(session, 0, 6)}))
    options = session.legal_for(0)
    session.handle(0, frame({"type": "ACT", "action": options[0]}))

    report = session.reproduction()
    rebuilt = game.replay(report["seed"], report["actions"], tuple(report["harvesters"]),
                          report["starting_player"], (report["bags"][0], report["bags"][1]))
    assert rebuilt == session.state
