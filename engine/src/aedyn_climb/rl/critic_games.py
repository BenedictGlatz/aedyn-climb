"""Games for a value net to learn from: every position, and who went on to win.

Used by `tools/train_critic.py`, which explains why the rows look the way they do. Kept apart from
it because playing games and fitting a network to them are different jobs.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import numpy as np

from .. import bots, game, setup as game_setup
from . import value_net
from .action_index import Unencodable

TURN_CAP = 200
ACTION_CAP = 20_000
#: How often a checkpoint samples its move rather than playing its favourite.
SAMPLED = 0.25


#: The checkpoint this worker plays with, loaded once: a reload per game would dominate the run.
_MODEL: dict[str, object] = {}


def _model_seat(path: str, seed: int):
    """A trained checkpoint as a player. It decides from its own view alone; the full state is
    only used to number the offers, exactly as `Match.indices` does.

    One move in four is SAMPLED instead of being its favourite. The value net has to judge
    whatever a search tries, and only ever seeing the favourite line would teach it too little
    about everything beside it.
    """
    from aedyn_climb.rl import action_index, checkpoint, networks

    if path not in _MODEL:
        checkpoint.single_threaded()
        _MODEL[path] = checkpoint.load_for_play(path)
    model = _MODEL[path]
    encode = networks.encoder_for_model(model).encode
    chance = random.Random(seed)

    def choose(state: dict, offers: list[dict], player: int) -> dict:
        table = action_index.lookup(state, offers)
        mask = np.zeros(action_index.space_size(), dtype=bool)
        mask[list(table)] = True
        index, _ = model.predict(encode(game.view(state, player)), action_masks=mask,
                                 deterministic=chance.random() >= SAMPLED)
        return table[int(index)]

    return choose


def _bot_seat(name: str, seed: int):
    bot = bots.POLICIES[name](seed)
    return lambda state, offers, player: bot(game.view(state, player), offers, player)


def make_seats(policy: str, seed: int) -> tuple:
    """Both players, each as `(state, offers, player) -> envelope`."""
    if policy.startswith("model:"):
        import torch

        seat = _model_seat(policy.split(":", 1)[1], seed)
        # After loading, which draws random numbers itself: seeded before it, the first game a
        # worker played could not be replayed from its seed.
        torch.manual_seed(seed)
        return seat, seat
    return _bot_seat(policy, seed * 2), _bot_seat(policy, seed * 2 + 1)


def collect_game(job: tuple) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """One game as (observations, labels, turns). float16 to keep a big run in memory.

    8,349 floats per row is what makes storage the binding constraint rather than compute: at
    float32 a quarter of a million rows is 8 GB. Halved here and widened again per batch, which
    costs nothing a gradient can notice.
    """
    seed, pair, policy, stride, scalars = job
    state = game.new_game(seed, tuple(pair), seed % 2, None)
    seats = make_seats(policy, seed)
    rows: list[np.ndarray] = []
    seat_of: list[int] = []
    turns: list[int] = []
    ply = actions = 0

    while state["winner"] is None and state["turn"] <= TURN_CAP and actions < ACTION_CAP:
        offers = game.legal_actions(state)
        if not offers:
            break
        player = offers[0]["player"]
        if ply % stride == 0:
            # Both seats, so the off-turn case a beam leaf lands in is in the data rather than
            # extrapolated to. The two rows are different views, not one row counted twice.
            for seat in (0, 1):
                rows.append(value_net.encode(game.view(state, seat),
                                             scalars).astype(np.float16))
                seat_of.append(seat)
                turns.append(state["turn"])
        try:
            chosen = seats[player](state, offers, player)
        except Unencodable:
            return None  # a position the action space cannot name; rare, and one game is no loss
        state = game.apply(state, chosen, check=False)
        ply += 1
        actions += 1

    if state["winner"] is None or not rows:
        return None  # an unfinished game has no label worth attaching
    winner = state["winner"]
    labels = np.array([1.0 if seat == winner else -1.0 for seat in seat_of], dtype=np.float32)
    return np.stack(rows), labels, np.array(turns, dtype=np.int16)


#: Rows a game can contribute before the store refuses more. Measured at ~108 at stride 4 with
#: both seats recorded, so this is generous by three times -- it exists to size a file, not to cap
#: a game, and a run that overflows it loses the tail of its last games rather than crashing.
ROWS_PER_GAME = 320


def collect(games: int, seed: int, policy: str, stride: int, jobs: int, scalars: bool,
            scratch: Path | None = None):
    """Play the games and stack the rows.

    **`scratch` is what makes a big run possible at all.** A row is 8,349 float16s, so a million
    positions is 17 GB and the concatenation briefly needs twice that -- past this machine before
    the interesting sizes start. With a path, the rows go into a `np.memmap` instead and RAM holds
    only the labels. The same trade `clone_greedy --memmap` makes, for the same reason.
    """
    rng = random.Random(seed)
    harvesters = game_setup.playable_harvesters()
    todo = [(seed + n, [rng.choice(harvesters), rng.choice(harvesters)], policy, stride,
             scalars) for n in range(games)]

    # **Streamed into the store, not collected and then written.** The first version of this
    # gathered every game's rows into a list and only afterwards copied them to the memmap, which
    # meant peak RAM was the whole dataset either way -- the file bought nothing and a 20,000-game
    # run walked the machine down to 1 GB free. Rows now go to disk as each game returns, and RAM
    # holds only the labels.
    store = None
    if scratch is not None:
        scratch.parent.mkdir(parents=True, exist_ok=True)
        width = value_net.input_size(scalars)
        store = np.memmap(scratch, dtype=np.float16, mode="w+",
                          shape=(games * ROWS_PER_GAME, width))

    rows: list[np.ndarray] = []
    labels: list[np.ndarray] = []
    stages: list[np.ndarray] = []
    owners: list[np.ndarray] = []
    at = 0
    kept_games = 0

    pool = None
    if jobs == 1:
        stream = (collect_game(job) for job in todo)
    else:
        from concurrent.futures import ProcessPoolExecutor

        pool = ProcessPoolExecutor(max_workers=jobs)
        stream = pool.map(collect_game, todo, chunksize=2)
    try:
        for result in stream:
            if result is None:
                continue
            block, label, turn = result
            if store is not None:
                if at + len(label) > len(store):
                    print("  store full; stopping collection early", file=sys.stderr)
                    break
                store[at:at + len(label)] = block
            else:
                rows.append(block)
            labels.append(label)
            stages.append(turn)
            owners.append(np.full(len(label), kept_games, dtype=np.int32))
            at += len(label)
            kept_games += 1
    finally:
        if pool is not None:
            pool.shutdown()

    y = np.concatenate(labels)
    turns = np.concatenate(stages)
    owner = np.concatenate(owners)
    if store is None:
        return np.concatenate(rows), y, turns, owner
    store.flush()
    return store[:at], y, turns, owner
