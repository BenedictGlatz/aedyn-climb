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
from aedyn_climb.rl import checkpoint, search, value_net  # noqa: E402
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


#: Set once per worker process by `_init_worker`. A torch model cannot be sent through a job
#: argument, so it is loaded in the worker from a path -- the same arrangement `eval_agent` and
#: `teacher` both use.
_WORKER: dict[str, object] = {}


def _init_worker(model_path: str, device: str, value_path: str | None = None) -> None:
    """**`single_threaded` first, and it is the whole reason this pool is worth having.**

    Torch spreads one forward pass across every physical core. The beam scores a batch of a few
    hundred small observations at a time -- nowhere near enough arithmetic to divide up, and with
    one worker per core each of them asking for every core, the run spends its time contending
    rather than computing. Measured before this existed: 10,832 seconds of CPU against 660 of wall
    clock on a 40-game run, which is sixteen cores fighting over one job's worth of work.
    """
    checkpoint.single_threaded()
    _WORKER["model"] = checkpoint.load_for_play(model_path, device)
    _WORKER["device"] = device
    _WORKER["evaluator"] = _make_evaluator(value_path, device)


#: `--value-net none` scores every non-terminal leaf at zero.
NULL_EVALUATOR = "none"


def _make_evaluator(value_path: str | None, device: str):
    """`None` leaves `SearchOpponent` on the checkpoint's own value head.

    **`"none"` is the control the search never had.** `search.terminal_evaluator` scores a finished
    game at +-1 and everything else at zero, so a beam using it can still find a forced win and has
    no opinion whatever about anything else. That is the floor every value net has to beat, and
    until it is run there is no way to tell a critic that steers from one that merely rides along
    -- or, worse, one that steers wrongly, which `critic_probe`'s sibling-spread ratio of 0.125
    says is the live possibility.
    """
    if not value_path:
        return None
    if value_path == NULL_EVALUATOR:
        return search.terminal_evaluator
    net, meta = value_net.load(Path(value_path), device)
    return value_net.NetEvaluator(net, device, scalars=bool(meta.get("scalars")),
                                  names=meta.get("scalar_names"))


def _play_job(job: tuple) -> dict:
    """One match in a worker, agent and opponent both built here.

    The searcher's counters are read out into the record rather than the agent being returned: an
    agent holds a torch model and does not survive a pickle, and the counters are all the caller
    wanted from it.
    """
    (label, seed, pair, seat, opponent_name, width, budget, expand, rethink, prune_root,
     promote_unlocks, trust, keep_policy) = job
    model, device = _WORKER["model"], str(_WORKER["device"])
    setup = MatchSetup(seed=seed, harvesters=tuple(pair))
    if label == "plain":
        agent = ModelOpponent(model, "plain")
    else:
        agent = SearchOpponent(model, "search", device=device,
                               width=width, budget=budget, expand=expand, rethink=rethink,
                               prune_root=prune_root, promote_unlocks=promote_unlocks,
                               trust=trust, keep_policy_line=keep_policy,
                               evaluator=_WORKER.get("evaluator"))
    record = play(agent, BotOpponent(opponent_name, seed), setup, seat)
    record["values"] = list(getattr(agent, "values", []))
    record["cost"] = {
        "searches": getattr(agent, "searches", 0), "nodes": getattr(agent, "nodes", 0),
        "fallbacks": getattr(agent, "fallbacks", 0), "replans": getattr(agent, "replans", 0),
        "rethinks": getattr(agent, "rethinks", 0),
        "deferrals": getattr(agent, "deferrals", 0),
        "unpriced": getattr(agent, "unpriced", 0),
        "agreed": getattr(agent, "agreed", 0),
        "unfinished": getattr(agent, "unfinished", 0),
        "cashed": getattr(agent, "cashed", 0),
    }
    return record


