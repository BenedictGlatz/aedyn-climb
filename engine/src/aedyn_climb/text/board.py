"""The 6x5 grid as ASCII.

Drawn from **player 0's seat**: y ascends up the page, so player 0's home row is at the bottom
and the enemy Harvester at the top, which is how the board sits on a table in front of you. The
board itself is symmetric, so this is a rendering choice and not a rule.

Each tile is two lines in seven columns:

    |0Chompr|   owner digit, then the card's name truncated
    |^ 2/3 x|   facing, attack / remaining HP, and `x` if exhausted

Truncation loses names, which is why `dump.py` prints a legend of every card on the field in
full beside the grid. The grid answers *where*; the legend answers *what*.

**Empty tiles show who threatens them.** A card's attack pattern is the least visible thing in
the game and the thing that decides every move, so an empty tile carries a mark if somebody could
strike a card standing on it: `.` for player 0, `:` for player 1, `*` for both. An exhausted card
projects no range at all (Q32), so it contributes no marks -- which makes exhaustion visible on
the board rather than only in a legend.
"""

from __future__ import annotations

from typing import Any

from .. import board, effective, locale, state as st

State = dict[str, Any]

#: Symbols, not strings: these are never translated. See the package docstring.
_FACING = {"N": "^", "E": ">", "S": "v", "W": "<"}
_EXHAUSTED = "x"
_THREAT = {(True, False): ".", (False, True): ":", (True, True): "*"}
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


def threatened(state: State) -> dict[tuple[int, int], tuple[bool, bool]]:
    """Which tiles each side currently covers, as `(x, y) -> (by player 0, by player 1)`.

    Computed once per rendered board rather than per tile: `covered_tiles` walks a card's whole
    pattern, and asking it thirty times over would be thirty times the work for the same answer.
    """
    marks: dict[tuple[int, int], tuple[bool, bool]] = {}
    for iid, inst in st.field(state):
        if inst.get("card_id") is None:
            continue  # a face-down card's range is not public
        side = inst["controller"]
        for tile in effective.covered_tiles(state, iid):
            key = (tile["x"], tile["y"])
            was = marks.get(key, (False, False))
            marks[key] = (was[0] or side == 0, was[1] or side == 1)
    return marks


def _cell_lines(state: State, iid: str | None,
                threat: tuple[bool, bool] | None = None) -> tuple[str, str]:
    if iid is None:
        mark = _THREAT.get(threat) if threat else None
        return _EMPTY_CELL, _EMPTY_CELL if mark is None else mark.center(_CELL_WIDTH)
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
    marks = threatened(state)
    lines = [_column_header(), _rule()]
    for y in reversed(range(board.BOARD_HEIGHT)):
        tops, bottoms = [], []
        for x in range(board.BOARD_WIDTH):
            top, bottom = _cell_lines(state, st.occupant(state, board.tile(x, y)),
                                      marks.get((x, y)))
            tops.append(top)
            bottoms.append(bottom)
        lines.append(f"{y} |" + "|".join(tops) + "|")
        lines.append("  |" + "|".join(bottoms) + "|")
        lines.append(_rule())
    return lines


#: World compass by (sign of dx, sign of dy). `y` grows toward player 1, so +y is north on the
#: page -- the same convention `board.py` uses, spelled out here because this is where a human
#: reads it.
_COMPASS = {(0, 1): "N", (1, 1): "NE", (1, 0): "E", (1, -1): "SE",
            (0, -1): "S", (-1, -1): "SW", (-1, 0): "W", (-1, 1): "NW"}


def range_text(state: State, iid: str) -> str:
    """A card's reach in **world** directions, longest ray per direction: `N2 NE1 NW1`.

    World rather than card-local, because the legend sits beside a drawn board and the reader is
    looking at the board. The card's own printed pattern is card-local (`N` means forward), and
    the two agree only for player 0 -- which is exactly the confusion worth spending a few
    characters to remove.
    """
    inst = st.find(state, iid)
    if inst is None or inst.get("tile") is None:
        return locale.text("ui.label.no_range")
    origin = inst["tile"]
    reach: dict[str, int] = {}
    for tile in effective.covered_tiles(state, iid):
        dx, dy = tile["x"] - origin["x"], tile["y"] - origin["y"]
        step = _COMPASS.get((_sign(dx), _sign(dy)))
        if step is None:
            continue
        reach[step] = max(reach.get(step, 0), max(abs(dx), abs(dy)))
    if not reach:
        return locale.text("ui.label.no_range")
    ordered = [d for d in board.DIRECTIONS if d in reach]
    return locale.text("ui.label.hits",
                       directions=" ".join(f"{d}{reach[d]}" for d in ordered))


def _sign(value: int) -> int:
    return (value > 0) - (value < 0)
