"""How a card names a target. The piece Phase 1c existed to design.

`select` is the *shape of the answer*, not a filter: `all` takes every match, `one` asks the
resolving player, `exactly`/`up_to` take a count, and `self`, `consumer`, `event` and
`previous_target` each name a card the context already knows. The four filtered modes must state
`of` and `side`, because leaving either out would make the widest possible reading the silent
default -- which is how a card ends up meaning something nobody authored.

**A selector's default scope is the field.** "Your creatures" means the ones on the board, and a
`zone` predicate is what widens it -- Razorback Boar's `one of your drained cards` says `drained`
out loud. Written here rather than in the schema because it is a reading of the card grammar, not
a shape: `{select: all, of: creature, side: own}` with no zone is Beetle Matriarch's aura, and it
plainly does not grant Swift to the creatures still in the bag.
"""

from __future__ import annotations

from typing import Any

from . import cards, predicates, state as st
from .context import Context

Selector = dict[str, Any]

#: The modes where somebody points at something. `all` takes every match and asks nobody.
CHOICE_MODES = frozenset({"one", "exactly", "up_to"})

#: The modes that name a card the context already holds, rather than searching for one.
_NAMED_MODES = frozenset({"self", "consumer", "event", "previous_target"})


def _mentions_zone(where: dict[str, Any] | None) -> bool:
    if not where:
        return False
    if "zone" in where:
        return True
    return any(_mentions_zone(alternative) for alternative in where.get("any_of", []))


def _of_matches(context: Context, iid: str, of: str) -> bool:
    """`of` filters on the card's printed `type`, exactly. `card` is any of them.

    A token is therefore **not** a creature for a selector's purposes -- `of` and the `type`
    predicate share one vocabulary in which `creature` and `token` are different words. It is the
    literal reading and the only self-consistent one; what it means at the table is that a board
    wipe over `enemy creatures` leaves a Shieldog standing, which Phase 4 should watch.
    """
    if of == "card":
        return True
    return cards.card(st.card_id(context.state, iid))["type"] == of


def _side_matches(context: Context, iid: str, side: str) -> bool:
    if side == "any":
        return True
    controller = st.controlled_by(context.state, iid)
    own = context.own_side()
    return controller == own if side == "own" else controller != own


def _scope(selector: Selector, context: Context) -> list[str]:
    """Which instances are even looked at. The field, unless the selector names a zone."""
    state = context.state
    where = selector.get("where")
    if _mentions_zone(where):
        pool = list(state["instances"])
    else:
        pool = [iid for iid, _inst in st.field(state)]
        if where and _mentions_self(where) and context.source and context.source not in pool:
            # `is_self` is how an optional self-target is written (Q48), and a Fruit resolving
            # its own atoms is not on the field. Including the source keeps that expressible
            # without widening the scope for every other selector.
            pool.append(context.source)
    return pool


def _mentions_self(where: dict[str, Any] | None) -> bool:
    if not where:
        return False
    if "is_self" in where:
        return True
    return any(_mentions_self(alternative) for alternative in where.get("any_of", []))


def candidates(selector: Selector, context: Context) -> list[str]:
    """Every instance this selector could pick out, in a fixed order.

    For `all` this *is* the answer. For a choice mode it is the pool the chooser picks from, and
    for the named modes it is the nought-or-one card the context already holds -- still passed
    through `where`, which Q43 relaxed onto the unfiltered selectors so Thunderhoove can ask
    whether the card its previous atom decayed was a Mountain card.
    """
    select = selector["select"]

    if select == "none":
        return []
    if select == "next_acquired":
        # The one selector naming a card that does not exist yet (Q42). It resolves at the
        # acquisition, not here, so it has no candidates and the atom that uses it knows so.
        return []

    if select in _NAMED_MODES:
        named = _named(selector, context)
        return [iid for iid in named
                if st.exists(context.state, iid)
                and predicates.matches(iid, selector.get("where"), context)]

    of, side = selector["of"], selector["side"]
    return [
        iid for iid in _scope(selector, context)
        if _of_matches(context, iid, of)
        and _side_matches(context, iid, side)
        and predicates.matches(iid, selector.get("where"), context)
    ]


def _named(selector: Selector, context: Context) -> list[str]:
    select = selector["select"]
    if select == "self":
        return [context.source] if context.source else []
    if select == "consumer":
        if context.source is None:
            return []
        consumer = st.instance(context.state, context.source).get("attached_to")
        return [consumer] if consumer else []
    if select == "event":
        event = context.event or {}
        found = event.get(selector["role"])
        return [found] if found else []
    # previous_target (Q43): what the last atom of this same effect resolved on.
    frame = context.frame or {}
    return list(frame.get("previous_target", []))


def is_choice(selector: Selector) -> bool:
    return selector["select"] in CHOICE_MODES


def chooser(selector: Selector, context: Context) -> int:
    """Q44: `side` says whose cards are eligible, `chooser` says who points at one. They agree on
    every card in the set but Timid Megalodon, which is your effect, their creatures, their
    choice -- so omitting it means the resolving player and no card ever writes `resolver` out."""
    if selector.get("chooser") == "opponent":
        return st.opponent(context.resolver)
    return context.resolver


def choice_bounds(selector: Selector, context: Context) -> tuple[int, int]:
    """How many the chooser must pick: `(minimum, maximum)`.

    `one` is exactly one. `exactly N` is N, and `up_to N` is anywhere from none to N -- and both
    are capped by how many candidates there actually are, because a card asking for three targets
    on a board holding two resolves against the two rather than not at all.
    """
    from . import queries

    pool = len(candidates(selector, context))
    select = selector["select"]
    if select == "one":
        return (min(1, pool), min(1, pool))
    count = queries.number(selector["count"], context)
    if select == "exactly":
        return (min(count, pool), min(count, pool))
    return (0, min(count, pool))


def resolve(selector: Selector, context: Context,
            chosen: list[str] | None = None) -> list[str]:
    """The final target list. A choice mode uses `chosen`, which the chain locked when the link
    was added (Q23); everything else is read off the board now.

    Targets that have gone are dropped rather than raising: a locked target can go stale between
    activation and resolution, and Q23 says it is skipped and nothing is refunded. That is what
    makes a 1-Root Vortex Bloom worth holding.
    """
    if is_choice(selector):
        picked = chosen or []
        return [iid for iid in picked if st.exists(context.state, iid)]
    return candidates(selector, context)
