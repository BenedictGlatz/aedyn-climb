"""Setting a game up: the messages that are legal only before anybody has acted.

Split from `test_server_session.py` alongside `pregame.py` itself. Everything here shares one
guard -- `session.log` is empty -- which is a property of the session's lifetime rather than of a
rule, and that is what makes it one file.

Ember is a Valley Harvester and Tharo a Mountain one, so seat 0's pool is `emberfox` and
`provisions_valley`. The pool is asked of the engine rather than written out here: Q27 widens it
one day, and a test holding its own copy of the answer would then be checking last year's rule.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine"))

from server.session import Session, envelope  # noqa: E402

from aedyn_climb import cards, game, setup  # noqa: E402

HARVESTERS = ("ember", "tharo")


def frame(message: dict[str, Any]) -> dict[str, Any]:
    return envelope(message)


def only(outgoing: list[tuple[int | None, dict[str, Any]]]) -> dict[str, Any]:
    assert len(outgoing) == 1, outgoing
    return outgoing[0][1]["message"]


@pytest.fixture()
def session() -> Session:
    return Session(31, HARVESTERS)


def _pool(session: Session, seat: int) -> list[str]:
    return setup.starter_pool(cards.card(session.harvesters[seat])["faction"])


def _bag(session: Session, seat: int, creatures: int) -> list[str]:
    """A ten-card bag with `creatures` of the faction's creature and the rest Provisions."""
    creature, provisions = _pool(session, seat)
    return [creature] * creatures + [provisions] * (10 - creatures)


def _loadout(session: Session, seat: int, creatures: int,
             harvester: str | None = None) -> dict[str, Any]:
    return {
        "type": "SET_LOADOUT",
        "harvester": harvester or session.harvesters[seat],
        "bag": _bag(session, seat, creatures),
    }


# --- a seat's own loadout -------------------------------------------------------------------

def test_a_loadout_deals_the_game_again_and_tells_both_seats(session) -> None:
    """A bag is not edited into a shuffled deck -- the game is rebuilt from the same seed, which is
    exact precisely because nothing has happened yet. Both seats hear, because the bags are
    shuffled off one generator in player order."""
    before = session.state
    outgoing = session.handle(0, frame(_loadout(session, 0, 5)))

    assert [seat for seat, _ in outgoing] == [0, 1], "both seats' deal changed"
    assert all(message["message"]["type"] == "STATE" for _, message in outgoing)
    assert session.state != before, "the loadout did not reach the deal"
    assert session.bags[0] == _bag(session, 0, 5)
    assert session.bags[1] is None, "the opponent did not ask for anything"


def test_a_packed_bag_is_what_the_seat_is_dealt(session) -> None:
    """Five creatures rather than three, counted in the state the engine built."""
    session.handle(0, frame(_loadout(session, 0, 5)))
    creature = _pool(session, 0)[0]
    held = [instance for instance in session.state["instances"].values()
            if instance["owner"] == 0 and instance["card_id"] == creature]
    assert len(held) == 5


def test_a_seat_may_bring_a_different_harvester_and_the_bag_packed_for_it(session) -> None:
    """The point of the pair travelling together: seat 0 arrives as a Mountain player, and the
    Mountain bag that comes with it is accepted rather than checked against the Valley Harvester it
    is replacing."""
    mountain = ["chomper"] * 4 + ["provisions_mountain"] * 6
    outgoing = session.handle(0, frame({"type": "SET_LOADOUT", "harvester": "tharo",
                                        "bag": mountain}))

    assert [seat for seat, _ in outgoing] == [0, 1]
    assert session.harvesters == ("tharo", "tharo")
    assert session.bags[0] == mountain


def test_the_other_seat_s_bag_survives_a_loadout(session) -> None:
    """Unlike NEW_GAME, which forgets both. Seat 1 packed for a Harvester nobody moved, and
    throwing that away because seat 0 changed its mind would be losing somebody else's work."""
    session.handle(1, frame(_loadout(session, 1, 6)))
    session.handle(0, frame({"type": "SET_LOADOUT", "harvester": "tharo",
                             "bag": ["chomper"] * 4 + ["provisions_mountain"] * 6}))
    assert session.bags[1] == _bag(session, 1, 6)


def test_both_seats_may_pack_and_neither_moves_the_other_s_choice(session) -> None:
    session.handle(0, frame(_loadout(session, 0, 4)))
    session.handle(1, frame(_loadout(session, 1, 6)))
    assert session.bags[0] == _bag(session, 0, 4)
    assert session.bags[1] == _bag(session, 1, 6)


def test_a_loadout_is_refused_once_the_game_has_begun(session) -> None:
    """A bag is what you brought to the table. Refused rather than queued for a next game, since a
    session has no next game."""
    options = session.legal_for(0)
    session.handle(0, frame({"type": "ACT", "action": options[0]}))
    before = session.state

    body = only(session.handle(0, frame(_loadout(session, 0, 5))))
    assert body == {"type": "ERROR", "reason": "error.game_begun"}
    assert session.state == before


