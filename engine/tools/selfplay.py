"""Phase 4's crash test: run a lot of games and see what falls off.

    python engine/tools/selfplay.py --games 10000

Round-robin over **ordered** Harvester pairs, mirrors included. 12 base Harvesters make 144
ordered cells, and each game takes the next cell, so 10,000 games give every cell about seventy
and first-player advantage falls out of the same run rather than needing its own. Uniform random
pairing was the alternative and it spreads the same games too thin to call any Harvester over-
or under-powered.

Every match is independent, so the work is split across processes. The engine is pure functions
over plain data (hard rule 4), which is exactly what makes that safe -- there is no shared
mutable anything to get wrong.

Output is **JSONL**, one match per line, and SQLite stays in Phase 7 where the roadmap put it. A
crash writes a numbered report holding the seed, the action log and the rendered board, which is
hard rule 3 doing the job it exists for.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Iterator

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import cards  # noqa: E402
from aedyn_climb.bots import POLICIES, MatchFailure, MatchSetup, play_match  # noqa: E402
from aedyn_climb.bots.match import ACTION_CAP, TURN_CAP  # noqa: E402

DEFAULT_OUT = REPO_ROOT / "engine" / "data" / "selfplay.jsonl"
DEFAULT_CRASH_DIR = REPO_ROOT / "engine" / "data" / "crashes"


def base_harvesters() -> list[str]:
    """The twelve Harvesters a game can start with.

    Derived rather than listed: a Root-Induced form is the target of another Harvester's
    `transformation`, and nobody ever picks one. Listing the twelve by hand would be a second
    place for the card set to be wrong.
    """
    index = cards.card_index()
    transformed = {card["transformation"]["into"] for card in index
                   if card.get("transformation")}
    return sorted(card["id"] for card in index
                  if card["type"] == "harvester" and card["id"] not in transformed)


def ordered_pairs(harvesters: list[str]) -> list[tuple[str, str]]:
    """Every ordered pair, mirrors included. A mirror is not a wasted game: it is the only
    matchup where a win says something about going first and nothing about the Harvesters."""
    return [(a, b) for a in harvesters for b in harvesters]


def setups(games: int, base_seed: int, pairs: list[tuple[str, str]]) -> Iterator[MatchSetup]:
    for index in range(games):
        yield MatchSetup(seed=base_seed + index, harvesters=pairs[index % len(pairs)],
                         starting_player=0)


def _play(job: tuple[dict[str, Any], int, int, str]) -> dict[str, Any]:
    """One match, in a worker process. Returns a plain dict either way -- an exception would
    lose the reproduction, so a failure is packed up and returned like any other result."""
    payload, turn_cap, action_cap, policy = job
    setup = MatchSetup(seed=payload["seed"], harvesters=tuple(payload["harvesters"]),
                       starting_player=payload["starting_player"])
    # Both bots are seeded off the match seed, so the match number alone reproduces the game.
    make = POLICIES[policy]
    bots = (make(setup.seed * 2), make(setup.seed * 2 + 1))
    try:
        record = play_match(setup, bots, turn_cap=turn_cap, action_cap=action_cap)
    except MatchFailure as failure:
        from aedyn_climb.text import render_action_log, render_state
        from aedyn_climb import game as game_module
        start = game_module.new_game(setup.seed, setup.harvesters, setup.starting_player)
        return {
            "outcome": "crash",
            "setup": setup.as_json(),
            "error": f"{type(failure.cause).__name__}: {failure.cause}",
            "actions": len(failure.log),
            "report": "\n\n".join([
                f"{type(failure.cause).__name__}: {failure.cause}",
                json.dumps(setup.as_json(), indent=2),
                render_state(failure.state),
                render_action_log(start, failure.log),
            ]),
            "log": failure.log,
        }
    return record.as_json()


class Summary:
    """The Phase 4 questions, counted as results arrive. Nothing here is a balance conclusion --
    it is the smallest thing that says whether the run is worth analysing at all."""

    def __init__(self) -> None:
        self.total = 0
        self.crashes = 0
        self.unfinished = 0
        self.first_player_wins = 0
        self.decided = 0
        self.turns: list[int] = []
        self.reshuffles = 0
        self.buys = 0
        self.cross_buys = 0
        self.wins_by_harvester: dict[str, list[int]] = {}

    def add(self, result: dict[str, Any]) -> None:
        self.total += 1
        if result["outcome"] == "crash":
            self.crashes += 1
            return
        if result["outcome"] == "unfinished":
            self.unfinished += 1
            return
        self.decided += 1
        self.turns.append(result["turns"])
        self.reshuffles += result["reshuffles"]
        self.buys += len(result["buys"])
        self.cross_buys += sum(1 for buy in result["buys"] if buy["cross"])
        if result["winner_went_first"]:
            self.first_player_wins += 1
        for seat, harvester in enumerate(result["setup"]["harvesters"]):
            tally = self.wins_by_harvester.setdefault(harvester, [0, 0])
            tally[1] += 1
            if result["winner"] == seat:
                tally[0] += 1

    def lines(self) -> list[str]:
        out = [
            f"games            {self.total}",
            f"crashes          {self.crashes}",
            f"unfinished       {self.unfinished} ({self._pct(self.unfinished, self.total)})",
            f"decided          {self.decided}",
        ]
        if not self.decided:
            return out
        turns = sorted(self.turns)
        out += [
            f"first player     {self._pct(self.first_player_wins, self.decided)} of decided games",
            f"turns            median {turns[len(turns) // 2]}, "
            f"min {turns[0]}, max {turns[-1]}",
            f"aedyn reshuffles {self.reshuffles / self.decided:.2f} per game",
            f"buys             {self.buys / self.decided:.2f} per game, "
            f"{self._pct(self.cross_buys, self.buys)} across the table",
            "win rate by Harvester:",
        ]
        for harvester, (wins, played) in sorted(
                self.wins_by_harvester.items(), key=lambda kv: -kv[1][0] / max(kv[1][1], 1)):
            out.append(f"  {harvester:<20} {self._pct(wins, played)}  ({played} games)")
        return out

    @staticmethod
    def _pct(part: int, whole: int) -> str:
        return "n/a" if not whole else f"{100 * part / whole:.1f}%"


def run(args: argparse.Namespace) -> int:
    pairs = ordered_pairs(base_harvesters())
    jobs = [(setup.as_json(), args.turn_cap, args.action_cap, args.policy)
            for setup in setups(args.games, args.seed, pairs)]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    summary = Summary()
    started = time.time()
    crash_index = 0

    with args.out.open("w", encoding="utf-8") as sink:
        for result in _results(jobs, args.jobs):
            if result["outcome"] == "crash" and crash_index < args.max_crash_reports:
                crash_index += 1
                _write_crash(args.crash_dir, crash_index, result)
            summary.add(result)
            sink.write(json.dumps({k: v for k, v in result.items()
                                   if k not in ("report", "log")}) + "\n")
            if summary.total % args.progress_every == 0:
                elapsed = time.time() - started
                rate = summary.total / elapsed
                print(f"  {summary.total}/{len(jobs)} games, {rate:.1f}/s, "
                      f"{summary.crashes} crashes", file=sys.stderr)

    print("\n".join(summary.lines()))
    print(f"\nwrote {args.out}")
    if summary.crashes:
        print(f"crash reports in {args.crash_dir}", file=sys.stderr)
    return 1 if summary.crashes else 0


def _results(jobs: list[tuple[dict[str, Any], int, int, str]], workers: int) -> Iterator[dict[str, Any]]:
    if workers == 1:
        yield from (_play(job) for job in jobs)
        return
    with ProcessPoolExecutor(max_workers=workers) as pool:
        yield from pool.map(_play, jobs, chunksize=4)


def _write_crash(directory: Path, index: int, result: dict[str, Any]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    seed = result["setup"]["seed"]
    (directory / f"crash_{index:03d}_seed{seed}.txt").write_text(result["report"],
                                                                encoding="utf-8")
    (directory / f"crash_{index:03d}_seed{seed}.json").write_text(
        json.dumps({"setup": result["setup"], "error": result["error"], "log": result["log"]},
                   indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=1, help="the first match seed")
    parser.add_argument("--jobs", type=int, default=0,
                        help="worker processes; 0 means one per core, 1 disables multiprocessing")
    parser.add_argument("--turn-cap", type=int, default=TURN_CAP)
    parser.add_argument("--action-cap", type=int, default=ACTION_CAP)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--crash-dir", type=Path, default=DEFAULT_CRASH_DIR)
    parser.add_argument("--max-crash-reports", type=int, default=25,
                        help="one broken rule can crash thousands of games; write the first few")
    parser.add_argument("--policy", choices=sorted(POLICIES), default="random",
                        help="random finds rules holes; greedy is what makes an economic"
                             " measurement mean anything")
    parser.add_argument("--progress-every", type=int, default=100)
    args = parser.parse_args(argv)
    if args.jobs <= 0:
        import os
        args.jobs = os.cpu_count() or 1
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
