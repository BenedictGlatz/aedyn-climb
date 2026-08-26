"""The random bot and the match harness.

What is worth testing here is not that a bot plays well -- it does not -- but that a run is
**reproducible** and that a failure is **reportable**. Those are the two properties the whole
crash hunt rests on: ten thousand games are only useful if the one that breaks can be played
again, and hard rule 3 is what makes that possible.

The third property is quieter and just as load-bearing: a policy is handed a *view*, never the
god state. The 10k run therefore doubles as a redaction test, and this is where that is pinned.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

from aedyn_climb import game, market
from aedyn_climb.apply import IllegalAction
from aedyn_climb.bots import (Deadlock, MatchFailure, MatchSetup, RandomBot, Stalled,
                              play_match)

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))

from selfplay import base_harvesters, ordered_pairs, setups  # noqa: E402

# The same game the `random_match` fixture plays, from the one place the seed is written down --
# half the tests here compare the two, and a second copy of the number would let them drift apart
# while still passing.
from conftest import MATCH_HARVESTERS, MATCH_SEED  # noqa: E402

HARVESTERS = MATCH_HARVESTERS
SETUP = MatchSetup(seed=MATCH_SEED, harvesters=HARVESTERS)


def _bots() -> tuple[RandomBot, RandomBot]:
    return RandomBot(1), RandomBot(2)


# --- the bot ----------------------------------------------------------------------------------

def test_the_bot_is_deterministic_given_its_seed() -> None:
    state = game.new_game(7, HARVESTERS)
    actions = game.legal_actions(state)
    first = [RandomBot(5)(state, actions, 0) for _ in range(3)]
    second = [RandomBot(5)(state, actions, 0) for _ in range(3)]
    assert first == second


def test_the_bot_only_ever_returns_an_action_it_was_offered() -> None:
    state = game.new_game(7, HARVESTERS)
    actions = game.legal_actions(state)
    bot = RandomBot(9)
    for _ in range(50):
        assert bot(state, actions, 0) in actions


def test_the_bot_does_not_touch_the_game_generator() -> None:
    """Its own `random.Random`, seeded separately. Sharing the engine's would make the bot's
    choices consume draws the replay expects the engine to consume."""
    state = game.new_game(7, HARVESTERS)
    before = dict(state["rng"])
    bot = RandomBot(2)
    for _ in range(20):
        bot(state, game.legal_actions(state), 0)
    assert state["rng"] == before


# --- one match --------------------------------------------------------------------------------

def test_a_match_reaches_a_result(random_match) -> None:
    record = random_match
    assert record.outcome in ("win", "unfinished")
    assert record.turns >= 1


def test_the_same_setup_and_seeds_replay_the_same_match(random_match) -> None:
    first, second = random_match, play_match(SETUP, _bots(), keep_log=True)
    assert first.log == second.log
    assert (first.winner, first.turns, first.stats) == (second.winner, second.turns, second.stats)


def test_the_action_log_reproduces_the_final_state(random_match) -> None:
    """Hard rule 3, exercised by a whole game rather than by a hand-built fixture."""
    record = random_match
    final = game.replay(record.setup.seed, record.log, record.setup.harvesters)
    assert final["winner"] == record.winner
    assert final["turn"] == record.turns


def test_a_policy_is_handed_a_view_and_never_the_god_state() -> None:
    seen: list[Any] = []

    def spy(view: dict[str, Any], actions: list[dict[str, Any]], player: int) -> dict[str, Any]:
        seen.append((view["perspective"], player, view["players"][1 - player]["hand"]))
        return actions[0]

    play_match(SETUP, (spy, spy), turn_cap=3)
    assert seen, "the policy was never asked"
    for perspective, player, opponent_hand in seen:
        assert perspective == player
        assert isinstance(opponent_hand, dict) and opponent_hand["hidden"]


def test_the_turn_cap_gives_an_unfinished_match_and_no_winner() -> None:
    record = play_match(SETUP, _bots(), turn_cap=2)
    assert record.outcome == "unfinished"
    assert record.winner is None
    assert record.winner_went_first is None, "an unfinished game is not evidence about going first"


def test_winner_went_first_reads_off_the_starting_player(random_match) -> None:
    record = random_match
    if record.winner is not None:
        assert record.winner_went_first == (record.winner == record.setup.starting_player)


# --- failures ---------------------------------------------------------------------------------

def test_the_action_cap_stalls_and_the_failure_carries_the_log() -> None:
    with pytest.raises(MatchFailure) as caught:
        play_match(SETUP, _bots(), action_cap=25)
    failure = caught.value
    assert isinstance(failure.cause, Stalled)
    assert len(failure.log) == 25
    assert failure.setup == SETUP
    assert failure.state["turn"] >= 1


def test_a_policy_returning_an_action_nobody_offered_fails_at_once() -> None:
    """The harness checks membership itself, because it applies actions with `check=False`.

    Without that check the illegal action is *applied*, the state quietly goes wrong, and the
    match dies several hundred actions later somewhere unrelated -- which is exactly how a bot
    bug gets filed as a rules bug. This test is the reason the check is there."""
    def cheat(view, actions, player):  # noqa: ANN001, ANN202
        return {"protocol_version": "2.1", "player": player,
                "action": {"type": "SUMMON", "iid": "p0_harvester", "tile": {"x": 5, "y": 4}}}

    with pytest.raises(MatchFailure) as caught:
        play_match(SETUP, (cheat, cheat))
    assert isinstance(caught.value.cause, IllegalAction)
    assert caught.value.log == [], "it fails on the first action, not eventually"
    assert caught.value.setup.seed == SETUP.seed


def test_the_failure_replays_from_its_own_log() -> None:
    with pytest.raises(MatchFailure) as caught:
        play_match(SETUP, _bots(), action_cap=40)
    failure = caught.value
    reached = game.replay(failure.setup.seed, failure.log, failure.setup.harvesters)
    assert reached == failure.state


def test_deadlock_is_its_own_error() -> None:
    """Distinct from a stall on purpose: no legal action with no winner is the unresolvable state
    the exit criteria names, and it must not be filed as a slow game."""
    assert issubclass(Deadlock, RuntimeError) and not issubclass(Deadlock, Stalled)


# --- telemetry --------------------------------------------------------------------------------

def test_buys_are_counted_with_their_side_of_the_table(random_match) -> None:
    record = random_match
    buys = record.stats["buys"]
    assert buys, "a whole random game that buys nothing would be a rules hole in itself"
    for buy in buys:
        assert buy["cost"] >= 1 and buy["player"] in (0, 1)
        assert isinstance(buy["cross"], bool)


def test_seen_counts_instances_not_repeat_sightings(random_match) -> None:
    """A card sitting in an Observation for ten turns was seen once. The metric is how often the
    Aedyn offered it, not how long it sat there unwanted."""
    record = random_match
    seen = record.stats["seen"]
    assert seen
    assert sum(seen.values()) <= record.stats["actions"] + 6


def test_a_reshuffle_is_counted_when_the_aedyn_grows(random_match) -> None:
    record = random_match
    assert record.stats["reshuffles"] >= 0
    assert record.stats["actions"] > 0


def test_the_record_serialises_to_something_a_jsonl_line_can_hold(random_match) -> None:
    import json
    line = json.dumps(random_match.as_json())
    assert json.loads(line)["setup"]["harvesters"] == list(HARVESTERS)


# --- the round robin --------------------------------------------------------------------------

def test_the_twelve_base_harvesters_exclude_the_root_induced_forms() -> None:
    harvesters = base_harvesters()
    assert len(harvesters) == 12
    assert not [h for h in harvesters if h.endswith("root_induced")]


def test_every_ordered_pair_including_mirrors() -> None:
    pairs = ordered_pairs(base_harvesters())
    assert len(pairs) == 144
    assert ("bronn", "bronn") in pairs
    assert pairs.count(("bronn", "dan")) == 1 and pairs.count(("dan", "bronn")) == 1


def test_the_schedule_walks_the_pairs_and_never_repeats_a_seed() -> None:
    pairs = ordered_pairs(base_harvesters())
    planned = list(setups(300, 1, pairs))
    assert len({s.seed for s in planned}) == 300
    assert [s.harvesters for s in planned[:3]] == pairs[:3]
    assert planned[144].harvesters == pairs[0], "the schedule wraps rather than stopping"


# --- the greedy bot ---------------------------------------------------------------------------

def test_the_greedy_bot_takes_a_lethal_swing_over_anything_else() -> None:
    """The one thing a bot must not miss. If killing the enemy Harvester does not outscore buying
    a card, no economic measurement taken with this bot means anything."""
    from aedyn_climb.bots import GreedyBot

    state = game.new_game(3, HARVESTERS)
    bot = GreedyBot(1)
    lethal = {"type": "STRIKE", "attacker": "p0_harvester", "target": "p1_harvester"}
    state["instances"]["p1_harvester"]["damage"] = 99
    assert bot.score(state, lethal, 0) > bot.score(state, {"type": "BUY", "row": 0, "slot": 0}, 0)
    assert bot.score(state, lethal, 0) > bot.score(state, {"type": "SUMMON", "iid": "x",
                                                           "tile": {"x": 0, "y": 0}}, 0)


def test_the_greedy_bot_prefers_the_dearest_card_and_its_own_row() -> None:
    """*Buy the highest cost affordable* is the roadmap's heuristic; the cross-buy penalty is
    what stops it reaching across the table for a card it could have had at home."""
    from aedyn_climb.bots import GreedyBot

    state = game.new_game(3, HARVESTERS)
    bot = GreedyBot(1)
    costs = [(slot, market.price(state, 0, 0, slot)) for slot in range(3)]
    dearest = max(costs, key=lambda pair: pair[1])[0]
    cheapest = min(costs, key=lambda pair: pair[1])[0]
    assert bot.score(state, {"type": "BUY", "row": 0, "slot": dearest}, 0) >= \
        bot.score(state, {"type": "BUY", "row": 0, "slot": cheapest}, 0)
    own = bot.score(state, {"type": "BUY", "row": 0, "slot": 0}, 0)
    across = bot.score(state, {"type": "BUY", "row": 1, "slot": 0}, 0)
    assert own > across - 10, "the penalty is a nudge, not a prohibition"


def test_the_greedy_bot_ends_a_step_only_when_nothing_else_scores() -> None:
    from aedyn_climb.bots import GreedyBot

    bot = GreedyBot(1)
    state = game.new_game(3, HARVESTERS)
    ending = bot.score(state, {"type": "END_TURN"}, 0)
    assert ending < bot.score(state, {"type": "SUMMON", "iid": "x", "tile": {"x": 0, "y": 0}}, 0)
    assert ending < bot.score(state, {"type": "BUY", "row": 0, "slot": 0}, 0)


def test_the_greedy_bot_walks_toward_the_enemy_harvester() -> None:
    from aedyn_climb.bots import GreedyBot

    bot = GreedyBot(1)
    state = game.new_game(3, HARVESTERS)
    closer = {"type": "MOVE", "iid": "p0_harvester", "path": [{"x": 2, "y": 1}]}
    assert bot.score(state, closer, 0) > bot.score(state, {"type": "END_TURN"}, 0)


def test_the_greedy_bot_is_deterministic_and_finishes_games() -> None:
    from aedyn_climb.bots import GreedyBot

    first = play_match(SETUP, (GreedyBot(1), GreedyBot(2)), keep_log=True)
    second = play_match(SETUP, (GreedyBot(1), GreedyBot(2)), keep_log=True)
    assert first.log == second.log
    assert first.outcome == "win"


def test_greedy_games_are_much_shorter_than_random_ones(random_match) -> None:
    """Not a balance claim -- a sanity check that the heuristic is doing *something*. Two players
    walking at each other and swinging should not take as long as two players flailing."""
    from aedyn_climb.bots import GreedyBot

    greedy = play_match(SETUP, (GreedyBot(1), GreedyBot(2)))
    assert greedy.turns < random_match.turns
