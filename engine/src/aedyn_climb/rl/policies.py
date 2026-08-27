"""Opponents: the things that can occupy the other seat.

Two languages meet here and neither is made to learn the other's. The heuristic bots speak
**envelopes** -- `(view, legal, player) -> envelope` -- because that is what `bots.match` has
always handed them. A trained agent speaks **indices**, because that is what a policy head emits.
Rather than convert one into the other, both are wrapped as an `Opponent` that knows how to take
its own turn, and the conversion happens once, here.

Every opponent receives `match.view(player)` and never the god state. That is the same rule the
Phase 4 bots follow, and it is what makes a training run double as a redaction test.

The pool is the answer to strategy collapse: an agent trained only against its current self
learns to beat that one opponent. Random and greedy start in the pool deliberately -- they are
free, they are the published Phase 4 baseline, and an agent that cannot beat them has not learned
anything worth measuring.
"""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any, Callable, Protocol

import numpy as np

from ..bots import POLICIES
from . import observation as obs
from .env import Match


class Opponent(Protocol):
    """Something that can take one turn. It is handed the match because only the match knows
    whose turn it is; it is expected to read `view(player)` and nothing else."""

    name: str

    def act(self, match: Match) -> None: ...


class BotOpponent:
    """A heuristic bot, in its own language."""

    def __init__(self, name: str, seed: int) -> None:
        self.name = name
        self._bot = POLICIES[name](seed)

    def act(self, match: Match) -> None:
        player = match.player_to_act()
        envelope = self._bot(match.view(player), match.legal(), player)
        match.step_envelope(envelope)


class ModelOpponent:
    """A frozen checkpoint. Deterministic by default, because a pool member that wanders is a
    moving target rather than a fixed opponent to measure against."""

    def __init__(self, model: Any, name: str, deterministic: bool = True) -> None:
        self.name = name
        self._model = model
        self._deterministic = deterministic

    def act(self, match: Match) -> None:
        player = match.player_to_act()
        vector = obs.encode(match.view(player))
        mask = np.array(match.mask(), dtype=bool)
        index, _ = self._model.predict(vector, action_masks=mask,
                                       deterministic=self._deterministic)
        match.step(int(index))


class RandomIndexOpponent:
    """Uniform over the mask. Not the same thing as `BotOpponent("random")`: that one is uniform
    over the ENVELOPES the engine listed, this one is uniform over the canonical indices. They
    agree exactly, because `offered_paths` already removed the duplicate routes that used to make
    the two differ -- and the test asserts it, since a divergence would mean the space had
    reacquired redundancy."""

    name = "random-index"

    def __init__(self, seed: int) -> None:
        self._rng = random.Random(seed)

    def act(self, match: Match) -> None:
        offered = sorted(match.indices())
        match.step(offered[self._rng.randrange(len(offered))])


class Pool:
    """The opponents a training run draws from, sampled fresh each episode."""

    def __init__(self, members: list[Callable[[int], Opponent]], seed: int = 0) -> None:
        if not members:
            raise ValueError("an empty pool leaves nobody in the other seat")
        self._members = members
        self._rng = random.Random(seed)

    def sample(self) -> Opponent:
        make = self._members[self._rng.randrange(len(self._members))]
        return make(self._rng.randrange(1 << 30))

    def add_checkpoint(self, path: Path, loader: Callable[[Path], Any]) -> None:
        """Freeze the current agent into the pool. The checkpoint is loaded once and reused; a
        pool member that reloaded from disk each episode would make a training run's speed depend
        on how many times it had checkpointed."""
        model = loader(path)
        name = path.stem
        self._members.append(lambda seed: ModelOpponent(model, name))

    def __len__(self) -> int:
        return len(self._members)

    @property
    def names(self) -> list[str]:
        return [member(0).name for member in self._members]


def baseline_pool(seed: int = 0) -> Pool:
    """Where a run starts: the two published Phase 4 bots.

    Random finds nothing about play and everything about legality; greedy is the bot
    `greedy_bot.py` nominates as "the baseline the Phase 6 policy has to beat to have learned
    anything". Beating it is the sanity gate before any balance number is trusted.
    """
    return Pool([
        lambda s: BotOpponent("random", s),
        lambda s: BotOpponent("greedy", s),
    ], seed=seed)
