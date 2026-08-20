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
