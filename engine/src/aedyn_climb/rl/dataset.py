"""The growing DAgger dataset: one buffer, sized once, filled in place.

Separate from `teacher.py` because storing a dataset and collecting one are different jobs, and
this one is all arithmetic -- it plays no games and imports no engine.

The arithmetic is the whole design. An observation is 8,259 float32, so a row is 33 KB, a thousand
games is 7 GB, and `np.concatenate`-ing a new round onto an existing set needs BOTH copies alive at
once. On a machine with 17 GB free that caps aggregation at about one round, which is no
aggregation at all.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from . import action_index as ai, observation as obs


class Aggregate:
    """The growing DAgger dataset, in a buffer big enough for every round from the start.

    Not a list of arrays and not repeated `np.concatenate`, and the reason is arithmetic rather
    than taste. An observation is 8,259 float32 -- 33 KB -- so a thousand games is 7 GB, and
    concatenating a new round onto an existing set needs BOTH copies alive at once. On a machine
    with 17 GB free that caps aggregation at about one round. Sized once and filled in place, the
    peak is the buffer plus the round being added.

    **`dtype=np.float16` is the cheap way to raise the cap.** Every plane is scaled to roughly
    0..1 on purpose and half precision carries ~3 decimal digits there, so it halves the row for a
    rounding error nothing downstream can detect. **`path` puts the observations in a file
    instead**, which lifts the cap further and is NOT cheap: an epoch becomes a pass of random
    33 KB reads across the whole file.

    Rows past `filled` are untouched; every accessor returns a view of the used part, so nothing
    downstream sees the spare capacity.
    """

    def __init__(self, capacity: int, path: Path | None = None,
                 dtype: Any = np.float32, width: int | None = None) -> None:
        self.capacity = capacity
        self.filled = 0
        self.path = path
        self.dtype = dtype
        # How many numbers one observation has, which depends on the encoder the run uses.
        width = obs.size() if width is None else width
        # Only the observations are worth putting on disk: at 8,259 float32 they are 33 KB a row
        # and everything else here is tens of bytes. A thousand games is 7 GB of observations and
        # under 300 MB of everything else, so backing the rest would buy nothing and cost the
        # speed of having it resident.
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.observations = np.memmap(path, dtype=dtype, mode="w+",
                                          shape=(capacity, width))
        else:
            self.observations = np.empty((capacity, width), dtype=dtype)
        self.actions = np.empty(capacity, dtype=np.int64)
        self.masks = np.empty((capacity, (ai.space_size() + 7) // 8), dtype=np.uint8)
        self.returns = np.empty(capacity, dtype=np.float32)
        self.game_of = np.empty(capacity, dtype=np.int32)
        self.margins = np.empty(capacity, dtype=np.float32)
        # Every action the teacher rated equal-best. A quarter of decisions are ties, and a loss
        # that names one of them punishes the student for picking an equally good other.
        self.accept = np.empty((capacity, (ai.space_size() + 7) // 8), dtype=np.uint8)

    def add(self, observations, actions, masks, returns, game_of, margins, accept) -> int:
        """Copy one round in. Returns how many rows were taken -- fewer than offered when the
        buffer is full, which is reported rather than raised: a round that overflows still leaves
        a usable dataset, and losing the tail of it is better than losing the run."""
        room = min(len(actions), self.capacity - self.filled)
        if room <= 0:
            return 0
        end = self.filled + room
        self.observations[self.filled:end] = observations[:room]
        self.actions[self.filled:end] = actions[:room]
        self.masks[self.filled:end] = masks[:room]
        self.returns[self.filled:end] = returns[:room]
        self.game_of[self.filled:end] = game_of[:room]
        self.margins[self.filled:end] = margins[:room]
        self.accept[self.filled:end] = accept[:room]
        self.filled = end
        return room

    def views(self) -> tuple[np.ndarray, ...]:
        n = self.filled
        return (self.observations[:n], self.actions[:n], self.masks[:n],
                self.returns[:n], self.game_of[:n], self.margins[:n], self.accept[:n])

    def close(self) -> None:
        """Flush a disk-backed buffer and let go of the file. A no-op in memory."""
        if self.path is not None:
            self.observations.flush()


def weights(margins: np.ndarray, strength: float) -> np.ndarray:
    """Per-decision loss weights, from how far the teacher's choice outscored the next one.

    **Why weight at all.** Plain cross-entropy treats every decision as equally worth getting
    right. They are nothing like equal: a game is ~200 decisions, one missed lethal loses it, and
    a thousand arbitrary choices between interchangeable Provisions lose nothing. Measured: a
    clone at 94.4% by-type agreement still declined **47.5% of the unanswerable wins** it was
    offered, because those positions were 0.16% of its decisions and an average cannot see 0.16%.

    **Why `log1p` and not the margin itself.** A Harvester kill scores 1000 against an ordinary
    action's handful, so weighting by the raw margin would make one decision worth a thousand
    others and the gradient would BE that decision. Compressed, a lethal is worth roughly eight
    ordinary choices: enough to be learned, not enough to be all that is learned.

    A tie has margin 0 and therefore weight 1, never 0. The action is still legal and sensible and
    the network should still learn to produce it; what it must not be is punished for picking a
    different member of the tie, which collecting with `tie_break="first"` already prevents.
    """
    return (1.0 + strength * np.log1p(np.maximum(margins, 0.0))).astype(np.float32)


def split(game_of: np.ndarray, holdout: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Which rows train and which are held out, split by GAME rather than by decision.

    Two decisions from the same game are nearly the same position with nearly the same answer, so
    a decision-level split leaks the test set into the training set and reports memorisation as
    skill. Whole games go one side or the other.

    **Each game's side is decided from its own id, and that is what makes it safe across DAgger
    rounds.** Shuffling the games present and taking the first slice looks equivalent and is not:
    the set grows every round, so the shuffle changes, and a game trained on in round 2 could
    become "held out" in round 3 -- scoring the network on rows it had already fitted. Hashing the
    id instead fixes a game's side the first time it is seen and never moves it.

    The cost is that the held-out share is only approximately `holdout`, since each game is decided
    independently. That is the right trade: an exact 5% that silently leaks is worth less than a
    4.7% that does not. At least one game is always held back -- rounding to nothing would score
    the gate over an empty set, and an empty gate does not fail, it passes.
    """
    games = np.unique(game_of)
    draws = np.array([np.random.default_rng([seed, int(game)]).random() for game in games])
    held = games[draws < holdout]
    if not len(held):
        held = games[np.argmin(draws)][None]
    is_held = np.isin(game_of, held)
    return np.nonzero(~is_held)[0], np.nonzero(is_held)[0]
