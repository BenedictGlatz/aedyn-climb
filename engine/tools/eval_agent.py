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

from aedyn_climb import cards, setup as game_setup  # noqa: E402
from aedyn_climb.analysis import (exposure as exposure_probe,  # noqa: E402
                                  lethal as lethal_probe, results_db)
from aedyn_climb.bots.match import MatchSetup  # noqa: E402
from aedyn_climb.rl import checkpoint, manifest as manifest_lib  # noqa: E402
from aedyn_climb.rl.env import Match  # noqa: E402
from aedyn_climb.rl.policies import BotOpponent, ModelOpponent, RandomIndexOpponent  # noqa: E402

DEFAULT_DB = REPO_ROOT / "engine" / "data" / "results.db"

#: Loaded once per worker process. A model reloaded per game would dominate the run time.
_WORKER: dict[str, object] = {}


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


def make_opponent(spec: str, seed: int, device: str):
    """`random`, `greedy`, `random-index`, or `model:<path>`."""
    if spec.startswith("model:"):
        path = Path(spec.split(":", 1)[1])
        return ModelOpponent(checkpoint.load_for_play(path, device), path.stem)
    if spec == "random-index":
        return RandomIndexOpponent(seed)
    return BotOpponent(spec, seed)


def play_one(model, opponent, setup: MatchSetup, agent_seat: int, device: str,
             deterministic: bool = True, watch_lethal: bool = True,
             watch_exposure: bool = True, searcher=None) -> dict:
    """One match: the agent in `agent_seat`, the opponent in the other.

    **Deterministic by default, and it has to match how the opponent plays.** `ModelOpponent`
    takes its argmax, so evaluating the subject by SAMPLING made the same checkpoint play two
    different strengths depending on which side of the table it sat -- an unfair comparison that
    cost the subject whatever the sampling noise was worth. Greedy is near-deterministic too, up
    to its tie-breaking.

    `watch_lethal` counts the one-strike wins the AGENT was offered and whether it took them, and
    `watch_exposure` is its defensive twin: the kills it walked into and the retreats it declined.
    Both watch the subject only -- the opponent's blunders are not this run's question. See `analysis/lethal.py` for what counts as one and why the contested ones are kept
    apart. It costs an `apply` per strike-at-a-Harvester offer, which is nothing until the
    position is one where it matters.
    """
    import numpy as np

    from aedyn_climb.rl import observation as obs

    match = Match(setup, telemetry=True)
    probe = lethal_probe.LethalProbe() if watch_lethal else None
    exposed = exposure_probe.ExposureProbe() if watch_exposure else None
    while not match.over:
        player = match.player_to_act()
        if player != agent_seat:
            opponent.act(match)
            continue
        if searcher is not None:
            # **The probes read the position BEFORE the action, as they do on the plain path.**
            # A searching seat delivers one action per call like any other, so what changes here
            # is only who chose it -- which is the point: the telemetry has to stay comparable
            # between a searching agent and a plain one or the two runs cannot be read together.
            position, offers, before = match.state, match.legal(), len(match.log)
            searcher.act(match)
            if (probe is not None or exposed is not None) and len(match.log) > before:
                chosen = match.log[before]
                if probe is not None:
                    probe.watch(position, offers, chosen)
                if exposed is not None:
                    exposed.watch(position, offers, chosen)
            continue
        vector = obs.encode(match.view(player))
        mask = np.array(match.mask(), dtype=bool)
        index, _ = model.predict(vector, action_masks=mask,
                                 deterministic=deterministic)
        if probe is not None or exposed is not None:
            # Before stepping, and against the same cached offer table the mask was built
            # from -- so what the probes read is exactly what the policy was choosing among.
            offers, chosen = match.legal(), match.indices()[int(index)]
            if probe is not None:
                probe.watch(match.state, offers, chosen)
            if exposed is not None:
                exposed.watch(match.state, offers, chosen)
        match.step(int(index))

    if probe is not None:
        # Closes the last turn: a win still on the table when the game ended is a miss.
        probe.finish()
    record = {
        "setup": setup.as_json(),
        "outcome": match.outcome(),
        "winner": match.winner,
        "turns": match.state["turn"],
        "agent_seat": agent_seat,
        "lethal": None if probe is None else probe.summary(),
        "exposure": None if exposed is None else exposed.summary(),
        **match.tally.summary(),
    }
    return record


def _init_worker(model_path: str, device: str, search: dict | None = None) -> None:
    checkpoint.single_threaded()
    _WORKER["model"] = checkpoint.load_for_play(model_path, device)
    _WORKER["device"] = device
    _WORKER["search"] = search


