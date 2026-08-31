"""How close a clone is to its teacher, measured where it matters: on its OWN games.

    python engine/tools/measure_clone.py --model engine/data/runs/dagger1/final.zip

**Why this exists as a tool.** Four clones were built. Agreement on the teacher's stored games
went from 50% to 90%, the missed-lethal rate fell from 47.5% to 38.8%, buying went from 10.1 cards
a game to matching greedy -- and every single one of them scored 44% against greedy. Every gate
built into the training script measured the wrong distribution, so none could tell the four apart.

This measures the right one, and it costs minutes instead of the hour an evaluation takes.

**Any of the teacher's tied-best actions counts as agreement.** 27.4% of decisions are ties --
`CHOOSE_TARGET` is tied 100% of the time, `END_TURN` 84%, `BEGIN_STEP` 53% -- and on those greedy
is picking between things it rates equal, with `legal_actions`' ordering deciding which it names.
Marking the others wrong scores the student on an ordering that is deliberately absent from its
observation. It moved `dagger2` from an apparent 29.9% error to a real 21.7%.

**How to read the error rate.** It is calibrated against a player of known quality: greedy, playing
a uniformly random legal move some fraction of the time, against ordinary greedy.

    error rate    0%   ->  59.8% win rate
    error rate    2%   ->  52.9%
    error rate    5%   ->  55.3%
    error rate   10%   ->  55.3%
    error rate   20%   ->  44.4%

(432 games per point, so the first four are one flat band inside the noise and only the last is
clearly apart.) The curve is nearly level to 10% and then falls off a cliff. `dagger1` measured 19%
error on its own trajectories and scored **44.4%** against greedy -- exactly where the curve puts
it. So the target is not "higher agreement", it is **error below 10% while the student drives**,
which is worth about eleven points of win rate.

A flawless clone of greedy(first ties) scores 59.8%, so cloning alone tops out around there and
anything past it has to come from PPO.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb.rl import agreement  # noqa: E402


def bag_counts(ratio: str) -> dict[str, int] | None:
    if ratio in ("default", ""):
        return None
    fruits, creatures = (int(part) for part in ratio.split("/"))
    return {"fruit": fruits, "creature": creatures}


def _line(label: str, scored: dict) -> str:
    decisive = ("     -" if scored["decisive"] is None
                else f"{100 * scored['decisive']:5.1f}%")
    return (f"  {label:<32} agrees {100 * scored['exact']:5.1f}%"
            f"   type {100 * scored['type']:5.1f}%"
            f"   decisive {decisive} (n={scored['decisive_n']})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True)
    parser.add_argument("--games", type=int, default=12,
                        help="a game is ~200 decisions, so a dozen is already thousands")
    parser.add_argument("--bag", default="7/3")
    parser.add_argument("--seed", type=int, default=8100)
    parser.add_argument("--device", default="cpu",
                        help="batch-of-one inference; the GPU round trip costs more than it saves")
    parser.add_argument("--target", type=float, default=0.10,
                        help="error rate on the student's own games worth aiming at. Below this "
                             "the calibration puts the win rate around 55%%; at 20%% it is 44%%")
    args = parser.parse_args(argv)

    from aedyn_climb.rl import checkpoint

    model = checkpoint.load_for_play(args.model, args.device)
    counts = bag_counts(args.bag)
    print(f"{args.model}, {args.games} games\n")
    taught = agreement.on_trajectories(model, args.games, bag=counts, seed=args.seed,
                                       student_drives=False)
    played = agreement.on_trajectories(model, args.games, bag=counts, seed=args.seed,
                                       student_drives=True)
    print(_line("greedy drives (how it TRAINED)", taught))
    print(_line("the clone drives (how it PLAYS)", played))

    # The gap between the two lines IS the distribution shift, and it is the thing a plain clone
    # cannot fix by seeing more of the teacher's games.
    print(f"\n  error while playing   {100 * played['error']:.1f}%"
          f"   (target {100 * args.target:.0f}%)")
    print(f"  shift                 {100 * (played['error'] - taught['error']):+.1f} points worse "
          f"on its own games than on greedy's")
    if played["error"] > args.target:
        print("\n  Above target. The calibration in this file's header puts a 20% error player at"
              "\n  44% against greedy and a 10% one at about 55%, so this is worth roughly eleven"
              "\n  points of win rate -- more than anything else on the table.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
