"""What the client may look into, checked against the view that redacted it.

The Drained and Decay Zones are face up at a physical table and both players' are
(`rules_overview.md`), so a player counting what is coming back on their next reshuffle is doing
something the rules already allow. The client drew every pile as one face-down card and a number
until now, which is the gap this closes.

**The claim under test is a redaction one**, because a pile browser is the first thing in this
client that could show a card the seat may not see:

* a **public** pile opens, and opens to exactly the ids the engine sent;
* a **hidden** one does not open at all -- neither deck, nor the opponent's hand.

That holds structurally rather than carefully. `Targets.pile_contents` returns what the state
sent; a hidden pile arrives as `{hidden, count}` with no ids in it and the instances behind it
dropped from the map, so there is nothing to browse and no list of forbidden zone names anywhere
to get wrong.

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
CHECK_SCRIPT = "res://tests/piles_check.gd"

sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import game, zones  # noqa: E402

PUBLIC = ("drained", "decay", "observation_decay")


def _case() -> dict[str, Any]:
    """A seat-0 view with something in every public pile, so an empty answer cannot pass for a
    correct one."""
    state = game.new_game(31, ("ember", "tharo"))
    for player in (0, 1):
        # Out of the deck, not the hand: only the starting player has drawn one at this point,
        # and a fixture that quietly leaves the second seat's piles empty proves nothing about
        # the second seat.
        held = list(state["players"][player]["deck"])
        for iid in held[:2]:
            zones.drain(state, iid)
        zones.decay(state, held[2])
        zones.decay(state, state["players"][player]["observation"][0])
    return {"full": state, "view": game.view(state, 0)}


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


def test_a_public_pile_opens_to_exactly_what_the_engine_sent(tmp_path: Path) -> None:
    case = _case()
    (answer,) = _run(tmp_path, [{"state": case["view"]}])

    for seat in (0, 1):
        for zone in PUBLIC:
            wanted = case["view"]["players"][seat][zone]
            assert wanted, f"{zone}:{seat} has to hold something for this to prove anything"
            assert answer[f"{zone}:{seat}"] == wanted, f"{zone}:{seat}"


def test_neither_deck_nor_the_opponents_hand_can_be_opened(tmp_path: Path) -> None:
    """The half that is really about redaction. Both decks arrive as counts, and so does the
    other seat's hand -- and a pile with no contents on the wire is one the browser shows
    nothing for, which is what makes a leak impossible rather than merely unlikely."""
    case = _case()
    (answer,) = _run(tmp_path, [{"state": case["view"]}])

    for seat in (0, 1):
        assert answer[f"deck:{seat}"] == [], f"deck {seat} is a count, not a list"
    assert answer["hand:1"] == [], "the opponent's hand is a count too"
    # ...and the seat's OWN hand is a list, which is what says the check can tell them apart.
    assert answer["hand:0"] == case["view"]["players"][0]["hand"]