def _results(jobs: list[tuple], workers: int, model_path: str, device: str, model,
             value_path: str | None = None):
    """Serial when `--jobs 1`, so a traceback is a traceback rather than a pool error.

    The serial path deliberately does NOT call `single_threaded`: one process doing the whole run
    is exactly the case where torch's own threads are free money, and thread count is process-wide
    state that a tool should not rewrite behind a user who asked for one process.
    """
    if workers == 1:
        _WORKER["model"], _WORKER["device"] = model, device
        _WORKER["evaluator"] = _make_evaluator(value_path, device)
        return [_play_job(job) for job in jobs]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                             initargs=(model_path, device, value_path)) as pool:
        return list(pool.map(_play_job, jobs, chunksize=1))


def run(args: argparse.Namespace) -> None:
    # Loaded in the parent only so that the serial path has a model to use; the workers load their
    # own from the path, because a model does not cross a process boundary.
    model = checkpoint.load_for_play(args.model, device=args.device) if args.jobs == 1 else None
    setups = []
    for i, pair in enumerate(pairs(args.pairs)):
        for k in range(args.repeats):
            setups.append((args.seed + 1000 * i + k, list(pair), k % 2))
    setups = setups[:args.games]
    print(f"{len(setups)} matches, checkpoint {args.model}, {args.jobs} worker(s)"
          + (f", leaves scored by {args.value_net}" if args.value_net else ""))

    results = {}
    for label in ("plain", "search"):
        jobs = [(label, seed, pair, seat, args.opponent, args.width, args.budget,
                 args.expand, args.rethink, args.prune_root, args.promote_unlocks,
                 args.trust, args.keep_policy_line)
                for seed, pair, seat in setups]
        started = time.perf_counter()
        records = _results(jobs, args.jobs, str(args.model), args.device, model,
                           None if args.value_net is None else str(args.value_net))
        results[label] = summarise(label, records, time.perf_counter() - started)
        if label == "search":
            # Summed across every game: a fresh searcher is built per match so that its plan queue
            # cannot leak between games, and no single one of them speaks for the run.
            cost = {key: sum(r["cost"][key] for r in records) for key in records[0]["cost"]}
            print(f"    search cost         "
                  f"{cost['nodes'] / max(1, cost['searches']):,.0f} applies/turn, "
                  f"{cost['fallbacks']} fallbacks, {cost['replans']} replans, "
                  f"{cost['rethinks']} rethinks")
            if cost["deferrals"] or cost["unpriced"]:
                print(f"    trust region        {cost['deferrals']} turns deferred to the policy, "
                      f"{cost['unpriced']} unpriced of {cost['searches']} searches "
                      f"({cost['agreed']} agreed with the policy, "
                      f"{cost['unfinished']} could not be priced, "
                      f"{cost['cashed']} were outright wins)")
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
    parser.add_argument("--value-net", default=None,
                        metavar="PATH|none",
                        help="score leaves with a train_critic.py net instead of the "
                             "checkpoint value head. The prior and the fallback policy "
                             "still come from the checkpoint")
    parser.add_argument("--prune-root", action="store_true", default=False,
                        help="ABLATION: prune the root as well, which is the bug the "
                             "committed code fixed. Only for reproducing an old run")
    parser.add_argument("--trust", type=float, default=0.0,
                        help="how much better than the policy's own turn the search's must be")
    parser.add_argument("--keep-policy-line", action="store_true", default=True,
                        help="reserve a beam slot for the line the policy wanted")
    parser.add_argument("--no-keep-policy-line", dest="keep_policy_line",
                        action="store_false", help="ABLATION: let the beam prune it away")
    parser.add_argument("--promote-unlocks", action="store_true", default=False,
                        help="ABLATION: keep a strike-creating MOVE out of the --expand cut")
    parser.add_argument("--no-promote-unlocks", dest="promote_unlocks", action="store_false",
                        help="ABLATION ONLY: the pre-fix cut, which drops it")
    parser.add_argument("--no-rethink", dest="rethink", action="store_false", default=True,
                        help="turn off the staleness detector. An ABLATION, not a tuning knob: "
                             "it is the one behaviour that changed between the numbers recorded "
                             "in the roadmap and the code that was committed after them")
    parser.add_argument("--jobs", type=int, default=0,
                        help="worker processes; 0 means one per core, 1 disables multiprocessing")
    args = parser.parse_args()
    if args.jobs <= 0:
        import os

        args.jobs = os.cpu_count() or 1
    run(args)


if __name__ == "__main__":
    main()
