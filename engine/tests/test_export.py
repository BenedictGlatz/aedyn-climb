"""Tests for the card export -- the spreadsheet report generated back out of `shared/cards/`.

The report is a build product, so what is worth pinning is not its formatting but the two things
a balance pass reads it for and would not notice were wrong:

  * an effect's **frame row** -- permanent, once per turn, or spend the card -- which is derived
    per Q30's glyph map and was thrown away entirely by the first version;
  * an effect's **price**, which is the other half of the same question, because it is the price
    and not the trigger that puts a `(Decay)` effect in the third row (Q39).

The sheets themselves are checked only for the invariant that keeps them joinable: one row per
printed effect, and the per-card counts adding up to it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))

from export_cards import (  # noqa: E402
    CARD_HEADERS, EFFECT_HEADERS, ROWS, card_row, cost, effect_rows, frame_row, keyword_names,
    selector,
)

CARDS_DIR = REPO_ROOT / "shared" / "cards"
LOCALE = json.loads((REPO_ROOT / "shared" / "locales" / "en.json").read_text(encoding="utf-8"))
CARDS = [json.loads(path.read_text(encoding="utf-8"))
         for path in sorted(CARDS_DIR.rglob("*.json"))]


NAMES = keyword_names(LOCALE)


def effect(trigger: str, **overrides: Any) -> dict[str, Any]:
    record = {"trigger": trigger, "text_key": "card.x.effect.1.text",
              "once_per_turn": trigger == "ACTIVATED", "quick": False,
              "cost": None, "condition": None, "atoms": [{"effect": "DRAW", "target": {}}]}
    return {**record, **overrides}


def test_the_three_printed_rows_keep_their_glyphs() -> None:
    """Q30: the frame draws one glyph per effect row, and the effect says which row it is in."""
    assert frame_row(effect("PERMANENT")) == ("permanent", "∞")
    assert frame_row(effect("ACTIVATED")) == ("once_per_turn", "(1)")
    assert frame_row(effect("ON_EXHAUST")) == ("spend", "↻")


def test_an_inline_trigger_prints_in_the_permanent_row() -> None:
    """`Strike:`, `Lie in Wait:` and `Frenzy:` are printed as a word in front of the clause, and
    the frame draws no fourth glyph for them. They need no activation, so they belong under the
    ∞ that means exactly that -- Coralwhipper's three effects fill the three rows one each."""
    for trigger in ("ON_STRIKE", "ON_KILL", "ON_ENEMY_ENTERS_RANGE", "ENTER"):
        assert frame_row(effect(trigger)) == ("permanent", "∞")


def test_a_free_effect_has_an_empty_price_and_each_cost_kind_reads_back() -> None:
    assert cost(None) == ""
    assert cost({"root": 2}) == "2 root"
    assert cost({"decay": {"select": "self"}}) == "decay self"
    assert cost({"drain": {"select": "one", "of": "creature", "side": "enemy"}}) == (
        "drain one enemy creature"
    )


def test_a_selector_keeps_its_predicates() -> None:
    """A `where` that vanished from the report would make two very different cards look alike."""
    rendered = selector({"select": "all", "of": "creature", "side": "own",
                         "where": {"nearby": "self", "has_keyword": "SYMBIOSIS"}})
    assert rendered == "all own creature nearby=self has_keyword=SYMBIOSIS"


def test_a_decay_price_prints_in_the_spend_row_with_its_own_glyph() -> None:
    """Q39: decaying REPLACES exhausting, so the two share the third row -- the one that means
    *spend this card* -- and differ only by glyph. The trigger alone would file these five one
    row too high, because a decay-priced effect is `ACTIVATED`; the price is what decides."""
    priced = [(card["id"], one) for card in CARDS for one in card["effects"]
              if (one["cost"] or {}).get("decay")]
    assert priced, "no decay-priced effects found -- has the cost vocabulary changed?"
    for card_id, one in priced:
        assert one["trigger"] == "ACTIVATED", card_id
        assert frame_row(one) == ("spend", "⊘"), card_id
    assert frame_row(effect("ON_EXHAUST"))[1] != "⊘", "exhaust and decay must not share a glyph"


def test_the_effects_sheet_has_one_row_per_printed_effect() -> None:
    rows = [row for card in CARDS for row in effect_rows(card, LOCALE)]
    assert len(rows) == sum(len(card["effects"]) for card in CARDS)
    assert all(len(row) == len(EFFECT_HEADERS) for row in rows)


def test_the_card_row_counts_agree_with_the_effects_sheet() -> None:
    """The two sheets are the same data at two grains, so they have to reconcile per card."""
    counted = {name: CARD_HEADERS.index(name) for name in ROWS}
    for card in CARDS:
        row = card_row(card, LOCALE, NAMES)
        assert len(row) == len(CARD_HEADERS), card["id"]
        assert sum(row[index] for index in counted.values()) == len(card["effects"]), card["id"]
