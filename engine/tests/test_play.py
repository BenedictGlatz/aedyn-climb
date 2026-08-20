"""The interactive loop, driven by a scripted person.

An input loop is usually written off as untestable, and it is not -- the reading and the writing
are injected, so a test can play the game. What is worth pinning is that it stays **thin**: it
offers only actions the engine called legal, it draws only the asking player's view, and a person
who types nonsense is asked again rather than having something chosen for them.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))

from play import Quit, by_type, choose, read_stdin, run  # noqa: E402

from aedyn_climb import game  # noqa: E402

HARVESTERS = ("ember", "tharo")


def scripted(*answers: str):
    """A person who types these lines, in this order, and then stops."""
    lines = iter(answers)
    return lambda: next(lines, "q")


def test_actions_are_grouped_by_kind() -> None:
    state = game.new_game(31, HARVESTERS)
    actions = game.legal_actions(state)
    grouped = by_type(actions)
    assert sum(len(bucket) for bucket in grouped.values()) == len(actions)
    assert set(grouped) == {envelope["action"]["type"] for envelope in actions}


def test_choosing_a_kind_then_an_action_returns_that_action() -> None:
    state = game.new_game(31, HARVESTERS)
    actions = game.legal_actions(state)
    kinds = sorted(by_type(actions))
    wanted = by_type(actions)[kinds[0]]
    picked = choose(state, actions, scripted("1", "1"), io.StringIO())
    assert picked == wanted[0], "the first action of the first kind"
    assert picked in actions, "it can only ever return something the engine offered"


def test_a_single_option_needs_no_second_question() -> None:
    """One legal END_TURN should not make somebody confirm which END_TURN they meant."""
    state = game.new_game(31, HARVESTERS)
    actions = [envelope for envelope in game.legal_actions(state)
               if envelope["action"]["type"] == "END_TURN"] or game.legal_actions(state)[:1]
    picked = choose(state, actions, scripted("1"), io.StringIO())
    assert picked == actions[0]


def test_nonsense_is_asked_again_rather_than_guessed_at() -> None:
    state = game.new_game(31, HARVESTERS)
    actions = game.legal_actions(state)
    write = io.StringIO()
    picked = choose(state, actions, scripted("banana", "999", "1", "1"), write)
    assert picked in actions
    assert write.getvalue().count("?") >= 2, "both bad answers were rejected"


def test_back_returns_to_the_kind_menu() -> None:
    state = game.new_game(31, HARVESTERS)
    actions = game.legal_actions(state)
    kinds = sorted(by_type(actions))
    crowded = next((index for index, kind in enumerate(kinds, start=1)
                    if len(by_type(actions)[kind]) > 1), None)
    assert crowded is not None, "this test needs a kind with more than one action in it"
    picked = choose(state, actions, scripted(str(crowded), "0", str(crowded), "1"), io.StringIO())
    assert picked in by_type(actions)[kinds[crowded - 1]]


def test_quitting_raises_from_either_menu() -> None:
    """`q` has to work from the action list too, not just the top one. It did not, and the loop
    printed `?` forever -- which is what a closed stdin looks like from inside the menu."""
    import pytest

    state = game.new_game(31, HARVESTERS)
    actions = game.legal_actions(state)
    with pytest.raises(Quit):
        choose(state, actions, scripted("q"), io.StringIO())
    crowded = next(index for index, kind in enumerate(sorted(by_type(actions)), start=1)
                   if len(by_type(actions)[kind]) > 1)
    with pytest.raises(Quit):
        choose(state, actions, scripted(str(crowded), "q"), io.StringIO())


def test_the_loop_shows_the_player_their_own_view_and_not_the_god_state() -> None:
    """The opponent's hand must not be readable off your own screen. This is the same redaction
    the bots exercise, at the one place where a leak would actually matter to a person."""
    state = game.new_game(31, HARVESTERS)
    write = io.StringIO()
    run(31, HARVESTERS, seat=0, bot_seed=7, read=scripted("q"), write=write)
    shown = write.getvalue()
    for iid in state["players"][1]["hand"]:
        assert iid not in shown


def test_the_loop_plays_the_bot_side_without_asking() -> None:
    """A person is asked only for their own decisions -- including their own chain windows, which
    is why the seat is checked per action rather than per turn."""
    write = io.StringIO()
    run(31, HARVESTERS, seat=1, bot_seed=7, read=scripted("q"), write=write)
    assert "P1" in write.getvalue(), "it drew the board for the human seat"


def test_a_short_game_can_be_played_to_the_cap() -> None:
    """End the turn whenever asked: the loop should advance rather than deadlock, and stop at the
    cap like every other harness in the phase."""
    actions_taken = []
    state = game.new_game(31, HARVESTERS)

    def always_first() -> str:
        actions_taken.append(1)
        return "1"

    final = run(31, HARVESTERS, seat=0, bot_seed=7, read=always_first,
                write=io.StringIO(), turn_cap=3)
    assert final["turn"] <= 4
    assert actions_taken, "the person was asked something"
    assert final is not state


def test_end_of_input_quits_rather_than_spinning(monkeypatch) -> None:
    """A finite script piped in must end the game, not re-prompt forever. `readline` returns the
    empty string at EOF and keeps on returning it, so this loop had no way out until it did."""
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert read_stdin() == "q"


def test_a_bare_newline_is_not_end_of_input(monkeypatch) -> None:
    """Pressing Enter means *ask me again*; only a closed stream means stop."""
    monkeypatch.setattr("sys.stdin", io.StringIO("\n1\n"))
    assert read_stdin() == "\n"
    assert read_stdin() == "1\n"
