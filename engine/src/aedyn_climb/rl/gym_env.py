"""The single-agent Gymnasium view of a two-player game: what `MaskablePPO` trains against.

The learner occupies one seat and the opponent -- sampled from a frozen pool each episode -- takes
its turns inside `step`, so from the outside this looks like an ordinary single-agent environment.
That is the standard self-play arrangement and it is what makes an off-the-shelf PPO usable
without teaching it whose turn it is.

**The learner's seat is sampled every episode.** It has to be: the action space and the
observation are agent-relative, so a learner pinned to seat 0 would never see a position from the
other end and the Harvester matrix would be measured by an agent that had only ever gone first.
Phase 4 round-robins ORDERED pairs for the same reason.

**The bag is fixed by the caller, not sampled.** Holding it constant is `CLAUDE.md`'s one variable
at a time, and it is the difference between measuring a bag and measuring an agent's ability to
adapt to one. `train.py` passes 7/3 for the baseline run and fine-tunes per ratio for Q26's sweep.

What is fixed is the RATIO, not the cards: `setup.check_bag` requires a bag to hold the
Harvester's own faction, so the actual bag is built per seat from the pair being played. Passing
one literal bag across all 144 pairs would be illegal for eleven of the twelve Harvesters -- and
would have been a rule invented out here rather than read from `setup`.
"""

from __future__ import annotations

import json
import random
import traceback
from pathlib import Path
from typing import Any, Callable

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from .. import cards, setup as game_setup
from ..bots.match import TURN_CAP, MatchSetup
from . import action_index as ai
from . import networks
from .action_index import Unencodable
from .env import Match, Stalled
from .move_filter import play_mask
from .policies import Pool, baseline_pool

State = dict[str, Any]

#: Where an encoding failure is written. It must not be lost, and it must not kill the run --
#: see `_encoding_failed`.
INCIDENT_DIR = Path(__file__).resolve().parents[4] / "engine" / "data" / "incidents"

#: How many openings to try before calling it a broken build rather than an unlucky shuffle.
_RESET_ATTEMPTS = 100


