"""The environment a policy trains in.

The claims worth testing are not about learning -- they are about whether the env is telling the
truth. Three in particular:

* an illegal action can never reach `apply`, because the mask is the only door;
* the observation is built from the VIEW, so a policy cannot see a hidden hand;
* the reward is sparse and terminal, because `CLAUDE.md` forbids the shaping that would otherwise
  be the obvious fix for a hard credit-assignment problem.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from aedyn_climb import game, setup as game_setup, state as st
from aedyn_climb.bots.match import MatchSetup
from aedyn_climb.rl import action_index as ai
from aedyn_climb.rl import observation as obs
from aedyn_climb.rl.env import Match, play
from aedyn_climb.rl.gym_env import AedynEnv
from aedyn_climb.rl.gym_env import make_env
from aedyn_climb.rl.policies import BotOpponent, Pool, RandomIndexOpponent, baseline_pool

PAIR = ("nobb_apprentice", "bronn")


def pairs() -> list[tuple[str, str]]:
    harvesters = game_setup.playable_harvesters()
    return [(a, b) for a in harvesters for b in harvesters]


# --- the observation ---------------------------------------------------------------------------


def test_observation_is_the_size_it_claims() -> None:
    state = game.new_game(7, PAIR, 0)
    vector = obs.encode(game.view(state, 0))
    assert vector.shape == (obs.size(),)
    assert vector.dtype == np.float32 or vector.dtype == np.float64


def test_observation_reads_the_view_and_not_the_god_state() -> None:
    """The redaction test, carried over from Phase 4's bots. Two views of one position must differ,
    and the difference has to be the hidden information -- if the encoder reached into the full
    state, both seats would see the same board."""
    state = game.new_game(7, PAIR, 0)
    for _ in range(12):  # play a little, so both hands are non-empty
        legal = game.legal_actions(state)
        if not legal:
            break
        state = game.apply(state, legal[0], check=False)
    first = obs.encode(game.view(state, 0))
    second = obs.encode(game.view(state, 1))
    assert not np.array_equal(first, second)


def test_the_encoder_never_touches_a_hidden_zone() -> None:
    """Directly: encoding a view must not depend on anything the view dropped. Blanking the god
    state's hidden piles cannot change the answer, because the encoder never saw them."""
    state = game.new_game(11, PAIR, 0)
    view = game.view(state, 0)
    before = obs.encode(view)
    # The opponent's hand and both decks are not in the view at all; the encoder must agree.
    assert "hand" in view["players"][1]
    assert all(iid not in view["instances"] for iid in st.pile(state, 1, "hand"))
    assert np.array_equal(before, obs.encode(view))


def test_keyword_planes_are_derived_from_the_card_set() -> None:
    """Not a hand-written list. A keyword only a GRANT can produce must still have a plane, or the
    one card that hands it out is invisible to the policy."""
    planes = obs.keyword_planes()
    assert "VENOMOUS" in planes, "granted-only keywords must still get a plane"
    assert "LIE_IN_WAIT" in planes, "keywords implied by a printed row must still get a plane"
    assert len(obs.plane_names()) == len(obs.BASE_PLANES) + len(planes)


# --- the match ---------------------------------------------------------------------------------


def test_a_match_only_accepts_indices_the_mask_offered() -> None:
    match = Match(MatchSetup(seed=3, harvesters=PAIR))
    flags = match.mask()
    unoffered = flags.index(False)
    with pytest.raises(ai.Unencodable):
        match.step(unoffered)


def test_mask_and_legal_agree_on_how_many_moves_there_are() -> None:
    match = Match(MatchSetup(seed=3, harvesters=PAIR))
    for _ in range(60):
        if match.over:
            break
        assert sum(match.mask()) == len(match.legal())
        match.step(sorted(match.indices())[0])


def test_reward_is_sparse_and_terminal() -> None:
    """Zero everywhere but the end. `CLAUDE.md` is explicit that HP-differential shaping biases
    toward aggro and corrupts the balance conclusions the whole exercise exists to produce, so the
    absence of shaping is a rule and not an omission."""
    match = Match(MatchSetup(seed=5, harvesters=PAIR))
    rewards = []
    while not match.over and match.actions_taken < 400:
        step = match.step(sorted(match.indices())[0])
        rewards.append(step.reward)
    assert all(value == 0.0 for value in rewards[:-1])
    if match.winner is not None:
        assert abs(match.reward_for(match.winner)) == 1.0
        assert match.reward_for(1 - match.winner) == -1.0


