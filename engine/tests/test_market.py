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


def _case(*, refresh_used: bool = False) -> dict[str, Any]:
    state = game.new_game(31, ("ember", "tharo"))
    state["players"][0]["root"] = ROOT
    state["players"][0]["refresh_used"] = refresh_used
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


def test_the_refresh_valve_offers_a_chip_per_slot_until_it_is_spent(tmp_path: Path) -> None:
    """The valve is once per turn and costs Root, and both are the engine's to decide.

    A client that drew a chip on every market card would look right for the first refresh of a
    turn and offer an illegal action for the rest of it -- which is why the spent case is run
    beside the fresh one rather than trusted to follow from it.
    """
    fresh = _case()
    spent = _case(refresh_used=True)

    wanted = sorted(entry["action"]["slot"]
                    for entry in fresh["legal"] if entry["action"]["type"] == "REFRESH")
    assert wanted, "the position has to offer the valve, or the check proves nothing"
    assert not [entry for entry in spent["legal"] if entry["action"]["type"] == "REFRESH"], (
        "a spent valve has to offer nothing, or the second half of the check proves nothing")

    offered, withheld = _run(tmp_path, [
        {"state": fresh["state"], "legal": fresh["legal"]},
        {"state": spent["state"], "legal": spent["legal"]},
    ])
    assert offered["refreshable"] == wanted
    assert withheld["refreshable"] == []
    # And the valve is not the market: spending it must not take the buyable slots with it.
    assert withheld["buyable"] == offered["buyable"]