class AedynEnv(gym.Env):
    """One seat of one game, with the other seat played by the pool.

    `action_masks()` is the hook `sb3_contrib`'s `MaskablePPO` looks for by name. It returns the
    canonical mask, so the policy head is `action_index.space_size()` wide in every state and only
    the true entries are reachable.
    """

    metadata = {"render_modes": []}

    def __init__(self, harvesters: list[tuple[str, str]], *, pool: Pool | None = None,
                 bag_counts: dict[str, int] | None = None, seed: int = 0,
                 turn_cap: int = TURN_CAP, encoder: str = "planes",
                 block_waste: bool = False) -> None:
        super().__init__()
        if not harvesters:
            raise ValueError("no Harvester pairs to play")
        self._harvesters = harvesters
        self._pool = pool if pool is not None else baseline_pool(seed)
        self._bag_counts = bag_counts
        self._turn_cap = turn_cap
        # Keeps the learner from choosing moves that cannot be right; see `move_filter.py`.
        self._block_waste = block_waste
        # The LEARNER's encoder. An opponent checkpoint brings its own, so a new network can train
        # against an old one. Passed by name because this is pickled into every worker.
        self._encoder = networks.encoder_named(encoder)
        self._rng = random.Random(seed)
        self._episodes = 0

        self.action_space = spaces.Discrete(ai.space_size())
        self.observation_space = spaces.Box(low=-10.0, high=self._encoder.high,
                                            shape=(self._encoder.size(),),
                                            dtype=np.float32)

        self.match: Match | None = None
        self.seat = 0
        self.opponent = None
        self._broken = False

    # --- the gym surface -----------------------------------------------------------------------

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        """A fresh episode, retried past an opening the engine cannot get through.

        **`step` has always guarded this and `reset` never did**, which made the opening moves the
        one unprotected place in a training run. The opponent takes its turn here, and it can
        raise the same two things it raises anywhere else: `Stalled` on a loop, `Unencodable` on
        an action the space has no index for -- twelve of which are on disk in
        `engine/data/incidents/` from earlier runs. In `step` either one ends the episode; here it
        escaped, and an exception out of `reset` kills the worker process, which takes
        `SubprocVecEnv` down with `BrokenProcessPool` and ends the whole run. Ten million steps is
        roughly ninety thousand resets rolling that dice.

        So a failed opening is retried with a different seed rather than being fatal. It gives up
        after `_RESET_ATTEMPTS`, because a hundred consecutive failures is a broken build rather
        than an unlucky shuffle, and silently looping forever would be worse than stopping.
        """
        super().reset(seed=seed)
        if seed is not None:
            self._rng.seed(seed)
        self._episodes += 1
        last: Exception | None = None
        for _ in range(_RESET_ATTEMPTS):
            self._broken = False
            pair = self._harvesters[self._rng.randrange(len(self._harvesters))]
            self.seat = self._rng.randrange(2)
            self.opponent = self._pool.sample()
            setup = MatchSetup(seed=self._rng.randrange(1 << 30), harvesters=pair,
                               starting_player=0, bags=self._bags_for(pair))
            self.match = Match(setup, turn_cap=self._turn_cap)
            try:
                self._let_opponent_play()
            except Unencodable as error:
                self._encoding_failed(error)
                last = error
                continue
            except Stalled as error:
                last = error
                continue
            return self._observe(), self._info()
        raise RuntimeError(
            f"no playable opening in {_RESET_ATTEMPTS} attempts; last was {last!r}") from last

    def step(self, action: int):
        match = self.match
        if match is None:
            raise RuntimeError("step before reset")
        if match.over:
            # Only reachable if a caller ignores `terminated`; returning a zero step rather than
            # raising would hide that, so it raises.
            raise RuntimeError("the match is over; reset")
        try:
            match.step(int(action))
            self._let_opponent_play()
        except Stalled:
            return self._observe(), 0.0, False, True, self._info(truncated="stalled")
        except Unencodable as error:
            self._encoding_failed(error)
            return self._observe(), 0.0, False, True, self._info(truncated="unencodable")

        terminated = match.winner is not None
        truncated = (match.over or self._broken) and not terminated
        reward = match.reward_for(self.seat) if terminated else 0.0
        return self._observe(), reward, terminated, truncated, self._info()

    def add_pool_checkpoint(self, path: str) -> str:
        """Freeze a checkpoint into THIS environment's opponent pool, from inside its own process.

        The way in for `SubprocVecEnv`, and the reason it has to exist: a worker holds its own
        pickled copy of the pool, so a checkpoint added to the parent's copy never reaches any
        environment. Every run before this one recorded a growing pool and trained against the
        founding bots alone.

        Called through `envs.env_method("add_pool_checkpoint", path)`, which runs it in each
        worker, so a frozen opponent is loaded once PER WORKER -- twenty-four copies for one
        past self. That used to be four gigabytes apiece and is the reason the pool caps how many
        it keeps. `load_for_play` drops the training rollout buffer those copies never fill, which
        takes a copy from ~880 MiB to the weights alone and makes a real league affordable; the
        cap stays anyway, because opponent VARIETY has diminishing returns of its own.
        """
        from .checkpoint import load_for_play, single_threaded

        single_threaded()
        self._pool.add_checkpoint(Path(path), load_for_play)
        return ",".join(self._pool.names)

    def action_masks(self) -> np.ndarray:
        """The name `MaskablePPO` looks for. All false when the match is over, which only the
        terminal step ever sees."""
        match = self.match
        if match is None or match.over or self._broken:
            return np.zeros(ai.space_size(), dtype=bool)
        try:
            return play_mask(match, self._block_waste)
        except Unencodable as error:
            self._encoding_failed(error)
            return np.zeros(ai.space_size(), dtype=bool)

    def _encoding_failed(self, error: Exception) -> None:
        """An action the space cannot name.

        The codec raises rather than clamping, which is right -- a silently truncated action is an
        agent trained on a lie. But raising through a vectorised env kills every worker and takes
        the whole run with it, and a bound set from too small a sample once cost a four-million-step
        run exactly that way.

        So the incident is **written to disk in full** and the EPISODE ends, not the process. The
        information is preserved -- which is the only thing the raise was protecting -- and the
        remaining thousands of episodes still happen. Nothing is trained on the unnamed action,
        because a masked-off episode contributes no such step.
        """
        self._broken = True
        INCIDENT_DIR.mkdir(parents=True, exist_ok=True)
        match = self.match
        path = INCIDENT_DIR / f"unencodable_{match.setup.seed}_{match.actions_taken}.json"
        path.write_text(json.dumps({
            "error": f"{type(error).__name__}: {error}",
            "setup": match.setup.as_json(),
            "actions_taken": match.actions_taken,
            "turn": match.state["turn"],
            "seat": self.seat,
            "hand_sizes": [len(match.state["players"][p]["hand"]) for p in (0, 1)],
            "drained_sizes": [len(match.state["players"][p]["drained"]) for p in (0, 1)],
            "log": match.log,
            "traceback": traceback.format_exc(),
        }, indent=2), encoding="utf-8")
        print(f"  UNENCODABLE ACTION -- episode abandoned, incident written to {path}",
              file=__import__("sys").stderr)

    def _bags_for(self, pair: tuple[str, str]) -> tuple[list[str], list[str]] | None:
        """One bag per seat, in the seat's own faction, at the run's fixed ratio."""
        if self._bag_counts is None:
            return None
        return tuple(game_setup.starter_bag(cards.card(harvester)["faction"], self._bag_counts)
                     for harvester in pair)

    # --- driving the other seat ----------------------------------------------------------------

    def _let_opponent_play(self) -> None:
        """Run the opponent until the learner is to act again, or the game stops.

        A loop rather than one call, because the opponent may take many actions in a row -- a
        whole turn is several -- and because a chain can hand priority back and forth without the
        learner ever being asked.
        """
        match = self.match
        guard = 0
        while not match.over and not self._broken and match.player_to_act() != self.seat:
            self.opponent.act(match)
            guard += 1
            if guard > match.action_cap:
                raise Stalled("the opponent never gave the turn back")

    def _observe(self) -> np.ndarray:
        """The learner's view. When the match is over there is nothing to be asked, and the
        terminal observation is never acted on -- but it must still have the right shape."""
        match = self.match
        if match.over or self._broken:
            return np.zeros(self._encoder.size(), dtype=np.float32)
        return self._encoder.encode(match.view(self.seat)).astype(np.float32)

    def _info(self, **extra) -> dict[str, Any]:
        match = self.match
        info: dict[str, Any] = {
            "seat": self.seat,
            "opponent": getattr(self.opponent, "name", "?"),
            "harvesters": list(match.setup.harvesters) if match else [],
            "turns": match.state["turn"] if match else 0,
        }
        if match is not None and match.over:
            info["outcome"] = match.outcome()
            info["winner"] = match.winner
            info["won"] = match.winner == self.seat
            # sb3 reads `is_success` for its success-rate rollout statistic.
            info["is_success"] = bool(match.winner == self.seat)
        info.update(extra)
        return info


def make_env(harvesters: list[tuple[str, str]], **kwargs) -> Callable[[], gym.Env]:
    """A thunk, for the vectorised constructors -- they want a factory rather than an instance."""

    def build() -> gym.Env:
        return AedynEnv(harvesters, **kwargs)

    return build
