"""Phase 2 contract tests: the action envelope, the version, and the generated GDScript.

CLAUDE.md hard rule 5 asks that a protocol change break a Python test and a GDScript type check
in the same commit. The last two tests here are that second half: `client/protocol/protocol.gd`
is generated from the contract, and a schema edited without regenerating it fails right here.

Nothing in this file has an opinion about whether an action is LEGAL. An envelope is well-formed
or it is not; legality is `legal_actions`' job and lands in Phase 3 (hard rule 1).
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
PROTOCOL_DIR = REPO_ROOT / "shared" / "protocol"
ACTION_PATH = PROTOCOL_DIR / "action.json"
STATE_PATH = PROTOCOL_DIR / "state.json"
EXAMPLES_PATH = PROTOCOL_DIR / "examples" / "actions.json"
GENERATOR_PATH = REPO_ROOT / "engine" / "tools" / "gen_protocol_gd.py"
GD_PATH = REPO_ROOT / "client" / "protocol" / "protocol.gd"


@pytest.fixture(scope="module")
def schema() -> dict[str, Any]:
    return json.loads(ACTION_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def validator(schema: dict[str, Any]) -> Draft202012Validator:
    return Draft202012Validator(schema)


@pytest.fixture(scope="module")
def envelopes() -> list[dict[str, Any]]:
    return json.loads(EXAMPLES_PATH.read_text(encoding="utf-8"))["envelopes"]


def action_types(schema: dict[str, Any]) -> set[str]:
    """Every `type` const in the union, read out of the schema rather than restated."""
    return {
        schema["$defs"][ref["$ref"].rsplit("/", 1)[-1]]["properties"]["type"]["const"]
        for ref in schema["$defs"]["action"]["oneOf"]
    }


# --- the envelope -------------------------------------------------------------------------


def test_schema_is_a_valid_json_schema(schema: dict[str, Any]) -> None:
    Draft202012Validator.check_schema(schema)


def test_every_example_envelope_validates(
    validator: Draft202012Validator, envelopes: list[dict[str, Any]]
) -> None:
    failures = {
        i: [f"{list(e.absolute_path)}: {e.message}" for e in validator.iter_errors(env)]
        for i, env in enumerate(envelopes)
    }
    failures = {i: errs for i, errs in failures.items() if errs}
    assert not failures, f"envelopes failing the schema: {json.dumps(failures, indent=2)}"


def test_every_action_type_has_a_worked_example(
    schema: dict[str, Any], envelopes: list[dict[str, Any]]
) -> None:
    """An action type nobody has ever written down is one nobody has checked the shape of."""
    missing = action_types(schema) - {env["action"]["type"] for env in envelopes}
    assert not missing, f"action types with no example: {sorted(missing)}"


def test_the_schema_actually_rejects_things(validator: Draft202012Validator) -> None:
    """The union is closed on purpose: a client cannot invent a move, and a well-formed action
    of one type cannot smuggle in a field belonging to another."""
    assert not validator.is_valid(
        {"protocol_version": "2.0", "player": 0, "action": {"type": "TELEPORT", "iid": "a"}}
    ), "an action type outside the union must fail"

    assert not validator.is_valid(
        {"protocol_version": "2.0", "player": 0,
         "action": {"type": "SUMMON", "iid": "a", "tile": {"x": 0, "y": 0}, "path": []}}
    ), "a SUMMON has no path"

    assert not validator.is_valid(
        {"protocol_version": "1.0", "player": 0, "action": {"type": "PASS"}}
    ), "a version mismatch must fail loudly"

    assert not validator.is_valid(
        {"protocol_version": "2.0", "player": 2, "action": {"type": "PASS"}}
    ), "there are two players"

    assert not validator.is_valid(
        {"protocol_version": "2.0", "player": 0, "action": {"type": "BUY", "row": 0, "slot": 3}}
    ), "an Observation has three slots"


def test_an_action_carries_no_free_text(schema: dict[str, Any]) -> None:
    """The envelope is a closed vocabulary of ids, coordinates and integers. A free-text field
    would be something the engine has to parse, and parsing is where a contract stops being one."""
    def walk(node: Any) -> list[str]:
        found = []
        if isinstance(node, dict):
            if node.get("type") == "string" and "pattern" not in node and "const" not in node \
                    and "enum" not in node:
                found.append(json.dumps(node))
            for value in node.values():
                found += walk(value)
        elif isinstance(node, list):
            for value in node:
                found += walk(value)
        return found

    unconstrained = walk(schema["$defs"])
    assert not unconstrained, f"unconstrained strings in the action envelope: {unconstrained}"


# --- the version ---------------------------------------------------------------------------


def test_the_version_agrees_across_the_contract() -> None:
    """Three copies on purpose -- two schemas and the generated GDScript -- so each document can
    be read on its own. This is the check that keeps the copies honest."""
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    action = json.loads(ACTION_PATH.read_text(encoding="utf-8"))
    gd = GD_PATH.read_text(encoding="utf-8")

    version = state["properties"]["protocol_version"]["const"]
    assert action["properties"]["protocol_version"]["const"] == version
    assert f'const PROTOCOL_VERSION := "{version}"' in gd


# --- the GDScript half ----------------------------------------------------------------------


def test_the_generated_gdscript_is_up_to_date(tmp_path: Path) -> None:
    """Hard rule 5, mechanised. Editing a vocabulary or the version without regenerating leaves
    the client's constants disagreeing with the engine's, which is precisely the drift the file
    is generated to prevent -- so it fails here rather than at runtime in a scene."""
    before = GD_PATH.read_text(encoding="utf-8")
    backup = tmp_path / "protocol.gd"
    backup.write_text(before, encoding="utf-8", newline="\n")

    result = subprocess.run([sys.executable, str(GENERATOR_PATH)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr

    after = GD_PATH.read_text(encoding="utf-8")
    if after != before:
        GD_PATH.write_text(before, encoding="utf-8", newline="\n")
    assert after == before, (
        "client/protocol/protocol.gd is out of date -- run python engine/tools/gen_protocol_gd.py"
    )


def test_godot_parses_the_generated_script() -> None:
    """The literal GDScript type check. Skipped where Godot is not installed, which is most CI --
    the test above is what enforces the contract there. This one catches the other half: a
    generator that emits something Godot will not load at all."""
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        pytest.skip("godot not on PATH")

    result = subprocess.run(
        [godot, "--headless", "--path", str(REPO_ROOT / "client"), "--check-only",
         "--script", "res://protocol/protocol.gd"],
        capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, f"godot rejected the generated script:\n{result.stdout}\n{result.stderr}"
