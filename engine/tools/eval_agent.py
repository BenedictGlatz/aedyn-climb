"""Play a checkpoint over the round-robin and record what happened.

    python engine/tools/eval_agent.py --model engine/data/runs/baseline/final.zip \
        --opponent greedy --games 1440 --db engine/data/results.db --run-id baseline-vs-greedy

Two jobs, and they are the same run:

* **the gate.** `greedy_bot.py` nominates itself as "the baseline the Phase 6 policy has to beat
  to have learned anything". Until a checkpoint clears it, nothing downstream is worth reading.
* **the log.** Every match is written to `results.db` with its Harvester pair, its seat, its bag
  and every card seen and bought -- which is what `balance_report.py` turns into the N x N matrix
  and the card tables.

**Ordered pairs, mirrors included**, like `selfplay.py`: 12 Harvesters make 144 cells, first-player
advantage falls out of the same run, and a mirror is the one matchup whose result says something
about going first and nothing about the Harvesters.

`--swap-seats` plays every pairing from both sides with the agent alternating seats, so an
agent's Harvester numbers are not confounded with the seat it happened to sit in.

**Four probes ride along**, all watching the agent and none of them stored: `lethal` (wins it
declined), `exposure` (kills it walked into), `reach` (strikes it could have repositioned to make)
and `feeding` (Fruits handed to the opponent for nothing). Playing and watching one match lives in
`eval_match.py`; this file schedules them and adds up what they said. `reach` is the expensive one
and the only one worth turning off inside a time-boxed stage.

**Games run across processes**, like `selfplay.py`, and for the same reason -- the engine is pure
functions over plain data (hard rule 4), so there is no shared mutable anything to get wrong. The
model runs on the **CPU** in each worker by default: inference here is one tiny MLP forward pass
per action, where a GPU round trip costs more than the arithmetic it saves, and sixteen CPU
workers beat one GPU doing batches of one. `--device cuda` is still there for a large policy.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))

from aedyn_climb import cards, setup as game_setup, turn  # noqa: E402
from aedyn_climb.analysis import results_db  # noqa: E402
from aedyn_climb.rl import checkpoint, manifest as manifest_lib  # noqa: E402

# Playing and watching one match lives next door -- see `eval_match.py` for why the two were
# split. `PROBES` names what may be watched; this file only decides which of them are on.
from eval_match import (PROBES, REPORTS, init_worker, play_job, set_worker,  # noqa: E402
                        use_rules)

DEFAULT_DB = REPO_ROOT / "engine" / "data" / "results.db"


def _model_name(path) -> str:
    """`run/checkpoint`, not just the checkpoint. Every run saves a `final.zip`, so the stem alone
    labelled every evaluation `final` and made the listing useless for telling runs apart."""
    path = Path(path)
    return f"{path.parent.name}/{path.stem}"


def ordered_pairs() -> list[tuple[str, str]]:
    harvesters = game_setup.playable_harvesters()
    return [(a, b) for a in harvesters for b in harvesters]


def bag_counts(ratio: str) -> dict[str, int] | None:
    if ratio in ("default", ""):
        return None
    fruits, creatures = (int(part) for part in ratio.split("/"))
    return {"fruit": fruits, "creature": creatures}


def bags_for(pair: tuple[str, str], counts: dict[str, int] | None):
    if counts is None:
        return None
    return tuple(game_setup.starter_bag(cards.card(harvester)["faction"], counts)
                 for harvester in pair)


def played_manifest(manifest: dict) -> dict:
    """The checkpoint's manifest, with the hashes of the game actually PLAYED.

    The manifest says what the agent was trained on. A run is compared by what its games were
    played on, and those differ in exactly the runs that matter: an old agent trying a new rule or
    a changed card. `parent_run` in the config still leads back to the training side.
    """
    return {**manifest, "card_set_hash": manifest_lib.card_set_hash(),
            "rules_hash": manifest_lib.rules_hash()}


def run(args: argparse.Namespace) -> int:
    use_rules(args.first_turn_hand)
    model = checkpoint.load_for_play(args.model, args.device)
    run_dir = Path(args.model).parent
    manifest_path = run_dir / "manifest.json"
    manifest = manifest_lib.read(manifest_path) if manifest_path.exists() else {}

    pairs = ordered_pairs()
    counts = bag_counts(args.bag)
    connection = results_db.connect(args.db)
    results_db.start_run(
        connection, run_id=args.run_id, kind="eval",
        policies=(_model_name(args.model), args.opponent), bag=args.bag or None,
        manifest=played_manifest(manifest), train_steps=(manifest.get("config") or {}).get("steps"),
        notes=args.notes,
        config={"games": args.games, "model": str(args.model), "opponent": args.opponent,
                "swap_seats": args.swap_seats, "deterministic": args.deterministic,
                "parent_run": manifest.get("run_id"),
                "block_wasted_feeds": args.block_wasted_feeds,
                "first_turn_hand": args.first_turn_hand,
                "agent_never_buys": args.agent_never_buys})

    # One tuple rather than a flag per probe on every job. See `eval_match.PROBES`: the point of
    # the registry is that adding a probe is a flag here and nothing else.
    probes = tuple(name for name in PROBES if getattr(args, name))

    jobs = []
    for number in range(args.games):
        pair = pairs[number % len(pairs)]
        seat = (number // len(pairs)) % 2 if args.swap_seats else 0
        bags = bags_for(pair, counts)
        jobs.append((number, list(pair), seat, args.seed + number,
                     None if bags is None else [list(b) for b in bags],
                     args.opponent, args.seed + number, args.deterministic, probes))

    wins = losses = unfinished = crashes = 0
    records = []
    started = time.time()
    search_spec = None
    if args.search:
        search_spec = {"value_net": None if args.search_value_net is None
                       else str(args.search_value_net),
                       "width": args.search_width, "budget": args.search_budget,
                       "expand": args.search_expand,
                       "promote_unlocks": args.promote_unlocks,
                       "trust": args.trust,
                       "keep_policy_line": args.keep_policy_line}
        print(f"agent plans its turns: width {args.search_width}, expand {args.search_expand}, "
              f"leaves by {args.search_value_net or 'the checkpoint value head'}", file=sys.stderr)
    for record in _results(jobs, args.jobs, str(args.model), args.device, model, search_spec,
                           args.block_wasted_feeds, args.first_turn_hand,
                           args.agent_never_buys):
        records.append(record)
        seat = record["agent_seat"]
        if record["outcome"] == "crash":
            crashes += 1
        elif record["winner"] is None:
            unfinished += 1
        elif record["winner"] == seat:
            wins += 1
        else:
            losses += 1
        if len(records) % args.progress_every == 0:
            rate = len(records) / max(time.time() - started, 1e-9)
            print(f"  {len(records)}/{args.games} games, {rate:.1f}/s, "
                  f"agent {wins}-{losses} ({unfinished} unfinished)", file=sys.stderr)

    results_db.add_matches(connection, args.run_id, records)
    decided = wins + losses
    rate = f"{100 * wins / decided:.1f}%" if decided else "n/a"
    print(f"\nagent vs {args.opponent}: {wins}-{losses}, win rate {rate} of {decided} decided")
    print(f"unfinished {unfinished} ({100 * unfinished / max(args.games, 1):.1f}%)")
    for name in probes:
        # Printed rather than stored: `results.db` has fixed columns, and a schema migration for a
        # diagnostic is a bigger commitment than the diagnostic has earned. Read it off the run.
        merge, report = REPORTS[name]
        print(report(merge(record.get(name) for record in records)))
    print(f"card set {manifest_lib.card_set_hash()}, rules {manifest_lib.rules_hash()}")
    print(f"wrote {args.db} as run '{args.run_id}'")
    if crashes:
        print(f"CRASHES: {crashes}", file=sys.stderr)
        for record in records:
            if record["outcome"] == "crash":
                print(f"  seed {record['setup']['seed']}: {record.get('error')}", file=sys.stderr)
                break

    if args.gate and decided and wins / decided < args.gate:
        print(f"\nGATE FAILED: {rate} is below the required {100 * args.gate:.0f}%",
              file=sys.stderr)
        return 1
    return 0


def _results(jobs, workers: int, model_path: str, device: str, model, search=None,
             block_waste: bool = False,
             first_turn_hand: int = turn.FIRST_TURN_HAND, never_buy: str | None = None):
    if workers == 1:
        set_worker(model, device, search, block_waste, never_buy)
        yield from (play_job(job) for job in jobs)
        return
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(max_workers=workers, initializer=init_worker,
                             initargs=(model_path, device, search, block_waste, first_turn_hand,
                                       never_buy)) as pool:
        yield from pool.map(play_job, jobs, chunksize=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True)
    parser.add_argument("--opponent", default="greedy",
                        help="random | greedy | random-index | model:<path>")
    parser.add_argument("--games", type=int, default=1440, help="a multiple of 144 covers the "
                                                               "round-robin evenly")
    parser.add_argument("--bag", default="7/3")
    parser.add_argument("--swap-seats", action="store_true", default=True)
    parser.add_argument("--no-swap-seats", dest="swap_seats", action="store_false")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--notes", default="")
    parser.add_argument("--search", action="store_true", default=False,
                        help="the AGENT plans each turn with a beam instead of choosing one "
                             "action at a time. Slower per game and measurably stronger -- and a "
                             "DIFFERENT measuring instrument, so say so on anything quoted from it")
    parser.add_argument("--search-value-net", type=Path, default=None,
                        help="train_critic.py net to score leaves with; without it the beam falls "
                             "back to the checkpoint's own value head, which was measured worse")
    parser.add_argument("--search-width", type=int, default=16)
    parser.add_argument("--search-budget", type=int, default=3000)
    parser.add_argument("--search-expand", type=int, default=4)
    parser.add_argument("--trust", type=float, default=None,
                        help="how much better than the POLICY's own turn the search's must be "
                             "before it is played (default 0.07, measured). 0 always plays it")
    parser.add_argument("--keep-policy-line", action="store_true", default=True,
                        help="reserve a beam slot for the line the policy wanted. Worth 10 points "
                             "on its own; on by default")
    parser.add_argument("--no-keep-policy-line", dest="keep_policy_line", action="store_false",
                        help="ABLATION: let the beam prune the policy's line away, as it did")
    parser.add_argument("--promote-unlocks", action="store_true", default=False,
                        help="ABLATION: keep a MOVE that puts something in range out of the "
                             "--search-expand cut. Measured as a no-op on both win rate and reach, "
                             "so it is OFF by default -- see rl/expansion.expanded")
    parser.add_argument("--no-promote-unlocks", dest="promote_unlocks", action="store_false",
                        help="ABLATION ONLY: restore the pre-fix cut, which drops the one move "
                             "that creates a strike because the policy ranks it low")
    parser.add_argument("--block-wasted-feeds", action="store_true", default=False,
                        help="no checkpoint at the table, agent or model: opponent, feeds a "
                             "Root-only Fruit to an enemy card when an own card could eat it. "
                             "A different player from the plain checkpoint, so say so on "
                             "anything quoted from it. Not with --search")
    parser.add_argument("--first-turn-hand", type=int, default=turn.FIRST_TURN_HAND,
                        help="Q78: cards the starting player draws in the game's first turn")
    parser.add_argument("--agent-never-buys", metavar="CARD", default=None,
                        choices=sorted(card["id"] for card in cards.card_index()),
                        help="the AGENT goes without this card, the opponent does not")
    parser.add_argument("--seed", type=int, default=500_000)
    parser.add_argument("--device", default="cpu",
                        help="cpu is faster here: batch-of-one inference in many workers beats "
                             "one GPU doing round trips per action")
    parser.add_argument("--jobs", type=int, default=0,
                        help="worker processes; 0 means one per core, 1 disables multiprocessing")
    parser.add_argument("--gate", type=float, default=None,
                        help="fail with a non-zero exit below this win rate, e.g. 0.55")
    parser.add_argument("--deterministic", action="store_true", default=True,
                        help="take the argmax, matching how a checkpoint plays as OPPONENT")
    parser.add_argument("--sample", dest="deterministic", action="store_false",
                        help="sample from the policy instead")
    parser.add_argument("--lethal", action="store_true", default=True,
                        help="count the one-strike wins the agent was offered and declined")
    parser.add_argument("--no-lethal", dest="lethal", action="store_false")
    parser.add_argument("--exposure", action="store_true", default=True,
                        help="count the kills the agent walked into and the retreats it declined")
    parser.add_argument("--no-exposure", dest="exposure", action="store_false")
    parser.add_argument("--reach", action="store_true", default=True,
                        help="count the strikes on the enemy Harvester the agent could have MOVED "
                             "into range for and did not. The expensive probe: turn it off inside "
                             "a time-boxed stage")
    parser.add_argument("--no-reach", dest="reach", action="store_false")
    parser.add_argument("--feeding", action="store_true", default=True,
                        help="count the Fruits fed to an opponent's card for nothing (free)")
    parser.add_argument("--no-feeding", dest="feeding", action="store_false")
    parser.add_argument("--progress-every", type=int, default=50)
    args = parser.parse_args(argv)
    if args.search and args.block_wasted_feeds:
        parser.error("--block-wasted-feeds does nothing to a searching agent yet")
    if args.search and args.agent_never_buys:
        parser.error("--agent-never-buys does nothing to a searching agent")
    if args.trust is None:
        from aedyn_climb.rl.search_policy import TRUST

        args.trust = TRUST
    if args.jobs <= 0:
        import os

        args.jobs = os.cpu_count() or 1
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
