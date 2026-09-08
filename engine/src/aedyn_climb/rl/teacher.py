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
from pathlib import Path
from typing import Any

import numpy as np

from .. import cards, setup as game_setup
from .. import bots as bot_registry
from ..bots.greedy_bot import GreedyBot
from ..bots.match import MatchSetup
from . import action_index as ai, observation as obs
from .env import Match

#: A guard against a game that never ends, not a rule. Far above the ~217 actions a real game
#: takes, so it only ever fires on a loop.
ACTION_LIMIT = 3000

#: Worker cap while a model is driving. Each worker holds its own copy of the checkpoint, so this
#: is a memory bound rather than a throughput one -- see the note in `collect`.
DRIVEN_WORKERS = 6

#: Worker cap while the SEARCH teacher is labelling. Higher than `DRIVEN_WORKERS` because the
#: trade is different: a search worker holds a checkpoint and a value net (~0.5 GB together) but
#: spends almost all of its time in `apply`, so throughput scales with workers where a driven
#: collection is bound by the model. Measured at roughly 190 seconds of worker time per game with
#: BOTH seats searching, which is what makes this cap the difference between a run that finishes
#: overnight and one that does not.
SEARCH_WORKERS = 10


def ordered_pairs() -> list[tuple[str, str]]:
    harvesters = game_setup.playable_harvesters()
    return [(a, b) for a in harvesters for b in harvesters]


def bags_for(pair: tuple[str, str], counts: dict[str, int] | None):
    if counts is None:
        return None
    return tuple(game_setup.starter_bag(cards.card(h)["faction"], counts) for h in pair)


#: Set once per worker process by `_init_driver`. A torch model cannot be handed to a worker as a
#: job argument, so it is loaded there from a path -- the same arrangement `eval_agent` uses.
_DRIVER: dict[str, Any] = {}


def _init_driver(model_path: str | None, search_spec: dict[str, Any] | None = None) -> None:
    if model_path:
        from .checkpoint import load_for_play, single_threaded

        single_threaded()
        _DRIVER["model"] = load_for_play(model_path)
    if search_spec:
        # The search teacher carries networks, which cannot ride in a job tuple, so it is built
        # once per worker exactly as the driver is. `single_threaded` matters more here than
        # anywhere: every worker is about to run a beam.
        from pathlib import Path

        from .checkpoint import load_for_play, single_threaded
        from .search import PolicyPrior
        from .search_teacher import make as make_search_teacher
        from .value_net import NetEvaluator, load as load_value_net

        single_threaded()
        checkpoint = load_for_play(search_spec["model"])
        net, meta = load_value_net(Path(search_spec["value_net"]))
        _DRIVER["teacher_factory"] = make_search_teacher({
            "evaluator": NetEvaluator(net, "cpu", scalars=bool(meta.get("scalars")),
                                     names=meta.get("scalar_names")),
            "prior": PolicyPrior(checkpoint, "cpu") if search_spec.get("expand") else None,
            "width": search_spec.get("width", 16),
            "budget": search_spec.get("budget", 3000),
            "expand": search_spec.get("expand", 4),
        })


def one_game(job: tuple) -> tuple[np.ndarray, ...]:
    """One game, as (observations, teacher's index, mask, return, margin) per decision.

    **The label is always greedy's answer. Who MOVES is a separate question**, and that separation
    is the whole of DAgger.

    With no driver, greedy also moves, and the states are the ones greedy visits -- ordinary
    behaviour cloning, whose failure `clone_greedy`'s header records with the numbers.

    With a driver, the model moves and greedy is asked what it *would have* done, so the states
    are the student's own, labelled with the right answer. That is the only way to teach it how to
    get out of the trouble it uniquely gets into.

    `student_seat` is the seat the model plays; greedy plays the other, because that is the matchup
    every evaluation runs. Decisions are recorded for BOTH seats -- a position reached in a
    student-vs-greedy game is on-distribution whoever is to act in it.
    """
    number, pair, seed, bags, gamma, tie_break, student_seat, teacher_name = job
    setup = MatchSetup(seed=seed, harvesters=tuple(pair), starting_player=0,
                       bags=None if bags is None else tuple(list(b) for b in bags))
    match = Match(setup)
    # Which greedy is teaching. `greedy-cautious` is the same bot with a danger term in `_move`,
    # and it takes the same two arguments -- so the teacher is a name rather than a class here.
    make = (_DRIVER["teacher_factory"] if teacher_name == "search"
            else bot_registry.POLICIES[teacher_name])
    bots = (make(seed * 2, tie_break), make(seed * 2 + 1, tie_break))
    driver = _DRIVER.get("model") if student_seat is not None else None
    rows_obs, rows_act, rows_mask, rows_player, rows_margin = [], [], [], [], []
    rows_accept = []
    while not match.over and match.actions_taken < ACTION_LIMIT:
        player = match.player_to_act()
        view = match.view(player)
        legal = match.legal()
        # A teacher that plans rather than reacts needs the position, not just the view. It is a
        # LABELLER, not a seat -- the same split `analysis/lethal.py` makes -- and the student
        # still trains on `view` alone, so nothing hidden reaches it.
        if getattr(bots[player], "needs_state", False):
            bots[player].see(match.state)
        acceptable, margin = bots[player].tied_best(view, legal, player)
        envelope = (acceptable[0] if tie_break == "first"
                    else acceptable[bots[player]._rng.randrange(len(acceptable))])
        try:
            index = ai.encode(match.state, player, envelope["action"])
            table = match.indices()
        except Exception:  # noqa: BLE001 -- an unencodable offer costs this decision, not the game
            match.step_envelope(envelope)
            continue
        mask = np.zeros(ai.space_size(), dtype=bool)
        for offered in table:
            mask[offered] = True
        # Every action the teacher rates equal-best, not just the one it named. A quarter of
        # decisions are ties and naming one of them makes the rest wrong, which asks the student
        # to predict `legal_actions`' ordering -- see `GreedyBot.tied_best`.
        accept = np.zeros(ai.space_size(), dtype=bool)
        for offered, e in table.items():
            if e in acceptable:
                accept[offered] = True
        rows_accept.append(np.packbits(accept))
        encoded = obs.encode(view).astype(np.float32)
        rows_obs.append(encoded)
        rows_act.append(index)
        rows_mask.append(np.packbits(mask))
        rows_player.append(player)
        rows_margin.append(margin)
        if driver is not None and player == student_seat:
            took, _ = driver.predict(encoded, action_masks=mask, deterministic=True)
            match.step(int(took))
        else:
            match.step_envelope(envelope)
    if not rows_obs:
        return _empty()

    return (np.stack(rows_obs), np.array(rows_act, dtype=np.int64), np.stack(rows_mask),
            _returns(rows_player, match.winner, gamma),
            np.array(rows_margin, dtype=np.float32), np.stack(rows_accept))


