"""Watch one game, turn by turn.

    python engine/tools/watch_game.py --seed 7 --harvesters ember tharo

Plays a single match with the random bot and prints the board at the top of every turn, then the
final position. It is the smallest useful thing built on top of the renderer, and it is the shape
the interactive loop will take: **render, then choose**. The only difference there is who does the
choosing, which is why nothing in `aedyn_climb.text` knows about either.

`--find` searches seeds for a game that ends within a turn budget, because a random game that
runs to the 200-turn cap is a long thing to read and says less than a decided one.

`--from-run` is the other way in, and the useful one after a 10,000-game sweep: every line of
`selfplay.jsonl` carries the seed and the Harvesters that produced it, so a game that looks odd
in the numbers can be pulled straight back onto a board.

    python engine/tools/watch_game.py --from-run engine/data/selfplay.jsonl --seed 4213

This works because the engine is deterministic (hard rule 3) and the bots are seeded off the
match seed: nothing about the game was stored, and nothing needed to be.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, TextIO

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import effective, game, state as st  # noqa: E402
from aedyn_climb.bots import RandomBot  # noqa: E402
from aedyn_climb.bots.match import TURN_CAP  # noqa: E402
from aedyn_climb.text import describe, render_state  # noqa: E402

State = dict[str, Any]


def digest(state: State) -> str:
    """One line for a whole turn: both Harvesters' remaining HP, the board count, Root, and how
    much Aedyn is left. Enough to scan a hundred turns and see where the game turned."""
    hp = [effective.remaining_hp(state, st.harvester(state, side)) for side in (0, 1)]
    on_field = [0, 0]
    for _iid, inst in st.field(state):
        on_field[inst["controller"]] += 1
    root = [st.root(state, side) for side in (0, 1)]
    return (f"turn {state['turn']:>3}  P{state['active_player']} to move   "
            f"HP {hp[0]}v{hp[1]}   field {on_field[0]}v{on_field[1]}   "
            f"root {root[0]}v{root[1]}   aedyn {len(state['aedyn'])}")


def play(seed: int, harvesters: tuple[str, str], starting_player: int, turn_cap: int,
         sink: TextIO | None, echo_actions: bool, brief: bool = False) -> State:
    """Play to a win or the cap, writing a snapshot at the top of each turn."""
    state = game.new_game(seed, harvesters, starting_player)
    bots = (RandomBot(seed * 2), RandomBot(seed * 2 + 1))
    shown = None

    while state["winner"] is None and state["turn"] <= turn_cap:
        if state["turn"] != shown and sink is not None:
            shown = state["turn"]
            if brief:
                print(digest(state), file=sink)
            else:
                print(f"\n{'=' * 78}", file=sink)
                print(render_state(state), file=sink)
        actions = game.legal_actions(state)
        if not actions:
            break
        player = actions[0]["player"]
        chosen = bots[player](game.view(state, player), actions, player)
        if echo_actions and sink is not None:
            print(f"      P{player}  {describe(state, chosen)}", file=sink)
        state = game.apply(state, chosen, check=False)

    if sink is not None:
        print(f"\n{'=' * 78}\nFINAL", file=sink)
        print(render_state(state), file=sink)
    return state


def setup_from_run(path: Path, seed: int) -> tuple[tuple[str, str], int]:
    """The Harvesters and starting player a recorded match used, looked up by its seed.

    The run stores no board and no action log -- it does not need to. A seed and the two
    Harvesters are the whole game, which is the property that lets ten thousand matches cost six
    kilobytes each and still be watchable one at a time.
    """
    with path.open(encoding="utf-8") as lines:
        for line in lines:
            record = json.loads(line)
            if record["setup"]["seed"] == seed:
                setup = record["setup"]
                return (setup["harvesters"][0], setup["harvesters"][1]), setup["starting_player"]
    raise SystemExit(f"no match with seed {seed} in {path}")


def find_short_game(harvesters: tuple[str, str], first_seed: int, seeds: int,
                    max_turns: int, turn_cap: int) -> tuple[int, int] | None:
    """The first seed that produces a decided game inside `max_turns`, and its length."""
    for seed in range(first_seed, first_seed + seeds):
        final = play(seed, harvesters, 0, turn_cap, sink=None, echo_actions=False)
        if final["winner"] is not None and final["turn"] <= max_turns:
            return seed, final["turn"]
        print(f"  seed {seed}: {final['turn']} turns, winner {final['winner']}", file=sys.stderr)
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--harvesters", nargs=2, default=["nobb_apprentice", "bronn"])
    parser.add_argument("--starting-player", type=int, default=0, choices=(0, 1))
    parser.add_argument("--turn-cap", type=int, default=TURN_CAP)
    parser.add_argument("--actions", action="store_true", help="echo every action, not just turns")
    parser.add_argument("--digest", action="store_true",
                        help="one line per turn instead of a board, for scanning a long game")
    parser.add_argument("--out", type=Path, help="write there instead of stdout")
    parser.add_argument("--find", type=int, metavar="MAX_TURNS",
                        help="search seeds for a game decided within MAX_TURNS, then play it")
    parser.add_argument("--search", type=int, default=200, help="how many seeds --find may try")
    parser.add_argument("--from-run", type=Path, metavar="JSONL",
                        help="take the Harvesters and starting player from a selfplay run,"
                             " matched on --seed")
    args = parser.parse_args(argv)

    harvesters = (args.harvesters[0], args.harvesters[1])
    seed = args.seed
    if args.from_run:
        harvesters, args.starting_player = setup_from_run(args.from_run, args.seed)
        print(f"seed {seed}: {harvesters[0]} vs {harvesters[1]}, "
              f"P{args.starting_player} starts", file=sys.stderr)
    if args.find:
        found = find_short_game(harvesters, args.seed, args.search, args.find, args.turn_cap)
        if found is None:
            print(f"no game decided within {args.find} turns in {args.search} seeds",
                  file=sys.stderr)
            return 1
        seed, turns = found
        print(f"seed {seed}: decided in {turns} turns", file=sys.stderr)

    sink = args.out.open("w", encoding="utf-8") if args.out else sys.stdout
    try:
        final = play(seed, harvesters, args.starting_player, args.turn_cap, sink,
                     args.actions, brief=args.digest)
    finally:
        if args.out:
            sink.close()
    outcome = "win" if final["winner"] is not None else "unfinished at the cap"
    print(f"seed {seed}: {outcome}, {final['turn']} turns", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
