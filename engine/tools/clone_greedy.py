"""Teach a fresh policy to imitate the greedy bot, before PPO ever runs.

    python engine/tools/clone_greedy.py --games 600 --rounds 4 --run cloned

**Why this and not a reward for buying.** Two runs totalling 8.3M steps reached 95.4% against
random and 40.9% against greedy, and the match data says why: the agent buys 10.1 cards a game
where greedy buys 19.2. Buying pays off several turns later and is never rewarded directly, in a
game whose only reward is +-1 at the end -- the plainest possible sparse-reward failure.

The obvious fix is a reward term for purchases, and it is forbidden. `CLAUDE.md` rules out
HP-differential shaping because it corrupts the balance conclusions this whole exercise exists to
produce; a buying reward corrupts them *more* directly, because it writes the balance question --
is the economy correctly priced? -- into the agent as an assumption. Whatever the agent then said
about the Root economy would be an echo of the shaping.

Cloning has no such problem. It changes where the policy STARTS, not what it is optimising: the
reward stays sparse and terminal, so PPO afterwards is free to discover that greedy's spending is
wrong. It just does not have to discover spending itself from a +-1 signal at the end of a
seventeen-turn game.

**Plain cloning was not enough, and the measurement that says so is the reason for `--rounds`.**
Fitting greedy's own games reached 94.4% agreement by type and moved play not at all: 44.6%
against greedy, where the previous clone scored 44.7%. It was declining 47.5% of the unanswerable
wins it was offered. Scored on the states each side reaches, the gap is plain -- 79.4% exact on
greedy's positions against 70.2% on its own, and 69.0% against 51.5% on the decisive ones -- and
it produced 2.4x as many high-stakes positions per game as greedy did. **It plays itself into
trouble greedy avoids, and it was never taught what to do there.**

So the rounds are **DAgger**: after each fit, the student plays and greedy is asked what it would
have done, and those positions join the training set. More of the teacher's own games cannot close
a gap that only exists off the teacher's path.

**The critic is cloned too, and the first attempt proved why it has to be.** Cloning only the
actor produced a 45.6% policy that PPO then made WORSE -- 38.4% after half a million steps, 40.2%
after three million. An immediate collapse followed by a partial recovery is the signature of a
value function that starts as noise: an advantage is `return - V(s)`, so a random critic turns the
first updates into large gradients in arbitrary directions, and the cloned policy is destroyed
before the critic catches up to it.

So the value head is fitted here as well, on the discounted outcome of the game each decision came
from, from the ACTING seat's point of view.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

import numpy as np  # noqa: E402

from aedyn_climb.rl import (  # noqa: E402
    action_index as ai, agreement, dataset, manifest, observation as obs, teacher,
)
from clone_fit import _fit, _score  # noqa: E402

RUNS_DIR = REPO_ROOT / "engine" / "data" / "runs"

#: Rows reserved per game in the aggregate buffer.
#:
#: **This is what silently truncates a DAgger run when it is too low**, and it was. 260 was set
#: against greedy's ~210 decisions a game. `greedy-cautious` retreats instead of trading, so its
#: games run LONGER -- measured at 374 rows a game, 44% over the reservation. Round 1 of a
#: 600/4x100 run therefore ate 96% of the buffer on its own, round 2 got the crumbs and rounds 3
#: and 4 collected nothing at all, leaving a plain behaviour clone. Which is exactly the shape the
#: header above says does not improve play.
#:
#: 460 covers the measured 374 with room for a teacher that stalls more still. The headroom costs
#: memory that is allocated either way; a truncated round costs the whole point of the run.
ROWS_PER_GAME = 460

#: The same trap, one teacher later. A SEARCH teacher logs 720-930 decisions a game, so 460
#: truncates it by roughly half -- silently, exactly as 260 truncated `greedy-cautious`. Kept
#: teacher-dependent rather than raised for everyone: the buffer is allocated up front, and 960
#: rows for a greedy run would double a reservation already measured in gigabytes to hold rows
#: nothing will write.
SEARCH_ROWS_PER_GAME = 960

#: Score margin above which a decision counts as decisive, per teacher.
#:
#: **The two teachers report margins in different UNITS, and that is the whole hazard.** Greedy's
#: is a difference of hand-written scores where a Harvester kill is 1000; 50 sits sensibly between
#: ordinary play and a real decision. `Plan.first_gap` is a difference of critic values, which live
#: in about [-2, +2], so 50 selects nothing: the last run recorded `decisive: null` and printed
#: BELOW THE GATE, and the `--oversample` machinery did nothing at all.
DECISIVE = {"search": 0.25}
DEFAULT_DECISIVE = 50.0


def rows_per_game(teacher: str) -> int:
    """Rows to reserve per game. Too LOW does not raise -- `Aggregate.add` truncates and returns a
    smaller count -- so this has to be right, not merely usually large enough."""
    return SEARCH_ROWS_PER_GAME if teacher == "search" else ROWS_PER_GAME


def train(args: argparse.Namespace) -> int:
    import torch
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from aedyn_climb.rl.gym_env import make_env
    from aedyn_climb.rl.policies import baseline_pool

    counts = None if args.bag in ("default", "") else {
        "fruit": int(args.bag.split("/")[0]), "creature": int(args.bag.split("/")[1])}
    out = RUNS_DIR / args.run
    out.mkdir(parents=True, exist_ok=True)
    checkpoint = out / "final.zip"

    envs = DummyVecEnv([make_env(teacher.ordered_pairs(), pool=baseline_pool(args.seed),
                                 bag_counts=counts, seed=args.seed)])
    model = MaskablePPO("MlpPolicy", envs, device=args.device, seed=args.seed,
                        n_steps=args.rollout, batch_size=args.batch, learning_rate=args.lr,
                        gamma=args.gamma, ent_coef=args.entropy,
                        policy_kwargs={"net_arch": [512, 512]})
    policy, device = model.policy, model.device
    optimiser = torch.optim.Adam(policy.parameters(), lr=args.bc_lr)

    total_games = args.games + args.dagger_games * max(args.rounds - 1, 0)
    scratch = (RUNS_DIR / args.run / "observations.raw") if args.memmap else None
    store = np.float16 if args.half else np.float32
    per_game = rows_per_game(args.teacher)
    if args.decisive is None:
        args.decisive = DECISIVE.get(args.teacher, DEFAULT_DECISIVE)
    aggregate = dataset.Aggregate(total_games * per_game, path=scratch, dtype=store)
    gigabytes = total_games * per_game * obs.size() * np.dtype(store).itemsize / 1e9
    print(f"observations: {'disk ' + str(scratch) if scratch else 'RAM'}, "
          f"{np.dtype(store).name}, {gigabytes:.1f} GB")
    scored: dict = {}
    collected = 0
    # Built once and handed to every round. The search teacher needs two networks, and a network
    # cannot ride in a job tuple -- `teacher._init_driver` loads them per worker from these paths.
    search_spec = None
    if args.teacher == "search":
        if not (args.teacher_model and args.teacher_value_net):
            parser_error = ("--teacher search needs --teacher-model and --teacher-value-net: "
                            "the beam scores leaves with the value net and orders them with the "
                            "checkpoint's policy head")
            raise SystemExit(parser_error)
        search_spec = {"model": str(args.teacher_model),
                       "value_net": str(args.teacher_value_net),
                       "width": args.teacher_width, "budget": args.teacher_budget,
                       "expand": args.teacher_expand, "trust": args.teacher_trust}
        print(f"teacher: turn search, width {args.teacher_width}, expand {args.teacher_expand}, "
              f"leaves scored by {args.teacher_value_net}")

    for round_number in range(args.rounds):
        later = round_number > 0
        games = args.dagger_games if later else args.games
        driver = str(checkpoint) if later else None
        who = (f"the STUDENT, labelled by {args.teacher}" if later
               else f"{args.teacher} ({args.tie_break} ties)")
        print(f"\nROUND {round_number + 1}/{args.rounds} -- {games} games driven by {who}")
        added = aggregate.add(*teacher.collect(
            games, args.jobs, counts, args.seed + 100_000 * round_number, args.gamma,
            args.tie_break, driver=driver, first_game=collected, teacher=args.teacher,
            search_spec=search_spec))
        collected += games
        print(f"  +{added} decisions, {aggregate.filled} in the set")
        if added == 0:
            print("  the buffer is full; stopping rather than fitting the same set twice",
                  file=sys.stderr)
            break

        data = aggregate.views()
        train_rows, test_rows = teacher.split(data[4], args.holdout, args.seed)
        _fit(policy, optimiser, data, train_rows, args, args.epochs, device)
        scored = _score(policy, data, test_rows, args, device)
        print(agreement.report(scored))
        # Saved every round, because the NEXT round is driven by it.
        model.save(checkpoint)

    reading = (scored.get("decisive") or scored or {"exact": 0.0})["exact"]
    if reading < args.gate:
        print(f"\n  BELOW THE GATE ({100 * args.gate:.0f}% exact where the margin says it"
              " mattered).\n  A clone that misses the moves which decide games starts PPO below"
              " the bar\n  instead of at it, and no training budget fixes a bad starting point."
              "\n  Saved anyway, so it can be inspected.", file=sys.stderr)

    record = manifest.build(run_id=args.run, kind="behaviour_clone", config={
        "games": args.games, "rounds": args.rounds, "dagger_games": args.dagger_games,
        "decisions": int(aggregate.filled), "epochs": args.epochs,
        "bc_lr": args.bc_lr, "bc_batch": args.bc_batch, "bag": args.bag, "seed": args.seed,
        "teacher": args.teacher, "tie_break": args.tie_break, "value_weight": args.value_weight,
        "holdout": args.holdout, "margin_weight": args.margin_weight,
        "decisive_above": args.decisive, "oversample": args.oversample,
        # Written down rather than printed. A checkpoint whose quality lives only in a terminal
        # that has since been closed cannot be compared against the next one.
        "held_out": scored,
    })
    manifest.write(out / "manifest.json", record)
    aggregate.close()
    envs.close()
    print(f"\nwrote {checkpoint}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", default="cloned")
    parser.add_argument("--teacher", default="greedy",
                        help="which bot supplies the labels, from bots.POLICIES. "
                             "greedy-cautious beats greedy 62.3%%, which raises the ceiling a "
                             "clone can reach -- a perfect clone of plain greedy tops out at "
                             "59.8%% against it")
    parser.add_argument("--teacher-model", default=None,
                        help="checkpoint the search teacher takes its action PRIOR from "
                             "(--teacher search)")
    parser.add_argument("--teacher-value-net", default=None,
                        help="train_critic.py net the search teacher scores LEAVES with. This is "
                             "what lifts the ceiling: a clone cannot beat its teacher, and the "
                             "old ceiling was a hand-written heuristic's")
    parser.add_argument("--teacher-trust", type=float, default=None,
                        help="how much better than its own POLICY's turn the search's turn must be "
                             "before it is taught (Q77). Defaults to search_policy.TRUST. 0 "
                             "teaches every plan, which is what the ungated teacher did and is "
                             "worth about nineteen points of teacher strength")
    parser.add_argument("--teacher-width", type=int, default=16)
    parser.add_argument("--teacher-budget", type=int, default=3000)
    parser.add_argument("--teacher-expand", type=int, default=4)
    parser.add_argument("--games", type=int, default=600,
                        help="games in round 1, the ones greedy drives")
    parser.add_argument("--rounds", type=int, default=4,
                        help="DAgger rounds. Round 1 is greedy's own games; every round after "
                             "collects the positions the STUDENT reaches and asks greedy for the "
                             "answer there. Round 1 alone gets high agreement on the teacher's "
                             "path and does not improve play")
    parser.add_argument("--dagger-games", type=int, default=200,
                        help="games per round after the first. Smaller than round 1 because the "
                             "whole set lives in RAM: budget ~7 GB per thousand games")
    parser.add_argument("--half", action="store_true",
                        help="store observations as float16, which halves the memory and so "
                             "doubles the games that fit. The encoder scales every plane to "
                             "roughly 0..1, where half precision carries ~3 decimal digits -- far "
                             "more than a feature like `damage / 10` means. Try this before "
                             "--memmap")
    parser.add_argument("--memmap", action="store_true",
                        help="keep the observations in a file rather than RAM. Lifts the ceiling "
                             "from ~1,100 games to whatever the disk holds, at the cost of "
                             "reading shuffled batches off it every epoch. The file is left "
                             "beside the checkpoint and is safe to delete")
    parser.add_argument("--jobs", type=int, default=0)
    parser.add_argument("--epochs", type=int, default=6,
                        help="fitting passes per ROUND, not for the whole run")
    parser.add_argument("--bc-lr", type=float, default=3e-4)
    parser.add_argument("--bc-batch", type=int, default=1024)
    parser.add_argument("--value-weight", type=float, default=0.5,
                        help="weight on the critic loss. The critic MUST be cloned "
                             "with the actor: PPO handed a random value function "
                             "destroys the policy on its first updates")
    parser.add_argument("--bag", default="7/3")
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--tie-break", default="first", choices=("first", "random"),
                        help="how the TEACHER breaks a tie while its games are collected. "
                             "'first' makes it a function instead of a distribution -- with the "
                             "die, interchangeable Provisions make an exact match unattainable "
                             "and a share of the loss is noise. Does not change how greedy plays "
                             "as a baseline or an opponent")
    parser.add_argument("--holdout", type=float, default=0.05,
                        help="fraction of GAMES kept out of training and scored against")
    parser.add_argument("--gate", type=float, default=0.95,
                        help="EXACT agreement on DECISIVE decisions below which the run says so "
                             "loudly. Not the aggregate: that passed a clone which then declined "
                             "47.5%% of the unanswerable wins it was offered")
    parser.add_argument("--margin-weight", type=float, default=1.0,
                        help="how hard the loss leans on decisions that mattered. 0 is plain "
                             "cross-entropy; the weight is 1 + this * log1p(greedy's score "
                             "margin), so a lethal counts about eight ordinary choices rather "
                             "than a thousand, which would not train")
    parser.add_argument("--oversample", type=int, default=1,
                        help="repeat each decision above --decisive this many times in the "
                             "fitting set. 1 is off. Weighting alone tops out because a lethal is "
                             "0.13%% of decisions; repeating changes how often the network sees "
                             "one rather than how loudly a single sighting shouts")
    parser.add_argument("--decisive", type=float, default=None,
                        help="score margin above which a decision is scored separately. Defaults "
                             "PER TEACHER, because the two teachers report margins in different "
                             "units: 50 for greedy, which clears a creature kill (60) and a "
                             "Harvester kill (1000) while leaving ordinary play below it, and "
                             "0.25 for the search, whose margins are critic values in about "
                             "[-2, +2] and which 50 would silently select nothing from")
    parser.add_argument("--device", default="cuda")
    # Carried so the saved model has the same hyper-parameters PPO will resume with.
    parser.add_argument("--rollout", type=int, default=512)
    parser.add_argument("--batch", type=int, default=1024)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--gamma", type=float, default=0.999)
    parser.add_argument("--entropy", type=float, default=0.01)
    args = parser.parse_args(argv)
    if args.jobs <= 0:
        import os

        args.jobs = os.cpu_count() or 1
    return train(args)


if __name__ == "__main__":
    raise SystemExit(main())
