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


def _fit(policy, optimiser, data, rows, args, epochs: int, device) -> None:
    """One stretch of supervised fitting over `rows` of `data`."""
    import torch
    from torch import nn

    observations, actions, masks, returns, _game_of, margins, accept = data
    weights = teacher.weights(margins, args.margin_weight)
    value_loss_fn = nn.MSELoss()
    width = ai.space_size()
    order = rows.copy()
    policy.set_training_mode(True)
    for epoch in range(epochs):
        np.random.default_rng(epoch).shuffle(order)
        total, correct, seen, value_total = 0.0, 0, 0, 0.0
        for start in range(0, len(order), args.bc_batch):
            batch = order[start:start + args.bc_batch]
            # float32 on the way in, whatever the store holds: the network's first layer wants
            # single precision and the saving being bought is in the dataset, not the maths.
            x = torch.as_tensor(np.asarray(observations[batch], dtype=np.float32), device=device)
            y = torch.as_tensor(actions[batch], device=device)
            m = torch.as_tensor(np.unpackbits(masks[batch], axis=1)[:, :width].astype(np.bool_),
                                device=device)
            g = torch.as_tensor(returns[batch], device=device)
            w = torch.as_tensor(weights[batch], device=device)
            ok = torch.as_tensor(np.unpackbits(accept[batch], axis=1)[:, :width].astype(np.bool_),
                                 device=device)
            features = policy.extract_features(x)
            if isinstance(features, tuple):
                features = features[0]
            latent = policy.mlp_extractor.forward_actor(features)
            logits = policy.action_net(latent)
            values = policy.value_net(policy.mlp_extractor.forward_critic(features)).squeeze(-1)
            # Only legal actions compete. The mask says the rest at run time anyway, so scoring
            # against them would spend capacity learning what illegality looks like.
            logits = torch.where(m, logits, torch.full_like(logits, -1e8))
            value_loss = value_loss_fn(values, g)
            # **Weighted by how much the decision mattered.** Plain cross-entropy treats every
            # decision as equally worth getting right, and they are nothing like equal: a game is
            # ~200 decisions, one missed lethal loses it, and a thousand arbitrary choices between
            # interchangeable Provisions lose nothing. The weight is greedy's own score margin.
            # **Any of the teacher's tied-best actions is a right answer.** Cross-entropy against
            # one named action makes the others wrong, and 27.4% of decisions are ties -- with
            # CHOOSE_TARGET tied 100% of the time. That asked the network to predict
            # `legal_actions`' ordering, which is deliberately not in its observation, on a
            # quarter of the target. Maximising the total probability of the acceptable set asks
            # the question that has an answer.
            log_probs = torch.log_softmax(logits, dim=1)
            per_row = -torch.logsumexp(log_probs.masked_fill(~ok, -1e9), dim=1)
            actor_loss = (per_row * w).sum() / w.sum()
            # One optimiser over both heads: the critic has to arrive WITH the actor, or PPO's
            # first updates destroy what was just cloned.
            loss = actor_loss + args.value_weight * value_loss
            optimiser.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(policy.parameters(), 0.5)
            optimiser.step()
            total += loss.detach().item() * len(batch)
            value_total += value_loss.detach().item() * len(batch)
            with torch.no_grad():
                correct += int(ok.gather(1, logits.argmax(dim=1, keepdim=True)).sum())
            seen += len(batch)
        print(f"    epoch {epoch + 1}/{epochs}  loss {total / seen:.4f}  "
              f"value {value_total / seen:.4f}  train agreement {100 * correct / seen:.1f}%")


def _score(policy, data, test_rows, args, device) -> dict:
    """Held-out agreement, overall and on the decisions that decide games.

    The decisive line is the gate. The aggregate one passed a clone that then declined 47.5% of
    its unanswerable wins, because those positions were 0.16% of its decisions and an average
    cannot see 0.16%.
    """
    observations, actions, masks, _returns, _game_of, margins, accept = data
    scored = agreement.score(policy, observations[test_rows], actions[test_rows],
                             masks[test_rows], device=device, batch=args.bc_batch,
                             accept=accept[test_rows])
    decisive = test_rows[margins[test_rows] >= args.decisive]
    scored["decisive"] = agreement.score(
        policy, observations[decisive], actions[decisive], masks[decisive],
        device=device, batch=args.bc_batch, accept=accept[decisive]) if len(decisive) else None
    return scored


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
    aggregate = dataset.Aggregate(total_games * ROWS_PER_GAME, path=scratch, dtype=store)
    gigabytes = total_games * ROWS_PER_GAME * obs.size() * np.dtype(store).itemsize / 1e9
    print(f"observations: {'disk ' + str(scratch) if scratch else 'RAM'}, "
          f"{np.dtype(store).name}, {gigabytes:.1f} GB")
    scored: dict = {}
    collected = 0

    for round_number in range(args.rounds):
        later = round_number > 0
        games = args.dagger_games if later else args.games
        driver = str(checkpoint) if later else None
        who = (f"the STUDENT, labelled by {args.teacher}" if later
               else f"{args.teacher} ({args.tie_break} ties)")
        print(f"\nROUND {round_number + 1}/{args.rounds} -- {games} games driven by {who}")
        added = aggregate.add(*teacher.collect(
            games, args.jobs, counts, args.seed + 100_000 * round_number, args.gamma,
            args.tie_break, driver=driver, first_game=collected, teacher=args.teacher))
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
        "decisive_above": args.decisive,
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
    parser.add_argument("--decisive", type=float, default=50.0,
                        help="score margin above which a decision is scored separately. 50 clears "
                             "a creature kill (60) and a Harvester kill (1000) while leaving "
                             "ordinary play below it")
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
