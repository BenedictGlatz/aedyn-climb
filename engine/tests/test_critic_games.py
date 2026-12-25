"""The games a value net learns from: labels, both seats, and a trained checkpoint as the player."""

from __future__ import annotations

import numpy as np
import pytest

from aedyn_climb.rl import critic_games, value_net


#: Fixes the untrained network, whose habits decide which of the games below finish.
SEED = 1


def _check(result) -> None:
    rows, labels, turns = result
    assert rows.shape == (len(labels), value_net.input_size(True)) and len(turns) == len(labels)
    # Both seats of every kept position, and exactly one of them won.
    assert np.array_equal(labels[0::2], -labels[1::2])
    assert set(np.unique(labels)) == {-1.0, 1.0}


def test_a_bot_game_is_labelled_from_both_seats() -> None:
    _check(critic_games.collect_game((5, ["ember", "tharo"], "greedy", 6, True)))


def test_a_checkpoint_can_play_the_games_and_replays_them_from_the_seed(tmp_path) -> None:
    pytest.importorskip("sb3_contrib")
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from aedyn_climb.rl import networks
    from aedyn_climb.rl.gym_env import make_env

    policy, kwargs = networks.policy_for("cards")
    env = DummyVecEnv([make_env([("ember", "tharo")], encoder="cards")])
    MaskablePPO(policy, env, policy_kwargs=kwargs, device="cpu", n_steps=8,
                batch_size=8, seed=SEED).save(tmp_path / "model.zip")

    # An untrained network may stall one game, which gives no label. Not all of them, though.
    jobs = [(seed, ["ember", "tharo"], f"model:{tmp_path / 'model.zip'}", 6, True)
            for seed in range(3)]
    games = [critic_games.collect_game(job) for job in jobs]
    finished = [i for i, result in enumerate(games) if result is not None]
    assert finished
    _check(games[finished[0]])
    again = critic_games.collect_game(jobs[finished[0]])
    assert np.array_equal(games[finished[0]][0], again[0])
