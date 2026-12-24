"""Train a policy by masked self-play.

    python engine/tools/train.py --steps 2000000 --run baseline

**The bag is held fixed** (7 Provisions / 3 creatures by default). That is `CLAUDE.md`'s one
variable at a time applied to the agent itself, and it is the same constant Phase 4 held, so the
result is comparable to the published greedy baseline rather than being a fresh start. Q26's
sweep is `--from` fine-tunes at equal `--steps`, one per ratio -- an agent trained only on 7/3 and
then *evaluated* on 5/5 is out of distribution and would lose for reasons that have nothing to do
with the bag.

**The opponent pool grows during the run.** Every `--snapshot-every` steps the current policy is
frozen and added, which is the roadmap's answer to strategy collapse: an agent that only ever
plays its current self learns to beat exactly one opponent. Random and greedy start in the pool
because they are free and because greedy is the published baseline the policy has to beat to have
learned anything.

Throughput is bounded by the ENGINE, not the network -- `apply` deep-copies the state, which is
hard rule 4 being paid for -- so the useful knob is `--envs`, not the GPU.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import cards, setup as game_setup  # noqa: E402
from aedyn_climb.rl import manifest, networks  # noqa: E402
from aedyn_climb.rl.checkpoint import load_for_play  # noqa: E402
from aedyn_climb.rl.gym_env import make_env  # noqa: E402
from aedyn_climb.rl.policies import DEFAULT_BASELINES, baseline_pool  # noqa: E402

RUNS_DIR = REPO_ROOT / "engine" / "data" / "runs"


def ordered_pairs() -> list[tuple[str, str]]:
    """Every ordered pair of the twelve playable Harvesters, mirrors included -- the same
    round-robin `selfplay.py` runs, so a trained agent's matrix lines up cell for cell with the
    Phase 4 baseline."""
    harvesters = game_setup.playable_harvesters()
    return [(a, b) for a in harvesters for b in harvesters]


def bag_counts(ratio: str) -> dict[str, int] | None:
    """A bag written as `fruits/creatures`, e.g. `7/3`. None means the engine's default.

    Counts rather than card ids, because `check_bag` requires a bag to hold the HARVESTER'S OWN
    faction -- so the ratio is the choice and the cards follow from who is playing. The
    composition being an input at all is Q26: a bag a player chooses cannot be expressed by
    editing each card's `copies`.
    """
    if ratio in ("default", ""):
        return None
    fruits, creatures = (int(part) for part in ratio.split("/"))
    if fruits + creatures != game_setup.BAG_SIZE:
        raise SystemExit(f"a bag holds {game_setup.BAG_SIZE} cards; {ratio} is "
                         f"{fruits + creatures}")
    return {"fruit": fruits, "creature": creatures}


def build(args: argparse.Namespace):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

    counts = bag_counts(args.bag)
    pool = baseline_pool(args.seed, baseline_share=args.baseline_share,
                         names=tuple(args.baselines), max_checkpoints=args.pool_checkpoints)
    # A fine-tune keeps the network it started with, so the checkpoint decides, not the flag.
    encoder = (networks.encoder_for_model(load_for_play(args.start_from)) if args.start_from
               else networks.encoder_for_network(args.network))
    factory = make_env(ordered_pairs(), pool=pool, bag_counts=counts, seed=args.seed,
                       encoder=encoder.name)
    maker = SubprocVecEnv if args.envs > 1 else DummyVecEnv
    envs = maker([factory for _ in range(max(args.envs, 1))])

    if args.start_from:
        model = MaskablePPO.load(args.start_from, env=envs, device=args.device)
        model.set_env(envs)
        # `load` does not carry the logging destination, so every fine-tune ran blind until this
        # was noticed -- and a fine-tune is exactly the run whose curve you want, because it is
        # the one that can go DOWN. Re-attached explicitly.
        model.tensorboard_log = str(RUNS_DIR / args.run / "tb")
        model._logger = None
        _apply_hyperparameters(model, args)
    else:
        policy, policy_kwargs = networks.policy_for(args.network)
        model = MaskablePPO(
            policy, envs, verbose=1, device=args.device, seed=args.seed,
            n_steps=args.rollout, batch_size=args.batch, learning_rate=rate_at(args, 0),
            gamma=args.gamma, ent_coef=args.entropy, n_epochs=args.n_epochs,
            target_kl=args.target_kl,
            policy_kwargs=policy_kwargs,
            tensorboard_log=str(RUNS_DIR / args.run / "tb"),
        )
    return model, envs, pool, counts


class ConstantRate:
    """A learning rate SB3 can call and `model.save()` can pickle.

    It exists because a lambda closing over the model cannot be saved. `save()` cloudpickles the
    algorithm's `__dict__`, `lr_schedule` is in it, a closure over `model` drags in `model.env`,
    and a `SubprocVecEnv` holds multiprocessing handles -- so the first checkpoint dies with
    "Pickling an AuthenticationString object is disallowed". That is not a hypothetical: it killed
    a ten-million-step run forty minutes in, at the first save, having trained perfectly until
    then. A module-level class pickles by reference and carries only a float.
    """

    def __init__(self, value: float) -> None:
        self.value = value

    def __call__(self, _progress_remaining: float) -> float:
        return self.value


def rate_at(args: argparse.Namespace, done: int) -> float:
    """The learning rate `done` steps into the run.

    **Decayed against the whole budget, which SB3 cannot do for us here.** `run()` calls `learn()`
    once per snapshot interval so it can freeze a checkpoint in between, and SB3 measures progress
    within each call -- with `reset_num_timesteps=False` it sets that call's total to
    `already_done + this_chunk`. A "linear" schedule therefore sawtooths: the first million falls
    to zero, the second starts at half, the tenth starts at a tenth and decays to nothing. Caught
    at 1.4M steps reading 3.2e-5 where a real decay gives 8.6e-5.

    So the rate is computed here and installed fresh before each chunk: piecewise constant across
    the run, one step per snapshot interval, which is close enough to linear and picklable.
    Floored at 5% rather than 0, because a run whose last stretch sits at exactly zero is burning
    the GPU.
    """
    if args.lr_schedule == "constant":
        return args.lr
    return args.lr * max(0.05, 1.0 - done / max(args.steps, 1))


def _apply_hyperparameters(model, args: argparse.Namespace) -> None:
    """Put the command line back in charge of a resumed model.

    **`MaskablePPO.load` restores the hyper-parameters saved INSIDE the checkpoint** and ignores
    everything passed alongside it. So `--lr`, `--gamma` and `--entropy` did nothing on a
    fine-tune -- while `run()` wrote them into the manifest regardless, which is worse than doing
    nothing: the manifest recorded settings the run never used, and a tuning experiment read off
    it would have concluded the opposite of the truth.

    Verified on `cloned3/final.zip`: straight after `load` it reports lr 3e-4, gamma 0.999,
    `target_kl` None -- the values it was SAVED with, not the ones asked for.

    `lr_schedule` rather than `learning_rate` is the field that bites: SB3 reads the schedule at
    the top of every update and pushes the result into the optimiser, so setting only the scalar
    would leave the old rate in force.
    """
    model.learning_rate = args.lr
    model.lr_schedule = ConstantRate(rate_at(args, 0))
    model.gamma = args.gamma
    model.ent_coef = args.entropy
    model.n_epochs = args.n_epochs
    model.target_kl = args.target_kl


def run(args: argparse.Namespace) -> int:
    out = RUNS_DIR / args.run
    out.mkdir(parents=True, exist_ok=True)
    model, envs, pool, counts = build(args)

    # Read back OFF THE MODEL, never off the arguments. A manifest that records what was asked
    # for rather than what took effect is how the fine-tune bug above stayed invisible for
    # 11.3M steps.
    config = {
        "network": networks.network_of(model),
        "steps": args.steps, "envs": args.envs, "bag": args.bag, "seed": args.seed,
        "rollout": args.rollout, "batch": args.batch,
        "lr": args.lr, "lr_schedule": args.lr_schedule,
        "gamma": model.gamma, "entropy": model.ent_coef, "n_epochs": model.n_epochs,
        "target_kl": model.target_kl, "device": args.device,
        "snapshot_every": args.snapshot_every, "baseline_share": args.baseline_share,
        "baselines": list(args.baselines), "pool_checkpoints": args.pool_checkpoints,
        # The PARENT's pool. It is the workers' pools that play, and they only grow when
        # --pool-checkpoints is set; recording this without that caveat is what made every
        # earlier manifest claim an eleven-member pool that never existed.
        "pool_at_start": pool.names,
        "bag_counts": counts,
    }
    record = manifest.build(run_id=args.run, kind="finetune" if args.start_from else "baseline",
                            config=config, parent=args.start_from,
                            observation_size=model.observation_space.shape[0])
    manifest.write(out / "manifest.json", record)
    print(f"card set {record['card_set_hash']}  git {record['git_sha']}"
          f"{' (dirty)' if record['git_dirty'] else ''}")
    print(f"action space {record['action_space']}, observation {record['observation_size']}")
    print(f"lr {config['lr']:g} ({args.lr_schedule})  gamma {config['gamma']}  "
          f"entropy {config['entropy']}  n_epochs {config['n_epochs']}  "
          f"target_kl {config['target_kl']}")
    # Spelled out, because "founders ['greedy'], baseline share 0.5" reads like a 50/50 split and
    # is not one: `baseline_share` only divides anything once frozen past selves exist to compete
    # with the founders, and none are added unless --pool-checkpoints asks for them.
    if args.pool_checkpoints:
        print(f"opponents: {pool.names} at {100 * args.baseline_share:.0f}% of episodes, "
              f"and up to {args.pool_checkpoints} frozen past selves at the rest")
    else:
        share = 100 // max(len(pool.names), 1)
        print(f"opponents: {pool.names} only, {share}% of episodes each "
              f"(--pool-checkpoints is 0, so baseline share does nothing)")

    started = time.time()
    done = 0
    chunk = args.snapshot_every if args.snapshot_every > 0 else args.steps
    while done < args.steps:
        this = min(chunk, args.steps - done)
        # Installed fresh each chunk, because SB3's own progress is per-call. See `rate_at`.
        model.lr_schedule = ConstantRate(rate_at(args, done))
        model.learn(total_timesteps=this, reset_num_timesteps=False,
                    progress_bar=args.progress)
        done += this
        checkpoint = out / f"step_{done}.zip"
        model.save(checkpoint)
        if args.snapshot_every > 0 and args.pool_checkpoints and done < args.steps:
            # Freeze this policy into the pool it will keep training against -- IN THE WORKERS.
            # Calling `pool.add_checkpoint` here instead would mutate this process's copy and
            # reach no environment at all, which is what every earlier run did while reporting a
            # growing pool. `env_method` runs it inside each worker, so each loads its own copy;
            # that cost is why `--pool-checkpoints` is opt-in and capped.
            names = envs.env_method("add_pool_checkpoint", str(checkpoint))
            print(f"  pool in the workers is now: {names[0]}")
        elapsed = time.time() - started
        print(f"  {done}/{args.steps} steps, {done / max(elapsed, 1e-9):.0f}/s")

    final = out / "final.zip"
    model.save(final)
    record["config"]["pool_at_end"] = pool.names
    record["config"]["wall_seconds"] = round(time.time() - started, 1)
    manifest.write(out / "manifest.json", record)
    envs.close()
    print(f"\nwrote {final}")
    print(f"manifest {out / 'manifest.json'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", default="baseline", help="name of the run directory")
    parser.add_argument("--steps", type=int, default=2_000_000)
    parser.add_argument("--envs", type=int, default=12,
                        help="parallel games; throughput is engine-bound, so this is the knob")
    parser.add_argument("--bag", default="7/3",
                        help="fruits/creatures, held FIXED for the run; 'default' for the "
                             "engine's own")
    parser.add_argument("--network", default=networks.DEFAULT, choices=networks.NETWORKS,
                        help="what a NEW model sees and how it rates moves; see rl/networks.py. "
                             "Ignored with --start-from, where the checkpoint decides")
    parser.add_argument("--start-from", dest="start_from", default=None,
                        help="a checkpoint to fine-tune, which is how Q26's equal-budget sweep "
                             "stays a comparison rather than three unrelated runs")
    parser.add_argument("--baselines", nargs="+", default=list(DEFAULT_BASELINES),
                        help="which published bots found the pool. Drop `random` on a fine-tune: "
                             "it takes a quarter of every run and the agent already beats it 95%% "
                             "of the time, so those episodes carry almost no gradient")
    parser.add_argument("--pool-checkpoints", type=int, default=0,
                        help="how many frozen past selves each worker keeps as opponents. 0 -- "
                             "the default, and what every run before this actually did -- means "
                             "the founding bots only. Each checkpoint is loaded once PER WORKER, "
                             "so 24 envs times a 172 MB model is four gigabytes apiece")
    parser.add_argument("--baseline-share", type=float, default=0.5,
                        help="fraction of episodes played against random and greedy rather than "
                             "against frozen checkpoints. A uniform pool dilutes greedy to 1/N "
                             "and the agent learns to beat its own past selves instead")
    parser.add_argument("--snapshot-every", type=int, default=250_000,
                        help="freeze the policy into the opponent pool this often; 0 disables")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--rollout", type=int, default=512)
    parser.add_argument("--batch", type=int, default=1024)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--gamma", type=float, default=0.999,
                        help="high: the reward is sparse and terminal, so credit has to travel "
                             "the length of a game")
    parser.add_argument("--entropy", type=float, default=0.01)
    parser.add_argument("--lr-schedule", default="constant", choices=("constant", "linear"),
                        help="`linear` decays the rate to zero across the run. Worth having on a "
                             "fine-tune, where the late updates are the ones that should be small")
    parser.add_argument("--n-epochs", type=int, default=10,
                        help="passes PPO makes over each rollout")
    parser.add_argument("--target-kl", type=float, default=None,
                        help="stop an update early once the policy has moved this far. The leash "
                             "a fine-tune wants: without one, PPO can lurch far enough in a "
                             "single update to undo what was cloned. ~0.02 is a normal value")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--progress", action="store_true")
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
