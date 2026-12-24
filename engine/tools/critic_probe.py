"""Is the value head good enough to steer a search, or only good enough to grade a game?

**The search rests on the critic and nobody had measured the thing the search actually asks of
it.** `search_probe.py` reports a calibration gap -- mean `V` in won games against lost ones --
and that gap is positive. But separating a winning GAME from a losing one is a much easier
question than separating a good MOVE from a mediocre one in the same position, and only the second
is what a beam does. A critic can pass the first test comfortably and be useless at the second.

Three measurements, each aimed at one way the critic could be failing.

**1. Discrimination, split by whose turn it is.** `CriticEvaluator` documents its own known
approximation: a beam leaf is usually a position where the turn has passed to the OPPONENT, while
PPO fitted the value head on positions where the encoding seat was about to act. It calls that
"worth watching rather than assuming away", and this is the watching. Reported as AUC -- the
probability that a randomly chosen winning position outranks a randomly chosen losing one -- with
0.5 meaning no information at all. If the off-turn number is near 0.5 while the on-turn number is
high, the beam is scoring positions the critic was never taught to score.

**2. Against a baseline that took one line to write.** Harvester HP differential, run through the
same AUC. This is the control the calibration gap never had: a positive gap only says the critic
beats nothing. If a single subtraction predicts outcomes as well, the 10M-step value head is not
carrying its weight and the search has nothing better to steer by.

**3. Sibling spread.** The beam never compares positions across games; it ranks the children of
ONE position against each other. So what matters is not how far `V` ranges over a run but how far
it ranges over the handful of moves actually being chosen between. Reported against the run-wide
spread: a ratio near zero means the beam is sorting differences smaller than the critic's own
noise, and widening it buys nothing.

Not a balance tool and not a rule. It reads a checkpoint and the engine's own outcomes.
"""

from __future__ import annotations

import argparse
import random
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aedyn_climb import bots, effective, game, setup as game_setup, state as st  # noqa: E402
from aedyn_climb.rl import checkpoint, value_net  # noqa: E402
from aedyn_climb.rl.search import CriticEvaluator, settle  # noqa: E402

TURN_CAP = 200
ACTION_CAP = 20_000


@dataclass
class Sample:
    """One position, from seat 0's point of view, with the result it eventually reached."""

    turn: int
    to_act: bool
    """Was seat 0 the one about to act. False is the case a beam leaf is usually in."""
    value: float
    hp_diff: float
    won: bool = False


@dataclass
class Spread:
    """How far apart the critic held the children of one position."""

    within: list[float] = field(default_factory=list)
    values: list[float] = field(default_factory=list)


def hp_diff(state: dict, player: int) -> float:
    """Own Harvester HP minus the enemy's. The one-line baseline the critic has to beat."""
    mine = effective.remaining_hp(state, st.harvester(state, player))
    theirs = effective.remaining_hp(state, st.harvester(state, 1 - player))
    return float(mine - theirs)


def auc(scores: list[float], labels: list[bool]) -> float | None:
    """Probability a random positive outranks a random negative, ties counted as half.

    Rank-based rather than a loop over pairs, and written out rather than imported: the RL group
    is a heavy optional dependency and this is twelve lines of Mann-Whitney.
    """
    positives = sum(labels)
    negatives = len(labels) - positives
    if not positives or not negatives:
        return None
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    ranks = [0.0] * len(scores)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and scores[order[j + 1]] == scores[order[i]]:
            j += 1
        shared = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = shared
        i = j + 1
    positive_rank = sum(r for r, label in zip(ranks, labels) if label)
    return (positive_rank - positives * (positives + 1) / 2.0) / (positives * negatives)


def play(seed: int, harvesters: tuple[str, str], policy: str, evaluate: CriticEvaluator,
         spread: Spread, spread_every: int) -> list[Sample]:
    """One game, sampling every position from seat 0's seat.

    Both seats are bots rather than the checkpoint. **That is deliberate and it is a limitation.**
    It keeps the positions comparable across configurations and cheap to produce, but it means the
    critic is being asked about a distribution it did not generate. Reported as what it is: a test
    of whether the value head generalises, which is exactly what a search needs it to do.
    """
    state = game.new_game(seed, harvesters, seed % 2, None)
    make = bots.POLICIES[policy]
    seats = (make(seed * 2), make(seed * 2 + 1))
    samples: list[Sample] = []
    states: list[dict] = []
    actions = 0

    while state["winner"] is None and state["turn"] <= TURN_CAP and actions < ACTION_CAP:
        offers = game.legal_actions(state)
        if not offers:
            break
        player = offers[0]["player"]
        states.append(state)
        samples.append(Sample(turn=state["turn"], to_act=(player == 0), value=0.0,
                              hp_diff=hp_diff(state, 0)))
        if spread_every and len(samples) % spread_every == 0 and player == 0:
            _measure_spread(state, offers, evaluate, spread)
        state = game.apply(state, seats[player](game.view(state, player), offers, player),
                           check=False)
        actions += 1

    if state["winner"] is None:
        return []  # an unfinished game has no label to attach

    won = state["winner"] == 0
    for sample, position in zip(samples, states):
        sample.won = won
    values = evaluate(states, 0)
    for sample, value in zip(samples, values):
        sample.value = float(value)
    return samples


