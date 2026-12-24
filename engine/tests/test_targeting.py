"""Step 9's transcription, checked against the engine that produced it.

The client lights a tile because an action naming it is in `legal`, and for no other reason
(CLAUDE.md hard rule 1). That makes `client/board/targets.gd` the one part of targeting that is
pure data rather than a picture -- so it is the one part a test can hold, and everything it gets
wrong is a tile lit that the engine never offered.

The fixture is not hand-written. It is a real opening position out of `Session`, with the real
`legal` list, so the expected answer below is derived from the same source the client reads. A new
action type that names a tile therefore shows up here as a mismatch instead of as a square that
never lights.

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
CHECK_SCRIPT = "res://tests/targets_check.gd"
PICK_SCRIPT = "res://tests/pick_check.gd"

sys.path.insert(0, str(REPO_ROOT))

from engine.server.session import Session  # noqa: E402

#: What the client's SHAPES table says an action offers. Restated here on purpose: this file is
#: the second opinion, and a test that imported the client's own table would agree with it by
#: construction.
ACTOR_FIELD = {
    "MOVE": "iid",
    "SUMMON": "iid",
    "STRIKE": "attacker",
    "EAT_FRUIT": "fruit",
    "ACTIVATE": "iid",
}


@pytest.fixture(scope="module")
def opening() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """A real first turn: seat 0's view and the actions the engine offered it."""
    session = Session(seed=1)
    message = session.state_message(0)["message"]
    return message["state"], message["legal"]


def _expected(state: dict[str, Any], legal: list[dict[str, Any]], iid: str) -> set[tuple[int, int]]:
    """Where the engine's own actions for `iid` point, worked out from the wire format."""
    tiles: set[tuple[int, int]] = set()
    for entry in legal:
        action = entry["action"]
        field = ACTOR_FIELD.get(action["type"])
        if field is None or action[field] != iid:
            continue
        if "tile" in action:
            tiles.add((action["tile"]["x"], action["tile"]["y"]))
        elif "path" in action:
            tiles.add((action["path"][-1]["x"], action["path"][-1]["y"]))
        elif action["type"] == "STRIKE":
            tiles.add(_where(state, action["target"]))
        elif action["type"] == "EAT_FRUIT":
            tiles.add(_where(state, action["consumer"]))
    return {tile for tile in tiles if tile is not None}


def _where(state: dict[str, Any], iid: str) -> tuple[int, int] | None:
    tile = state["instances"].get(iid, {}).get("tile")
    return (tile["x"], tile["y"]) if tile else None


def _run(tmp_path: Path, state: dict[str, Any], legal: list[dict[str, Any]],
         selections: list[str]) -> dict[str, Any]:
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        pytest.skip("godot not on PATH")

    case = tmp_path / "case.json"
    case.write_text(
        json.dumps({"state": state, "legal": legal, "selections": selections}),
        encoding="utf-8",
    )
    result = subprocess.run(
        [godot, "--headless", "--path", str(CLIENT_DIR), "--script", CHECK_SCRIPT,
         "--", str(case)],
        capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    # Godot prints its banner first; the answer is the last line that parses as JSON.
    for line in reversed(result.stdout.splitlines()):
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            continue
    pytest.fail(f"no JSON answer from the client:\n{result.stdout}\n{result.stderr}")


def test_the_client_lights_exactly_what_the_engine_offered(
    tmp_path: Path, opening: tuple[dict[str, Any], list[dict[str, Any]]]
) -> None:
    """Both directions at once: nothing offered goes unlit, and nothing unoffered lights."""
    state, legal = opening
    selections = sorted({entry["action"][field]
                         for entry in legal
                         for field in [ACTOR_FIELD.get(entry["action"]["type"])]
                         if field is not None})
    assert selections, "the opening position offers nobody anything -- the fixture is wrong"

    answer = _run(tmp_path, state, legal, selections)
    assert set(answer["actors"]) == set(selections)
    lit = 0
    for iid in selections:
        got = {(tile["x"], tile["y"]) for tile in answer[iid]}
        assert got == _expected(state, legal, iid), f"tiles lit for {iid}"
        lit += len(got)
    # Two empty sets are equal, so without this the test would pass a client that lights nothing
    # -- which is the exact failure the next test is about.
    assert lit > 0, "the opening position lit no tiles at all"


def test_an_empty_legal_list_lights_nothing(
    tmp_path: Path, opening: tuple[dict[str, Any], list[dict[str, Any]]]
) -> None:
    """The seat that may not act is sent an empty list, and that emptiness is the whole signal --
    a client that lit anything here would be telling a player it is their turn."""
    state, _ = opening
    answer = _run(tmp_path, state, [], ["p0_harvester"])
    assert answer["actors"] == []
    assert answer["p0_harvester"] == []


def test_a_tile_reached_two_ways_hands_the_client_two_actions(tmp_path: Path) -> None:
    """Releasing on a tile sends the action that lands there -- and the client is only entitled to
    send without asking when there is exactly one.

    Since `movement.offered_paths` the engine offers one MOVE per distinguishable move, so that is
    almost always true. What survives the pruning is walking to a tile versus JUMPING there off a
    friendly card, which differ by Moved by Effect and are a real decision. This builds that
    position and checks the client sees two candidates on the one square and one everywhere else
    -- which is what makes it open the chooser there and only there.
    """
    import boards
    from aedyn_climb import game, state as st

    state = boards.scenario(p0=[("supersonic_beetle", (2, 2))],
                            harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((2, 1), (4, 5)), step="movement")
    nobb = st.harvester(state, 0)
    # Movement enough to walk round the Beetle as well as hop over it; Nobb prints one point,
    # which reaches the springboard and nothing past it.
    st.instance(state, nobb)["modifiers"] = [
        {"source": nobb, "duration": "PERMANENT",
         "stats": {"attack": 0, "hp": 0, "movement": 3}}
    ]
    legal = [entry for entry in game.legal_actions(state) if entry["player"] == 0]

    answer = _run(tmp_path, game.view(state, 0), legal, [nobb])
    counts = {(tile["x"], tile["y"]): tile["n"] for tile in answer[nobb]}
    assert counts.pop((2, 3)) == 2, "walking and jumping to one tile are two offers"
    assert counts and set(counts.values()) == {1}, (
        f"every other tile is one action and needs no question: {counts}"
    )


def test_every_tile_picks_back_as_itself() -> None:
    """The other half of targeting: a click on a square has to find the card standing on it.

    `--select` renders what a selection lights, and nothing renders what a click resolves to -- so
    this is the one part of step 9 a screenshot cannot check. `Board.tile_under` casts a ray at the
    plane the cards lie in and `BoardSpace.world_of` is what put them there; the only thing that
    must hold is that the two are inverses. Both seats, because the camera moves and the grid does
    not, and a seat that picked a mirrored tile would mean the grid had grown the second coordinate
    system this client is 3D to avoid.
    """
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        pytest.skip("godot not on PATH")

    result = subprocess.run(
        [godot, "--headless", "--path", str(CLIENT_DIR), "--script", PICK_SCRIPT],
        capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    assert "mismatches: 0" in result.stdout, result.stdout
