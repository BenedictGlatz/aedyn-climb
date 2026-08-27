"""Which row of the card frame an effect prints in, and the glyph beside it.

**The one implementation.** Q30 fixed the glyph map, Q39 put a decay price in the third row, and
Q54 ruled that the row must not be derived a second time in GDScript. So it lives here, in the
library, and both consumers import it: `engine/tools/export_cards.py` for the balance sheet and
`engine/tools/gen_card_data.py` for the bundle the client reads. The client never derives a row --
it is handed one.

The row is derived rather than stored for the same reason the board is: storing it would let a
card file disagree with its own trigger.
"""

from __future__ import annotations

from typing import Any

# Q30: the frame carries one glyph per effect row. THREE rows are drawn, and every effect lands
# in one of them:
#
#   permanent      ∞   nothing to activate -- `PERMANENT`, and the triggers printed inline as a
#                      word in front of the clause (`Strike:`, `Lie in Wait:`, `Frenzy:`)
#   once per turn  (1) you choose to use it, once a turn
#   spend the card ↻/⊘ you exhaust it, or you decay it
#
# The third row is where an activated effect with a `decay` price belongs, not the once-per-turn
# row: Q39 made decaying the alternative to exhausting, so the two share a row and differ by
# glyph. Reading the row off the trigger alone would file those five cards one row too high.
ROWS = ("permanent", "once_per_turn", "spend")

#: `transformation` is not an effect and so is not in ROWS -- a Harvester's DNA row prints its
#: `transformation.text_key`, below the three effect rows. It is here because it is a glyph the
#: frame draws, and the frame's glyph vocabulary belongs in one place.
GLYPHS = {"permanent": "∞", "once_per_turn": "(1)", "exhaust": "↻", "decay": "⊘",
          "transformation": "DNA"}

#: Not in GLYPHS, because GLYPHS maps a name to the character the SPREADSHEET prints and this
#: one has no character worth putting in a cell -- it is a glyph the frame draws and nothing
#: else. `frame_glyph` is what decides when it is used.
FRUIT = "fruit"


def frame_row(effect: dict[str, Any]) -> tuple[str, str]:
    """The printed row an effect sits in, and the glyph the frame draws beside it."""
    if (effect["cost"] or {}).get("decay"):
        return "spend", GLYPHS["decay"]
    if effect["trigger"] == "ON_EXHAUST":
        return "spend", GLYPHS["exhaust"]
    if effect["trigger"] == "ACTIVATED":
        return "once_per_turn", GLYPHS["once_per_turn"]
    return "permanent", GLYPHS["permanent"]


def frame_glyph(card: dict[str, Any], effect: dict[str, Any]) -> tuple[str, str]:
    """The row an effect prints in, and the NAME of the glyph beside it, for one card.

    `frame_row` answers from the effect alone, which is right for three of the four glyphs. The
    fourth needs the card: **a Fruit prints the Fruit symbol where any other card prints the
    once-per-turn marker.** A Fruit is eaten, and eating it IS the activation, so `(1)` says
    nothing a Fruit does not already say by being a Fruit. Every Fruit in the set has exactly one
    such row; the four that also carry a `(Decay)` price keep the decay glyph on that row, because
    that row is a genuine second choice.
    """
    row, glyph = frame_row(effect)
    name = glyph_id(glyph)
    if card["type"] == "fruit" and name == "once_per_turn":
        name = FRUIT
    return row, name


def glyph_id(glyph: str) -> str:
    """The name of a glyph, for a renderer that draws it rather than typing it.

    The client draws these: Godot's default font has nothing dependable for `↻` or `⊘` and nothing
    at all for the DNA symbol, so the bundle carries the name and the scene carries the drawing.
    """
    for name, character in GLYPHS.items():
        if character == glyph:
            return name
    raise KeyError(f"no glyph named {glyph!r}")
