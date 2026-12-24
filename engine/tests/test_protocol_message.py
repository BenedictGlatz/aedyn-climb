"""The wire contract: `shared/protocol/message.json`.

The third schema, and the thinnest. What is worth checking is not that a JOIN has a seat -- the
schema says so and JSON Schema is good at it -- but the three things a schema cannot say on its
own: that the **version** agrees with the other two contracts, that the four message words come
from the **registry** rather than being typed out again here, and that **every frame the server
actually emits** validates, which is the only check that survives the server being rewritten.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOL_DIR = REPO_ROOT / "shared" / "protocol"
sys.path.insert(0, str(REPO_ROOT / "engine"))

from server.session import Session  # noqa: E402

from conftest import assert_valid  # noqa: E402


@pytest.fixture(scope="module")
def message_schema() -> dict[str, Any]:
    return json.loads((PROTOCOL_DIR / "message.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def message_validator(message_schema) -> Draft202012Validator:
    return Draft202012Validator(message_schema)


@pytest.fixture(scope="module")
def registry() -> dict[str, Any]:
    return json.loads((PROTOCOL_DIR / "keywords.json").read_text(encoding="utf-8"))


def declared_types(schema: dict[str, Any]) -> list[str]:
    """The `type` const of each record in the union -- the schema's own list of message words.

    Read out of the union rather than from a list of record names written here: a fifth message
    type added to the schema and not to that list would leave this test passing while checking
    four of five, which is the one thing it exists to prevent.
    """
    names = [ref["$ref"].rsplit("/", 1)[-1] for ref in schema["$defs"]["message"]["oneOf"]]
    return [schema["$defs"][name]["properties"]["type"]["const"] for name in names]


# --- the three things a schema cannot check about itself ----------------------------------

def test_one_version_names_all_three_contracts(message_schema) -> None:
    """A client that can read a state and not an action is broken in a way a second version
    number would only hide."""
    versions = {
        name: json.loads((PROTOCOL_DIR / f"{name}.json").read_text(encoding="utf-8"))
        ["properties"]["protocol_version"]["const"]
        for name in ("state", "action", "message")
    }
    assert len(set(versions.values())) == 1, versions
    assert versions["message"] == Session(1).state_message(0)["protocol_version"]


def test_the_message_words_come_from_the_registry(message_schema, registry) -> None:
    """The registry owns the words wherever they are spelled -- the Phase 2 rule, applied to the
    one vocabulary Phase 5 added."""
    assert sorted(declared_types(message_schema)) == \
        sorted(registry["vocabularies"]["message_type"])


def test_the_client_is_generated_with_the_message_words() -> None:
    """Hard rule 5: the schema change and the GDScript change land together. `protocol.gd` is a
    build product, so this reads it rather than trusting that somebody regenerated it."""
    generated = (REPO_ROOT / "client" / "protocol" / "protocol.gd").read_text(encoding="utf-8")
    assert ("enum MessageType { JOIN, STATE, ACT, SET_LOADOUT, NEW_GAME, SERVER_INFO, SEATS, "
            "ERROR }" in generated)


def test_the_client_is_generated_with_the_seat_words() -> None:
    """The same rule for 2.9's second vocabulary: the client draws a lobby off these words, so a
    SEATS message it cannot name is a screen that cannot stop waiting."""
    generated = (REPO_ROOT / "client" / "protocol" / "protocol.gd").read_text(encoding="utf-8")
    assert "enum SeatOccupant { EMPTY, PLAYER, BOT }" in generated


def test_the_seat_words_come_from_the_registry(message_schema, registry) -> None:
    """The SEATS message may only say what the registry declares, for the same reason every other
    vocabulary is checked this way: a word spelled twice drifts."""
    declared = message_schema["$defs"]["seats"]["properties"]["seats"]["items"]["enum"]
    assert sorted(declared) == sorted(registry["vocabularies"]["seat_occupant"])


def test_every_error_reason_has_a_string(message_schema) -> None:
    """Reasons are locale keys, and a key with no string is a client showing a raw identifier to
    a player."""
    from aedyn_climb import locale

    strings = locale.strings()
    for reason in message_schema["$defs"]["error"]["properties"]["reason"]["enum"]:
        assert reason in strings, reason


# --- the examples -------------------------------------------------------------------------

def test_every_example_message_validates(message_validator) -> None:
    examples = json.loads((PROTOCOL_DIR / "examples" / "messages.json").read_text(
        encoding="utf-8"))
    shown = [value for key, value in examples.items() if not key.startswith("$")]
    for document in shown:
        assert_valid(message_validator, {k: v for k, v in document.items()
                                         if not k.startswith("$")})


def test_every_message_type_has_an_example(registry) -> None:
    """A type nobody wrote an example for is a type nobody has read.

    Counted by TYPE rather than by example, which is what the count of five used to do badly: a
    message type may honestly want two examples -- NEW_GAME against a bot and against a person
    are different enough to be worth both -- and one asserted number turned that into a failure.
    STATE is here only as its shape, because a real one embeds a whole state.json document;
    `test_every_frame_a_session_emits_validates` is what checks a real one.
    """
    examples = json.loads((PROTOCOL_DIR / "examples" / "messages.json").read_text(
        encoding="utf-8"))
    shown = {value["message"]["type"] for key, value in examples.items()
             if not key.startswith("$") and "message" in value}
    expected = set(registry["vocabularies"]["message_type"])
    assert shown == expected


# --- what the server actually sends -------------------------------------------------------

def test_every_frame_a_session_emits_validates(message_validator, state_validator) -> None:
    """Play a whole game through the session and validate every frame, state included.

    This is the check that matters: the examples are what somebody wrote down, and this is what
    the server does. It also re-validates each embedded view against `state.json`, so a redaction
    that broke would fail here rather than in a Godot client.
    """
    from aedyn_climb.bots import GreedyBot

    session = Session(31, ("ember", "tharo"))
    bots = {0: GreedyBot(1), 1: GreedyBot(2)}
    frames = 0

    for seat in (0, 1):
        for _target, frame in session.handle(None, {"protocol_version": "2.2",
                                                    "message": {"type": "JOIN", "seat": seat}}):
            assert_valid(message_validator, frame)
            frames += 1

    for _ in range(400):
        if session.state["winner"] is not None:
            break
        seat = 0 if session.legal_for(0) else 1
        options = session.legal_for(seat)
        if not options:
            break
        chosen = bots[seat](session.state_message(seat)["message"]["state"], options, seat)
        for _target, frame in session.handle(seat, {"protocol_version": "2.2",
                                                    "message": {"type": "ACT",
                                                                "action": chosen}}):
            assert_valid(message_validator, frame)
            body = frame["message"]
            if body["type"] == "STATE":
                assert_valid(state_validator, body["state"])
            frames += 1

    assert frames > 50, "the game barely started; this test is not exercising much"


def test_a_refusal_validates_too(message_validator) -> None:
    """The error path is a wire message like any other, and it is the one nobody looks at until
    it is malformed in front of a player."""
    session = Session(31, ("ember", "tharo"))
    for _target, frame in session.handle(1, {"protocol_version": "2.2",
                                             "message": {"type": "ACT", "action": {}}}):
        assert_valid(message_validator, frame)
        assert frame["message"]["type"] == "ERROR"
