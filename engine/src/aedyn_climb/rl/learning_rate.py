"""How fast a run learns, and how that falls off towards its end. Used by `tools/train.py`."""

from __future__ import annotations

import argparse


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
