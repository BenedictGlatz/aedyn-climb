"""Seeded randomness, counted.

Hard rule 3: the engine is deterministic given a seed, and every game replays from
`(seed, action_log)`. The state carries `rng.seed` and `rng.draws` rather than a live generator,
so a snapshot resumes exactly rather than only replaying from turn one -- which is what a bug
report attached to a mid-game state needs.

The generator is therefore *reconstructed* from `(seed, draws)` every time it is used: seed a
`random.Random`, burn `draws` values, take what is wanted, and write the new count back. Slower
than keeping one generator alive, and it is the only arrangement in which the number in the
state is the truth rather than a hopeful annotation.

A future C# port depends on this too, which is why the primitive is `randrange`-free: every
draw here is one `random()` float turned into an index by the same arithmetic, so the sequence
can be reproduced by any language with the same Mersenne Twister rather than by matching
CPython's `randrange` rejection sampling.
"""

from __future__ import annotations

import random
from typing import Any, TypeVar

T = TypeVar("T")


def _generator(seed: int, draws: int) -> random.Random:
    gen = random.Random(seed)
    for _ in range(draws):
        gen.random()
    return gen


def new_rng(seed: int) -> dict[str, int]:
    return {"seed": seed, "draws": 0}


def shuffled(rng: dict[str, int], items: list[T]) -> list[T]:
    """Fisher-Yates, using one float per swap so `draws` counts exactly the numbers consumed.

    Takes the list and returns a new one; the caller writes the result back. `rng` is mutated in
    place because it is a field of the state the caller already owns -- the purity hard rule 4
    asks for is at the `apply()` boundary, not inside it.
    """
    out = list(items)
    for i in range(len(out) - 1, 0, -1):
        j = _index(rng, i + 1)
        out[i], out[j] = out[j], out[i]
    return out


def _index(rng: dict[str, int], upper: int) -> int:
    """One draw, turned into `0 <= n < upper`."""
    gen = _generator(rng["seed"], rng["draws"])
    value = int(gen.random() * upper)
    rng["draws"] += 1
    # `random()` can in principle return a value that rounds up at the boundary; clamping is
    # cheaper than a rejection loop and keeps the draw count one-per-call, which is the property
    # `draws` exists to guarantee.
    return min(value, upper - 1)


def snapshot(rng: dict[str, int]) -> dict[str, int]:
    return {"seed": rng["seed"], "draws": rng["draws"]}


def equal(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return left["seed"] == right["seed"] and left["draws"] == right["draws"]
