"""Atoms that move a card, or turn it around.

**Moved by Effect** is the line these atoms sit on (Q21). Jump, Swap and Teleport each put a card
somewhere *because an effect said so*, and all three set the flag Lie in Wait reads. Fly does
not: it changes what an ordinary move may pass over, and the move is still the card's own
Movement Step. The test is **who decided**, not how far the card went or what it crossed.

Conqueror's `MOVE` is on the same side of the line -- the keyword's own definition says so in as
many words -- which is why it is here and not in `movement`, the module that owns a player
walking their own creature.
"""

from __future__ import annotations

from typing import Any

from .. import board, effective, markers, queries, selectors, state as st
from ..context import Context

State = dict[str, Any]
Answers = list[dict[str, Any]]


def _place(state: State, iid: str, tile: board.Tile, *, by_effect: bool = True) -> bool:
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field" or not st.is_free(state, tile):
        return False
    _carry_attachments(state, iid, tile)
    inst["tile"] = dict(tile)
    if by_effect:
        inst["moved_by_effect_this_turn"] = True
    return True


def _carry_attachments(state: State, iid: str, tile: board.Tile) -> None:
    """A Fruit is set *on* a card and rides with it. It shares the Consumer's tile so that
    geometry reading the board finds it where the card it sits on is, and so that Q35's `a Fruit
    goes wherever its Consumer goes` needs no second rule for movement."""
    for fruit in st.attachments(state, iid):
        st.instance(state, fruit)["tile"] = dict(tile)


def move(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
         context: Context) -> list[str]:
    """The destination-carrying move. Conqueror's `onto the tile it just vacated` is its only
    printed user, and it is what no existing movement keyword covered -- Jump, Fly, Teleport,
    Push and Swap are all *how* something moves, and a vacated tile is *where*."""
    destination = atom["params"].get("destination") or {}
    moved = []
    for iid in targets:
        tile = _destination_tile(state, destination, answers, context)
        if tile is not None and _place(state, iid, tile):
            moved.append(iid)
    return moved


def teleport(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
             context: Context) -> list[str]:
    """*Move the target card to the given location.* Both parameters default: no target means
    this card, no destination means a free tile nearby."""
    params = atom.get("params") or {}
    subjects = targets or ([context.source] if context.source else [])
    destination = params.get("destination")
    moved = []
    for iid in subjects:
        tile = _destination_tile(state, destination, answers, context)
        if tile is not None and _place(state, iid, tile):
            moved.append(iid)
    return moved


def _destination_tile(state: State, destination: dict[str, Any] | None, answers: Answers,
                      context: Context) -> board.Tile | None:
    from .. import summoning

    if destination is None or destination["select"] == "chosen_tile":
        for answer in answers:
            if "tile" in answer:
                return answer["tile"]
        return None
    if destination["select"] == "vacated_tile":
        return (context.event or {}).get("vacated_tile")
    anchors = selectors.candidates(destination["of"], context)
    return summoning.in_front_of(state, anchors[0]) if anchors else None


def push(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
         context: Context) -> list[str]:
    """*If possible, move the target X tiles directly away from the card using this effect.*

    The direction is read off the two tiles, so the source's position is what matters rather than
    its facing -- and "if possible" makes a blocked push a legal no-op rather than an illegal
    action. A push that would leave the board or run into something stops where it can.
    """
    distance = queries.number(atom["params"]["distance"], context)
    pusher = st.find(state, context.source) if context.source else None
    if pusher is None or pusher["zone"] != "field":
        return []

    pushed = []
    for iid in targets:
        inst = st.find(state, iid)
        if inst is None or inst["zone"] != "field":
            continue
        step = _away(pusher["tile"], inst["tile"])
        if step is None:
            continue
        landing = inst["tile"]
        for _ in range(distance):
            candidate = board.tile(landing["x"] + step[0], landing["y"] + step[1])
            if not st.is_free(state, candidate):
                break
            landing = candidate
        if not board.same_tile(landing, inst["tile"]) and _place(state, iid, landing):
            pushed.append(iid)
    return pushed


def _away(source: board.Tile, target: board.Tile) -> tuple[int, int] | None:
    """The unit step directly away from `source`. `None` when the two are not on one of the eight
    lines, which is the case a push has no direction for."""
    dx = target["x"] - source["x"]
    dy = target["y"] - source["y"]
    if dx == 0 and dy == 0:
        return None
    unit = (_sign(dx), _sign(dy))
    straight = dx == 0 or dy == 0 or abs(dx) == abs(dy)
    return unit if straight else None


def _sign(value: int) -> int:
    return (value > 0) - (value < 0)


def swap(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
         context: Context) -> list[str]:
    """*Exchange tiles with the target card.* Only usable if no card stands between the two,
    unless the swapping card has Shoot High -- the same lifting Shoot High does for attacks.

    Counts as Moved by Effect **for both cards**, which means one Swap can trigger two Lie in
    Wait effects. Logged as a `swap` event because Nobb counts them.
    """
    mover = st.find(state, context.source) if context.source else None
    if mover is None or mover["zone"] != "field":
        return []

    swapped = []
    for iid in targets:
        other = st.find(state, iid)
        if other is None or other["zone"] != "field":
            continue
        if not _clear_between(state, mover["tile"], other["tile"], context):
            continue
        here, there = dict(mover["tile"]), dict(other["tile"])
        _carry_attachments(state, context.source, there)
        _carry_attachments(state, iid, here)
        mover["tile"], other["tile"] = there, here
        mover["moved_by_effect_this_turn"] = True
        other["moved_by_effect_this_turn"] = True
        st.log_event(state, "swap", context.resolver, by=context.source, card_id=None)
        swapped.append(iid)
    return swapped


def _clear_between(state: State, start: board.Tile, end: board.Tile,
                   context: Context) -> bool:
    if context.source and effective.has_keyword(state, context.source, "SHOOT_HIGH"):
        return True
    step = _away(start, end)
    if step is None:
        # Not on a line at all. Nothing is "between" two tiles that do not face each other, so
        # the restriction cannot bite and the swap is allowed.
        return True
    walk = board.tile(start["x"] + step[0], start["y"] + step[1])
    while not board.same_tile(walk, end):
        if not st.is_free(state, walk):
            return False
        walk = board.tile(walk["x"] + step[0], walk["y"] + step[1])
    return True


def whirl(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
          context: Context) -> list[str]:
    """*Turn the target card's attack pattern upside down, as though the card were rotated 180
    degrees, until end of turn.*

    Implemented as flipping the card's stored `facing`, which is the same rotation the pattern
    encoding names -- `rotated[i] = pattern[(i + 4) % 8]` -- applied once to the card instead of
    on every read. The marker modifier is what turns it back at the End Phase.
    """
    turned = []
    for iid in targets:
        inst = st.find(state, iid)
        if inst is None or inst["zone"] != "field":
            continue
        inst["facing"] = "S" if inst["facing"] == "N" else "N"
        inst.setdefault("modifiers", []).append(
            {"source": context.source or iid, "duration": "END_OF_TURN",
             "keyword": markers.WHIRLED}
        )
        turned.append(iid)
    return turned
