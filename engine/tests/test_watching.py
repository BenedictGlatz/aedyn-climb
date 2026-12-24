"""What a WATCHER sees, checked against the recording the engine writes.

A replay frame is a god document (`view.spectate`), and both of the client's readings of "whose
number is this" used to return nothing at all when handed one -- so a recorded game drew six
face-up Observation cards with a blank where every price belonged, and an empty corner where the
Root meter lives. Two claims are under test here, and both are transcription rather than judgement
(CLAUDE.md hard rule 1):

  1. **A spectator's prices come from `active_prices`** (protocol 2.10) and a player's from
     `prices`, and they agree: what a watcher reads is exactly what the player to move would be
     quoted. The client picks a field; the engine did the arithmetic, including Q33's cross-buy
     exemption, which is why the client cannot be asked to work it out.
  2. **A spectator's Root is the active player's**, and it follows the turn. Tinted with that
     seat's colour, because the meter changes hands in a recording and an untinted number would
     silently swap owner.

The positions are built so the two seats hold DIFFERENT Root and face different prices. A
recording that showed the wrong seat throughout would pass a test taken where both answers agree.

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
CHECK_SCRIPT = "res://tests/watching_check.gd"

sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import game  # noqa: E402

#: Different per seat on purpose: a meter reading the wrong player is only visible when the two
#: numbers differ.
ROOT = {0: 5, 1: 2}


def _position(active: int) -> dict[str, Any]:
    state = game.new_game(31, ("ember", "tharo"))
    state["active_player"] = active
    for seat, amount in ROOT.items():
        state["players"][seat]["root"] = amount
    return state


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


def test_a_watcher_reads_the_acting_seat_s_prices_and_root(tmp_path: Path) -> None:
    """Both spectator readings, on the same two positions, with the turn in different hands.

    The prices are asserted against the acting player's OWN view rather than against six numbers
    written down here: the claim is "a watcher sees what the player to move sees", and a literal
    would still pass on the day the two drifted apart.
    """
    positions = [_position(0), _position(1)]
    answers = _run(tmp_path, [{"state": game.spectate(state)} for state in positions])

    for state, answer in zip(positions, answers, strict=True):
        active = state["active_player"]
        assert answer["prices"] == game.view(state, active)["prices"], \
            f"a watcher was quoted prices seat {active} would not be"
        assert answer["root_known"], "the Root meter stayed blank on a recording"
        assert answer["root"] == ROOT[active], \
            f"the meter showed {answer['root']}, which is seat {1 - active}'s Root"
        assert answer["root_seat"] == active, "the amount was not tinted with the acting seat"


def test_a_player_s_own_view_is_still_read_as_before(tmp_path: Path) -> None:
    """The fallback is a fallback. A seated player carries `prices`, so `active_prices` is never
    consulted -- and their Root is their own even on the opponent's turn, drawn in the usual amber
    rather than in a seat colour, because at the table it never changes hands."""
    # The turn belongs to seat 1; the document belongs to seat 0. A view that quietly followed the
    # ACTIVE player would show the watcher's answer to a player, which is the mirror mistake.
    state = _position(1)
    answers = _run(tmp_path, [{"state": game.view(state, 0)}])

    assert answers[0]["prices"] == game.view(state, 0)["prices"]
    assert answers[0]["root"] == ROOT[0], "a seated player was shown the other seat's Root"
    assert answers[0]["root_seat"] == -1, "a player's own Root should stay amber"