def _make_searcher(model, device: str):
    """A `SearchOpponent` for the AGENT seat, or `None` to leave it playing the plain policy.

    **The value net scores leaves; the checkpoint still supplies the prior and the fallback.**
    Keeping that split is what makes a searching run comparable to a plain one -- the actions on
    offer are the same, only the choosing changes.
    """
    spec = _WORKER.get("search")
    if not spec:
        return None
    from pathlib import Path as _Path

    from aedyn_climb.rl.search_policy import SearchOpponent
    from aedyn_climb.rl.value_net import NetEvaluator, load as load_value_net

    evaluator = None
    if spec.get("value_net"):
        net, meta = load_value_net(_Path(spec["value_net"]), device)
        evaluator = NetEvaluator(net, device, scalars=bool(meta.get("scalars")))
    return SearchOpponent(model, "search", device=device, width=spec["width"],
                          budget=spec["budget"], expand=spec["expand"], evaluator=evaluator)


def _play_job(job: tuple) -> dict:
    """One match in a worker. Returns a plain dict either way: an exception here would lose the
    reproduction, so a failure is packed up and returned like any other result."""
    (number, pair, seat, seed, bags, opponent_spec, opponent_seed, deterministic,
     watch_lethal, watch_exposure) = job
    setup = MatchSetup(seed=seed, harvesters=tuple(pair), starting_player=0,
                       bags=None if bags is None else tuple(list(b) for b in bags))
    opponent = make_opponent(opponent_spec, opponent_seed, str(_WORKER["device"]))
    try:
        record = play_one(_WORKER["model"], opponent, setup, seat, str(_WORKER["device"]),
                          deterministic=deterministic, watch_lethal=watch_lethal,
                          watch_exposure=watch_exposure,
                          searcher=_make_searcher(_WORKER["model"], str(_WORKER["device"])))
    except Exception as error:  # noqa: BLE001 -- reported, with the seed that reproduces it
        return {"setup": setup.as_json(), "outcome": "crash", "winner": None, "turns": 0,
                "agent_seat": seat, "match_id": number,
                "error": f"{type(error).__name__}: {error}"}
    record["match_id"] = number
    return record


def run(args: argparse.Namespace) -> int:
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
        manifest=manifest, train_steps=(manifest.get("config") or {}).get("steps"),
        notes=args.notes,
        config={"games": args.games, "model": str(args.model), "opponent": args.opponent,
                "swap_seats": args.swap_seats, "deterministic": args.deterministic,
                "parent_run": manifest.get("run_id")})

    jobs = []
    for number in range(args.games):
        pair = pairs[number % len(pairs)]
        seat = (number // len(pairs)) % 2 if args.swap_seats else 0
        bags = bags_for(pair, counts)
        jobs.append((number, list(pair), seat, args.seed + number,
                     None if bags is None else [list(b) for b in bags],
                     args.opponent, args.seed + number, args.deterministic, args.lethal,
                     args.exposure))

    wins = losses = unfinished = crashes = 0
    records = []
    started = time.time()
    search_spec = None
    if args.search:
        search_spec = {"value_net": None if args.search_value_net is None
                       else str(args.search_value_net),
                       "width": args.search_width, "budget": args.search_budget,
                       "expand": args.search_expand}
        print(f"agent plans its turns: width {args.search_width}, expand {args.search_expand}, "
              f"leaves by {args.search_value_net or 'the checkpoint value head'}", file=sys.stderr)
    for record in _results(jobs, args.jobs, str(args.model), args.device, model, search_spec):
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
    if args.lethal:
        # Printed rather than stored: `results.db` has fixed columns, and a schema migration for a
        # diagnostic is a bigger commitment than the diagnostic has earned. Read it off the run.
        print(lethal_probe.report(lethal_probe.merge(r.get("lethal") for r in records)))
    if args.exposure:
        print(exposure_probe.report(
            exposure_probe.merge(r.get("exposure") for r in records)))
    print(f"card set {manifest.get('card_set_hash', '?')}")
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


def _results(jobs, workers: int, model_path: str, device: str, model, search=None):
    if workers == 1:
        _WORKER["model"], _WORKER["device"] = model, device
        _WORKER["search"] = search
        yield from (_play_job(job) for job in jobs)
        return
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                             initargs=(model_path, device, search)) as pool:
        yield from pool.map(_play_job, jobs, chunksize=2)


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
    parser.add_argument("--progress-every", type=int, default=50)
    args = parser.parse_args(argv)
    if args.jobs <= 0:
        import os

        args.jobs = os.cpu_count() or 1
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
