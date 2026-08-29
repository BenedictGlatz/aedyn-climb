"""Games from a teacher bot, as the arrays a behaviour clone trains on.

Split out of `engine/tools/clone_greedy.py` when that file outgrew the 300-line rule, and the seam
is a real one rather than a line count: **collecting a dataset and fitting a network are different
jobs**, and only the first needs the engine. This module imports no learning library, so the
collection can be tested and the arrays inspected without a GPU — the same split `env.py` makes
against `gym_env.py`, for the same reason.

Four things come out per decision, and three of them are less obvious than they look.

* the **mask**, so the loss only ever competes among LEGAL actions. Scoring against the ten
  thousand indices that were never on offer would spend the network's capacity learning what is
  illegal, which the mask tells it for free at run time.
* the **game number**, so a held-out split can hold out whole games. Two decisions from one game
  are nearly the same position with the same answer; splitting between them measures memorisation.
* the **margin** — how far the teacher's chosen action outscored the next one. This is what makes
  a decision's importance visible to a loss that would otherwise treat all of them alike. See
  `weights`.
"""

from __future__ import annotations

import sys
import time
from typing import Any

import numpy as np

from .. import cards, setup as game_setup
from ..bots.greedy_bot import GreedyBot
from ..bots.match import MatchSetup
from . import action_index as ai, observation as obs
from .env import Match

#: A guard against a game that never ends, not a rule. Far above the ~217 actions a real game
#: takes, so it only ever fires on a loop.
ACTION_LIMIT = 3000


def ordered_pairs() -> list[tuple[str, str]]:
    harvesters = game_setup.playable_harvesters()
    return [(a, b) for a in harvesters for b in harvesters]


def bags_for(pair: tuple[str, str], counts: dict[str, int] | None):
    if counts is None:
        return None
    return tuple(game_setup.starter_bag(cards.card(h)["faction"], counts) for h in pair)


def one_game(job: tuple) -> tuple[np.ndarray, ...]:
    """One teacher-vs-teacher game, as (observations, chosen index, mask, return, margin).

    A plain tuple argument rather than keywords because this is what `ProcessPoolExecutor.map`
    hands a worker.
    """
    number, pair, seed, bags, gamma, tie_break = job
    setup = MatchSetup(seed=seed, harvesters=tuple(pair), starting_player=0,
                       bags=None if bags is None else tuple(list(b) for b in bags))
    match = Match(setup)
    bots = (GreedyBot(seed * 2, tie_break), GreedyBot(seed * 2 + 1, tie_break))
    rows_obs, rows_act, rows_mask, rows_player, rows_margin = [], [], [], [], []
    while not match.over and match.actions_taken < ACTION_LIMIT:
        player = match.player_to_act()
        view = match.view(player)
        legal = match.legal()
        envelope, margin = bots[player].choose(view, legal, player)
        try:
            index = ai.encode(match.state, player, envelope["action"])
            table = match.indices()
        except Exception:  # noqa: BLE001 -- an unencodable offer costs this decision, not the game
            match.step_envelope(envelope)
            continue
        mask = np.zeros(ai.space_size(), dtype=bool)
        for offered in table:
            mask[offered] = True
        rows_obs.append(obs.encode(view).astype(np.float32))
        rows_act.append(index)
        rows_mask.append(np.packbits(mask))
        rows_player.append(player)
        rows_margin.append(margin)
        match.step_envelope(envelope)
    if not rows_obs:
        return _empty()

    return (np.stack(rows_obs), np.array(rows_act, dtype=np.int64), np.stack(rows_mask),
            _returns(rows_player, match.winner, gamma),
            np.array(rows_margin, dtype=np.float32))


def _empty() -> tuple[np.ndarray, ...]:
    return (np.zeros((0, obs.size()), np.float32), np.zeros(0, np.int64),
            np.zeros((0, (ai.space_size() + 7) // 8), np.uint8), np.zeros(0, np.float32),
            np.zeros(0, np.float32))


def _returns(players: list[int], winner: int | None, gamma: float) -> np.ndarray:
    """What each decision was worth to the seat that made it.

    Sparse and terminal, exactly as the environment pays it -- +-1 at the end, discounted back by
    how many of THAT seat's decisions were still to come. An unfinished game is worth zero to
    both, never half a win, which is the same ruling Phase 4 made about win rates.
    """
    out = np.zeros(len(players), dtype=np.float32)
    remaining = {0: 0, 1: 0}
    for i in range(len(players) - 1, -1, -1):
        seat = players[i]
        sign = 0.0 if winner is None else (1.0 if winner == seat else -1.0)
        out[i] = sign * (gamma ** remaining[seat])
        remaining[seat] += 1
    return out


def collect(games: int, jobs: int, counts: dict[str, int] | None, seed: int,
            gamma: float, tie_break: str = "first",
            log: Any = sys.stderr) -> tuple[np.ndarray, ...]:
    """Every decision from `games` teacher games, as one array each.

    Returns `(observations, actions, masks, returns, game_of, margins)`. All of it is held in RAM,
    which is the binding constraint on this machine rather than time: an observation is 8,259
    floats and a game is ~210 decisions, so a thousand games is about 7 GB and the concatenation
    briefly needs twice that. Raise the game count with that arithmetic in hand.
    """
    from concurrent.futures import ProcessPoolExecutor

    pairs = ordered_pairs()
    work = [(n, list(pairs[n % len(pairs)]), seed + n,
             None if counts is None else [list(b) for b in bags_for(pairs[n % len(pairs)], counts)],
             gamma, tie_break)
            for n in range(games)]
    kept: list[list[np.ndarray]] = [[] for _ in range(6)]
    started = time.time()
    done = 0
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for number, result in enumerate(pool.map(one_game, work, chunksize=4)):
            if len(result[1]):
                for slot, array in enumerate(result):
                    kept[slot].append(array)
                kept[5].append(np.full(len(result[1]), number, dtype=np.int32))
            done += 1
            if done % 200 == 0 and log is not None:
                rows = sum(len(c) for c in kept[1])
                print(f"  {done}/{games} games, {rows} decisions, "
                      f"{done / max(time.time() - started, 1e-9):.1f} games/s", file=log)
    observations, actions, masks, returns, margins, game_of = (
        np.concatenate(chunk) if chunk else np.zeros(0) for chunk in kept)
    return observations, actions, masks, returns, game_of, margins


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
    skill. Whole games go one side or the other, and at least one game is always held back --
    rounding to zero would score the gate over an empty set, which does not fail, it passes.
    """
    games = np.unique(game_of)
    shuffled = np.random.default_rng(seed).permutation(games)
    count = max(1, int(round(len(games) * holdout)))
    is_held = np.isin(game_of, shuffled[:count])
    return np.nonzero(~is_held)[0], np.nonzero(is_held)[0]