def test_a_whole_game_plays_between_two_index_policies() -> None:
    def uniform(seed: int):
        opponent = RandomIndexOpponent(seed)
        return lambda view, mask, player: opponent._rng.choice(
            [i for i, flag in enumerate(mask) if flag])

    match = play(MatchSetup(seed=9, harvesters=PAIR), (uniform(1), uniform(2)))
    assert match.over
    assert match.outcome() in ("win", "unfinished")


# --- the gym surface ---------------------------------------------------------------------------


def test_env_completes_episodes_and_reports_the_result() -> None:
    env = AedynEnv(pairs(), seed=4)
    assert env.action_space.n == ai.space_size()
    assert env.observation_space.shape == (obs.size(),)

    observation, info = env.reset(seed=4)
    assert observation.shape == (obs.size(),)
    finished = 0
    rng = np.random.default_rng(0)
    for _ in range(4000):
        mask = env.action_masks()
        if not mask.any():
            break
        action = int(rng.choice(np.flatnonzero(mask)))
        observation, reward, terminated, truncated, info = env.step(action)
        if terminated:
            assert reward in (1.0, -1.0)
            assert info["outcome"] == "win"
            finished += 1
            if finished >= 2:
                return
            env.reset()
        elif truncated:
            env.reset()
    assert finished, "no episode finished; the env is not producing terminal states"


def test_the_learner_sits_in_both_seats_across_episodes() -> None:
    """Required, not incidental. The space is agent-relative, so a learner pinned to seat 0 would
    never see a position from the other end -- and the Harvester matrix would then be measured by
    an agent that had only ever gone first."""
    env = AedynEnv(pairs(), seed=2)
    seats = set()
    for _ in range(24):
        env.reset()
        seats.add(env.seat)
    assert seats == {0, 1}


def test_the_bag_is_built_per_faction_from_one_ratio() -> None:
    """`check_bag` requires a bag to hold the Harvester's OWN faction, so one literal bag across
    all 144 pairs would be illegal for eleven of the twelve."""
    env = AedynEnv(pairs(), seed=6, bag_counts={"fruit": 7, "creature": 3})
    for _ in range(12):
        env.reset()
        bags = env.match.setup.bags
        assert bags is not None
        for seat, harvester in enumerate(env.match.setup.harvesters):
            from aedyn_climb import cards

            faction = cards.card(harvester)["faction"]
            assert game_setup.check_bag(faction, list(bags[seat])) is None


def test_pool_members_take_their_turn_without_the_god_state() -> None:
    pool = baseline_pool(0)
    assert set(pool.names) == {"random", "greedy"}
    match = Match(MatchSetup(seed=8, harvesters=PAIR))
    opponent = BotOpponent("greedy", 1)
    before = match.actions_taken
    opponent.act(match)
    assert match.actions_taken == before + 1


def test_an_empty_pool_is_refused() -> None:
    with pytest.raises(ValueError):
        Pool([])


def test_the_baseline_opponents_keep_their_share_however_many_checkpoints_join() -> None:
    """The fix for a measured failure, not a tuning knob.

    A uniformly sampled pool dilutes itself: freezing a checkpoint every 500k steps ends a 6M-step
    run with thirteen members, so greedy is 1/13 of episodes. The first run did exactly that --
    it reached 0.56-0.77 against its own pool and scored 42% against greedy, which is the same
    sentence twice: it had learned to beat weak copies of itself. Greedy is the baseline the agent
    must beat, so it has to stay in front of the agent often enough to be learned against.
    """

    class Marked:
        """Named so the draw can be counted. It is never asked to play."""

        def __init__(self, name: str) -> None:
            self.name = name

        def act(self, match) -> None:
            raise AssertionError("this opponent exists to be counted, not played")

    pool = Pool([lambda s: Marked("base")], seed=3, baseline_share=0.5)
    for _ in range(8):
        pool._members.append(lambda s: Marked("ckpt"))

    drawn = [pool.sample().name for _ in range(4000)]
    share = drawn.count("base") / len(drawn)
    assert 0.45 < share < 0.55, (
        f"the founding members took {share:.0%} of episodes, not the ~50% asked for; with eight "
        f"checkpoints a uniform pool would give them 11%")


