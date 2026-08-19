"""Tiny constructors for the schema shapes, so the phrase table reads like the printed card.

Nothing here makes a decision; it only saves the phrase table from being a wall of braces, and
it centralises the two invariants the schema enforces on every selector -- a filtered selector
must state `of` and `side`, and an unfiltered one must state neither.
"""

from __future__ import annotations

from typing import Any

FILTERED = ("one", "all", "exactly", "up_to")


def sel(
    select: str,
    of: str | None = None,
    side: str | None = None,
    where: dict[str, Any] | None = None,
    count: Any = None,
    role: str | None = None,
) -> dict[str, Any]:
    target: dict[str, Any] = {"select": select}
    if role is not None:
        target["role"] = role
    if select in FILTERED:
        target["of"] = of or "card"
        target["side"] = side or "any"
    if count is not None:
        target["count"] = count
    if where:
        target["where"] = where
    return target


NONE = sel("none")
SELF = sel("self")
CONSUMER = sel("consumer")


def atom(effect: str, target: dict[str, Any], **params: Any) -> dict[str, Any]:
    record: dict[str, Any] = {"effect": effect, "target": target}
    if params:
        record["params"] = params
    return record


def effect(
    trigger: str,
    atoms: list[dict[str, Any]],
    once_per_turn: bool = False,
    quick: bool = False,
    cost: dict[str, Any] | None = None,
    condition: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "trigger": trigger,
        "once_per_turn": once_per_turn,
        "quick": quick,
        "cost": cost,
        "condition": condition,
        "atoms": atoms,
    }


def count_of(**where: Any) -> dict[str, Any]:
    """`count_of` over a filtered selector -- by far the most common query on a printed card."""
    side = where.pop("side", "any")
    of = where.pop("of", "card")
    return {"count_of": sel("all", of=of, side=side, where=where)}


def nearby_symbiosis() -> dict[str, Any]:
    """The set half of the game's most-repeated phrase, "nearby cards with Symbiosis"."""
    return count_of(nearby="self", has_keyword="SYMBIOSIS")


SYMBIOSIS_CONDITION = {
    "compare": {"left": nearby_symbiosis(), "op": "at_least", "right": 1}
}
