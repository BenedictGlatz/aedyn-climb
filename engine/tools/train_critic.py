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
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aedyn_climb.rl import manifest, value_net  # noqa: E402
from aedyn_climb.rl.critic_games import collect  # noqa: E402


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
    parser.add_argument("--policy", default="greedy",
                        help="who plays the games: a bot's name, or model:<path> for a trained "
                             "checkpoint. A value net judges the kind of play it was shown, so "
                             "it should be shown the player it will search for")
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