def test_a_harvester_the_engine_will_not_deal_is_refused(session) -> None:
    """`playable_harvesters` rather than "is a Harvester card": the transformed forms are
    Harvesters, and dealing one would start a game mid-transformation."""
    unknown = only(session.handle(0, frame({"type": "SET_LOADOUT", "harvester": "not_a_harvester",
                                            "bag": _bag(session, 0, 5)})))
    assert unknown == {"type": "ERROR", "reason": "error.unknown_harvester"}

    # Asked of the card set rather than named: a Harvester that IS a Harvester and is still not
    # dealable is the whole point of `playable_harvesters` being a narrower list than the type.
    playable = set(setup.playable_harvesters())
    transformed = next((card["id"] for card in cards.card_index()
                        if card.get("type") == "harvester" and card["id"] not in playable), None)
    assert transformed is not None, "the set has no transformed Harvester to check"
    induced = only(session.handle(0, frame({"type": "SET_LOADOUT", "harvester": transformed,
                                            "bag": _bag(session, 0, 5)})))
    assert induced == {"type": "ERROR", "reason": "error.unknown_harvester"}

    malformed = only(session.handle(0, frame({"type": "SET_LOADOUT", "harvester": 7,
                                              "bag": _bag(session, 0, 5)})))
    assert malformed == {"type": "ERROR", "reason": "error.bad_message"}
    assert session.harvesters == HARVESTERS, "a refused loadout must not be half-applied"


def test_a_bag_of_the_wrong_size_or_the_wrong_cards_is_refused_by_the_engine(session) -> None:
    """Both refusals are `setup.check_bag`'s, relayed. The server does not know what a bag may
    hold, which is why there is no second copy of the rule beside the socket."""
    creature = _pool(session, 0)[0]
    short = only(session.handle(0, frame({"type": "SET_LOADOUT", "harvester": "ember",
                                          "bag": [creature] * 9})))
    assert short == {"type": "ERROR", "reason": "error.bag_size"}

    # Chomper is Mountain's starter creature, and the Harvester arriving here is Valley.
    foreign = only(session.handle(0, frame({"type": "SET_LOADOUT", "harvester": "ember",
                                            "bag": ["chomper"] * 10})))
    assert foreign == {"type": "ERROR", "reason": "error.bag_card"}

    malformed = only(session.handle(0, frame({"type": "SET_LOADOUT", "harvester": "ember",
                                              "bag": "emberfox"})))
    assert malformed == {"type": "ERROR", "reason": "error.bad_message"}
    assert session.bags == [None, None], "a refused bag must not be half-applied"
    assert session.harvesters == HARVESTERS, "nor may the Harvester land without its bag"


def test_a_session_with_packed_bags_still_replays_from_its_reproduction(session) -> None:
    """The seed stopped describing the deal the moment a bag became a choice, so a reproduction
    that left the bags out would rebuild a different game."""
    session.handle(0, frame(_loadout(session, 0, 6)))
    options = session.legal_for(0)
    session.handle(0, frame({"type": "ACT", "action": options[0]}))

    report = session.reproduction()
    rebuilt = game.replay(report["seed"], report["actions"], tuple(report["harvesters"]),
                          report["starting_player"], (report["bags"][0], report["bags"][1]))
    assert rebuilt == session.state


# --- dealing a new game ---------------------------------------------------------------------
#
# Backfilled with 2.9: NEW_GAME shipped in 2.8 with no coverage at all, and this file is where it
# belongs now that the handler lives in `pregame.py`.

def test_a_new_game_is_dealt_from_the_setup_the_client_chose(session) -> None:
    outgoing = session.handle(0, frame({"type": "NEW_GAME", "harvesters": ["tharo", "ember"],
                                        "starting_player": 1, "seed": 77}))
    assert [seat for seat, _ in outgoing] == [0, 1]
    assert session.harvesters == ("tharo", "ember")
    assert session.starting_player == 1
    assert session.seed == 77


def test_a_new_game_forgets_both_bags(session) -> None:
    """Unlike a loadout. A bag is checked against the faction of the Harvester it was packed for,
    and both Harvesters have just changed."""
    session.handle(0, frame(_loadout(session, 0, 5)))
    session.handle(0, frame({"type": "NEW_GAME", "harvesters": ["tharo", "ember"], "seed": 5}))
    assert session.bags == [None, None]


def test_a_seed_the_client_did_not_name_is_written_down(session) -> None:
    """The whole reason that branch exists: `reproduction()` turns a game somebody was playing into
    a bug report, and it is worthless if the seed was invented and discarded."""
    session.handle(0, frame({"type": "NEW_GAME", "harvesters": ["ember", "tharo"]}))
    assert isinstance(session.seed, int) and session.seed > 0
    assert session.reproduction()["seed"] == session.seed


def test_a_new_game_is_refused_once_the_game_has_begun(session) -> None:
    """So a menu can never pull a game out from under an opponent mid-play."""
    session.handle(0, frame({"type": "ACT", "action": session.legal_for(0)[0]}))
    body = only(session.handle(0, frame({"type": "NEW_GAME", "harvesters": ["tharo", "ember"]})))
    assert body == {"type": "ERROR", "reason": "error.game_begun"}


@pytest.mark.parametrize("message, reason", [
    ({"harvesters": ["ember"]}, "error.bad_message"),
    ({"harvesters": ["ember", "tharo", "bronn"]}, "error.bad_message"),
    ({"harvesters": "ember"}, "error.bad_message"),
    ({"harvesters": ["ember", "not_a_harvester"]}, "error.unknown_harvester"),
    ({"harvesters": ["ember", "tharo"], "starting_player": 2}, "error.bad_message"),
    ({"harvesters": ["ember", "tharo"], "seed": "31"}, "error.bad_message"),
    ({"harvesters": ["ember", "tharo"], "seed": True}, "error.bad_message"),
])
def test_a_malformed_new_game_is_refused(session, message, reason) -> None:
    before = session.harvesters
    body = only(session.handle(0, frame({"type": "NEW_GAME"} | message)))
    assert body == {"type": "ERROR", "reason": reason}
    assert session.harvesters == before, "a refused deal must not be half-applied"
