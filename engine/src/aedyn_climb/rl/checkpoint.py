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
