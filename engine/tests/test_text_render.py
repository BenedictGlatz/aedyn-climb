"""The text renderer: does it draw the board, and does it obey the i18n rule.

The interesting tests here are not the ones that check a grid is 6 wide. They are the two
contract tests: **every action type has a description** -- the eleven in `action.json`, not the
ones a random game happened to produce -- and **every key the renderer builds at run time exists
in `en.json`**, since `ui.zone.` + a zone name is a key nothing would notice was missing until a
player hit that zone.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

from aedyn_climb import board, effective, game, locale, market, registry
from aedyn_climb.text import (board_lines, describe, describe_all, render_action_log,
                              render_state)
from aedyn_climb.text import panels
from aedyn_climb.text.board import range_text, threatened
from aedyn_climb.bots import RandomBot

REPO_ROOT = Path(__file__).resolve().parents[2]
TEXT_DIR = REPO_ROOT / "engine" / "src" / "aedyn_climb" / "text"

HARVESTERS = ("nobb_apprentice", "bronn")


@pytest.fixture()
def fresh():
    return game.new_game(7, HARVESTERS)


# --- the grid ---------------------------------------------------------------------------------

def test_board_is_five_rows_of_two_lines_between_rules(fresh) -> None:
    lines = board_lines(fresh)
    rules = [line for line in lines if set(line.strip()) <= {"+", "-"}]
    assert len(rules) == board.BOARD_HEIGHT + 1
    assert len({len(line) for line in lines[1:]}) == 1, "every drawn line is the same width"


def test_board_is_drawn_from_player_zero_seat(fresh) -> None:
    """The far row at the top, your own home row at the bottom -- the board as it sits in front of
    you. The two players sit at opposite ends, so one of them is always reading it upside down;
    player 0's seat is the one the renderer picks."""
    labelled = [line[0] for line in board_lines(fresh) if line[:1].isdigit()]
    assert labelled == [str(y) for y in reversed(range(board.BOARD_HEIGHT))]


def test_both_harvesters_appear_on_the_board(fresh) -> None:
    drawn = "\n".join(board_lines(fresh))
    assert "0Nobb" in drawn and "1Bronn" in drawn


def test_legend_names_every_card_on_the_field(fresh) -> None:
    """The grid has seven columns and a name has as many as it likes; the legend is the record.

    Read through `locale.card_name` rather than typed out. Phase 5 step 7 split the epithet off
    into `card.<id>.subtitle` so the card frame could print it on a second line, which shortened
    every Harvester's name here -- a hardcoded string would have made that a renderer failure
    instead of what it was, a locale change.
    """
    rendered = render_state(fresh)
    for card_id, iid in ((HARVESTERS[0], "p0_harvester"), (HARVESTERS[1], "p1_harvester")):
        assert f"{locale.card_name(card_id)}[{iid}]" in rendered


# --- describing actions -----------------------------------------------------------------------

def _one_of_each() -> dict[str, dict]:
    """A well-formed example of every action type. Written out rather than harvested from a game,
    because the point is to cover the eleven the protocol declares."""
    tile = {"x": 2, "y": 1}
    return {
        "MOVE": {"type": "MOVE", "iid": "p0_harvester", "path": [tile]},
        "SUMMON": {"type": "SUMMON", "iid": "p0_bag_09", "tile": tile},
        "STRIKE": {"type": "STRIKE", "attacker": "p0_harvester", "target": "p1_harvester"},
        "EAT_FRUIT": {"type": "EAT_FRUIT", "fruit": "p0_bag_04", "consumer": "p0_harvester"},
        "ACTIVATE": {"type": "ACTIVATE", "iid": "p0_harvester", "effect_index": 0},
        "BUY": {"type": "BUY", "row": 1, "slot": 0},
        "REFRESH": {"type": "REFRESH", "slot": 2},
        "BEGIN_STEP": {"type": "BEGIN_STEP", "step": "movement"},
        "END_TURN": {"type": "END_TURN"},
        "PASS": {"type": "PASS"},
        "CHOOSE": {"type": "CHOOSE", "targets": ["p1_harvester"]},
    }


def test_every_action_type_has_a_description(fresh) -> None:
    declared = registry.registry()["vocabularies"]["action_type"]
    examples = _one_of_each()
    assert sorted(examples) == sorted(declared), "an action type with no example is untested"
    for kind, action in examples.items():
        text = describe(fresh, {"protocol_version": "2.1", "player": 0, "action": action})
        assert text and not text.startswith("ui."), kind


def test_an_unknown_action_type_raises(fresh) -> None:
    """Silence would be worse: a client sending a type the renderer forgot should be loud."""
    with pytest.raises(KeyError):
        describe(fresh, {"protocol_version": "2.1", "player": 0, "action": {"type": "TELEPORT"}})


def test_every_choose_answer_is_describable(fresh) -> None:
    answers = [{"targets": []}, {"number": 3}, {"order": [1, 0]},
               {"tile": {"x": 0, "y": 0}}, {"consumer": "p0_harvester"}]
    for answer in answers:
        action = {"type": "CHOOSE", **answer}
        text = describe(fresh, {"protocol_version": "2.1", "player": 0, "action": action})
        assert text.startswith(locale.text("ui.action.choose", what="").strip()[:6])


