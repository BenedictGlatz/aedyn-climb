"""What the client draws for a target a rule is withholding, checked against the engine that
withheld it.

The bug this exists to prevent is the one that was reported: an all-round attacker with a Taunt
card beside it may hit only that card, the other squares silently stop lighting, and the board is
indistinguishable from a broken one. `blocked` is the engine's answer and this is the check that
the client transcribes it rather than reconstructing it.

Two claims, one per side of hard rule 1:

* **The marked squares are the engine's.** A client working out what an attacker could otherwise
  reach would be doing geometry, and geometry is a rule. So the withheld tiles have to be exactly
  the ones `blocked` names -- and offered and withheld must never overlap, which holds by
  construction in `combat.py` and would stop holding silently if either list were rebuilt.
* **The sentence is a lookup.** The keyword travels as an id and resolves through `keyword.*.name`,
  because the server owns no prose (the rule `ERROR.reason` follows). A hardcoded "Taunt" in
  GDScript would read identically in English and be untranslatable, which is exactly the failure
  the i18n rule exists to prevent -- so the check asserts the NAME came out, in a position a raw
  id could not fake.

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

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIENT_DIR = REPO_ROOT / "client"
CHECK_SCRIPT = "res://tests/blocked_check.gd"

sys.path.insert(0, str(REPO_ROOT / "engine"))

import boards  # noqa: E402
from server.session import Session  # noqa: E402


def _taunted_position() -> dict[str, Any]:
    """The reported board: a Razorback Boar reaching all eight ways, a Taunt card east of it, and
    two enemies it could otherwise hit."""
    state = boards.scenario(
        p0=[("razorback_boar", (2, 3))],
        p1=[("chomper", (3, 3)), ("thunderhoove", (1, 2))],
        harvesters=("ember", "tharo"),
        harvester_tiles=((2, 5), (1, 4)), step="strike")
    session = Session(31, ("ember", "tharo"))
    session.state = state
    body = session.state_message(0)["message"]
    return {
        "state": body["state"],
        "legal": body["legal"],
        "blocked": body["blocked"],
        "actor": boards.find(state, "razorback_boar"),
        "source_names": ["Chomper"],
    }


def _run(tmp_path: Path, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        pytest.skip("godot not on PATH")

    case_file = tmp_path / "cases.json"
    case_file.write_text(json.dumps({"cases": cases}), encoding="utf-8")
    result = subprocess.run(
        [godot, "--headless", "--path", str(CLIENT_DIR), "--script", CHECK_SCRIPT,
         "--", str(case_file)],
        capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    for line in reversed(result.stdout.splitlines()):
        try:
            return json.loads(line)["answers"]
        except (json.JSONDecodeError, KeyError):
            continue
    pytest.fail(f"no JSON answer from the client:\n{result.stdout}\n{result.stderr}")


def test_the_client_marks_exactly_the_squares_the_engine_withheld(tmp_path: Path) -> None:
    case = _taunted_position()
    assert case["blocked"], "the position has to withhold something, or the check proves nothing"
    assert [entry for entry in case["legal"] if entry["action"]["type"] == "STRIKE"], (
        "and it has to offer something, or a client lighting nothing would pass")

    (answer,) = _run(tmp_path, [case])

    # (1,2) is Thunderhoove and (1,4) is Tharo -- both reachable, both taken by the Taunt.
    assert answer["withheld"] == ["1,2", "1,4"]
    # (3,3) is the Chomper: the one target Taunt leaves.
    assert answer["offered"] == ["3,3"]
    assert not set(answer["withheld"]) & set(answer["offered"]), (
        "a target is offered or withheld, never both")


def test_the_reason_names_the_keyword_and_the_card(tmp_path: Path) -> None:
    """`Taunt` is the locale's word for the id `TAUNT`, so its presence is the evidence that the
    lookup ran. A client printing the raw id would produce "TAUNT" here and fail."""
    (answer,) = _run(tmp_path, [_taunted_position()])

    assert len(answer["lines"]) == 2
    for line in answer["lines"]:
        assert "Taunt" in line, line
        assert "TAUNT" not in line, "the id leaked instead of resolving to a name"
        assert "Chomper" in line, "the card doing the taunting has to be named"
