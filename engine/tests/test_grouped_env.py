"""Games sharing a process must play exactly as they would with a process each."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("stable_baselines3")
from stable_baselines3.common.vec_env import DummyVecEnv  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from aedyn_climb.rl.grouped_env import GroupedVecEnv  # noqa: E402
from aedyn_climb.rl.gym_env import make_env  # noqa: E402

PAIRS = [("nobb_apprentice", "bronn"), ("ember", "tharo")]


def test_grouped_games_match_separate_ones_step_for_step() -> None:
    """Five games on two processes, so the groups are uneven. A low turn cap makes several
    episodes end inside the test, which covers the automatic reset too."""
    factory = make_env(PAIRS, turn_cap=4, encoder="cards")
    grouped, plain = GroupedVecEnv([factory] * 5, workers=2), DummyVecEnv([factory] * 5)
    try:
        chooser, ended = np.random.default_rng(0), 0
        for envs in (grouped, plain):
            envs.seed(7)
        assert np.array_equal(grouped.reset(), plain.reset())
        for _ in range(60):
            masks = np.stack(plain.env_method("action_masks"))
            assert np.array_equal(np.stack(grouped.env_method("action_masks")), masks)
            actions = np.array([chooser.choice(np.flatnonzero(mask)) for mask in masks])
            ours, theirs = grouped.step(actions), plain.step(actions)
            for mine, expected in zip(ours[:3], theirs[:3]):
                assert np.array_equal(mine, expected)
            for mine, expected in zip(ours[3], theirs[3]):
                assert mine["TimeLimit.truncated"] == expected["TimeLimit.truncated"]
                if "terminal_observation" in expected:
                    ended += 1
                    assert np.array_equal(mine["terminal_observation"],
                                          expected["terminal_observation"])
        assert ended, "no episode ended, so the automatic reset was never compared"
        assert grouped.has_attr("action_masks") and not grouped.has_attr("no_such_thing")
        # Answers come back in the order asked for, across both processes.
        assert grouped.get_attr("seat", indices=[4, 0]) == plain.get_attr("seat", indices=[4, 0])
    finally:
        grouped.close()
        plain.close()


def test_games_in_one_process_keep_different_past_selves(tmp_path) -> None:
    """Games in one process share a pool and each reports the same new checkpoint. It must count
    once: counted per game, the newest version filled every place and pushed the older ones out."""
    from aedyn_climb.rl import networks
    from aedyn_climb.rl.policies import baseline_pool
    from sb3_contrib import MaskablePPO

    pool = baseline_pool(1, names=("greedy",), max_checkpoints=2)
    factory = make_env(PAIRS, pool=pool, encoder="cards")
    policy, kwargs = networks.policy_for("cards")
    model = MaskablePPO(policy, DummyVecEnv([factory]), policy_kwargs=kwargs, device="cpu",
                        n_steps=8, batch_size=8)
    grouped = GroupedVecEnv([factory] * 4, workers=2)
    try:
        for step in (1, 2, 3):
            model.save(tmp_path / f"step_{step}.zip")
            names = grouped.env_method("add_pool_checkpoint", str(tmp_path / f"step_{step}.zip"))
        assert names == ["greedy,step_2,step_3"] * 4
    finally:
        grouped.close()
