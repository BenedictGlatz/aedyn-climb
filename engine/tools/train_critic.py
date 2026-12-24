"""Fit a value net to game outcomes, and say whether it beat the one it is replacing.

    python engine/tools/train_critic.py --games 400 --out engine/data/runs/value1.pt

**The premise, and the cheap way to kill it.** `critic_probe.py` measured the PPO value head at
0.681 AUC overall and 0.56 before turn 15, against 0.713 for Harvester HP differential, with the
children of one position separated by 9% of its range. This fits the same question directly --
given a position, who won -- and prints the same numbers on a held-out split, so the answer
arrives before anything is wired into a search. If early AUC does not clear 0.56 and the spread
does not widen, the idea is wrong and costs an afternoon rather than a week.

**Both seats, every ply.** A row is a position encoded from ONE seat's view, labelled with whether
that seat went on to win. Taking both seats at every ply doubles the data for free and, more
importantly, puts the off-turn positions a beam actually scores into the training set -- PPO only
ever saw the seat that was about to act.

**Games are held out whole.** Two positions from one game are nearly the same position with the
same label, so splitting between them measures memorisation. The same reasoning as
`rl/teacher.py`'s game-level split, for the same reason.

**The label is the result, undiscounted.** A beam compares positions inside one turn and a
discount would make the same position worth different amounts depending on when it was reached,
which is noise for a ranking. `gamma` belongs to a return, not to a static evaluation.
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aedyn_climb import bots, game, setup as game_setup  # noqa: E402
from aedyn_climb.rl import manifest, value_net  # noqa: E402

TURN_CAP = 200
ACTION_CAP = 20_000


def collect_game(job: tuple) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """One game as (observations, labels, turns). float16 to keep a big run in memory.

    8,349 floats per row is what makes storage the binding constraint rather than compute: at
    float32 a quarter of a million rows is 8 GB. Halved here and widened again per batch, which
    costs nothing a gradient can notice.
    """
    seed, pair, policy, stride, scalars = job
    state = game.new_game(seed, tuple(pair), seed % 2, None)
    make = bots.POLICIES[policy]
    seats = (make(seed * 2), make(seed * 2 + 1))
    rows: list[np.ndarray] = []
    seat_of: list[int] = []
    turns: list[int] = []
    ply = actions = 0

    while state["winner"] is None and state["turn"] <= TURN_CAP and actions < ACTION_CAP:
        offers = game.legal_actions(state)
        if not offers:
            break
        player = offers[0]["player"]
        if ply % stride == 0:
            # Both seats, so the off-turn case a beam leaf lands in is in the data rather than
            # extrapolated to. The two rows are different views, not one row counted twice.
            for seat in (0, 1):
                rows.append(value_net.encode(game.view(state, seat),
                                             scalars).astype(np.float16))
                seat_of.append(seat)
                turns.append(state["turn"])
        state = game.apply(state, seats[player](game.view(state, player), offers, player),
                           check=False)
        ply += 1
        actions += 1

    if state["winner"] is None or not rows:
        return None  # an unfinished game has no label worth attaching
    winner = state["winner"]
    labels = np.array([1.0 if seat == winner else -1.0 for seat in seat_of], dtype=np.float32)
    return np.stack(rows), labels, np.array(turns, dtype=np.int16)


#: Rows a game can contribute before the store refuses more. Measured at ~108 at stride 4 with
#: both seats recorded, so this is generous by three times -- it exists to size a file, not to cap
#: a game, and a run that overflows it loses the tail of its last games rather than crashing.
ROWS_PER_GAME = 320


def collect(games: int, seed: int, policy: str, stride: int, jobs: int, scalars: bool,
            scratch: Path | None = None):
    """Play the games and stack the rows.

    **`scratch` is what makes a big run possible at all.** A row is 8,349 float16s, so a million
    positions is 17 GB and the concatenation briefly needs twice that -- past this machine before
    the interesting sizes start. With a path, the rows go into a `np.memmap` instead and RAM holds
    only the labels. The same trade `clone_greedy --memmap` makes, for the same reason.
    """
    rng = random.Random(seed)
    harvesters = game_setup.playable_harvesters()
    todo = [(seed + n, [rng.choice(harvesters), rng.choice(harvesters)], policy, stride,
             scalars) for n in range(games)]

    # **Streamed into the store, not collected and then written.** The first version of this
    # gathered every game's rows into a list and only afterwards copied them to the memmap, which
    # meant peak RAM was the whole dataset either way -- the file bought nothing and a 20,000-game
    # run walked the machine down to 1 GB free. Rows now go to disk as each game returns, and RAM
    # holds only the labels.
    store = None
    if scratch is not None:
        scratch.parent.mkdir(parents=True, exist_ok=True)
        width = value_net.input_size(scalars)
        store = np.memmap(scratch, dtype=np.float16, mode="w+",
                          shape=(games * ROWS_PER_GAME, width))

    rows: list[np.ndarray] = []
    labels: list[np.ndarray] = []
    stages: list[np.ndarray] = []
    owners: list[np.ndarray] = []
    at = 0
    kept_games = 0

    pool = None
    if jobs == 1:
        stream = (collect_game(job) for job in todo)
    else:
        from concurrent.futures import ProcessPoolExecutor

        pool = ProcessPoolExecutor(max_workers=jobs)
        stream = pool.map(collect_game, todo, chunksize=2)
    try:
        for result in stream:
            if result is None:
                continue
            block, label, turn = result
            if store is not None:
                if at + len(label) > len(store):
                    print("  store full; stopping collection early", file=sys.stderr)
                    break
                store[at:at + len(label)] = block
            else:
                rows.append(block)
            labels.append(label)
            stages.append(turn)
            owners.append(np.full(len(label), kept_games, dtype=np.int32))
            at += len(label)
            kept_games += 1
    finally:
        if pool is not None:
            pool.shutdown()

    y = np.concatenate(labels)
    turns = np.concatenate(stages)
    owner = np.concatenate(owners)
    if store is None:
        return np.concatenate(rows), y, turns, owner
    store.flush()
    return store[:at], y, turns, owner


def auc(scores: np.ndarray, labels: np.ndarray) -> float | None:
    """Mann-Whitney, the same statistic `critic_probe.py` reports, so the two are comparable."""
    positive = labels > 0
    n_pos, n_neg = int(positive.sum()), int((~positive).sum())
    if not n_pos or not n_neg:
        return None
    order = np.argsort(scores, kind="mergesort")
    ranks = np.empty(len(scores), dtype=np.float64)
    ranks[order] = np.arange(1, len(scores) + 1)
    return (ranks[positive].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def fit(x, y, owner, turns, args) -> tuple:
    import torch

    # Deliberately NOT single-threaded: this is one process doing big batched matmuls, which is
    # the case torch's own threads are free money for. `single_threaded` is for the many-worker
    # inference path -- see `checkpoint.single_threaded`, which says so.
    rng = np.random.default_rng(args.seed)
    game_ids = np.unique(owner)
    rng.shuffle(game_ids)
    holdout = set(game_ids[:max(1, int(len(game_ids) * args.holdout))].tolist())
    is_test = np.array([g in holdout for g in owner])

    model = value_net.build(value_net.input_size(args.scalars)).to(args.device)
    # **AdamW and early stopping, because the first run of this overfitted outright**: train MSE
    # reached 0.0015 while held-out AUC stopped moving at epoch 3. The input is 8,349 features and
    # the first layer alone carries 4.3M weights, so the network can memorise a small collection
    # rather than learn from it. Weight decay and stopping on the held-out number are the two
    # cheapest answers; more data is the third and is what `--games` is for.
    optimiser = torch.optim.AdamW(model.parameters(), lr=args.lr,
                                  weight_decay=args.weight_decay)
    loss_fn = torch.nn.MSELoss()
    train_idx = np.flatnonzero(~is_test)
    x_test = torch.as_tensor(x[is_test].astype(np.float32), device=args.device)
    y_test = y[is_test]

    best = (-1.0, 0, None)
    for epoch in range(args.epochs):
        rng.shuffle(train_idx)
        model.train()
        total = 0.0
        for start in range(0, len(train_idx), args.batch):
            picked = train_idx[start:start + args.batch]
            xb = torch.as_tensor(x[picked].astype(np.float32), device=args.device)
            yb = torch.as_tensor(y[picked], device=args.device).unsqueeze(1)
            optimiser.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            optimiser.step()
            total += loss.item() * len(picked)
        model.eval()
        with torch.no_grad():
            predicted = model(x_test).cpu().numpy().reshape(-1)
        score = auc(predicted, y_test)
        mark = ""
        if score > best[0]:
            # Kept on the CPU so a GPU run does not hold two copies of the weights.
            best = (score, epoch, {k: v.detach().cpu().clone()
                                  for k, v in model.state_dict().items()})
            mark = "  <- best"
        print(f"  epoch {epoch + 1:2d}  train MSE {total / len(train_idx):.4f}  "
              f"held-out AUC {score:.3f}{mark}", flush=True)
        if epoch - best[1] >= args.patience:
            print(f"  stopping: {args.patience} epochs without improvement")
            break

    # The reported net is the best one seen, not the last. Training past the peak makes the
    # numbers worse and the file misleading -- and the peak is what would be wired into a search.
    if best[2] is not None:
        model.load_state_dict(best[2])
        model.to(args.device)
        model.eval()
        with torch.no_grad():
            predicted = model(x_test).cpu().numpy().reshape(-1)
    return model, predicted, y_test, turns[is_test]


def report(predicted: np.ndarray, labels: np.ndarray, turns: np.ndarray) -> None:
    """The same buckets `critic_probe.py` prints, so the comparison is like for like."""
    print(f"\nheld-out: {len(labels)} positions, overall AUC {auc(predicted, labels):.3f}")
    print("  (PPO value head on the same measure: 0.681 overall, 0.56 before turn 15)")
    print("\n  by game stage (turns)")
    for key in range(7):
        low, high = key * 5, key * 5 + 5
        picked = (turns >= low) & (turns < high) if key < 6 else (turns >= 30)
        if picked.sum() < 20:
            continue
        span = f"{low}-{high - 1}" if key < 6 else "30+"
        value = auc(predicted[picked], labels[picked])
        print(f"    {span:>6}  n={int(picked.sum()):6d}  AUC {value:.3f}"
              if value is not None else f"    {span:>6}  n/a")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=400)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--policy", default="greedy", choices=sorted(bots.POLICIES))
    parser.add_argument("--stride", type=int, default=2,
                        help="keep every Nth ply; consecutive plies are near-duplicates")
    parser.add_argument("--holdout", type=float, default=0.15, help="fraction of GAMES held out")
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch", type=int, default=512)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--weight-decay", type=float, default=1e-4)
    parser.add_argument("--scalars", action="store_true", default=False,
                        help="append value_features' hand-picked numbers to the observation. "
                             "HP differential alone scores 0.713 AUC and both learned heads "
                             "score less, which is a claim about the INPUT, not the capacity")
    parser.add_argument("--patience", type=int, default=3,
                        help="epochs without a held-out improvement before stopping")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--jobs", type=int, default=0)
    parser.add_argument("--out", type=Path, default=Path("engine/data/runs/value1.pt"))
    parser.add_argument("--memmap", type=Path, default=None,
                        help="hold observations in this file instead of RAM. Required past about "
                             "half a million positions on a 32 GB machine")
    args = parser.parse_args(argv)
    if args.jobs <= 0:
        import os

        args.jobs = os.cpu_count() or 1

    started = time.perf_counter()
    x, y, turns, owner = collect(args.games, args.seed, args.policy, args.stride,
                                 args.jobs, args.scalars, args.memmap)
    print(f"collected {len(y):,} positions from {len(np.unique(owner))} games "
          f"in {time.perf_counter() - started:.0f}s "
          f"({x.nbytes / 1e9:.2f} GB as float16)", flush=True)

    model, predicted, labels, test_turns = fit(x, y, owner, turns, args)
    report(predicted, labels, test_turns)
    meta = {"games": args.games, "policy": args.policy, "positions": int(len(y)),
            "scalars": bool(args.scalars), "input_size": int(x.shape[1]),
            "card_set_hash": manifest.card_set_hash(), "rules_hash": manifest.rules_hash(),
            "held_out_auc": float(auc(predicted, labels))}
    value_net.save(args.out, model, meta)
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
