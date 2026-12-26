"""The filter that keeps a trained agent from feeding the enemy for nothing."""

from __future__ import annotations

import random
from pathlib import Path
from types import SimpleNamespace

import boards
from aedyn_climb import legal, state as st
from aedyn_climb.bots.match import MatchSetup
from aedyn_climb.rl import move_filter, policies
from aedyn_climb.rl.env import Match
from aedyn_climb.rl.gym_env import AedynEnv
from aedyn_climb.rl.policies import baseline_pool

PLAIN = "provisions_valley"  # Root and nothing else
AIMED = "vortex_bloom"  # acts on whoever eats it


def _wasted(state: dict) -> list[dict]:
    return [entry["action"] for entry in
            move_filter.wasted_feeds(state, legal.legal_actions(state))]


def test_only_the_enemy_half_of_a_root_only_feed_is_wasted() -> None:
    state = boards.scenario(p0_hand=[PLAIN], harvester_tiles=((2, 2), (2, 4)))
    wasted = _wasted(state)

    assert [action["consumer"] for action in wasted] == [st.harvester(state, 1)]


def test_a_fruit_that_acts_on_its_consumer_may_still_go_to_the_enemy() -> None:
    state = boards.scenario(p0_hand=[AIMED], harvester_tiles=((2, 2), (2, 4)))

    assert _wasted(state) == []


def test_the_mask_loses_exactly_the_wasted_feeds_and_only_when_asked() -> None:
    match = Match(MatchSetup(seed=3, harvesters=("bronn", "doralu"), starting_player=0,
                             bags=None))
    seen = 0
    for _ in range(40):
        if match.over:
            break
        plain = move_filter.play_mask(match)
        blocked = move_filter.play_mask(match, block_waste=True)
        wasted = move_filter.wasted_feeds(match.state, match.legal())
        assert plain.sum() == len(match.indices())
        assert plain.sum() - blocked.sum() == len(wasted)
        assert blocked.any()
        seen += len(wasted)
        match.step(int(blocked.nonzero()[0][0]))
    assert seen, "the game never offered a wasted feed, so this proved nothing"


def test_a_banned_card_is_the_only_purchase_that_disappears() -> None:
    match = Match(MatchSetup(seed=3, harvesters=("bronn", "doralu"), starting_player=0,
                             bags=None))
    pick = random.Random(0)
    seen = others = 0
    for _ in range(400):
        if match.over:
            break
        state = match.state
        buys = [entry["action"] for entry in match.legal() if entry["action"]["type"] == "BUY"]
        names = [st.card_id(state, st.pile(state, buy["row"], "observation")[buy["slot"]])
                 for buy in buys]
        plain = move_filter.play_mask(match)
        if names:
            banned = move_filter.play_mask(match, never_buy=names[0])
            assert plain.sum() - banned.sum() == names.count(names[0])
            assert banned.any()
            seen += 1
            others += len(set(names)) > 1
        match.step(int(pick.choice(plain.nonzero()[0])))
    assert seen and others, "nothing was ever for sale, so this proved nothing"


def test_the_training_environment_hides_the_wasted_feeds_from_the_learner() -> None:
    env = AedynEnv([("bronn", "doralu")], pool=baseline_pool(0, names=("greedy",)), seed=5,
                   block_waste=True)
    env.reset(seed=5)
    seen = 0
    for _ in range(60):
        mask = env.action_masks()
        wasted = move_filter.wasted_feeds(env.match.state, env.match.legal())
        assert mask.sum() == len(env.match.indices()) - len(wasted)
        seen += len(wasted)
        _, _, terminated, truncated, _ = env.step(int(mask.nonzero()[0][0]))
        if terminated or truncated:
            env.reset()
    assert seen, "the learner was never offered a wasted feed, so this proved nothing"


def test_past_selves_play_by_the_same_filter(monkeypatch) -> None:
    """Otherwise the learner would train against a weaker habit it no longer has."""
    monkeypatch.setattr(policies.networks, "encoder_for_model",
                        lambda model: SimpleNamespace(encode=None))
    pool = baseline_pool(0, baseline_share=0.0, block_waste=True)
    pool.add_checkpoint(Path("old.zip"), lambda path: object())

    assert pool.sample()._block_waste
