"""A recorded replay is the game it says it is.

The viewer draws whatever `make_replay.py` wrote, and it evaluates no rule to do it -- so if the
frames are wrong, nothing downstream can notice. That makes the recorder the whole of the claim,
and there are three parts to it:

* **frame N is the position after N actions.** Checked against `game.replay(seed, log[:n])`, which
  is hard rule 3's own primitive rather than a second walk of the log written here to agree with
  the first;
* **a recording hides nothing, and `--hidden` still hides the right things.** A replay is watched
  rather than played, so both hands are on the wire and a game no longer has to be recorded twice
  to be followed from both sides. The seat-redacted recording remains, because it answers the
  narrower question -- what the agent did WITH WHAT IT COULD SEE -- and a leak there would make it
  look like it played on information it never had;
* **`legal` is empty in every frame**, because that is what makes the board unclickable while
  watching, without a mode having been invented to say so.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))

from aedyn_climb import game  # noqa: E402
from aedyn_climb.bots import GreedyBot  # noqa: E402
from aedyn_climb.bots.match import MatchSetup, play_match  # noqa: E402

from make_replay import frames  # noqa: E402

SEED = 7
SETUP = MatchSetup(SEED, ("ember", "tharo"))


def _recorded(seat: int | None = None):
    """`seat=None` is a full recording -- the default, and what `make_replay.py` writes."""
    record = play_match(SETUP, (GreedyBot(SEED * 2), GreedyBot(SEED * 2 + 1)), keep_log=True)
    log = record.log or []
    return log, frames(SETUP, log, seat)


def test_there_is_one_frame_per_action_plus_the_opening() -> None:
    log, built = _recorded()
    assert len(built) == len(log) + 1
    assert built[0]["action"] is None, "the opening position was produced by no action"
    assert built[0]["caption"] == ""


def test_each_frame_is_the_position_after_that_many_actions() -> None:
    """The claim the whole viewer rests on, checked against the engine's own `replay`."""
    log, built = _recorded()
    # Every frame would be slow on a long game and proves nothing extra; the ends and a spread
    # through the middle are where an off-by-one lives.
    for index in {0, 1, 2, len(log) // 3, len(log) // 2, len(log) - 1, len(log)} - {-1}:
        expected = game.spectate(game.replay(SEED, log[:index], SETUP.harvesters))
        assert built[index]["state"] == expected, f"frame {index} is not the position after {index}"


def test_a_recording_shows_both_hands_and_offers_nothing() -> None:
    """The whole game, because a spectator is making no decisions with what they can see -- which
    is what stops a replay having to be recorded once per seat and watched twice."""
    log, built = _recorded()
    assert built[-1]["state"]["perspective"] == "god"
    assert all(frame["legal"] == [] for frame in built), "a replay must offer no action"
    assert all(frame["blocked"] == [] for frame in built)
    # Both hands are lists of instance ids rather than a `{hidden, count}`, at a point in the game
    # where both players are holding something.
    middle = built[len(log) // 2]["state"]
    for seat in (0, 1):
        hand = middle["players"][seat]["hand"]
        assert isinstance(hand, list), f"seat {seat}'s hand is hidden in a full recording: {hand!r}"
    # A price is a fact about a buyer and a spectator is not one. `state.json` forbids the field
    # here, so a recording that carried it would be a document the client is never served.
    assert "prices" not in middle
    # `active_prices` is the field a watcher reads instead (2.10), and it prices the seat that is
    # about to act rather than a seat chosen once at the top of the file -- so it has to MOVE.
    # Six slots, two rows of three, on every frame.
    assert all(len(frame["state"]["active_prices"]) == 2 for frame in built)
    assert all(len(row) == 3 for row in middle["active_prices"])
    seats = {frame["state"]["active_player"] for frame in built}
    assert seats == {0, 1}, "a recording that never changes hands cannot test that prices follow it"


def test_hidden_still_records_one_seat_s_view() -> None:
    """The narrower recording is still available and still redacts, since the question it answers
    -- what could this seat SEE -- is destroyed by a leak."""
    log, built = _recorded(seat=1)
    assert built[-1]["state"]["perspective"] == 1
    hand = built[len(log) // 2]["state"]["players"][0]["hand"]
    assert isinstance(hand, dict) and "hidden" in hand, f"seat 0's hand leaked: {hand!r}"


def test_every_action_frame_carries_a_caption() -> None:
    """Rendered by the engine's own `text.actions.describe`, so a caption that stops arriving means
    the recorder stopped describing rather than that the sentence changed."""
    _, built = _recorded()
    assert all(frame["caption"] for frame in built[1:])
    assert any("summon" in frame["caption"] for frame in built), built[1]["caption"]


# --- how a recording is filed --------------------------------------------------------------

def test_a_recording_is_named_after_the_matchup() -> None:
    """**Not a nicety: the old name lost files.** `seed_7_seat_0.json` said nothing about who was
    playing, and two different Harvester pairs recorded from the same seed wrote to the same path,
    so the second silently destroyed the first."""
    from make_replay import replay_name

    assert replay_name(SETUP, 0) == "ember_vs_tharo_seed7_seat0.json"
    other = MatchSetup(SEED, ("bronn", "dalora"))
    assert replay_name(other, 0) != replay_name(SETUP, 0), "same seed, different matchup, one file"
    assert replay_name(SETUP, 1) != replay_name(SETUP, 0), "the two views are two files"
    # A full recording is not seat 0's view, and a name saying so would let the two overwrite
    # each other -- the very thing this naming scheme was introduced to stop.
    assert replay_name(SETUP, None) == "ember_vs_tharo_seed7_full.json"


def test_a_recording_from_a_sweep_says_which_game_of_it_that_was(tmp_path: Path) -> None:
    """The index is what makes a shelf answerable -- `#2 of 3` in a named run -- and it is read off
    the sweep rather than guessed, so a game that is not in the file is an error rather than a
    plausible-looking number."""
    import json

    from make_replay import setup_from_run

    run = tmp_path / "sweep.jsonl"
    run.write_text("\n".join(json.dumps({"setup": {"seed": seed, "harvesters": ["ember", "tharo"]}})
                             for seed in (11, 7, 42)) + "\n", encoding="utf-8")

    setup, source = setup_from_run(run, 7)
    assert setup.seed == 7
    assert source == {"run": "sweep.jsonl", "index": 2, "total": 3}


def test_a_seed_that_is_not_in_the_sweep_is_an_error(tmp_path: Path) -> None:
    import json

    import pytest

    from make_replay import setup_from_run

    run = tmp_path / "sweep.jsonl"
    run.write_text(json.dumps({"setup": {"seed": 1, "harvesters": ["ember", "tharo"]}}) + "\n",
                   encoding="utf-8")
    with pytest.raises(SystemExit):
        setup_from_run(run, 999)


def test_the_header_carries_a_policy_per_seat(tmp_path: Path) -> None:
    """One policy plays both seats today, so the two agree -- but the moment Phase 6 puts a trained
    agent against a frozen checkpoint they will not, and a recording made before that would be
    unable to say which side was which."""
    import json

    from make_replay import main

    out = tmp_path / "one.json"
    assert main(["--seed", "3", "--harvesters", "ember", "tharo", "--bot", "random",
                 "--turn-cap", "4", "-o", str(out)]) == 0
    document = json.loads(out.read_text(encoding="utf-8"))
    assert document["policies"] == ["random", "random"]
    # Null rather than a seat: this recording hides nothing, and the viewer says so on opening.
    assert document["seat"] is None
    # Absent rather than a made-up `#1 of 1`: this game is not the nth of any run.
    assert document["source"] is None
