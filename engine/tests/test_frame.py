"""Tests for the frame-row derivation -- the rule that says which row a card prints an effect in.

This moved out of `engine/tools/export_cards.py` in Phase 5 step 7, because the client became a
second consumer of it and Q54 forbids a second derivation. `test_export.py` still covers what the
spreadsheet does with a row; this covers the rule itself, branch by branch, and the one ordering
that is easy to get wrong: a **decay price beats the trigger** (Q39), so an `ACTIVATED` effect
with one prints in the third row and not the second.
"""

from __future__ import annotations

from typing import Any

from aedyn_climb.frame import GLYPHS, ROWS, frame_row, glyph_id


def effect(trigger: str, cost: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"trigger": trigger, "cost": cost}


def test_permanent_is_the_default_row() -> None:
    # Every trigger that is not activated and not exhaust-driven prints under the infinity glyph
    # with its trigger word inline -- Strike, Frenzy, Enter and the rest.
    for trigger in ("PERMANENT", "ENTER", "ON_STRIKE", "ON_KILL", "ON_KEYWORD_TRIGGERED"):
        assert frame_row(effect(trigger)) == ("permanent", GLYPHS["permanent"])


def test_activated_is_the_once_per_turn_row() -> None:
    assert frame_row(effect("ACTIVATED")) == ("once_per_turn", GLYPHS["once_per_turn"])


def test_on_exhaust_is_the_spend_row() -> None:
    assert frame_row(effect("ON_EXHAUST")) == ("spend", GLYPHS["exhaust"])


def test_a_decay_price_beats_the_trigger() -> None:
    """Q39: decaying is the alternative to exhausting, so the two share the third row.

    Reading the row off the trigger alone files these one row too high, which is exactly the bug
    the ordering in `frame_row` exists to prevent.
    """
    priced = effect("ACTIVATED", {"decay": {"select": "self"}})
    assert frame_row(priced) == ("spend", GLYPHS["decay"])


def test_a_root_price_does_not_move_a_row() -> None:
    # Only a decay price relocates an effect. No card in the set has a Root activation cost yet
    # (Q5), but the rule is about the decay key and nothing else.
    priced = effect("ACTIVATED", {"root": 1})
    assert frame_row(priced) == ("once_per_turn", GLYPHS["once_per_turn"])


def test_every_row_name_is_reachable() -> None:
    produced = {frame_row(e)[0] for e in (effect("PERMANENT"), effect("ACTIVATED"),
                                          effect("ON_EXHAUST"))}
    assert produced == set(ROWS)


def test_glyph_id_names_every_glyph() -> None:
    """The client draws these rather than typing them, so it is handed the NAME of a glyph.

    Godot's default font has nothing dependable for the exhaust and decay characters and nothing
    at all for the DNA symbol, so the bundle carries `"exhaust"` and the scene draws the arrow.
    """
    for name, character in GLYPHS.items():
        assert glyph_id(character) == name


def test_transformation_has_a_glyph_but_is_not_a_row() -> None:
    """A Harvester's DNA row is a printed row that is not an effect (Phase 5 step 7).

    It has a glyph because the frame draws one, but it can never come out of `frame_row` -- there
    is no effect record behind it, only `transformation.text_key`.
    """
    assert "transformation" in GLYPHS
    assert "transformation" not in ROWS
