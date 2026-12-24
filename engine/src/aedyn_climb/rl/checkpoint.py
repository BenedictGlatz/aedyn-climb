"""Loading a saved policy to PLAY with, rather than to carry on training.

`MaskablePPO.load` restores everything a run needs to resume, and one of those things is the
rollout buffer -- the scratch space PPO fills with experience between updates. It is sized from
the settings stored in the checkpoint, so a run trained with 24 environments and a 512-step
rollout rebuilds it at that size no matter what the loader intends to do next:

    observations   512 x 24 x 8,259 floats  =  387 MiB
    action masks   512 x 24 x 10,509 floats =  493 MiB

**880 MiB per load, for a buffer that is never written to unless `learn()` is called.** Nothing
that only calls `predict` touches it. Sixteen evaluation workers each paid it, which is 14 GB on a
34 GB machine, and the 20M evaluation died of exactly that: `BrokenProcessPool`, with
`numpy._core._exceptions._ArrayMemoryError: Unable to allocate 387. MiB` underneath it. The
identical evaluation had passed the night before with the same checkpoint size -- it was never
comfortable, only lucky about what else was open.

`load_for_play` overrides the two numbers that size the buffer, and nothing else. The weights come
back byte-identical (asserted in `test_checkpoint.py`); the buffer arrives at 0.1 MiB.

**This is also what makes an opponent league affordable.** Holding three frozen past selves across
24 training workers costs 72 loads, which at 880 MiB each is not a thing this machine can do and
at 0.1 MiB is free.

Use `MaskablePPO.load` directly only where training actually resumes -- `train.py --start-from`,
which needs the real buffer.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

#: A rollout buffer cannot be zero-sized, so this is the smallest one that constructs. It is never
#: filled: `predict` reads the policy network and leaves the buffer alone.
IDLE_ROLLOUT = {"n_steps": 1, "n_envs": 1}


def load_for_play(path: str | Path, device: str = "cpu") -> Any:
    """A checkpoint's policy, without the training scratch space that comes with it.

    `device` defaults to the CPU because that is right for every caller here: inference is one
    small forward pass per action, and the round trip to a GPU costs more than the arithmetic it
    saves. `eval_agent` and `measure_clone` still expose `--device` for a larger policy later.
    """
    from sb3_contrib import MaskablePPO

    return MaskablePPO.load(str(path), device=device, **IDLE_ROLLOUT)


def single_threaded() -> None:
    """Stop this process from trying to use every core, which is how a worker should behave.

    Torch defaults to spreading one forward pass across all physical cores. That is right for a
    lone process doing big batches and wrong for everything here: a decision is ONE observation
    through a 512x512 MLP, far too small to divide up, and the parallelism that matters is the
    sixteen worker PROCESSES playing sixteen games at once. Left alone, each of those sixteen asks
    for every core, and they spend their time contending for cores instead of using them.

    Measured on the 144-game self-play evaluation: **313 seconds down to 75**, a 4.2x speedup for
    one line of setup. Call it in a worker initializer, before the model is loaded.

    It is deliberately NOT called by `load_for_play`. Thread count is process-wide state and a
    function named "load" should not quietly rewrite it -- `agreement.score` loads a model in a
    single process and then does batches of 1,024, which is exactly the case that wants the cores.
    """
    import torch

    torch.set_num_threads(1)
