"""The `where` vocabulary: fifteen predicates, ANDed.

The vocabulary is closed, which is the point -- a card can only ask what `keywords.json` says a
card may ask, so the Phase 6 feature vector stays fixed width and a typo fails schema validation
rather than silently matching nothing.

Two predicates are **geometric**, and geometry is always read off a card and never off a bare
tile: `nearby` is the eight neighbouring tiles of the anchor and never the anchor itself, and
`in_range_of` is inside the anchor's attack pattern. `any_of` is the one OR (Q48), spelled like
the condition grammar's so it is one idea in two places rather than two.
"""

from __future__ import annotations

from typing import Any, Callable

from . import board, cards, effective, state as st
from .context import Context

Where = dict[str, Any]


def _anchor_instance(anchor: Any, context: Context) -> str | None:
    """`self`, `consumer` or `event` resolved to one instance. A selector may also be given where
    an anchor is expected (Q47), and that case is handled by the caller -- an anchor names one
    card, a selector names a set, and only `in_range_of` accepts both."""
    if anchor == "self":
        return context.source
    if anchor == "consumer":
        if context.source is None:
            return None
        return st.instance(context.state, context.source).get("attached_to")
    if anchor == "event":
        event = context.event or {}
        for role in ("defender", "victim", "intruder", "attacker", "source"):
            if event.get(role):
                return event[role]
    return None


def _nearby(iid: str, anchor: Any, context: Context) -> bool:
    anchor_iid = _anchor_instance(anchor, context)
    if anchor_iid is None:
        return False
    anchor_inst = st.find(context.state, anchor_iid)
    target = st.find(context.state, iid)
    if anchor_inst is None or target is None:
        return False
    if anchor_inst["zone"] != "field" or target["zone"] != "field":
        return False
    return any(board.same_tile(tile, target["tile"])
               for tile in board.neighbours(anchor_inst["tile"]))


def _in_range_of(iid: str, anchor: Any, context: Context) -> bool:
    """Q47: an anchor, or a selector whose cards' ranges are unioned. Q32 applies per lender --
    an exhausted card projects no range, so it contributes nothing to either form."""
    if isinstance(anchor, dict):
        from . import selectors

        return any(effective.in_range_of(context.state, lender, iid)
                   for lender in selectors.candidates(anchor, context))
    anchor_iid = _anchor_instance(anchor, context)
    if anchor_iid is None:
        return False
    return effective.in_range_of(context.state, anchor_iid, iid)


def _card_of(context: Context, iid: str) -> dict[str, Any]:
    return cards.card(st.card_id(context.state, iid))


#: One test per predicate. Each takes `(instance id, the predicate's value, context)`.
_TESTS: dict[str, Callable[[str, Any, Context], bool]] = {
    "nearby": _nearby,
    "in_range_of": _in_range_of,
    "has_keyword": lambda iid, value, ctx: effective.has_keyword(
        ctx.state, iid, value, shallow=ctx.shallow),
    "lacks_keyword": lambda iid, value, ctx: not effective.has_keyword(
        ctx.state, iid, value, shallow=ctx.shallow),
    "type": lambda iid, value, ctx: _is_kind(ctx, iid, value),
    "type_not": lambda iid, value, ctx: not _is_kind(ctx, iid, value),
    "faction": lambda iid, value, ctx: _card_of(ctx, iid)["faction"] == value,
    "tribe": lambda iid, value, ctx: cards.is_tribe(st.card_id(ctx.state, iid), value),
    "zone": lambda iid, value, ctx: st.zone_of(ctx.state, iid) == value,
    "cost_at_most": lambda iid, value, ctx: _cost_is(ctx, iid, at_most=value),
    "cost_at_least": lambda iid, value, ctx: _cost_is(ctx, iid, at_least=value),
    "exhausted": lambda iid, value, ctx: bool(
        st.instance(ctx.state, iid).get("exhausted")) is value,
    "transformed": lambda iid, value, ctx: bool(
        st.instance(ctx.state, iid).get("transformed")) is value,
    "is_self": lambda iid, value, ctx: (iid == ctx.source) is value,
}


def _is_kind(context: Context, iid: str, kind: str) -> bool:
    """The `type` predicate, reading `creature` the way Q58 settled it: a token is a creature.
    Kept beside `_of_matches` in meaning on purpose -- `of` and `type` are one vocabulary, and a
    card asking `where: {type: creature}` and one asking `of: creature` are asking one question."""
    if kind == "creature":
        return cards.is_creature(st.card_id(context.state, iid))
    return _card_of(context, iid)["type"] == kind


def _cost_is(context: Context, iid: str, *, at_most: int | None = None,
             at_least: int | None = None) -> bool:
    """A starter's cost is `null`, not `0` (decided 1b), which keeps starters out of any effect
    reading `cards costing 2 or less`. A card with no cost therefore matches no cost comparison
    in either direction."""
    cost = _card_of(context, iid)["cost"]
    if cost is None:
        return False
    if at_most is not None:
        return cost <= at_most
    return cost >= at_least


def matches(iid: str, where: Where | None, context: Context) -> bool:
    """Every predicate in `where` must hold. `any_of` is the OR, and predicates beside it still
    AND with its result."""
    if not where:
        return True
    for key, value in where.items():
        if key == "any_of":
            if not any(matches(iid, alternative, context) for alternative in value):
                return False
            continue
        if not _TESTS[key](iid, value, context):
            return False
    return True


def tile_matches(tile: board.Tile, where: Where | None, context: Context) -> bool:
    """The `tile_where` vocabulary: the two geometric predicates only (Q47).

    Deliberately not the card `where` -- a tile has no faction, keyword or cost, and reusing that
    vocabulary would let a card ask a tile whether it is exhausted. The two they do share mean
    the same thing about a tile as about a card standing on it, which is exactly the check
    Temporal Shifter's `move to a tile in range of your Forest cards` needs.
    """
    if not where:
        return True
    for key, value in where.items():
        if key == "nearby":
            anchor_iid = _anchor_instance(value, context)
            anchor = st.find(context.state, anchor_iid) if anchor_iid else None
            if anchor is None or anchor["zone"] != "field":
                return False
            if not any(board.same_tile(t, tile) for t in board.neighbours(anchor["tile"])):
                return False
        elif key == "in_range_of":
            if not _tile_in_range(tile, value, context):
                return False
    return True


def _tile_in_range(tile: board.Tile, anchor: Any, context: Context) -> bool:
    if isinstance(anchor, dict):
        from . import selectors

        lenders = selectors.candidates(anchor, context)
    else:
        anchor_iid = _anchor_instance(anchor, context)
        lenders = [anchor_iid] if anchor_iid else []
    return any(
        any(board.same_tile(covered, tile)
            for covered in effective.covered_tiles(context.state, lender))
        for lender in lenders
    )
