"""The zones that sit beside the field.

`rules_overview.md` puts the shared Aedyn at the **middle-left of the board**, with each player's
Observation on their own side of the table, and every private pile on the owner's side. This
module draws that arrangement rather than a list of counts, because where a zone *is* carries
meaning at a table: nobody reaches across, and the Observation you can see across the board is
the one you pay +1 to buy out of.

So the left column reads top to bottom as player 1's Observation, the Aedyn between them, then
player 0's Observation -- and the right column is each player's own piles, top and bottom the
same way. The field goes in the middle, which is why everything here returns a list of lines: a
caller stacks columns side by side and the field decides the height.
"""

from __future__ import annotations

from typing import Any, Iterable

from .. import locale, market, state as st

State = dict[str, Any]

LEFT_WIDTH = 26
RIGHT_WIDTH = 28

#: The piles drawn on a player's own side, in the order a turn touches them: you draw from the
#: Sproutbag into your hand, spent cards drain, and decayed ones leave the game.
PILES = ("hand", "deck", "drained", "decay")

#: A pile is drawn as a little stack, so a glance says "thick" or "nearly gone" without reading
#: the number. Symbols, not language -- see the package docstring.
_STACK_FULL = "#"
_STACK_EMPTY = "."
_STACK_CELLS = 8


def _stack(count: int, per_cell: int = 3) -> str:
    """`[###.....] 9` -- one mark per `per_cell` cards, capped at the width of the box."""
    filled = min(_STACK_CELLS, (count + per_cell - 1) // per_cell)
    return f"[{_STACK_FULL * filled}{_STACK_EMPTY * (_STACK_CELLS - filled)}] {count}"


def _card_row(state: State, iid: str | None, price: int | None, width: int) -> str:
    if iid is None:
        return f"  {'-' * (width - 4)}"
    name = locale.card_name(st.card_id(state, iid))
    cost = f"{price}" if price is not None else "-"
    return f"  [{cost}] {name}"[:width]


def _hidden_or_len(contents: Any) -> int:
    """A zone is a list in the god state and `{hidden, count}` in a view. Both know their size,
    which is the only thing a pile drawing needs."""
    return contents["count"] if isinstance(contents, dict) else len(contents)


def observation_column(state: State, height: int) -> list[str]:
    """Player 1's Observation, the Aedyn, then player 0's -- the table seen from the left edge."""
    aedyn_left = _hidden_or_len(state["aedyn"])
    lines: list[str] = []

    for player in (1, 0):
        if player == 0:
            lines += ["", f"  {locale.text('ui.panel.aedyn')}", f"  {_stack(aedyn_left, 12)}", ""]
        lines.append(f"  P{player} {locale.text('ui.panel.observation')}")
        for slot, iid in enumerate(st.pile(state, player, "observation")):
            lines.append(_card_row(state, iid, market.price(state, player, player, slot),
                                   LEFT_WIDTH))
        decayed = _hidden_or_len(state["players"][player]["observation_decay"])
        lines.append(f"  {locale.text('ui.short.observation_decay'):<9} {_stack(decayed)}")
        if player == 1:
            lines.append("")

    return _fit(lines, height, LEFT_WIDTH)


def piles_column(state: State, height: int) -> list[str]:
    """Each player's own piles, on their own side. Hand included: it is a pile like any other
    from across the table, where all you can see is how many cards are in it."""
    lines: list[str] = []
    for player in (1, 0):
        lines.append(f"  P{player} {locale.text('ui.panel.piles')}")
        for zone in PILES:
            label = locale.text(f"ui.short.{zone}")
            count = _hidden_or_len(state["players"][player][zone])
            lines.append(f"  {label:<9} {_stack(count)}")
        lines.append(f"  {locale.text('ui.short.root'):<9} {st.root(state, player)}")
        lines.append("")
    return _fit(lines, height, RIGHT_WIDTH)


def _fit(lines: list[str], height: int, width: int) -> list[str]:
    """Pad to the field's height and to a fixed width, so columns stack without ragged edges."""
    lines = lines[:height] + [""] * max(0, height - len(lines))
    return [line[:width].ljust(width) for line in lines]


def beside(*columns: Iterable[str]) -> list[str]:
    """Join columns side by side. Every column is already padded, so this is a zip and a join."""
    rows = list(zip(*columns))
    return ["".join(row).rstrip() for row in rows]
