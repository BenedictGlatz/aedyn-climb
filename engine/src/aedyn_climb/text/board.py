"""The 6x5 grid as ASCII.

Drawn from **player 0's seat**: y ascends up the page, so player 0's home row is at the bottom
and the enemy Harvester at the top, which is how the board sits on a table in front of you. The
board itself is symmetric, so this is a rendering choice and not a rule.

Each tile is two lines in seven columns:

    |0Chompr|   owner digit, then the card's name truncated
    |^ 2/3 x|   facing, attack / remaining HP, and `x` if exhausted

Truncation loses names, which is why `dump.py` prints a legend of every card on the field in
full beside the grid. The grid answers *where*; the legend answers *what*.
"""

from __future__ import annotations

from typing import Any

from .. import board, effective, locale, state as st

State = dict[str, Any]

#: Symbols, not strings: these are never translated. See the package docstring.
_FACING = {"N": "^", "E": ">", "S": "v", "W": "<"}
_EXHAUSTED = "x"
_EMPTY_CELL = " " * 7
_CELL_WIDTH = 7


def name_of(state: State, iid: str) -> str:
    """A card's printed name. A redacted card -- Q56's face-down instance, whose `card_id` is
    `None` in a view -- has no name, and says so rather than guessing at one."""
    card_id = st.instance(state, iid).get("card_id")
    if card_id is None:
        return locale.text("ui.label.unknown")
    return locale.card_name(card_id)


def short_name(state: State, iid: str) -> str:
    """The same name cut to the cell width. Only the grid truncates -- everywhere with room for
    the whole name prints the whole name, which is what the legend is for."""
    return name_of(state, iid)[:_CELL_WIDTH - 1]


def _cell_lines(state: State, iid: str | None) -> tuple[str, str]:
    if iid is None:
        return _EMPTY_CELL, _EMPTY_CELL
    inst = st.instance(state, iid)
    top = f"{inst['controller']}{short_name(state, iid):<{_CELL_WIDTH - 1}}"
    if inst.get("card_id") is None:
        # Nothing about a face-down card's stats is public, so the second line stays blank
        # rather than being filled in from a card the viewer cannot see.
        return top, _EMPTY_CELL
    attack = effective.stats(state, iid)["attack"]
    hp = effective.remaining_hp(state, iid)
    flag = _EXHAUSTED if inst.get("exhausted") else " "
    bottom = f"{_FACING[inst['facing']]}{attack:>2}/{hp:<2}{flag}"
    return top, bottom[:_CELL_WIDTH]


def _rule() -> str:
    return "  " + "+" + "+".join("-" * _CELL_WIDTH for _ in range(board.BOARD_WIDTH)) + "+"


def _column_header() -> str:
    labels = (str(x).center(_CELL_WIDTH) for x in range(board.BOARD_WIDTH))
    return "  " + " " + " ".join(labels)


def board_lines(state: State) -> list[str]:
    """The grid, top row first. Returned as lines rather than one string so a caller can put
    something beside it -- which `dump.py` does with the legend."""
    lines = [_column_header(), _rule()]
    for y in reversed(range(board.BOARD_HEIGHT)):
        tops, bottoms = [], []
        for x in range(board.BOARD_WIDTH):
            top, bottom = _cell_lines(state, st.occupant(state, board.tile(x, y)))
            tops.append(top)
            bottoms.append(bottom)
        lines.append(f"{y} |" + "|".join(tops) + "|")
        lines.append("  |" + "|".join(bottoms) + "|")
        lines.append(_rule())
    return lines
