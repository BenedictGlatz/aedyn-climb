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
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

import numpy as np  # noqa: E402

from aedyn_climb import cards, setup as game_setup  # noqa: E402
from aedyn_climb.bots.greedy_bot import GreedyBot  # noqa: E402
from aedyn_climb.bots.match import MatchSetup  # noqa: E402
from aedyn_climb.rl import agreement, manifest, observation as obs  # noqa: E402
from aedyn_climb.rl import action_index as ai  # noqa: E402
from aedyn_climb.rl.env import Match  # noqa: E402

RUNS_DIR = REPO_ROOT / "engine" / "data" / "runs"


def ordered_pairs() -> list[tuple[str, str]]:
    harvesters = game_setup.playable_harvesters()
    return [(a, b) for a in harvesters for b in harvesters]


def bags_for(pair: tuple[str, str], counts: dict[str, int] | None):
    if counts is None:
        return None
    return tuple(game_setup.starter_bag(cards.card(h)["faction"], counts) for h in pair)


def _collect_one(job: tuple) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """One greedy-vs-greedy game, as (observations, chosen index, mask) per decision.

    The mask is kept because the loss must only compete among LEGAL actions -- a policy scored
    against the 7,000 indices that were never on offer would spend its capacity learning what is
    illegal, which the mask already tells it for free at run time.
    """
    number, pair, seed, bags, gamma, tie_break = job
    setup = MatchSetup(seed=seed, harvesters=tuple(pair), starting_player=0,
                       bags=None if bags is None else tuple(list(b) for b in bags))
    match = Match(setup)
    bots = (GreedyBot(seed * 2, tie_break), GreedyBot(seed * 2 + 1, tie_break))
    rows_obs, rows_act, rows_mask, rows_player = [], [], [], []
    while not match.over and match.actions_taken < 3000:
        player = match.player_to_act()
        view = match.view(player)
        legal = match.legal()
        envelope = bots[player](view, legal, player)
        try:
            index = ai.encode(match.state, player, envelope["action"])
            table = match.indices()
        except Exception:  # noqa: BLE001 -- an unencodable offer costs this decision, not the game
            match.step_envelope(envelope)
            continue
        mask = np.zeros(ai.space_size(), dtype=bool)
        for offered in table:
            mask[offered] = True
        rows_obs.append(obs.encode(view).astype(np.float32))
        rows_act.append(index)
        rows_mask.append(np.packbits(mask))
        rows_player.append(player)
        match.step_envelope(envelope)
    if not rows_obs:
        return (np.zeros((0, obs.size()), np.float32), np.zeros(0, np.int64),
                np.zeros((0, (ai.space_size() + 7) // 8), np.uint8), np.zeros(0, np.float32))

    # The value target: what this decision was worth to the seat that made it. Sparse and
    # terminal, exactly as the environment pays it -- +1 or -1 at the end, discounted back by how
    # many of THAT seat's decisions were still to come. An unfinished game is worth zero to both,
    # never half a win, which is the same ruling Phase 4 made about win rates.
    returns = np.zeros(len(rows_player), dtype=np.float32)
    remaining = {0: 0, 1: 0}
    for i in range(len(rows_player) - 1, -1, -1):
        seat = rows_player[i]
        sign = 0.0 if match.winner is None else (1.0 if match.winner == seat else -1.0)
        returns[i] = sign * (gamma ** remaining[seat])
        remaining[seat] += 1
    return (np.stack(rows_obs), np.array(rows_act, dtype=np.int64), np.stack(rows_mask), returns)


def collect(games: int, jobs: int, counts: dict[str, int] | None, seed: int,
            gamma: float, tie_break: str = "first"):
    """Every decision from `games` teacher games, plus which GAME each decision came from.

    The game number is what makes an honest held-out split possible. Splitting by decision would
    put turn 4 of a game in the training set and turn 5 of the same game in the test set -- two
    nearly identical positions with the same answer -- and the test score would be measuring
    memorisation. Whole games go one side or the other.
    """
    from concurrent.futures import ProcessPoolExecutor

    pairs = ordered_pairs()
    work = [(n, list(pairs[n % len(pairs)]), seed + n,
             None if counts is None else [list(b) for b in bags_for(pairs[n % len(pairs)], counts)],
             gamma, tie_break)
            for n in range(games)]
    chunks_obs, chunks_act, chunks_mask, chunks_ret, chunks_game = [], [], [], [], []
    started = time.time()
    done = 0
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for number, (o, a, m, r) in enumerate(pool.map(_collect_one, work, chunksize=4)):
            if len(a):
                chunks_obs.append(o)
                chunks_act.append(a)
                chunks_mask.append(m)
                chunks_ret.append(r)
                chunks_game.append(np.full(len(a), number, dtype=np.int32))
            done += 1
            if done % 200 == 0:
                rows = sum(len(c) for c in chunks_act)
                print(f"  {done}/{games} games, {rows} decisions, "
                      f"{done / max(time.time() - started, 1e-9):.1f} games/s", file=sys.stderr)
    return (np.concatenate(chunks_obs), np.concatenate(chunks_act),
            np.concatenate(chunks_mask), np.concatenate(chunks_ret),
            np.concatenate(chunks_game))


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
    observations, actions, masks, returns, game_of = collect(
        args.games, args.jobs, counts, args.seed, args.gamma, args.tie_break)
    print(f"{len(actions)} decisions from {args.games} games")

    train_rows, test_rows = _split(game_of, args.holdout, args.seed)
    print(f"{len(train_rows)} to train on, {len(test_rows)} held out "
          f"({100 * args.holdout:.0f}% of games)")

    envs = DummyVecEnv([make_env(ordered_pairs(), pool=baseline_pool(args.seed),
                                 bag_counts=counts, seed=args.seed)])
    model = MaskablePPO("MlpPolicy", envs, device=args.device, seed=args.seed,
                        n_steps=args.rollout, batch_size=args.batch, learning_rate=args.lr,
                        gamma=args.gamma, ent_coef=args.entropy,
                        policy_kwargs={"net_arch": [512, 512]})
    policy = model.policy
    device = model.device
    optimiser = torch.optim.Adam(policy.parameters(), lr=args.bc_lr)
    loss_fn = nn.CrossEntropyLoss()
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
            # One optimiser over both heads: the critic has to arrive WITH the
            # actor, or PPO's first updates destroy what was just cloned.
            loss = loss_fn(logits, y) + args.value_weight * value_loss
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
    print("\nHELD OUT -- the gate:")
    print(agreement.report(scored))
    if scored["type"] < args.gate:
        print(f"\n  BELOW THE GATE ({100 * args.gate:.0f}% by type). A clone that cannot"
              " reproduce\n  greedy starts PPO below the bar instead of at it, and no training"
              " budget\n  fixes a bad starting point. Saved anyway, so it can be inspected.",
              file=sys.stderr)

    out = RUNS_DIR / args.run
    out.mkdir(parents=True, exist_ok=True)
    model.save(out / "final.zip")
    record = manifest.build(run_id=args.run, kind="behaviour_clone", config={
        "games": args.games, "decisions": int(len(actions)), "epochs": args.epochs,
        "bc_lr": args.bc_lr, "bc_batch": args.bc_batch, "bag": args.bag, "seed": args.seed,
        "teacher": "greedy", "tie_break": args.tie_break, "value_weight": args.value_weight,
        "holdout": args.holdout,
        # Written down rather than printed. A checkpoint whose quality lives only in a terminal
        # that has since been closed cannot be compared against the next one.
        "held_out": scored,
    })
    manifest.write(out / "manifest.json", record)
    envs.close()
    print(f"\nwrote {out / 'final.zip'}")
    return 0


def _split(game_of: np.ndarray, holdout: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Which rows train and which are held out, split by GAME rather than by decision.

    Two decisions from the same game are nearly the same position with nearly the same answer, so
    a decision-level split leaks the test set into the training set and reports memorisation as
    skill. Whole games go one side or the other.
    """
    games = np.unique(game_of)
    shuffled = np.random.default_rng(seed).permutation(games)
    count = max(1, int(round(len(games) * holdout)))
    is_held = np.isin(game_of, shuffled[:count])
    return np.nonzero(~is_held)[0], np.nonzero(is_held)[0]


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
                        help="by-type agreement below which the run says so loudly")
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