def test_describe_all_numbers_the_actions_it_was_given(fresh) -> None:
    actions = game.legal_actions(fresh)
    lines = describe_all(fresh, actions)
    assert len(lines) == len(actions)
    assert lines[0].split()[0] == "0"


def test_buy_names_the_cross_buy_price(fresh) -> None:
    """The +1 is the whole cross-buy rule, so the description a player reads has to carry it."""
    own = describe(fresh, {"protocol_version": "2.1", "player": 0,
                           "action": {"type": "BUY", "row": 0, "slot": 0}})
    across = describe(fresh, {"protocol_version": "2.1", "player": 0,
                              "action": {"type": "BUY", "row": 1, "slot": 0}})
    assert locale.text("ui.row.own") in own
    assert locale.text("ui.row.cross") in across


# --- the i18n contract ------------------------------------------------------------------------

def test_every_literal_ui_key_in_the_renderer_exists() -> None:
    strings = locale.strings()
    used = set()
    for path in TEXT_DIR.glob("*.py"):
        used |= set(re.findall(r'"(ui\.[a-z_.]+)"', path.read_text(encoding="utf-8")))
    missing = sorted(key for key in used if not key.endswith(".") and key not in strings)
    assert not missing, f"renderer asks for strings that do not exist: {missing}"


@pytest.mark.parametrize("prefix,vocabulary", [
    ("ui.zone.", "state_zone"), ("ui.step.", "turn_step"), ("ui.phase.", "phase"),
])
def test_every_vocabulary_word_has_a_label(prefix: str, vocabulary: str) -> None:
    """The renderer builds these keys by concatenation, so a word added to the registry without a
    string here would only fail on the game that reaches it."""
    strings = locale.strings()
    words = registry.registry()["vocabularies"][vocabulary]
    missing = [word for word in words
               if prefix + word.lower() not in strings and prefix + word.lower() != "ui.zone.field"
               and prefix + word.lower() != "ui.zone.aedyn"]
    assert not missing, f"{vocabulary} words with no {prefix} string: {missing}"


def test_no_english_sentence_is_hardcoded_in_the_renderer() -> None:
    """`CLAUDE.md`'s i18n rule, enforced rather than remembered.

    Read as syntax rather than by regex, so an f-string's fragments are not mistaken for prose.
    The rule is deliberately narrow, and each exclusion earns its place: a literal is prose if it
    holds **two space-separated words**, which lets `EAT_FRUIT`, `card_id` and `" <- "` through as
    the dispatch constants and separators they are. Docstrings and the text of a `raise` are
    excluded too -- both are read by whoever is maintaining the engine, never by a player.
    """
    offenders = []
    for path in sorted(TEXT_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        exempt = {id(inner) for node in ast.walk(tree) if isinstance(node, ast.Raise)
                  for inner in ast.walk(node)}
        exempt |= {id(node) for node in ast.walk(tree)
                   if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef))
                   and (body := node.body) and isinstance(body[0], ast.Expr)
                   for node in [body[0].value]}
        for node in ast.walk(tree):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            literal = node.value
            if id(node) in exempt or literal.startswith(("ui.", "card.")):
                continue
            if len([word for word in literal.split() if re.fullmatch(r"[A-Za-z]{2,}", word)]) >= 2:
                offenders.append((path.name, node.lineno, literal))
    assert not offenders, f"hardcoded display strings: {offenders}"


# --- views and logs ---------------------------------------------------------------------------

def test_a_view_renders_and_keeps_the_opponent_hand_hidden(fresh) -> None:
    state = game.apply(fresh, game.legal_actions(fresh)[0])
    rendered = render_state(game.view(state, 1))
    hidden = state["players"][0]["hand"]
    assert locale.text("ui.label.hidden", count=len(hidden)) in rendered
    for iid in hidden:
        assert iid not in rendered


def test_the_god_state_shows_both_hands(fresh) -> None:
    rendered = render_state(fresh)
    assert all(iid in rendered for iid in fresh["players"][0]["hand"])


def test_a_finished_game_renders_its_winner(random_match) -> None:
    record = random_match
    assert record.outcome == "win"
    final = game.replay(record.setup.seed, record.log, record.setup.harvesters)
    assert locale.text("ui.header.over", turn=final["turn"],
                       player="").split("|")[1].strip() in render_state(final)


def test_the_action_log_replays_into_sentences(random_match) -> None:
    record = random_match
    start = game.new_game(record.setup.seed, record.setup.harvesters)
    rendered = render_action_log(start, record.log, apply_fn=game.apply)
    assert rendered.count("\n") >= len(record.log)
    assert locale.text("ui.label.turn_of", turn=1) in rendered


