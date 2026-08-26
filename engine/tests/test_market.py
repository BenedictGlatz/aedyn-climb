"""What the market row shows, checked against the engine that offered it.

One claim, and it is transcription rather than judgement (CLAUDE.md hard rule 1): **a card is lit
when there is a BUY for its slot in `legal`.** The client never works out what is affordable. It
cannot: buying out of the opponent's row costs the cross-buy surcharge on top of the printed
price, and Q33's faction discount would move the number again -- so a client comparing the
printed cost against the Root total would be wrong in both directions.
The number printed beside a slot is the CARD's, straight out of the bundle -- the price and the
judgement come from different places on purpose. That half is not checked from here: a `--script`
run has no autoloads and so no card bundle, and it is a lookup of one generated field that
`test_client_data.py` already guards.

The position is built with enough Root that some cards are buyable and others are not: a client
that lit everything, or nothing, would pass a test taken at an opening where the answer is the
same for every slot.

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
CHECK_SCRIPT = "res://tests/market_check.gd"

sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import game  # noqa: E402

#: Enough to afford something and not everything, which is the only interesting amount.
ROOT = 5


def _case() -> dict[str, Any]:
    state = game.new_game(31, ("ember", "tharo"))
    state["players"][0]["root"] = ROOT
    legal = [entry for entry in game.legal_actions(state) if entry["player"] == 0]
    return {"state": game.view(state, 0), "legal": legal, "full": state}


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


def test_the_market_lights_exactly_what_the_engine_offered(tmp_path: Path) -> None:
    case = _case()
    wanted = sorted(f"{entry['action']['row']}:{entry['action']['slot']}"
                    for entry in case["legal"] if entry["action"]["type"] == "BUY")
    assert wanted, "the position has to offer something, or the check proves nothing"
    assert len(wanted) < 6, "and it has to withhold something, or so does lighting everything"

    (answer,) = _run(tmp_path, [{"state": case["state"], "legal": case["legal"]}])
    assert answer["buyable"] == wanted


