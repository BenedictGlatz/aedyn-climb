"""Step 9a's reading of the turn, checked against the engine that produced it.

The bar has to say which of the three Steps is under way, and **the protocol never says so.**
`legal.open_step()` reads it off the board -- a card that has moved says the Movement Step is
under way -- and re-deriving that in GDScript would be a rule in the client (hard rule 1). So the
client reads it out of the SHAPE of `legal` instead: the engine offers an `END_STEP` for every
Step a player may take, which is every unspent one when none is open and *only the open one* when
one is.

That inference is the whole of `client/ui/steps.gd`, and it is the part of the bar a test can
hold. The cases below are real `Session` positions, driven forward with real actions, so a change
to what the engine offers shows up here as a mismatch rather than as a chip that quietly stops
lighting.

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
CHECK_SCRIPT = "res://tests/steps_check.gd"

sys.path.insert(0, str(REPO_ROOT))

from engine.server.session import Session  # noqa: E402

STEPS = ("movement", "summon", "strike")


def _view(session: Session, seat: int) -> dict[str, Any]:
    message = session.state_message(seat)["message"]
    return {"state": message["state"], "legal": message["legal"]}


def _act(session: Session, seat: int, **body: Any) -> None:
    """Take the first legal action matching `body`, through the server rather than around it."""
    chosen = next(entry for entry in session.legal_for(seat)
                  if all(entry["action"].get(key) == value for key, value in body.items()))
    outgoing = session.handle(seat, {"protocol_version": "2.2",
                                     "message": {"type": "ACT", "action": chosen}})
    assert [seat for seat, _ in outgoing] == [0, 1], f"refused: {outgoing}"


@pytest.fixture(scope="module")
def cases() -> list[dict[str, Any]]:
    """Four positions, chosen so that every chip state appears at least once."""
    session = Session(seed=1)
    opening = _view(session, 0)
    waiting = _view(session, 1)

    _act(session, 0, type="MOVE")
    mid_movement = _view(session, 0)

    _act(session, 0, type="END_STEP", step="movement")
    after_movement = _view(session, 0)

    return [opening, waiting, mid_movement, after_movement]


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
    # Godot prints its banner first; the answer is the last line that parses as JSON.
    for line in reversed(result.stdout.splitlines()):
        try:
            return json.loads(line)["answers"]
        except (json.JSONDecodeError, KeyError):
            continue
    pytest.fail(f"no JSON answer from the client:\n{result.stdout}\n{result.stderr}")


def test_the_bar_reads_the_turn_the_way_the_engine_left_it(
    tmp_path: Path, cases: list[dict[str, Any]]
) -> None:
    opening, waiting, mid_movement, after_movement = _run(tmp_path, cases)

    # Nothing taken yet: all three free to begin, and the turn has not left Preparation.
    assert opening["phase"] == "PREPARATION"
    assert opening["yours"] and opening["acting"]
    assert opening["steps"] == dict.fromkeys(STEPS, "offered")
    assert sorted(opening["end_step"]) == sorted(STEPS)
    assert opening["end_turn"]

    # The seat that may not act is sent an empty list, and that emptiness is the whole signal.
    assert not waiting["yours"] and not waiting["acting"]
    assert waiting["steps"] == dict.fromkeys(STEPS, "locked")
    assert waiting["end_step"] == [] and not waiting["end_turn"]

    # One card has moved. The engine now offers END_STEP for movement ALONE, and that exclusion
    # is the only thing that says the Step is open -- which is exactly what the client reads.
    assert mid_movement["phase"] == "ACTION", "taking a Step ends Preparation"
    assert mid_movement["steps"] == {"movement": "open", "summon": "locked", "strike": "locked"}
    assert mid_movement["end_step"] == ["movement"]

    # Ended: struck through, and the other two are free again.
    assert after_movement["steps"] == {"movement": "spent", "summon": "offered",
                                       "strike": "offered"}
    assert sorted(after_movement["end_step"]) == ["strike", "summon"]


def test_a_spent_step_is_never_pressable(tmp_path: Path, cases: list[dict[str, Any]]) -> None:
    """The chip is pressable exactly when the engine put an `END_STEP` for it in `legal`, so this
    is really a check that the two halves cannot drift: a Step cannot be both spent and offered,
    and a locked one cannot be pressed into ending something that is not open."""
    for answer in _run(tmp_path, cases):
        for step, state in answer["steps"].items():
            pressable = step in answer["end_step"]
            assert pressable == (state in ("open", "offered")), f"{step} is {state}"
