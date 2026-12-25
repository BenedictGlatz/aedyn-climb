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
from . import networks
from .env import Match
from .move_filter import play_mask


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

    def __init__(self, model: Any, name: str, deterministic: bool = True,
                 block_waste: bool = False) -> None:
        self.name = name
        self._model = model
        self._deterministic = deterministic
        self._block_waste = block_waste
        self._encode = networks.encoder_for_model(model).encode

    def act(self, match: Match) -> None:
        player = match.player_to_act()
        vector = self._encode(match.view(player))
        mask = play_mask(match, self._block_waste)
        index, _ = self._model.predict(vector, action_masks=mask,
                                       deterministic=self._deterministic)
        match.step(int(index))


class FinisherOpponent:
    """A checkpoint with a hand-written finisher: if a forced win is on the table, take it.

    **For playtesting, not for balance runs**, and the split is the whole point of it existing
    under its own name. greedy and greedy-cautious take 100% of unanswerable one-strike wins
    (0 missed of 103 and 114); the 10M agent leaves 15.8% of them on the table when its turn ends.
    A human meeting that loses a game they had already won, which is the most annoying flaw an
    opponent can have, and it is one rule to fix.

    It must NOT be used to measure cards. An override that always cashes a kill shortens games and
    systematically favours aggressive lines -- the same distortion `CLAUDE.md` bans HP-differential
    shaping for, arriving by a different door. Whether it actually moves a balance table is an
    empirical question and worth answering rather than assuming; run the Harvester table with and
    without and compare.

    Only *unanswerable* wins are taken. A line the opponent still holds a response to is left to
    the policy, because declining one of those can be correct and a rule that grabbed them would
    be playing worse, not better.
    """

    def __init__(self, model: Any, name: str, deterministic: bool = True) -> None:
        self.name = name
        self._model = model
        self._deterministic = deterministic
        self._encode = networks.encoder_for_model(model).encode
        self.finishes = 0

    def act(self, match: Match) -> None:
        from ..analysis import lethal

        player = match.player_to_act()
        offers = match.legal()
        for envelope, answerable in lethal.lethal_lines(match.state, player, offers):
            if not answerable:
                self.finishes += 1
                match.step_envelope(envelope)
                return
        vector = self._encode(match.view(player))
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
    """The opponents a training run draws from, sampled fresh each episode.

    **The baseline members keep a fixed share of episodes.** A pool sampled uniformly would dilute
    itself: a run freezing a checkpoint every 500k steps ends with thirteen members, so greedy
    would be 1/13 of episodes and the agent would spend 92% of its games against its own past
    selves.

    That was written up as the explanation for the first 6M-step run scoring 42% against greedy,
    and **the explanation was wrong**, because until `AedynEnv.add_pool_checkpoint` existed no
    checkpoint ever reached a worker. That run faced the founding bots and nothing else -- half
    its episodes against `random`, which it beat 95% of the time. The share is still the right
    design; it was never the thing that run needed.

    So `baseline_share` of episodes go to the founding members -- random and greedy -- however
    many checkpoints accumulate. Greedy is the published Phase 4 baseline and the thing the agent
    has to beat to have learned anything, so it must stay in front of the agent often enough to
    be learned against rather than drifted away from.
    """

    def __init__(self, members: list[Callable[[int], Opponent]], seed: int = 0,
                 baseline_share: float = 0.5, max_checkpoints: int = 0,
                 block_waste: bool = False) -> None:
        if not members:
            raise ValueError("an empty pool leaves nobody in the other seat")
        self._members = members
        self._baseline_count = len(members)
        self._baseline_share = baseline_share
        self._max_checkpoints = max_checkpoints
        self._block_waste = block_waste  # past selves play by the learner's own filter
        self._added: set[str] = set()
        self._rng = random.Random(seed)

    def sample(self) -> Opponent:
        checkpoints = self._members[self._baseline_count:]
        if checkpoints and self._rng.random() >= self._baseline_share:
            make = checkpoints[self._rng.randrange(len(checkpoints))]
        else:
            make = self._members[self._rng.randrange(self._baseline_count)]
        return make(self._rng.randrange(1 << 30))

    def add_checkpoint(self, path: Path, loader: Callable[[Path], Any]) -> None:
        """Freeze the current agent into the pool. The checkpoint is loaded once and reused; a
        pool member that reloaded from disk each episode would make a training run's speed depend
        on how many times it had checkpointed.

        **This must be called INSIDE the process that owns the environment.** Calling it on a pool
        that has already been handed to a `SubprocVecEnv` does nothing: every worker holds its own
        pickled copy, so the checkpoint lands in the parent's object and no environment ever sees
        it. That is not hypothetical -- it is what every run before this did, while the manifest
        recorded an eleven-member pool. `AedynEnv.add_pool_checkpoint` is the way in.

        The oldest checkpoint is dropped past `max_checkpoints`, because each one is a whole model
        held per worker: twenty-four workers times a 172 MB checkpoint is four gigabytes
        for ONE frozen opponent, so even a cap of two is a serious bill.
        """
        # Games that share a process share this pool (`grouped_env.py`), and each of them passes
        # the same checkpoint on. Without this, eight copies of the newest one pushed every older
        # version out, and the variety the pool exists for was gone.
        if str(path) in self._added:
            return
        self._added.add(str(path))
        model = loader(path)
        name = path.stem
        self._members.append(
            lambda seed: ModelOpponent(model, name, block_waste=self._block_waste))
        if self._max_checkpoints:
            excess = len(self._members) - self._baseline_count - self._max_checkpoints
            if excess > 0:
                del self._members[self._baseline_count:self._baseline_count + excess]

    def __len__(self) -> int:
        return len(self._members)

    @property
    def names(self) -> list[str]:
        return [member(0).name for member in self._members]


#: The founding members, in the order a run gets them by default.
DEFAULT_BASELINES = ("random", "greedy")


def baseline_pool(seed: int = 0, baseline_share: float = 0.5,
                  names: tuple[str, ...] | list[str] = DEFAULT_BASELINES,
                  max_checkpoints: int = 0, block_waste: bool = False) -> Pool:
    """Where a run starts: the published Phase 4 bots, or a chosen subset of them.

    Random finds nothing about play and everything about legality; greedy is the bot
    `greedy_bot.py` nominates as "the baseline the Phase 6 policy has to beat to have learned
    anything". Beating it is the sanity gate before any balance number is trusted.

    **Drop `random` on a fine-tune, and it is not a small saving.** The founders split their share
    evenly, so with `baseline_share=0.5` the budget went 25% random, 25% greedy, 50% frozen past
    selves — a quarter of every run spent on an opponent the agent beats 95.4% of the time, which
    is close to no gradient at all. Random is in the pool to expose a fresh policy to the rules; a
    behaviour clone has already seen them, and after cloning the seat is better spent on the only
    opponent the run is measured against. `greedy` alone takes greedy from a quarter of episodes
    to a half at no cost.
    """
    if not names:
        raise ValueError("a pool needs at least one baseline; nobody would be in the other seat")
    return Pool([(lambda s, n=name: BotOpponent(n, s)) for name in names],
                seed=seed, baseline_share=baseline_share, max_checkpoints=max_checkpoints,
                block_waste=block_waste)
