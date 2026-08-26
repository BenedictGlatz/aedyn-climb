"""The bar's reading of the turn, checked against the engine that produced it.

The bar has to say which of the three Steps is open, and the protocol now says so outright:
a Step is ENTERED with `BEGIN_STEP` and `player.open_step` records which one. `client/ui/steps.gd`
reads that and `steps_used` together -- a Step is spent by being entered, so the two agree about
the open Step and only their difference tells OPEN from SPENT.

The cases below are real `Session` positions, driven forward with real actions, so a change to
what the engine offers shows up here as a mismatch rather than as a chip that quietly stops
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
    outgoing = session.handle(seat, {"protocol_version": "2.3",
                                     "message": {"type": "ACT", "action": chosen}})
    assert [seat for seat, _ in outgoing] == [0, 1], f"refused: {outgoing}"


@pytest.fixture(scope="module")
def cases() -> list[dict[str, Any]]:
    """Four positions, chosen so that every chip state appears at least once."""
    session = Session(seed=1)
    opening = _view(session, 0)
    waiting = _view(session, 1)

    _act(session, 0, type="BEGIN_STEP", step="movement")
    _act(session, 0, type="MOVE")
    mid_movement = _view(session, 0)

    _act(session, 0, type="BEGIN_STEP", step="strike")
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

    # Nothing entered yet: all three free to enter, and the turn has not left Preparation.
    assert opening["phase"] == "PREPARATION"
    assert opening["yours"] and opening["acting"]
    assert opening["steps"] == dict.fromkeys(STEPS, "offered")
    assert sorted(opening["begin_step"]) == sorted(STEPS)
    assert opening["end_turn"]

    # The seat that may not act is sent an empty list, and that emptiness is the whole signal.
    assert not waiting["yours"] and not waiting["acting"]
    assert waiting["steps"] == dict.fromkeys(STEPS, "locked")
    assert waiting["begin_step"] == [] and not waiting["end_turn"]

    # The player entered Movement and moved a card. The Step is open, and the chip for it is not
    # pressable -- there is nothing to send for the Step you are already in.
    assert mid_movement["phase"] == "ACTION", "entering a Step ends Preparation"
    assert mid_movement["steps"] == {"movement": "open", "summon": "offered",
                                     "strike": "offered"}
    assert sorted(mid_movement["begin_step"]) == ["strike", "summon"]

    # Entering the Strike Step left Movement behind: struck through, and never offered again.
    assert after_movement["steps"] == {"movement": "spent", "summon": "offered",
                                       "strike": "open"}
    assert after_movement["begin_step"] == ["summon"]


def test_only_an_offered_step_is_pressable(tmp_path: Path, cases: list[dict[str, Any]]) -> None:
    """A chip is pressable exactly when the engine put a `BEGIN_STEP` for it in `legal`, so this
    is really a check that the two halves cannot drift: a spent Step is never offered again, and
    the Step already open is not offered either -- pressing it would send nothing."""
    for answer in _run(tmp_path, cases):
        for step, state in answer["steps"].items():
            pressable = step in answer["begin_step"]
            assert pressable == (state == "offered"), f"{step} is {state}"