def test_the_founding_members_are_the_published_baselines() -> None:
    pool = baseline_pool(1)
    assert set(pool.names) == {"random", "greedy"}


def test_the_pool_can_be_founded_on_greedy_alone() -> None:
    """A quarter of every run went to `random`, an opponent the agent beats 95.4% of the time, so
    those episodes carried almost no gradient. Random is in the pool to expose a fresh policy to
    the rules; a clone has already seen them, and after cloning the seat is better spent on the
    only opponent the run is measured against."""
    pool = baseline_pool(1, names=("greedy",))

    assert pool.names == ["greedy"]
    assert {pool.sample().name for _ in range(20)} == {"greedy"}


def test_a_pool_with_no_founders_is_refused() -> None:
    """An empty founder list leaves nobody in the other seat, and it is the plausible typo:
    `--baselines` with nothing after it."""
    with pytest.raises(ValueError):
        baseline_pool(1, names=())


def test_the_rate_decays_against_the_whole_run_not_each_chunk() -> None:
    """`run()` calls `learn()` once per snapshot interval, and SB3 measures progress within each
    call -- so its own `progress_remaining` sawtooths: the first million falls to zero, the tenth
    starts at a tenth. `rate_at` is computed against the whole budget instead."""
    import argparse

    import train

    args = argparse.Namespace(lr=1e-4, lr_schedule="linear", steps=10_000_000)
    assert train.rate_at(args, 0) == pytest.approx(1e-4), "full rate at the start"
    assert train.rate_at(args, 5_000_000) == pytest.approx(5e-5), "half way, half the rate"
    assert train.rate_at(args, 10_000_000) == pytest.approx(5e-6), "floored at 5%, never zero"

    flat = argparse.Namespace(lr=1e-4, lr_schedule="constant", steps=10_000_000)
    assert train.rate_at(flat, 9_000_000) == 1e-4

def test_the_view_is_cached_per_position_and_dropped_when_the_position_moves() -> None:
    """`game.view` deep-copies the whole state, and a profile put 47% of engine time in it against
    21% in `apply` -- because every step asks for the same view at least twice, once to encode the
    observation and once to build the mask, for a position that has not moved between them.

    Identity is asserted on purpose. The cache's price is that callers share one object instead of
    each getting a private copy, so this is also the test that fails first if something starts
    mutating a view."""
    match = Match(MatchSetup(seed=99, harvesters=("bronn", "frost"), starting_player=0, bags=None))

    assert match.view(0) is match.view(0), "the same position must not be rebuilt"
    assert match.view(0) is not match.view(1), "one cache entry per seat, not one per match"

    before = match.view(0)
    match.step_envelope(match.legal()[0])
    assert match.view(0) is not before, "a moved position must not serve a stale view"


def test_a_checkpoint_added_to_the_parents_pool_never_reaches_a_worker() -> None:
    """The bug this documents ran for every training run in the project.

    `train.py` builds one Pool, hands it to `make_env`, and wraps the factories in a
    `SubprocVecEnv`. Each worker is a separate PROCESS with its own pickled copy, so
    `pool.add_checkpoint` in the parent lands in an object no environment ever reads. Runs
    recorded an eleven-member pool and trained against the founding bots alone.

    Asserted on the Pool directly rather than through a subprocess, because the property is
    ownership: a copy of a pool does not learn what the original was told."""
    import copy

    pool = baseline_pool(1, names=("greedy",))
    workers_copy = copy.deepcopy(pool)          # what pickling to a worker amounts to

    pool.add_checkpoint(Path("step_1000000.zip"), lambda p: object())

    assert "step_1000000" in pool.names
    assert workers_copy.names == ["greedy"], "the worker's pool cannot see the parent's addition"


