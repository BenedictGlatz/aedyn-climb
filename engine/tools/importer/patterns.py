"""Decode the sheet's ASCII attack art into the 8-direction radial map.

The art is a picture of the arrows printed on the card border, drawn as up to two rows:
a comma separates the top row from the bottom row. That comma is the whole reason this is not
a character lookup -- `\` is NW on the top row and SE on the bottom one, and `/` is NE on top
and SW below. CLAUDE.md calls the comma meaningless; it is not. It is the only thing that says
which row a lone diagonal belongs to, so it is honoured here.

Which row a diagonal sits in, in order of precedence:
  1. `^` in the same segment  -> top row      (`\ ^(1,2)v /` is NW/N/S/NE, per CLAUDE.md)
  2. `v` in the same segment  -> bottom row   (`\ v /` is SW/S/SE)
  3. the segment's position   -> first is top, second is bottom
Anything else raises. A misread pattern is silent and permanent, so guessing is not on offer.
"""

from __future__ import annotations

import re

DIRECTIONS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
EMPTY = {d: 0 for d in DIRECTIONS}

# A glyph, with its optional contiguous-reach suffix: `^`, `^(2)`, `^(1,2)`.
GLYPH = re.compile(r"([\^v<>\\/xO])\s*(\((?:\d+\s*,\s*)*\d+\))?")

# A comma separates the two rows of art -- except inside a reach suffix like `(1,2)`, where it
# separates distances. Splitting on the wrong one turns Coral Koi-Dragon into six rows of art.
ROW_BREAK = re.compile(r",(?![^()]*\))")

CARDINALS = {"^": "N", "v": "S", "<": "W", ">": "E"}
DIAGONALS = {"N": {"\\": "NW", "/": "NE"}, "S": {"\\": "SE", "/": "SW"}}
CORNERS = ("NE", "SE", "SW", "NW")


class UnreadablePattern(ValueError):
    """The art contains something this decoder will not guess at."""


def _reach(suffix: str | None) -> int:
    """`(1,2)` -> 2. Ranges are always contiguous, so only the largest number carries meaning."""
    if not suffix:
        return 1
    return max(int(n) for n in re.findall(r"\d+", suffix))


def parse_pattern(art: str | None) -> dict[str, int] | None:
    """Return the radial map, or None when the cell is empty (no such pattern at all)."""
    if art is None or not str(art).strip():
        return None
    segments = ROW_BREAK.split(str(art))
    if len(segments) > 2:
        raise UnreadablePattern(f"{art!r}: more than two rows of art")

    pattern = dict(EMPTY)
    for index, segment in enumerate(segments):
        row = "N" if "^" in segment else "S" if "v" in segment else ("N", "S")[index]
        unread = re.sub(r"\s+", "", segment)
        for match in GLYPH.finditer(segment):
            unread = unread.replace(re.sub(r"\s+", "", match.group(0)), "", 1)
            glyph, distance = match.group(1), _reach(match.group(2))
            if glyph == "O":
                targets = DIRECTIONS
            elif glyph == "x":
                targets = CORNERS
            elif glyph in CARDINALS:
                targets = (CARDINALS[glyph],)
            else:
                targets = (DIAGONALS[row][glyph],)
            for direction in targets:
                pattern[direction] = max(pattern[direction], distance)
        if unread:
            raise UnreadablePattern(f"{art!r}: segment {index} has unreadable glyphs {unread!r}")
    return pattern


def render(pattern: dict[str, int] | None) -> str:
    """A 3x3 picture of a parsed pattern, for eyeballing the whole set in one pass."""
    if pattern is None:
        return "(none)"
    def cell(direction: str) -> str:
        value = pattern[direction]
        return "." if value == 0 else str(value)
    return "/".join((
        f"{cell('NW')}{cell('N')}{cell('NE')}",
        f"{cell('W')}o{cell('E')}",
        f"{cell('SW')}{cell('S')}{cell('SE')}",
    ))
