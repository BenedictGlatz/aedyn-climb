"""The client's menu, asked what it offers.

The menu exists so that starting a game is one command instead of two, and the risk it introduces
is a **second copy of the engine's answers**: a screen that listed Harvesters by filtering the card
bundle on `type` would offer the four `*_root_induced` forms, which are states a Harvester
transforms into mid-game and not things anybody sits down as. That is the same mistake
`test_bag_client.py` exists to prevent for the starter pool, so this is the same shape of check --
run the real client, ask it what is on the menu, compare against the engine.

The bot names are not checked here. They arrive in SERVER_INFO rather than from the bundle, and a
check that needed a running server would be testing the socket; `test_bot_seat.py` pins that they
are `bots.POLICIES`.

Skipped where Godot is not on PATH, the same as the other GDScript-side checks.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIENT_DIR = REPO_ROOT / "client"
CHECK_SCRIPT = "res://tests/menu_check.gd"

sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import setup  # noqa: E402


@pytest.fixture(scope="module")
def answer() -> dict[str, Any]:
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        pytest.skip("godot not on PATH")

    result = subprocess.run(
        [godot, "--headless", "--path", str(CLIENT_DIR), "--script", CHECK_SCRIPT],
        capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    for line in reversed(result.stdout.splitlines()):
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            continue
    pytest.fail(f"no JSON answer from the client:\n{result.stdout}\n{result.stderr}")


@pytest.fixture(scope="module")
def message_schema() -> dict[str, Any]:
    return json.loads((REPO_ROOT / "shared" / "protocol" / "message.json").read_text(
        encoding="utf-8"))


def test_the_menu_offers_the_engines_harvesters(answer) -> None:
    """Not "a list that looks right" -- the same list. A transformed form on this menu would deal
    a game from the middle of a transformation."""
    assert answer["harvesters"] == setup.playable_harvesters()


def test_no_transformed_harvester_is_on_the_menu(answer) -> None:
    """The reason the list is the engine's, stated as its own claim so a regression says WHY it
    matters rather than only that two lists differ."""
    from aedyn_climb import cards

    becomes = {card["transformation"]["into"] for card in cards.card_index()
               if card.get("transformation") is not None}
    assert becomes, "no card transforms, so this test is checking nothing"
    assert not becomes & set(answer["harvesters"])


def test_the_menu_has_the_four_entries(answer) -> None:
    assert answer["entries"] == ["play", "bag", "replays", "quit"]


def test_the_three_human_modes_are_the_clients_own(answer) -> None:
    """One screen, a second window and another machine are facts about the CLIENT: the server has
    never been able to tell them apart, and this is the list that says so."""
    assert answer["human_modes"] == ["shared", "host", "join"]


def test_the_frame_the_menu_builds_is_a_valid_message(answer, message_schema) -> None:
    errors = [error.message
              for error in Draft202012Validator(message_schema).iter_errors(answer["frame"])]
    assert not errors, json.dumps(errors, indent=2)


def test_an_unnamed_seed_is_left_out_rather_than_invented(answer) -> None:
    """A client that made up a random seed would be inventing part of the game. Omitting the field
    is the schema's own way of saying "you pick one", and the server writes down what it used."""
    assert "seed" not in answer["frame"]["message"]


def test_a_named_seed_and_a_human_opponent_travel_as_given(answer, message_schema) -> None:
    seeded = answer["seeded_frame"]
    errors = [error.message
              for error in Draft202012Validator(message_schema).iter_errors(seeded)]
    assert not errors, json.dumps(errors, indent=2)
    assert seeded["message"]["seed"] == 31
    assert seeded["message"]["starting_player"] == 1
    assert seeded["message"]["opponent"] == {"kind": "human"}


def test_the_game_the_menu_asks_for_is_one_the_session_deals(answer) -> None:
    """The whole point of the screen: a NEW_GAME the client builds is one the server accepts. A
    menu that composed a frame the engine refused would look broken to a player and correct to
    every other test here."""
    sys.path.insert(0, str(REPO_ROOT / "engine"))
    from server.session import Session

    session = Session(1, ("nobb_apprentice", "bronn"))
    replies = session.handle(0, answer["frame"])
    assert [message["message"]["type"] for _, message in replies] == ["STATE", "STATE"]
    assert list(session.harvesters) == answer["frame"]["message"]["harvesters"]


def test_the_loadout_the_client_builds_is_one_the_session_accepts(answer, message_schema) -> None:
    """Hard rule 5's GDScript half, and the point of 2.9 besides. The frame is built in real
    GDScript through the generated `Protocol.MessageType.SET_LOADOUT`, validated against the
    schema, and then fed to a real `Session` -- so a client whose Harvester and bag disagreed would
    be caught here rather than by a player."""
    sys.path.insert(0, str(REPO_ROOT / "engine"))
    from server.session import Session

    frame = answer["loadout_frame"]
    errors = [error.message
              for error in Draft202012Validator(message_schema).iter_errors(frame)]
    assert not errors, json.dumps(errors, indent=2)

    session = Session(1, ("nobb_apprentice", "bronn"))
    replies = session.handle(0, frame)
    assert [message["message"]["type"] for _, message in replies] == ["STATE", "STATE"]
    assert session.harvesters[0] == frame["message"]["harvester"]
    assert session.bags[0] == frame["message"]["bag"]


def test_a_hotseat_client_names_the_seat_it_is_speaking_for(answer, message_schema) -> None:
    """One socket holds both seats, and before anybody has acted the server's fallback -- whoever
    is to act -- is the same seat both times. Without the field the second loadout silently
    overwrote the first, which is what SET_BAG did."""
    frame = answer["hotseat_loadout_frame"]
    errors = [error.message
              for error in Draft202012Validator(message_schema).iter_errors(frame)]
    assert not errors, json.dumps(errors, indent=2)
    assert frame["message"]["seat"] == 1


def test_the_client_reads_seats_with_the_registry_s_own_words(answer) -> None:
    """A lobby that spelled "empty" itself would stop waiting on the day the word changed."""
    registry = json.loads((REPO_ROOT / "shared" / "protocol" / "keywords.json").read_text(
        encoding="utf-8"))
    assert answer["seat_words"] == registry["vocabularies"]["seat_occupant"]
