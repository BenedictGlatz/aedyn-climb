"""Does planning the turn beat choosing one action at a time?

The go/no-go for `rl/search.py`. Plays the same matches twice on the same seeds -- once with the
checkpoint choosing action by action, once with it planning each turn against its own critic --
and reports the three things that decide whether the search is worth its cost:

* **forced wins taken**, from `analysis/lethal.py`. This is the number the search was built for.
  A beam that short-circuits terminal positions to +-1 should find every one-action win by
  construction, and multi-action ones the policy could never have assembled.
* **win rate**, so that fixing the finish is not paid for by playing worse everywhere else.
* **critic calibration**, because the whole search rests on the value head being able to rank
  positions. If `V` does not correlate with the eventual result, the beam is sorting noise and the
  answer is to fix the critic rather than to widen the beam.

Not a balance tool. A searching agent is a different measuring instrument from a plain one -- the
matched-seed work showed Harvester numbers moving fifteen points when the opponent merely learned
to retreat -- so nothing here should be quoted at a card.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aedyn_climb import setup as game_setup  # noqa: E402
from aedyn_climb.analysis import lethal as lethal_probe  # noqa: E402
from aedyn_climb.bots.match import MatchSetup  # noqa: E402
from aedyn_climb.rl import checkpoint  # noqa: E402
from aedyn_climb.rl.env import Match, Stalled  # noqa: E402
from aedyn_climb.rl.policies import BotOpponent, ModelOpponent  # noqa: E402
from aedyn_climb.rl.search_policy import SearchOpponent  # noqa: E402


def pairs(limit: int | None) -> list[tuple[str, str]]:
    """Ordered Harvester pairs, self-mirrors dropped -- a mirror tells you nothing about a seat."""
    harvesters = game_setup.playable_harvesters()
    every = [(a, b) for a in harvesters for b in harvesters if a != b]
    return every if limit is None else every[:limit]


def play(agent, opponent, setup: MatchSetup, agent_seat: int) -> dict:
    """One match. The probe watches the AGENT only; the opponent's blunders are not the question.

    Values are recorded at every position the agent acted in, so that calibration can be measured
    against the result the game actually reached rather than against the critic's own opinion.
    """
    match = Match(setup, telemetry=True)
    probe = lethal_probe.LethalProbe()
    seats = {agent_seat: agent, 1 - agent_seat: opponent}
    try:
        while not match.over:
            player = match.player_to_act()
            if player != agent_seat:
                seats[player].act(match)
                continue
            # Everything the probe needs is read BEFORE the action lands: the position it was
            # choosing in, and the offer table the choice was made from. Both are gone afterwards.
            position, offers, before = match.state, match.legal(), len(match.log)
            seats[player].act(match)
            if len(match.log) > before:
                probe.watch(position, offers, match.log[before])
    except Stalled:
        pass
    probe.finish()
    return {"winner": match.winner, "agent_seat": agent_seat,
            "lethal": probe.summary(), "turns": match.state["turn"]}


def summarise(label: str, records: list[dict], seconds: float) -> dict:
    wins = sum(1 for r in records if r["winner"] == r["agent_seat"])
    total = lethal_probe.LethalProbe()
    for r in records:
        s = r["lethal"]
        total.add(lethal_probe.LethalProbe(
            offered=int(s.get("offered", 0)), taken=int(s.get("taken", 0)),
            taken_after_a_detour=int(s.get("taken_after_a_detour", 0))))
    took = total.taken + total.taken_after_a_detour
    rate = 100.0 * total.missed / total.offered if total.offered else 0.0
    print(f"\n=== {label}: {len(records)} games, {seconds:.0f}s "
          f"({seconds / max(1, len(records)):.1f}s/game)")
    print(f"    win rate            {100.0 * wins / len(records):.1f}%  ({wins}/{len(records)})")
    print(f"    forced wins         {took}/{total.offered} taken, "
          f"{total.missed} missed ({rate:.1f}%)")
    print(f"    game length         {statistics.mean(r['turns'] for r in records):.1f} turns")
    return {"wins": wins, "games": len(records), "offered": total.offered,
            "missed": total.missed, "missed_pct": rate}


def calibration(records: list[dict]) -> None:
    """Does the critic's opinion of a turn separate the games that were won from the ones lost?

    The beam ranks positions by `V`, so this is the assumption the whole search rests on. Reported
    as two means rather than a correlation because the useful question is not "how strong is the
    relationship" but "does it point the right way at all" -- and a gap that is zero or inverted
    says to fix the critic instead of widening the beam.
    """
    won = [v for r in records if r["winner"] == r["agent_seat"] for v in r["values"]]
    lost = [v for r in records if r["winner"] != r["agent_seat"] for v in r["values"]]
    if not won or not lost:
        print("    critic calibration  n/a (one-sided results)")
        return
    gap = statistics.mean(won) - statistics.mean(lost)
    verdict = "points the right way" if gap > 0 else "INVERTED -- the beam is sorting noise"
    print(f"    critic calibration  V {statistics.mean(won):+.3f} in wins vs "
          f"{statistics.mean(lost):+.3f} in losses (gap {gap:+.3f}, {verdict})")


def run(args: argparse.Namespace) -> None:
    model = checkpoint.load_for_play(args.model, device=args.device)
    setups = []
    for i, pair in enumerate(pairs(args.pairs)):
        for k in range(args.repeats):
            setups.append((MatchSetup(seed=args.seed + 1000 * i + k, harvesters=pair), k % 2))
    setups = setups[:args.games]
    print(f"{len(setups)} matches, checkpoint {args.model}")

    results = {}
    for label in ("plain", "search"):
        records, searchers = [], []
        started = time.perf_counter()
        for setup, seat in setups:
            if label == "plain":
                agent = ModelOpponent(model, "plain")
            else:
                agent = SearchOpponent(model, "search", device=args.device,
                                       width=args.width, budget=args.budget,
                                       expand=args.expand)
                searchers.append(agent)
            opponent = BotOpponent(args.opponent, setup.seed)
            record = play(agent, opponent, setup, seat)
            record["values"] = list(getattr(agent, "values", []))
            records.append(record)
        results[label] = summarise(label, records, time.perf_counter() - started)
        if searchers:
            # Summed across every game, not read off the last one -- a fresh searcher is built per
            # match so that its plan queue cannot leak between games.
            searches = sum(s.searches for s in searchers)
            print(f"    search cost         "
                  f"{sum(s.nodes for s in searchers) / max(1, searches):,.0f} applies/turn, "
                  f"{sum(s.fallbacks for s in searchers)} fallbacks, "
                  f"{sum(s.replans for s in searchers)} replans")
            calibration(records)

    a, b = results["plain"], results["search"]
    print(f"\nmissed forced wins  {a['missed_pct']:.1f}% -> {b['missed_pct']:.1f}%")
    print(f"win rate            {100.0 * a['wins'] / a['games']:.1f}% -> "
          f"{100.0 * b['wins'] / b['games']:.1f}%")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", help="checkpoint .zip to probe")
    parser.add_argument("--games", type=int, default=40)
    parser.add_argument("--repeats", type=int, default=2, help="matches per Harvester pair")
    parser.add_argument("--pairs", type=int, default=None, help="cap the pair list")
    parser.add_argument("--opponent", default="greedy")
    parser.add_argument("--seed", type=int, default=900_000)
    parser.add_argument("--width", type=int, default=16)
    parser.add_argument("--budget", type=int, default=3000)
    parser.add_argument("--expand", type=int, default=None,
                        help="expand only the policy's top-N actions per node. Off by default; "
                             "it is a cost lever, and a winning action pruned away is a win lost")
    parser.add_argument("--device", default="cpu")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
