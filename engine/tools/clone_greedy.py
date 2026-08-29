"""Teach a fresh policy to imitate the greedy bot, before PPO ever runs.

    python engine/tools/clone_greedy.py --games 3000 --epochs 12 --run cloned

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

The ceiling is greedy, by construction, and that is the point. Greedy is the gate; a clone that
matches it starts the search at the bar instead of forty points below it.

**The critic is cloned too, and the first attempt proved why it has to be.** Cloning only the
actor produced a 45.6% policy that PPO then made WORSE -- 38.4% after half a million steps, 40.2%
after three million. An immediate collapse followed by a partial recovery is the signature of a
value function that starts as noise: an advantage is `return - V(s)`, so a random critic turns the
first updates into large gradients in arbitrary directions, and the cloned policy is destroyed
before the critic catches up to it.

So the value head is fitted here as well, on the discounted outcome of the game each decision came
from, from the ACTING seat's point of view. It costs one more pass over data already collected,
and it is what makes the hand-off to PPO a continuation rather than a restart.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

import numpy as np  # noqa: E402

from aedyn_climb.rl import action_index as ai, agreement, manifest, teacher  # noqa: E402

RUNS_DIR = REPO_ROOT / "engine" / "data" / "runs"


def train(args: argparse.Namespace) -> int:
    import torch
    from torch import nn
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from aedyn_climb.rl.gym_env import make_env
    from aedyn_climb.rl.policies import baseline_pool

    counts = None if args.bag in ("default", "") else {
        "fruit": int(args.bag.split("/")[0]), "creature": int(args.bag.split("/")[1])}

    print(f"collecting {args.games} greedy games (tie-break: {args.tie_break}) ...")
    observations, actions, masks, returns, game_of, margins = teacher.collect(
        args.games, args.jobs, counts, args.seed, args.gamma, args.tie_break)
    weights = teacher.weights(margins, args.margin_weight)
    print(f"{len(actions)} decisions from {args.games} games")

    train_rows, test_rows = teacher.split(game_of, args.holdout, args.seed)
    print(f"{len(train_rows)} to train on, {len(test_rows)} held out "
          f"({100 * args.holdout:.0f}% of games)")

    envs = DummyVecEnv([make_env(teacher.ordered_pairs(), pool=baseline_pool(args.seed),
                                 bag_counts=counts, seed=args.seed)])
    model = MaskablePPO("MlpPolicy", envs, device=args.device, seed=args.seed,
                        n_steps=args.rollout, batch_size=args.batch, learning_rate=args.lr,
                        gamma=args.gamma, ent_coef=args.entropy,
                        policy_kwargs={"net_arch": [512, 512]})
    policy = model.policy
    device = model.device
    optimiser = torch.optim.Adam(policy.parameters(), lr=args.bc_lr)
    loss_fn = nn.CrossEntropyLoss(reduction="none")
    value_loss_fn = nn.MSELoss()
    width = ai.space_size()

    order = train_rows.copy()
    for epoch in range(args.epochs):
        np.random.default_rng(epoch).shuffle(order)
        total, correct, seen, value_total = 0.0, 0, 0, 0.0
        for start in range(0, len(order), args.bc_batch):
            batch = order[start:start + args.bc_batch]
            x = torch.as_tensor(observations[batch], device=device)
            y = torch.as_tensor(actions[batch], device=device)
            m = torch.as_tensor(np.unpackbits(masks[batch], axis=1)[:, :width].astype(np.bool_),
                                device=device)
            g = torch.as_tensor(returns[batch], device=device)
            w = torch.as_tensor(weights[batch], device=device)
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
            # decision as equally worth getting right, and they are nothing like equal: a clone at
            # 94.4% agreement still declined 47.5% of its unanswerable wins, because those were
            # 0.16% of its decisions and an average cannot see 0.16%. The weight is greedy's own
            # score margin, so a lethal outweighs a choice between interchangeable Provisions
            # rather than being drowned by a hundred thousand of them.
            actor_loss = (loss_fn(logits, y) * w).sum() / w.sum()
            # One optimiser over both heads: the critic has to arrive WITH the
            # actor, or PPO's first updates destroy what was just cloned.
            loss = actor_loss + args.value_weight * value_loss
            optimiser.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(policy.parameters(), 0.5)
            optimiser.step()
            total += loss.detach().item() * len(batch)
            value_total += value_loss.detach().item() * len(batch)
            with torch.no_grad():
                correct += int((logits.argmax(dim=1) == y).sum())
            seen += len(batch)
        print(f"  epoch {epoch + 1}/{args.epochs}  loss {total / seen:.4f}  "
              f"value {value_total / seen:.4f}  "
              f"train agreement {100 * correct / seen:.1f}%")

    # The number that counts, on games the network has never seen. The per-epoch figure above is
    # measured on the batches it just fitted, so it is always the optimistic one.
    scored = agreement.score(policy, observations[test_rows], actions[test_rows],
                             masks[test_rows], device=device, batch=args.bc_batch)
    # The decisions that DECIDE games, scored on their own. This is the gate that matters: the
    # aggregate one passed a clone which then declined 47.5% of the unanswerable wins it was
    # offered, because those positions were 0.16% of its decisions.
    decisive = test_rows[margins[test_rows] >= args.decisive]
    scored["decisive"] = agreement.score(
        policy, observations[decisive], actions[decisive], masks[decisive],
        device=device, batch=args.bc_batch) if len(decisive) else None
    print("\nHELD OUT -- the gate:")
    print(agreement.report(scored))
    reading = (scored["decisive"] or scored)["exact"]
    if reading < args.gate:
        print(f"\n  BELOW THE GATE ({100 * args.gate:.0f}% exact where the margin says it"
              " mattered).\n  A clone that misses the moves which decide games starts PPO below"
              " the bar\n  instead of at it, and no training budget fixes a bad starting point."
              "\n  Saved anyway, so it can be inspected.", file=sys.stderr)

    out = RUNS_DIR / args.run
    out.mkdir(parents=True, exist_ok=True)
    model.save(out / "final.zip")
    record = manifest.build(run_id=args.run, kind="behaviour_clone", config={
        "games": args.games, "decisions": int(len(actions)), "epochs": args.epochs,
        "bc_lr": args.bc_lr, "bc_batch": args.bc_batch, "bag": args.bag, "seed": args.seed,
        "teacher": "greedy", "tie_break": args.tie_break, "value_weight": args.value_weight,
        "holdout": args.holdout, "margin_weight": args.margin_weight,
        "decisive_above": args.decisive,
        # Written down rather than printed. A checkpoint whose quality lives only in a terminal
        # that has since been closed cannot be compared against the next one.
        "held_out": scored,
    })
    manifest.write(out / "manifest.json", record)
    envs.close()
    print(f"\nwrote {out / 'final.zip'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", default="cloned")
    parser.add_argument("--games", type=int, default=3000)
    parser.add_argument("--jobs", type=int, default=0)
    parser.add_argument("--epochs", type=int, default=12)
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
