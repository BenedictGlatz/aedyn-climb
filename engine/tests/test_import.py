"""Phase 1d tests for the importer itself.

The card tests next door check the RESULT. These check the three things that produced it, each
of which fails in its own way:

  * the ASCII attack art decoder, where a wrong answer is silent and permanent;
  * the effect-text parser, where the danger is reading a sentence half-right;
  * the row merger, whose one job is to STOP when two copies of a card disagree.

The importer is a one-shot migration, but these outlive it: they pin the readings that produced
the committed JSON, so a later argument about what `</ \\>` meant has an answer in the repo.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))

from importer.effects import parse_cell  # noqa: E402
from importer.naming import card_id, clean  # noqa: E402
from importer.patterns import UnreadablePattern, parse_pattern, render  # noqa: E402
from importer.sheet import ConflictingRows, CardRow, _merge  # noqa: E402

CONTEXT = {"first_word": "nobb"}


# -- The attack art -------------------------------------------------------------------------
# Every reading here is one a human can check against the printed frame. The rows marked with a
# reason are the ones where the art is ambiguous on its face and the decoder had to take a rule.
@pytest.mark.parametrize(
    "art, expected, reason",
    [
        ("\\^/", "111/.o./...", "CLAUDE.md's translation table: N, NE, NW"),
        ("\\ /", "1.1/.o./...", "Nobb Root-Induced: the two forward diagonals, no forward attack"),
        ("O", "111/1o1/111", "all eight neighbours"),
        ("x", "1.1/.o./1.1", "Q14: the four corners, the diagonal counterpart of O"),
        ("^(1,2)", ".2./.o./...", "contiguous reach 2 straight ahead"),
        ("<(1,2) \\ ^(1,2) / >(1,2)", "121/2o2/...", "Coral Koi-Dragon, as committed in 1b"),
        ("\\ ^(1,2)v /", "121/.o./.1.",
         "two rows of art in ONE segment: the `^` keeps both diagonals northern"),
        ("\\ v /", ".../.o./111",
         "a `v` with no `^` puts the diagonals on the bottom row, so `\\` reads SE not NW"),
        ("\\ ^ /, / v \\", "111/.o./111",
         "the comma is a row break: segment 0 is the top row, segment 1 the bottom"),
        ("/> ,  \\", "..1/.o1/..1",
         "no vertical glyph in either segment, so the row comes from the segment's position"),
        ("^, v", ".1./.o./.1.", "Nobb Root-Induced's summon range, front and back"),
    ],
)
def test_the_art_decodes_to_the_pattern_on_the_card(art: str, expected: str, reason: str) -> None:
    assert render(parse_pattern(art)) == expected, reason


def test_an_empty_cell_is_no_pattern_at_all() -> None:
    """Not the same as all zeros. Nobb HAS a summon step that reaches nowhere; a creature has
    no summon step, and the builder is what turns the first case into zeros."""
    assert parse_pattern(None) is None
    assert parse_pattern("   ") is None


def test_unknown_art_raises_rather_than_decoding_to_nothing() -> None:
    """The failure mode worth preventing: a glyph nobody recognised quietly meaning `no reach`."""
    with pytest.raises(UnreadablePattern):
        parse_pattern("^ ? v")


# -- Names and the two renames ----------------------------------------------------------------
def test_mana_becomes_root_inside_effect_text_too() -> None:
    """Q12 called this out as the half of the rename that gets skipped."""
    assert clean("(2 Mana) Draw (1)") == "(2 Root) Draw (1)"
    assert clean("Gain mana") == "Gain root"


def test_a_harvester_pair_shares_a_stem() -> None:
    """`transformation.into` is derived, not tabulated, so the two forms must agree by rule."""
    assert card_id("Dalora the Tactician", "harvester", "forest") == "dalora"
    assert card_id("Dalora Root-Induced", "harvester", "forest") == "dalora_root_induced"


def test_provisions_is_four_cards_and_the_faction_is_what_separates_them() -> None:
    assert card_id("Provisions", "fruit", "forest") == "provisions_forest"
    assert card_id("Provisions", "fruit", "valley") == "provisions_valley"


# -- The effect text ---------------------------------------------------------------------------
def test_a_bare_keyword_run_becomes_card_keywords_not_effects() -> None:
    parsed = parse_cell("Mobilize, Swift, Jump", "PERMANENT", CONTEXT)
    assert parsed.keywords == ["MOBILIZE", "SWIFT", "JUMP"]
    assert parsed.effects == []
    assert parsed.stubs == []


def test_a_trigger_prefix_makes_its_own_effect() -> None:
    parsed = parse_cell("Strike: Exhaust the attacked creature.", "PERMANENT", CONTEXT)
    assert [effect["trigger"] for effect in parsed.effects] == ["ON_STRIKE"]
    assert parsed.effects[0]["atoms"][0]["effect"] == "EXHAUST"


def test_a_keyword_after_a_trigger_prefix_belongs_to_the_card() -> None:
    """`Enter: Heal (2), Jump` is an Enter effect and a Jump keyword -- a flag has no moment."""
    parsed = parse_cell("Enter: Heal (2), Jump", "PERMANENT", CONTEXT)
    assert parsed.keywords == ["JUMP"]
    assert [effect["trigger"] for effect in parsed.effects] == ["ENTER"]


def test_symbiosis_becomes_a_condition_rather_than_a_trigger() -> None:
    """The 1c shape: Symbiosis' conditional half is an ordinary activated effect that is only
    available while another Symbiosis card is nearby."""
    parsed = parse_cell("Symbiosis: Scout (2)", "ACTIVATED", CONTEXT)
    effect = parsed.effects[0]
    assert effect["trigger"] == "ACTIVATED" and effect["once_per_turn"]
    assert effect["condition"]["compare"]["right"] == 1
    assert effect["atoms"][0] == {"effect": "SCOUT", "target": {"select": "none"},
                                  "params": {"count": 2}}


def test_quick_is_read_off_the_text_and_not_left_in_it() -> None:
    parsed = parse_cell("(Quick) The Consumer gains +2/0/0 until end of turn.", "ACTIVATED",
                        CONTEXT)
    assert parsed.effects[0]["quick"] is True
    assert parsed.effects[0]["atoms"][0]["effect"] == "MODIFY_STATS"


def test_a_printed_decay_is_a_cost_and_moves_the_trigger() -> None:
    """Q39: decaying REPLACES exhausting, so `(Decay):` in the Exhausted column is an activated
    effect with a price -- and no longer needs a note on the card, since the rule is settled."""
    parsed = parse_cell("(Decay): (4 Root)", "ON_EXHAUST", CONTEXT)
    effect = parsed.effects[0]
    assert effect["trigger"] == "ACTIVATED"
    assert effect["cost"] == {"decay": {"select": "self"}}
    assert parsed.notes == [] and parsed.stubs == []


def test_an_unreadable_clause_stubs_the_whole_cell() -> None:
    """The rule the importer exists to follow: half a sentence understood is not an effect.
    `Scout (3)` on its own parses, so this proves the failure is not per-clause salvage."""
    parsed = parse_cell("Scout (3). Rearrange the sun.", "ACTIVATED", CONTEXT)
    assert parsed.stubs == ["Scout (3). Rearrange the sun."]
    assert parsed.effects == [] and parsed.keywords == []


def test_a_card_naming_itself_deals_damage_to_itself() -> None:
    parsed = parse_cell("Teleport. Deal 1 Damage to Nobb.", "ACTIVATED", CONTEXT)
    assert [atom["effect"] for atom in parsed.effects[0]["atoms"]] == ["TELEPORT", "DAMAGE"]
    assert parsed.effects[0]["atoms"][1]["target"] == {"select": "self"}


def test_a_card_naming_someone_else_does_not() -> None:
    """Anything but self-damage is a named card the importer cannot resolve, so it stubs."""
    assert parse_cell("Deal 1 Damage to Dalora.", "ACTIVATED", CONTEXT).stubs


# -- The hard stop -------------------------------------------------------------------------
def rows(*variants: str) -> list[tuple[int, dict[str, object]]]:
    base = {field: None for field in ("type", "cost", "name", "faction", "summon", "attack_art",
                                      "attack", "hp", "movement", "permanent", "activated",
                                      "on_exhaust", "evolution")}
    return [(number, {**base, "name": "Feastweaver", "attack_art": art})
            for number, art in enumerate(variants, start=2)]


def test_copies_that_agree_merge_into_one_card() -> None:
    merged = _merge("Feastweaver", rows("<^>", "<^>", "<^>"))
    assert isinstance(merged, CardRow)
    assert merged.copies == 3 and merged.rows == (2, 3, 4)


def test_copies_that_disagree_stop_the_import() -> None:
    """Q16: the owner asked for exactly one hard stop, and this is it. Q15 refused a
    'most specific copy wins' heuristic, so there is nothing to fall back on by design."""
    with pytest.raises(ConflictingRows) as raised:
        _merge("Coralwhipper", rows("<^>", "\\ /"))
    assert "rows 2 and 3 disagree" in str(raised.value)


def test_an_adjudicated_disagreement_is_settled_rather_than_fatal() -> None:
    """Feastweaver is the one real case, and Q15 ruled for the four-way fan with no forward
    attack. The ruling lives in a table naming the question, never in a heuristic."""
    merged = _merge("Feastweaver", rows("<\\ />", "<^>", "<^>"))
    assert render(parse_pattern(merged["attack_art"])) == "1.1/1o1/..."
    assert merged.copies == 3


# --- per-effect text ---------------------------------------------------------------------
# The frame prints one row per effect, so the text divides the same way. The importer is the only
# thing that ever knew which printed words produced which effect; these pin that it still does.


def test_each_effect_carries_the_printed_words_that_produced_it() -> None:
    """Two effects out of one cell, and each keeps its own half. This is the whole reason the
    split could be exact rather than a sentence-count guess at the finished blob."""
    parsed = parse_cell("Frenzy: Let one of your drained cards decay. Draw (1).", "PERMANENT",
                        CONTEXT)
    assert len(parsed.effects) == len(parsed.texts) == 1
    assert parsed.texts[0] == "Frenzy: Let one of your drained cards decay. Draw (1)."


def test_a_bare_keyword_is_not_repeated_in_the_effect_text() -> None:
    """`Mobilize, Swift, Jump` becomes card keywords, which render from the registry's own name.
    Leaving them in the effect's text would print them twice on the card."""
    parsed = parse_cell("Mobilize, Swift, Jump. (2 Root)", "ON_EXHAUST", CONTEXT)
    assert parsed.keywords == ["MOBILIZE", "SWIFT", "JUMP"]
    assert parsed.texts == ["(2 Root)."]


def test_a_stripped_prefix_goes_back_into_the_text() -> None:
    """`(Decay)` and `(Quick)` are parsed off the front and are still PRINTED on the card."""
    assert parse_cell("(Decay): (4 Root)", "ON_EXHAUST", CONTEXT).texts == ["(Decay) (4 Root)."]
    quick = parse_cell("(Quick) The Consumer gains +2/0/0 until end of turn.", "ACTIVATED",
                       CONTEXT)
    assert quick.texts[0].startswith("(Quick) ")