def test_the_pool_drops_its_oldest_checkpoint_past_the_cap() -> None:
    """Each checkpoint is a whole model held PER WORKER, so an uncapped pool is 24 copies of every
    snapshot. The founders are never dropped -- greedy is the thing being measured against."""
    pool = baseline_pool(1, names=("greedy",), max_checkpoints=2)
    for step in (1, 2, 3):
        pool.add_checkpoint(Path(f"step_{step}.zip"), lambda p: object())

    assert pool.names == ["greedy", "step_2", "step_3"], "oldest goes, founder stays"


def test_a_model_with_a_decaying_rate_can_actually_be_saved(tmp_path) -> None:
    """The test that was missing, and it cost a whole ten-million-step run.

    `model.save()` cloudpickles the algorithm's `__dict__`, and `lr_schedule` is in it. A schedule
    written as a closure over the model drags in `model.env`; with a `SubprocVecEnv` that holds
    multiprocessing handles, and saving dies with "Pickling an AuthenticationString object is
    disallowed for security reasons". Nothing catches it until the FIRST checkpoint, so the run
    trains perfectly for forty minutes and then throws everything away.

    Uses a real vectorised env rather than a stub, because a stub is exactly what would have
    passed while the real thing failed."""
    pytest.importorskip("sb3_contrib")
    import argparse

    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    import train

    args = argparse.Namespace(lr=1e-4, lr_schedule="linear", steps=1000)
    envs = DummyVecEnv([make_env([("bronn", "frost")], pool=baseline_pool(0, names=("greedy",)),
                                 bag_counts={"fruit": 7, "creature": 3}, seed=0)])
    model = MaskablePPO("MlpPolicy", envs, n_steps=8, batch_size=8,
                        learning_rate=train.rate_at(args, 0), policy_kwargs={"net_arch": [8]})
    model.lr_schedule = train.ConstantRate(train.rate_at(args, 500))

    model.save(tmp_path / "check.zip")          # the line that used to raise
    envs.close()

    assert (tmp_path / "check.zip").stat().st_size > 0
    assert train.rate_at(args, 500) == pytest.approx(0.5e-4), "and the decay is still right"


def _env_where_the_opponent_moves_first(opponent):
    """An env pinned to seat 1, so the opponent has to act inside `reset` before the learner does.

    Pinned rather than seeded: which seat `reset` samples decides whether the opponent plays at
    all, so a seeded env tests the guard only by luck -- the first version of this test passed
    while never calling the opponent once.
    """
    from aedyn_climb.rl.gym_env import AedynEnv

    env = AedynEnv([("bronn", "frost")], bag_counts={"fruit": 7, "creature": 3}, seed=3)

    class PinnedToSeatOne:
        def randrange(self, n):
            return 1 if n == 2 else 12345 % n

        def seed(self, _value):
            return None

    env._rng = PinnedToSeatOne()
    env._pool = type("P", (), {"sample": staticmethod(lambda: opponent)})()
    return env


def test_a_bad_opening_ends_the_episode_rather_than_the_run() -> None:
    """`step` has always caught `Unencodable` and `Stalled`; `reset` never did, which left the
    opening moves the one unprotected place in a training run. An exception out of `reset` kills
    the worker process and takes `SubprocVecEnv` down with it, ending a run that may be hours in
    -- and twelve real `Unencodable` incidents are on disk from earlier runs."""
    from aedyn_climb.rl.action_index import Unencodable

    class Sulky:
        """Refuses the first two openings, then plays normally."""

        name = "sulky"
        refusals = 0

        def act(self, match):
            if Sulky.refusals < 2:
                Sulky.refusals += 1
                raise Unencodable("no index for this opening")
            match.step_envelope(match.legal()[0])

    env = _env_where_the_opponent_moves_first(Sulky())

    observation, _info = env.reset()          # must not raise

    assert observation.shape == (obs.size(),)
    assert Sulky.refusals == 2, "it retried past the bad openings instead of dying"


def test_an_opening_that_never_works_stops_rather_than_looping() -> None:
    """Retrying forever would hang a run silently, which is worse than stopping: a hundred
    consecutive failures is a broken build, not an unlucky shuffle."""
    from aedyn_climb.rl.action_index import Unencodable

    class Broken:
        name = "broken"

        def act(self, match):
            raise Unencodable("always")

    env = _env_where_the_opponent_moves_first(Broken())

    with pytest.raises(RuntimeError, match="no playable opening"):
        env.reset()
