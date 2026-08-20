"""Play a game against the greedy bot, in the terminal.

    python engine/tools/play.py --seat 0 --harvesters ember tharo

The Phase 4 addendum, and deliberately the *last* thing built rather than the first: it is worth
nothing until there is a bot worth losing to. It answers the one question ten thousand games
cannot, which is whether the rules feel right to a person.

It is a **thin** layer, and staying thin is the design. Everything it draws comes from
`aedyn_climb.text`; every action it offers comes from `legal_actions`; it decides nothing. The
split the renderer was built around -- render, then choose -- is the whole of this file, with a
person in the choosing half instead of a bot.

You are shown **your own view**, never the god state, so the hidden information is genuinely
hidden: you cannot read the opponent's hand off your own screen, because it is not there.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Callable, TextIO

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import game, locale  # noqa: E402
from aedyn_climb.bots import GreedyBot  # noqa: E402
from aedyn_climb.bots.match import TURN_CAP  # noqa: E402
from aedyn_climb.text import describe, render_state  # noqa: E402

State = dict[str, Any]
Action = dict[str, Any]
Reader = Callable[[], str]

QUIT = "q"
BACK = "0"


class Quit(Exception):
    """The player asked to stop, or the input ran out.

    An exception rather than a sentinel return, because *both* menus have to honour it and a
    `None` already means "go back" in the inner one. Quitting from three levels down was the bug:
    `q` inside the action menu was not a digit, so it printed `?` and asked again -- forever, once
    stdin was closed and every subsequent read returned the same thing.
    """


def by_type(actions: list[Action]) -> dict[str, list[Action]]:
    """Group the legal actions by what kind of thing they are.

    A flat list is unusable at a real decision point: five Provisions in hand times three legal
    Consumers is fifteen lines that all say the same thing. Grouping turns one impossible menu
    into two short ones, and it is presentation only -- the engine's list is untouched.
    """
    grouped: dict[str, list[Action]] = {}
    for envelope in actions:
        grouped.setdefault(envelope["action"]["type"], []).append(envelope)
    return grouped


def choose(state: State, actions: list[Action], read: Reader, write: TextIO) -> Action:
    """Ask a person which action they want. Raises `Quit` if they would rather stop."""
    grouped = by_type(actions)
    while True:
        kinds = sorted(grouped)
        write.write("\n")
        for index, kind in enumerate(kinds, start=1):
            write.write(f"  {index}) {kind} ({len(grouped[kind])})\n")
        write.write(f"  {QUIT}) quit\n> ")
        write.flush()
        chosen = _as_index(_ask(read), len(kinds))
        if chosen is None:
            write.write("  ?\n")
            continue
        picked = _pick_one(state, grouped[kinds[chosen]], read, write)
        if picked is not None:
            return picked
        # BACK from the second menu: fall through and ask for a kind again.


def _pick_one(state: State, options: list[Action], read: Reader,
              write: TextIO) -> Action | None:
    """The second menu: which of these, described in words rather than as JSON."""
    if len(options) == 1:
        return options[0]
    while True:
        write.write("\n")
        for index, envelope in enumerate(options, start=1):
            write.write(f"  {index:>3}) {describe(state, envelope)}\n")
        write.write(f"  {BACK}) back\n> ")
        write.flush()
        answer = _ask(read)
        if answer == BACK:
            return None
        chosen = _as_index(answer, len(options))
        if chosen is None:
            write.write("  ?\n")
            continue
        return options[chosen]


def _ask(read: Reader) -> str:
    """One answer, normalised, with `q` raising rather than being returned as a value nobody
    downstream remembers to check."""
    answer = read().strip().lower()
    if answer == QUIT:
        raise Quit
    return answer


def read_stdin() -> str:
    """A line from the terminal, with **end of input treated as quit**.

    `readline` returns an empty string at EOF and keeps returning it, so a loop that re-prompts on
    unrecognised input spins forever the moment stdin closes -- which is what happens the instant
    anybody pipes a finite script into this. An empty line is not the same thing: pressing Enter
    gives a newline, and that still means "ask me again".
    """
    line = sys.stdin.readline()
    return QUIT if line == "" else line


def _as_index(answer: str, count: int) -> int | None:
    """One-based input to a zero-based index, or `None` if it was not a choice at all."""
    if not answer.isdigit():
        return None
    value = int(answer) - 1
    return value if 0 <= value < count else None


def run(seed: int, harvesters: tuple[str, str], seat: int, bot_seed: int,
        read: Reader, write: TextIO, turn_cap: int = TURN_CAP) -> State:
    """One game, a person in `seat` and the greedy bot in the other."""
    state = game.new_game(seed, harvesters, starting_player=0)
    bot = GreedyBot(bot_seed)
    shown_turn = None

    while state["winner"] is None and state["turn"] <= turn_cap:
        actions = game.legal_actions(state)
        if not actions:
            break
        player = actions[0]["player"]
        if player != seat:
            state = game.apply(state, bot(game.view(state, player), actions, player), check=False)
            continue

        if state["turn"] != shown_turn:
            shown_turn = state["turn"]
        # Redrawn on every decision rather than once a turn: the board changes under you while
        # the chain resolves, and a stale board is worse than no board.
        write.write("\n" + render_state(game.view(state, seat)) + "\n")
        try:
            envelope = choose(state, actions, read, write)
        except Quit:
            write.write("\n" + locale.text("ui.action.pass") + "\n")
            return state
        write.write(f"  -> {describe(state, envelope)}\n")
        state = game.apply(state, envelope, check=False)

    write.write("\n" + render_state(game.view(state, seat)) + "\n")
    return state


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--harvesters", nargs=2, default=["ember", "tharo"])
    parser.add_argument("--seat", type=int, default=0, choices=(0, 1),
                        help="which side you play; 0 goes first")
    parser.add_argument("--bot-seed", type=int, default=7)
    parser.add_argument("--turn-cap", type=int, default=TURN_CAP)
    args = parser.parse_args(argv)

    final = run(args.seed, (args.harvesters[0], args.harvesters[1]), args.seat, args.bot_seed,
                read_stdin, sys.stdout, args.turn_cap)
    if final["winner"] is not None:
        print(f"\nwinner: P{final['winner']}"
              f"{' (you)' if final['winner'] == args.seat else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
