"""Determinism, replay, the view, and the golden files.

Hard rule 3: **the engine is deterministic given a seed, and every game is replayable from
`(seed, action_log)`.** That underpins the tests, the RL training and every bug report -- a state
on its own is a symptom, while a seed and a list of actions is the disease.

The golden files in `engine/tests/golden/` are the strongest form of it: a recorded action log,
and the state it must produce. One of them is chosen to run long enough to trigger an Aedyn
reshuffle, which is the only mid-game seeded random event in the game (Q24) and therefore the one
place a replay could silently diverge.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

import boards
import aedyn_climb as ac
from aedyn_climb import board, cards, effective, setup, state as st
from conftest import assert_valid

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
#: Each golden game: a name, a seed, the two Harvesters, who starts, and the bot seed that chose
#: the actions. Together they are the whole input -- the action log itself is the recorded output.
#: `reshuffle`'s seed was re-picked when the board turned out to be 5x6 rather than 6x5:
#: on the corrected geometry the old one ended before the Aedyn ever cycled, and a fixture
#: that no longer covers the thing it exists for is worse than no fixture.

#: A creature with printed stats worth buffing, for the view test below. The same card
#: `test_engine_turn.py` uses for Q9, and for the same reason: it is a plain 2-line creature.
LINE_2 = "supersonic_beetle"

GOLDEN_GAMES = [
    ("opening", 20260820, ("nobb_apprentice", "bronn"), 0, 11, 60),
    ("reshuffle", 161803, ("ember", "tharo"), 1, 18, 900),
]


def _random_game(seed: int, harvesters: tuple[str, str], starting_player: int,
                 bot_seed: int, steps: int) -> tuple[list[dict], dict]:
    """Play a game with a random-legal bot and return `(action log, final state)`."""
    chooser = random.Random(bot_seed)
    state = ac.new_game(seed, harvesters, starting_player)
    log: list[dict] = []
    for _ in range(steps):
        options = ac.legal_actions(state)
        if not options:
            break
        action = chooser.choice(options)
        log.append(action)
        state = ac.apply(state, action)
        if state["winner"] is not None:
            break
    return log, state


# --- determinism ------------------------------------------------------------------------------


def test_the_same_seed_deals_the_same_game() -> None:
    first = ac.new_game(20260820)
    second = ac.new_game(20260820)
    assert first == second


def test_a_different_seed_deals_a_different_game() -> None:
    assert ac.new_game(1)["aedyn"] != ac.new_game(2)["aedyn"]


def test_the_draw_count_records_every_random_number_consumed() -> None:
    """`rng.draws` is what lets a snapshot resume exactly rather than only replaying from turn
    one -- which is what a bug report attached to a mid-game state needs."""
    state = ac.new_game(20260820)
    assert state["rng"]["draws"] > 0

    from aedyn_climb import rng

    before = state["rng"]["draws"]
    rng.shuffled(state["rng"], ["a", "b", "c"])
    assert state["rng"]["draws"] == before + 2, "one draw per Fisher-Yates swap"


def test_apply_does_not_touch_the_state_it_was_given() -> None:
    """Pure over plain data (hard rule 4). The purity that matters is at this boundary, because
    that is where replay, testing and any future port depend on it."""
    state = ac.new_game(20260820)
    before = json.dumps(state, sort_keys=True)

    ac.apply(state, ac.legal_actions(state)[0])
    assert json.dumps(state, sort_keys=True) == before


def test_replaying_a_log_reproduces_the_state_exactly() -> None:
    log, expected = _random_game(4242, ("dalora", "frost"), 0, 3, 200)
    assert ac.replay(4242, log, ("dalora", "frost"), 0) == expected


# --- the opening ------------------------------------------------------------------------------


def test_a_new_game_matches_the_setup_rules(state_validator) -> None:
    """Shuffle, place both Harvesters in the centre of their first row, reveal three cards each
    into the two Observations."""
    state = ac.new_game(20260820)
    assert_valid(state_validator, state)

    dealt = [iid for iid, inst in state["instances"].items()
             if not iid.startswith("made_")]
    assert len(dealt) == 80 + 10 + 10 + 2, "the Aedyn, two bags and two Harvesters"
    assert all(slot is not None for player in state["players"]
               for slot in player["observation"])
    assert len(state["aedyn"]) == 80 - 6

    for player in (0, 1):
        harvester = st.instance(state, st.harvester(state, player))
        assert harvester["zone"] == "field"
        assert harvester["tile"]["y"] == board.home_row(player), "their own first row"

    # The rules say *the centre of their first row*, and a row of five has one. This is the
    # assertion that was impossible to write while the board was read as six wide, which is how
    # the transposition survived into Phase 4: the placement code invented a mirror rule to
    # explain away the fact that the two Harvesters sat in different columns. They do not.
    tiles = [st.instance(state, st.harvester(state, player))["tile"] for player in (0, 1)]
    assert tiles[0]["x"] == tiles[1]["x"], "the two Harvesters face each other down one column"
    assert tiles[0]["x"] == board.BOARD_WIDTH // 2, "and that column is the centre"
    assert board.BOARD_WIDTH % 2 == 1, "a row with no centre has no centre to place them in"


def test_a_starter_bag_is_three_creatures_and_seven_provisions() -> None:
    """Q26 and Q27: the bag is not a choice yet. Three copies of the one starter creature of the
    Harvester's faction, and seven of that faction's own Provisions -- which is not cosmetic,
    because it decides whether *your Forest cards* counts the seven Provisions in a Forest bag."""
    from aedyn_climb import cards

    for faction in ("forest", "water", "mountain", "valley"):
        bag = setup.starter_bag(faction)
        assert len(bag) == 10
        kinds = [cards.card(card_id)["type"] for card_id in bag]
        assert kinds.count("creature") == 3 and kinds.count("fruit") == 7
        assert all(cards.card(card_id)["faction"] == faction for card_id in bag)


# --- the view ---------------------------------------------------------------------------------


@pytest.mark.parametrize("viewer", [0, 1])
def test_a_view_hides_what_a_physical_table_hides(state_validator, viewer: int) -> None:
    """Both deck orders, the Aedyn, and the opponent's hand. Everything else is public, because at
    a table it is. The redaction is **structural**: a leaking view fails schema validation rather
    than failing review, which is the one bug in `state.json` that cannot be caught by reading
    it."""
    state = ac.new_game(20260820)
    seen = ac.view(state, viewer)
    assert_valid(state_validator, seen)

    assert seen["aedyn"] == {"hidden": True, "count": len(state["aedyn"])}
    for side in (0, 1):
        assert seen["players"][side]["deck"]["hidden"] is True
        if side == viewer:
            assert isinstance(seen["players"][side]["hand"], list)
        else:
            assert seen["players"][side]["hand"]["hidden"] is True


@pytest.mark.parametrize("viewer", [0, 1])
def test_a_hidden_zone_names_no_instances(viewer: int) -> None:
    """Counting is allowed; naming is not. Listing the ids would let a card be tracked from a hand
    through a drain and a reshuffle back into a deck by watching one instance id move, which is
    information no physical table gives away -- so the instances go too."""
    state = ac.new_game(20260820)
    seen = ac.view(state, viewer)

    hidden = set(state["aedyn"]) | set(state["players"][0]["deck"]) \
        | set(state["players"][1]["deck"]) | set(state["players"][1 - viewer]["hand"])
    assert not (hidden & set(seen["instances"]))


@pytest.mark.parametrize("viewer", [0, 1])
def test_a_view_answers_the_sums_a_client_may_not_do(state_validator, viewer: int) -> None:
    """Protocol 2.5. `remaining_hp` is base HP plus every modifier and every aura, less damage --
    the arithmetic hard rule 1 keeps out of the client, and the number a player most wants to see.

    The board is contrived rather than an opening, because an opening has no modifiers on it and
    would pass with the additions left out entirely. Checked against `effective` itself, which is
    the point: the field is that function's answer, carried to a client that cannot call it.
    """
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[(LINE_2, (2, 3))])
    buffed = boards.find(state, LINE_2)
    st.instance(state, buffed)["modifiers"] = [
        {"source": buffed, "duration": "END_OF_TURN",
         "stats": {"attack": 2, "hp": 3, "movement": 0}}
    ]
    st.instance(state, buffed)["damage"] = 1

    seen = ac.view(state, viewer)
    assert_valid(state_validator, seen)

    for iid, inst in seen["instances"].items():
        if inst["zone"] != "field":
            assert "effective" not in inst, "a card off the field is at nothing in particular"
            continue
        if cards.card(st.card_id(state, iid))["stats"] is None:
            assert "effective" not in inst, "a Fruit has no stats, which is not a stat of zero"
            continue
        assert inst["effective"] == {
            "attack": effective.stats(state, iid)["attack"],
            "movement": effective.stats(state, iid)["movement"],
            "max_hp": effective.max_hp(state, iid),
            "remaining_hp": effective.remaining_hp(state, iid),
        }

    # The one card the fixture exists for: printed stats would say none of this.
    shown = seen["instances"][buffed]["effective"]
    printed = cards.card(st.card_id(state, buffed))["stats"]
    assert shown["attack"] == printed["attack"] + 2
    assert shown["max_hp"] == printed["hp"] + 3
    assert shown["remaining_hp"] == shown["max_hp"] - 1


def test_the_god_document_carries_no_effective_stats(state_validator) -> None:
    """It is derived, so it lives only where it is rebuilt from scratch. In the state the engine
    mutates it would be a second copy of the truth that every `apply` has to remember, which is
    the mistake the board itself avoids by being derived from instances rather than stored."""
    state = ac.new_game(20260820)
    assert_valid(state_validator, state)
    assert not any("effective" in inst for inst in state["instances"].values())


# --- the golden files ---------------------------------------------------------------------------


@pytest.mark.parametrize("name,seed,harvesters,starter,bot_seed,steps", GOLDEN_GAMES)
def test_a_recorded_game_replays_to_the_recorded_state(
    name: str, seed: int, harvesters: tuple[str, str], starter: int, bot_seed: int, steps: int,
    state_validator,
) -> None:
    """`(seed, action_log) -> expected state`, byte for byte.

    Regenerate with `python engine/tools/record_golden.py` after a deliberate rules change, and
    read the diff before committing it: this test failing is either a bug or a decision, and the
    diff is how you tell which.
    """
    golden = json.loads((GOLDEN_DIR / f"{name}.json").read_text(encoding="utf-8"))
    assert golden["seed"] == seed and golden["harvesters"] == list(harvesters)

    replayed = ac.replay(seed, golden["actions"], harvesters, starter)
    assert_valid(state_validator, replayed)
    assert replayed == golden["final_state"], (
        f"golden game '{name}' diverged -- regenerate it deliberately, never to make this pass"
    )


def test_the_reshuffle_golden_game_actually_triggers_a_reshuffle() -> None:
    """The reason that fixture is long. The Aedyn reshuffling from the two Observation Decay
    piles is the only mid-game seeded random event in the game, so a replay that never reaches
    one has not tested the thing the golden files exist for."""
    golden = json.loads((GOLDEN_DIR / "reshuffle.json").read_text(encoding="utf-8"))
    assert golden["reshuffles"] >= 2, "this fixture is only worth its length if it reshuffles"


def test_a_random_game_never_leaves_the_schema(state_validator) -> None:
    """The cheapest crash test there is, and a small rehearsal for Phase 4's ten thousand games:
    every state a random-legal bot can reach is a state the protocol accepts."""
    chooser = random.Random(99)
    state = ac.new_game(777, ("butch", "eery"), 0)
    for _ in range(150):
        options = ac.legal_actions(state)
        if not options:
            break
        state = ac.apply(state, chooser.choice(options))
        assert_valid(state_validator, state)
        if state["winner"] is not None:
            break


def test_an_illegal_action_is_refused() -> None:
    state = boards.scenario(p0=[("chomper", (2, 1))])
    nonsense = {"protocol_version": setup.PROTOCOL_VERSION, "player": 1,
                "action": {"type": "END_TURN"}}
    with pytest.raises(ac.IllegalAction):
        ac.apply(state, nonsense)
