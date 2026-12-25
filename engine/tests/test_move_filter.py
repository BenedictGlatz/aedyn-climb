"""The filter that keeps a trained agent from feeding the enemy for nothing."""

from __future__ import annotations

import boards
from aedyn_climb import legal, state as st
from aedyn_climb.bots.match import MatchSetup
from aedyn_climb.rl import move_filter
from aedyn_climb.rl.env import Match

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
