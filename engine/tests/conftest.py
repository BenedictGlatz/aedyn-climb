"""Test setup: put the engine on the path, and share one JSON-Schema validator.

The engine is a source tree rather than an installed package during development, so the path
insertion here is what lets `import aedyn_climb` work from a bare `pytest` at the repo root.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))
# `engine/tools/` too, because several tests drive a tool directly rather than re-implementing
# what it prints. It used to work only because `test_replay_tool.py` inserted this at import time,
# so running one of the other files ALONE failed -- a test that passes only in company is not a
# test you can debug with.
sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))


@pytest.fixture(scope="session")
def state_validator() -> Draft202012Validator:
    """The protocol contract, as a callable check.

    Every engine test that produces a state runs it through this: hard rule 5 says the schema is
    the contract, and an engine that quietly emits something the schema rejects would be a Phase 5
    bug found by a Godot client rather than a Phase 3 bug found here.
    """
    schema = json.loads(
        (REPO_ROOT / "shared" / "protocol" / "state.json").read_text(encoding="utf-8")
    )
    return Draft202012Validator(schema)


@pytest.fixture(scope="session")
def action_validator() -> Draft202012Validator:
    schema = json.loads(
        (REPO_ROOT / "shared" / "protocol" / "action.json").read_text(encoding="utf-8")
    )
    return Draft202012Validator(schema)


def assert_valid(validator: Draft202012Validator, document: dict[str, Any]) -> None:
    errors = [f"{list(e.absolute_path)}: {e.message}" for e in validator.iter_errors(document)]
    assert not errors, json.dumps(errors, indent=2)


#: The one random game the tests share, named here so `test_bots.py` and the `random_match`
#: fixture cannot disagree about which game they mean -- they used to hold a copy of the seed
#: each, and a test that replays the fixture only proves something while the two match.
#:
#: The seed is chosen for one property: this game **finishes**, so there is a winner to render
#: and a log that replays to one. Random play rarely gets there, so a seed that does is a fixture
#: rather than a coincidence -- and it was re-picked when Q33 variant 1 changed what the bots
#: could afford, and again when Q78 shrank the first hand. Both moved every random game.
MATCH_SEED = 5
MATCH_HARVESTERS = ("nobb_apprentice", "bronn")


@pytest.fixture(scope="session")
def random_match():
    """One whole random game, played once for the whole session.

    A full random match is a couple of thousand actions and several seconds, and half a dozen
    tests want to look at the same finished game rather than at a different one each. Session
    scope is safe here for the reason hard rule 4 exists: the record is plain data, and nothing
    reading it mutates it.
    """
    from aedyn_climb.bots import MatchSetup, RandomBot, play_match

    return play_match(MatchSetup(seed=MATCH_SEED, harvesters=MATCH_HARVESTERS),
                      (RandomBot(1), RandomBot(2)), keep_log=True)
