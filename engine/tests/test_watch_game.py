"""The turn-by-turn viewer.

Thin by design, and the tests are here to keep it thin. What is worth pinning is the split the
whole package rests on: `watch_game` renders and then chooses, and everything it renders comes
from `aedyn_climb.text` rather than from a string built here. The interactive loop replaces the
*choosing* half and nothing else.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))

from watch_game import digest, find_short_game, play  # noqa: E402

HARVESTERS = ("ember", "tharo")


def test_a_digest_line_carries_both_harvesters_and_the_aedyn() -> None:
    from aedyn_climb import game

    line = digest(game.new_game(31, HARVESTERS))
    assert "turn   1" in line
    assert "HP 6v5" in line, "both Harvesters, opening HP"
    assert "field 1v1" in line, "one Harvester each and nothing else yet"
    assert "aedyn 74" in line, "80 less the six revealed into the two Observations"


def test_playing_to_the_cap_stops_at_the_cap() -> None:
    final = play(31, HARVESTERS, 0, turn_cap=3, sink=None, echo_actions=False)
    assert final["turn"] == 4, "it stops once the turn counter passes the cap"
    assert final["winner"] is None


def test_a_snapshot_is_written_once_per_turn() -> None:
    sink = io.StringIO()
    play(31, HARVESTERS, 0, turn_cap=3, sink=sink, echo_actions=False)
    text = sink.getvalue()
    assert text.count("Turn 1 |") == 1 and text.count("Turn 2 |") == 1
    assert "FINAL" in text


def test_the_brief_mode_is_one_line_per_turn() -> None:
    sink = io.StringIO()
    play(31, HARVESTERS, 0, turn_cap=5, sink=sink, echo_actions=False, brief=True)
    lines = [line for line in sink.getvalue().splitlines() if line.startswith("turn ")]
    assert [line.split()[1] for line in lines] == ["1", "2", "3", "4", "5"]


def test_echoing_actions_uses_the_renderer_not_a_repr() -> None:
    """A dumped dict would be useless to read and would drift from what the client shows."""
    sink = io.StringIO()
    play(31, HARVESTERS, 0, turn_cap=2, sink=sink, echo_actions=True)
    assert "{'type':" not in sink.getvalue(), "actions are described, never dumped"
    assert "'action':" not in sink.getvalue()


def test_the_seed_search_reports_nothing_when_no_game_is_short_enough() -> None:
    assert find_short_game(HARVESTERS, 31, 1, max_turns=1, turn_cap=5) is None


def test_the_seed_search_finds_the_game_it_promises() -> None:
    found = find_short_game(HARVESTERS, 31, 1, max_turns=50, turn_cap=60)
    assert found is not None
    seed, turns = found
    assert seed == 31 and turns <= 50
    final = play(seed, HARVESTERS, 0, turn_cap=60, sink=None, echo_actions=False)
    assert final["winner"] is not None and final["turn"] == turns


def test_a_seed_from_a_run_replays_with_the_harvesters_it_used(tmp_path) -> None:
    """The point of `--from-run`: a run stores no board and no log, so a seed and two Harvesters
    have to be enough to put the game back on screen."""
    import json

    from watch_game import setup_from_run

    path = tmp_path / "run.jsonl"
    path.write_text("\n".join(json.dumps(row) for row in [
        {"setup": {"seed": 11, "harvesters": ["dan", "frost"], "starting_player": 1}},
        {"setup": {"seed": 12, "harvesters": ["ember", "tharo"], "starting_player": 0}},
    ]), encoding="utf-8")

    assert setup_from_run(path, 12) == (("ember", "tharo"), 0)
    assert setup_from_run(path, 11) == (("dan", "frost"), 1)


def test_a_seed_that_is_not_in_the_run_says_so(tmp_path) -> None:
    import json

    import pytest

    from watch_game import setup_from_run

    path = tmp_path / "run.jsonl"
    path.write_text(json.dumps(
        {"setup": {"seed": 11, "harvesters": ["dan", "frost"], "starting_player": 1}}),
        encoding="utf-8")
    with pytest.raises(SystemExit):
        setup_from_run(path, 999)