def _empty() -> tuple[np.ndarray, ...]:
    packed = (ai.space_size() + 7) // 8
    return (np.zeros((0, obs.size()), np.float32), np.zeros(0, np.int64),
            np.zeros((0, packed), np.uint8), np.zeros(0, np.float32),
            np.zeros(0, np.float32), np.zeros((0, packed), np.uint8))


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
            gamma: float, tie_break: str = "first", log: Any = sys.stderr,
            driver: str | None = None, first_game: int = 0,
            teacher: str = "greedy",
            search_spec: dict[str, Any] | None = None) -> tuple[np.ndarray, ...]:
    """Every decision from `games` games, as one array each.

    Returns `(observations, actions, masks, returns, game_of, margins, accept)`. All of it is held in RAM,
    which is the binding constraint on this machine rather than time: an observation is 8,259
    floats and a game is ~210 decisions, so a thousand games is about 7 GB and the concatenation
    briefly needs twice that. Raise the game count with that arithmetic in hand.

    `driver` is a checkpoint path. With one, the model plays one seat and greedy the other, and
    the seat alternates by game number so neither side of the board is over-represented -- the
    same reason `eval_agent` swaps seats. Without one, greedy plays both.

    `first_game` offsets the game numbering so a later DAgger round does not reuse ids the first
    round already spent; the held-out split keys on them.

    `teacher` names which bot supplies the labels, from `bots.POLICIES`. `greedy-cautious` is
    `greedy` plus a danger term in `_move`, and it beats plain greedy 62.3% over 528 games -- which
    matters because a flawless clone of plain greedy was measured to top out at 59.8% against it.
    Changing the teacher moves that ceiling; it is recorded in the manifest so two clones taught by
    different bots are never mistaken for the same experiment.
    """
    from concurrent.futures import ProcessPoolExecutor

    pairs = ordered_pairs()
    work = [(n, list(pairs[n % len(pairs)]), seed + n,
             None if counts is None else [list(b) for b in bags_for(pairs[n % len(pairs)], counts)],
             gamma, tie_break, (n % 2) if driver else None, teacher)
            for n in range(games)]
    kept: list[list[np.ndarray]] = [[] for _ in range(7)]
    started = time.time()
    done = 0
    # **Fewer workers when there is a driver**, because each one loads its own copy of the
    # checkpoint. Sixteen of those alongside a ten-gigabyte aggregate is what killed the dagger2
    # run at round five with a BrokenProcessPool -- a worker was OOM-killed and took the pool with
    # it, four rounds in. The collection is engine-bound anyway, so the workers given up here cost
    # little; a run that dies costs everything before it.
    if search_spec:
        workers = min(jobs, SEARCH_WORKERS)
    elif driver:
        workers = min(jobs, DRIVEN_WORKERS)
    else:
        workers = jobs
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_driver,
                             initargs=(driver, search_spec)) as pool:
        for number, result in enumerate(pool.map(one_game, work, chunksize=4)):
            if len(result[1]):
                for slot, array in enumerate(result):
                    kept[slot].append(array)
                kept[6].append(np.full(len(result[1]), first_game + number, dtype=np.int32))
            done += 1
            if done % 200 == 0 and log is not None:
                rows = sum(len(c) for c in kept[1])
                print(f"  {done}/{games} games, {rows} decisions, "
                      f"{done / max(time.time() - started, 1e-9):.1f} games/s", file=log)
    observations, actions, masks, returns, margins, accept, game_of = (
        np.concatenate(chunk) if chunk else np.zeros(0) for chunk in kept)
    return observations, actions, masks, returns, game_of, margins, accept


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
