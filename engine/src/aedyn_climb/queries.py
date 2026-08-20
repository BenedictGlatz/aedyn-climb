"""Numbers a card can ask for, and the one condition grammar.

Any `int` on a card is either a literal or exactly one query object (Q4). The vocabulary is
**closed** so the Phase 6 feature vector stays fixed width, and four of the five read the board
while `choose` asks the player (Q49).

**A query binds once per resolution** (Q29). Both mentions of X in *Draw (X), then X cards in
your hand decay* are the same number, and drawing cannot change the number that then decays --
so a resolved value is written onto the chain frame under a key derived from the expression
itself, and any second mention of the same expression reads it back. That was a convenience while
every X was a board reading and is load-bearing now one of them is a player's choice.
"""

from __future__ import annotations

import json
from typing import Any

from . import cards, effective, predicates, selectors, state as st
from .context import Context

IntValue = Any


def binding_key(query: dict[str, Any]) -> str:
    """The expression, canonically. Two mentions of the same query share a binding; two different
    queries on one card do not, which is what makes the rule *per expression* rather than per
    effect -- and readable in a dumped frame, which a hash would not be."""
    return json.dumps(query, sort_keys=True, separators=(",", ":"))


def number(value: IntValue, context: Context) -> int:
    """A literal or a query, resolved to an integer."""
    if isinstance(value, int):
        return value

    key = binding_key(value)
    frame = context.frame
    if frame is not None and key in frame.get("bindings", {}):
        return frame["bindings"][key]

    resolved = _evaluate(value, context)
    if frame is not None:
        frame.setdefault("bindings", {})[key] = resolved
    return resolved


def _evaluate(query: dict[str, Any], context: Context) -> int:
    (kind, argument), = query.items()
    if kind == "count_of":
        return len(selectors.candidates(argument, context))
    if kind == "count_of_events":
        return _count_events(argument, context)
    if kind == "stat_of":
        return _stat_of(argument, context)
    if kind == "value_of":
        return int((context.event or {}).get(argument, 0))
    # `choose` -- the player names it. A frame that reaches here without a binding means the
    # decision was never asked, which the chain must not allow; the minimum is the safe reading
    # and matches declining, which `min: 0` says out loud is a real option.
    return number(argument["min"], context)


def _stat_of(argument: dict[str, Any], context: Context) -> int:
    """One stat of one card. HP is what a **player reads off the table** -- the current maximum
    less marked damage -- because that is what Nobb's `when your HP is 3 or less` means: 2 damage
    on a 5 maximum is 3 HP, and the transformation fires."""
    found = selectors.candidates(argument["of"], context)
    if not found:
        return 0
    iid = found[0]
    if argument["stat"] == "hp":
        return effective.remaining_hp(context.state, iid)
    return effective.stats(context.state, iid)[argument["stat"]]


def _count_events(argument: dict[str, Any], context: Context) -> int:
    """How many times something happened, this turn or this game.

    **Counted for the asking side only.** The event vocabulary carries `by` for the card that did
    a thing and `where` for the card it was about, and neither can say *whose* -- so Tharo's
    `when you get a 7+ card from the Observation` would otherwise transform him on the opponent's
    purchase. Every user of this query prints a "you", so own-side is the reading, not a default
    chosen for want of one.
    """
    state = context.state
    side = context.own_side()
    total = 0
    for event in state["event_log"]:
        if event["type"] != argument["event"]:
            continue
        if event["player"] != side:
            continue
        if argument["scope"] == "turn" and event["turn"] != state["turn"]:
            continue
        if "keyword" in argument and event.get("keyword") != argument["keyword"]:
            continue
        if "by" in argument:
            doers = selectors.candidates(argument["by"], context)
            if event.get("by") not in doers:
                continue
        if "where" in argument and not _card_matches(event.get("card_id"), argument["where"]):
            continue
        total += 1
    return total


def _card_matches(card_id: str | None, where: dict[str, Any]) -> bool:
    """A `where` applied to the CARD an event was about, rather than to an instance on the board.

    An event names a card type, not a card in play, so only the predicates that are properties of
    a printed card can be asked -- which is all any user needs: Doralu's transformation filters
    the card bought by its cost. A geometric predicate here would be asking where a card that has
    already left the Observation is standing, so it simply does not match.
    """
    if card_id is None or card_id not in cards.card_index():
        return False
    card = cards.card(card_id)
    for key, value in where.items():
        if key == "type" and card["type"] != value:
            return False
        if key == "type_not" and card["type"] == value:
            return False
        if key == "faction" and card["faction"] != value:
            return False
        if key == "tribe" and not cards.is_tribe(card_id, value):
            return False
        if key == "has_keyword" and value not in card["keywords"]:
            return False
        if key == "lacks_keyword" and value in card["keywords"]:
            return False
        if key == "cost_at_least" and (card["cost"] is None or card["cost"] < value):
            return False
        if key == "cost_at_most" and (card["cost"] is None or card["cost"] > value):
            return False
        if key in ("nearby", "in_range_of", "exhausted", "transformed", "zone", "is_self"):
            return False
        if key == "any_of" and not any(_card_matches(card_id, alt) for alt in value):
            return False
    return True


# --- conditions -----------------------------------------------------------------------------


_COMPARISONS = {
    "at_least": lambda left, right: left >= right,
    "at_most": lambda left, right: left <= right,
    "equals": lambda left, right: left == right,
}


def condition_holds(condition: dict[str, Any] | None, context: Context) -> bool:
    """One grammar, shared by an effect's `condition` and a Harvester's transformation condition.
    `null` is no condition, which is true.

    **When** it is read is Q36's ruling and not this function's business: a static effect asks
    continuously, an activated one asks at activation and locks the answer there. A condition
    that lapses mid-chain does not undo an activation -- a stale *target* is skipped, a lapsed
    *condition* is not rechecked.
    """
    if condition is None:
        return True
    (kind, argument), = condition.items()
    if kind == "compare":
        left = number(argument["left"], context)
        right = number(argument["right"], context)
        return _COMPARISONS[argument["op"]](left, right)
    if kind == "is_active_player":
        # Conqueror's `during your turn`, and the reason a retaliation kill on the opponent's
        # turn must not drag the creature forward.
        return (context.own_side() == context.state["active_player"]) is argument
    if kind == "all_of":
        return all(condition_holds(part, context) for part in argument)
    return any(condition_holds(part, context) for part in argument)


def where_matches(iid: str, where: dict[str, Any] | None, context: Context) -> bool:
    """Re-exported so callers outside the selector code can ask the same question -- eligibility
    rules such as a Fruit's `eaten_by` are a `where` and not an effect (Q41)."""
    return predicates.matches(iid, where, context)


def instance_exists(state: dict[str, Any], iid: str) -> bool:
    return st.exists(state, iid)
