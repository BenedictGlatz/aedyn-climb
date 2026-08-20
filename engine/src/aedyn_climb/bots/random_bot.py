"""The random-legal-action bot.

Uniform over `legal_actions`, and that uniformity is the point rather than a placeholder: a bot
with any taste at all stops visiting the strange corners, and the strange corners are where the
rules holes are. A greedy bot comes later and answers a different question -- whether the
economy bites -- which is why it is a separate policy rather than a difficulty setting on this
one.

It carries **its own generator**, seeded separately from the game's. Touching `state["rng"]`
would make the bot's choices consume draws the replay expects the engine to consume, and hard
rule 3 would quietly stop being true.
"""

from __future__ import annotations

import random
from typing import Any

State = dict[str, Any]
Action = dict[str, Any]


class RandomBot:
    """Picks uniformly. Deterministic given its seed, so a crash reproduces exactly."""

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self._rng = random.Random(seed)

    def __call__(self, view: State, actions: list[Action], player: int) -> Action:
        # `view` is ignored on purpose: this bot has no reason to look at the board, and taking
        # the argument anyway is what makes it interchangeable with a policy that does.
        return actions[self._rng.randrange(len(actions))]

    def __repr__(self) -> str:
        return f"RandomBot(seed={self.seed})"