def test_render_state_never_asks_for_a_missing_string() -> None:
    """One full random game, rendered at every step. This is the test that actually covers the
    branches -- a chain block, a damaged card, an exhausted one -- since `locale.text` raises."""
    state = game.new_game(21, HARVESTERS)
    bot = RandomBot(4)
    for _ in range(400):
        if state["winner"] is not None:
            break
        actions = game.legal_actions(state)
        render_state(state)
        state = game.apply(state, bot(game.view(state, actions[0]["player"]), actions,
                                      actions[0]["player"]), check=False)
    render_state(state)


def test_examples_in_the_protocol_render() -> None:
    """The Phase 2 fixtures include the two chain windows, which a random game reaches rarely."""
    for path in sorted((REPO_ROOT / "shared" / "protocol" / "examples").glob("state_*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        assert render_state(document), path.name


# --- the table around the field ---------------------------------------------------------------

def test_the_left_column_holds_both_observations_and_the_aedyn_between_them() -> None:
    """The layout is the rule: `rules_overview.md` puts the Aedyn at the middle-left, and each
    Observation on its owner's side of it."""
    state = game.new_game(31, ("ember", "tharo"))
    column = panels.observation_column(state, height=20)
    text = "\n".join(column)
    p1_row = next(i for i, line in enumerate(column) if "P1 " in line)
    aedyn_row = next(i for i, line in enumerate(column) if locale.text("ui.panel.aedyn") in line)
    p0_row = next(i for i, line in enumerate(column) if "P0 " in line)
    assert p1_row < aedyn_row < p0_row, "player 1 above, the Aedyn between, player 0 below"
    assert "74" in text, "80 less the six revealed"


def test_an_observation_row_shows_the_owner_price() -> None:
    state = game.new_game(31, ("ember", "tharo"))
    column = "\n".join(panels.observation_column(state, height=20))
    for slot, iid in enumerate(state["players"][0]["observation"]):
        price = market.price(state, 0, 0, slot)
        assert f"[{price}] {locale.card_name(state['instances'][iid]['card_id'])}"[:24] in column


def test_the_right_column_holds_every_pile_for_both_players() -> None:
    state = game.new_game(31, ("ember", "tharo"))
    column = "\n".join(panels.piles_column(state, height=20))
    for zone in panels.PILES:
        assert column.count(locale.text(f"ui.short.{zone}")) == 2, "one per player"
    assert "10" in column, "player 1 has drawn nothing yet, so ten cards are still in the bag"


def test_every_pile_has_a_short_label() -> None:
    """The panel builds `ui.short.` + a zone name, so a pile with no short form would only fail
    on the board that shows it."""
    strings = locale.strings()
    for zone in panels.PILES + ("observation_decay", "root"):
        assert f"ui.short.{zone}" in strings


def test_a_view_draws_a_hidden_pile_as_a_count() -> None:
    """A pile drawing needs a size and nothing else, which is exactly what a view leaves."""
    state = game.new_game(31, ("ember", "tharo"))
    column = "\n".join(panels.piles_column(game.view(state, 1), height=20))
    assert locale.text("ui.short.deck") in column
    assert "10" in column


# --- attack ranges ----------------------------------------------------------------------------

def test_reach_is_reported_in_world_directions_not_card_local_ones() -> None:
    """The card is written card-local -- `N` means forward -- and the two players face opposite
    ways. The legend sits beside a drawn board, so it says which way is which *on the board*: the
    same printed pattern reads `N` for player 0 and `S` for player 1."""
    state = game.new_game(31, ("ember", "tharo"))
    assert "N" in range_text(state, "p0_harvester")
    assert "S" in range_text(state, "p1_harvester")
    assert "N" not in range_text(state, "p1_harvester")


def test_the_board_marks_the_tiles_each_side_threatens() -> None:
    state = game.new_game(31, ("ember", "tharo"))
    marks = threatened(state)
    for tile in effective.covered_tiles(state, "p0_harvester"):
        assert marks[(tile["x"], tile["y"])][0], "player 0 threatens what player 0 covers"
    for tile in effective.covered_tiles(state, "p1_harvester"):
        assert marks[(tile["x"], tile["y"])][1]


def test_an_exhausted_card_threatens_nothing(fresh) -> None:
    """Q32: an exhausted card projects no range. That is invisible in a list of stats and obvious
    on a board that stops marking the tiles it used to cover."""
    before = threatened(fresh)
    covered = effective.covered_tiles(fresh, "p0_harvester")
    assert covered, "this test needs a Harvester with a range to take away"
    fresh["instances"]["p0_harvester"]["exhausted"] = True
    after = threatened(fresh)
    for tile in covered:
        key = (tile["x"], tile["y"])
        assert before[key][0] and not after.get(key, (False, False))[0]


def test_a_card_with_no_range_says_so(fresh) -> None:
    fresh["instances"]["p0_harvester"]["exhausted"] = True
    assert range_text(fresh, "p0_harvester") == locale.text("ui.label.no_range")


def test_the_threat_key_is_printed_with_the_board() -> None:
    rendered = render_state(game.new_game(31, ("ember", "tharo")))
    assert locale.text("ui.panel.threatened") in rendered