def _measure_spread(state: dict, offers: list, evaluate: CriticEvaluator,
                    spread: Spread) -> None:
    """Score every child of one position, exactly as the beam's first level does."""
    children = []
    for envelope in offers:
        landed = settle(game.apply(state, envelope, check=False), 0)
        if landed is not None:
            children.append(landed.state)
    if len(children) < 2:
        return
    values = [float(v) for v in evaluate(children, 0)]
    spread.within.append(statistics.pstdev(values))
    spread.values += values


def report(samples: list[Sample], spread: Spread) -> str:
    on = [s for s in samples if s.to_act]
    off = [s for s in samples if not s.to_act]
    lines = [f"{len(samples)} positions from finished games "
             f"({len(on)} on-turn, {len(off)} off-turn)", ""]

    for label, group in (("all positions", samples), ("seat 0 to act", on),
                         ("opponent to act  <- what a beam leaf usually is", off)):
        if not group:
            continue
        critic = auc([s.value for s in group], [s.won for s in group])
        naive = auc([s.hp_diff for s in group], [s.won for s in group])
        lines.append(f"  {label:48} n={len(group)}")
        lines.append(f"    critic AUC        {_fmt(critic)}")
        lines.append(f"    HP-diff AUC       {_fmt(naive)}   <- the one-line baseline")

    lines.append("")
    buckets: dict[int, list[Sample]] = {}
    for s in samples:
        buckets.setdefault(min(s.turn // 5, 6), []).append(s)
    lines.append("  by game stage (turns)")
    for key in sorted(buckets):
        group = buckets[key]
        span = f"{key * 5}-{key * 5 + 4}" if key < 6 else "30+"
        lines.append(f"    {span:>6}  n={len(group):5d}  critic {_fmt(auc([s.value for s in group], [s.won for s in group]))}"
                     f"  hp {_fmt(auc([s.hp_diff for s in group], [s.won for s in group]))}")

    if spread.within:
        overall = statistics.pstdev(spread.values) if len(spread.values) > 1 else 0.0
        within = statistics.mean(spread.within)
        ratio = within / overall if overall else float("nan")
        lines += ["",
                  f"  sibling spread    {within:.4f} within a position",
                  f"  overall spread    {overall:.4f} across all scored children",
                  f"  ratio             {ratio:.3f}   "
                  f"<- near zero means the beam is ranking noise"]
    return "\n".join(lines)


def _fmt(value: float | None) -> str:
    if value is None:
        return "  n/a"
    flag = "" if value > 0.6 else ("   <- NO SIGNAL" if value < 0.55 else "   <- weak")
    return f"{value:.3f}{flag}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("model", nargs="?", default=None,
                        help="a PPO checkpoint .zip, or omit it and pass --value-net")
    parser.add_argument("--value-net", type=Path, default=None,
                        help="measure a train_critic.py net instead, on the same games and "
                             "the same buckets -- the only like-for-like comparison")
    parser.add_argument("--games", type=int, default=60)
    parser.add_argument("--seed", type=int, default=900_000)
    parser.add_argument("--policy", default="greedy", choices=sorted(bots.POLICIES))
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--spread-every", type=int, default=40,
                        help="measure sibling spread every Nth decision; 0 turns it off")
    args = parser.parse_args(argv)

    checkpoint.single_threaded()
    if args.value_net is not None:
        net, meta = value_net.load(args.value_net, args.device)
        evaluate = value_net.NetEvaluator(net, args.device,
                                          scalars=bool(meta.get('scalars')),
                                          names=meta.get('scalar_names'))
        described = f"value net {args.value_net} ({meta.get('positions', '?')} positions)"
    elif args.model is not None:
        evaluate = CriticEvaluator(checkpoint.load_for_play(args.model, args.device), args.device)
        described = f"checkpoint {args.model}"
    else:
        parser.error("give a checkpoint or --value-net")
    rng = random.Random(args.seed)
    harvesters = game_setup.playable_harvesters()
    samples: list[Sample] = []
    spread = Spread()
    for n in range(args.games):
        pair = (rng.choice(harvesters), rng.choice(harvesters))
        samples += play(args.seed + n, pair, args.policy, evaluate, spread, args.spread_every)
    print(f"checkpoint {args.model}, {args.games} games of {args.policy}\n")
    print(report(samples, spread))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
