"""Atoms that leave something behind on a card, and the one that fires another card's effect.

Everything here writes an `instance.modifiers` entry -- except when the same atom sits on a
`PERMANENT` row, where it writes nothing at all. Q36 made a static effect *continuously true*, so
a permanent grant is derived on every read by `effective` and never stored; storing it would mean
maintaining it, and maintaining it is the bookkeeping the ruling refused. The handlers below are
therefore reached only from an activated or triggered row, which is where a duration is a real
answer to "until when".
"""

from __future__ import annotations

from typing import Any

from .. import board, cards, damage as dmg, effective, selectors, state as st
from ..context import Context

State = dict[str, Any]
Answers = list[dict[str, Any]]


def _apply(state: State, iid: str, context: Context, duration: str, **slots: Any) -> None:
    inst = st.find(state, iid)
    if inst is None:
        return
    modifier: dict[str, Any] = {"source": context.source or iid, "duration": duration}
    modifier.update(slots)
    inst.setdefault("modifiers", []).append(modifier)


def modify_stats(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
                 context: Context) -> list[str]:
    """`+X/+Y/+Z` is +X Attack, +Y HP, +Z Movement. Two Fruits changing the same stat both apply
    and the changes **add** -- no cap and no most-recent-wins, which is why `modifiers` is a list
    (Q22)."""
    from .. import queries

    params = atom["params"]
    stats = {stat: queries.number(params.get(stat, 0), context)
             for stat in ("attack", "hp", "movement")}
    for iid in targets:
        _apply(state, iid, context, params.get("duration", "END_OF_TURN"), stats=stats)
        # A debuff can drop a maximum below the damage already marked. Q9 says that never kills.
        dmg.cap_to_survive(state, iid)
    return list(targets)


def grant_keyword(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
                  context: Context) -> list[str]:
    """Hands out a flag. The one interesting case is `{select: next_acquired}` (Q42), which names
    a card that does not exist yet -- the next card the resolving player takes from the
    Observation, bought or free -- so the grant waits in `pending_grants` until the acquisition
    consumes it."""
    params = atom["params"]
    duration = params.get("duration", "END_OF_TURN")
    if atom["target"]["select"] == "next_acquired":
        state["pending_grants"].append({
            "player": context.resolver,
            "source": context.source or st.harvester(state, context.resolver),
            "keyword": params["keyword"],
            "duration": duration,
        })
        return []
    for iid in targets:
        _apply(state, iid, context, duration, keyword=params["keyword"])
    return list(targets)


def grant_effect(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
                 context: Context) -> list[str]:
    """Q45: a whole triggered effect handed to another card, trigger and targets and all. The
    granted record is an `effect_shape` -- the effect without a `text_key`, because a `text_key`
    is a claim on a printed row and a granted effect has no row of its own."""
    params = atom["params"]
    for iid in targets:
        _apply(state, iid, context, params.get("duration", "END_OF_TURN"),
               effect=params["effect"])
    return list(targets)


def modify_effect(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
                  context: Context) -> list[str]:
    """Q2: modifying an effect is a **repeat count**, never arithmetic on the numbers inside it.
    A doubled `Symbiosis: Scout (2)` is two separate Scout (2) resolutions, not `Scout (4)`.
    `repeat: 0` is the same parameter at its other end and means suppression, which is how
    Crimson Nightstalker's *Lie in Wait doesn't trigger this turn* needed nothing new."""
    from .. import queries

    params = atom["params"]
    spec = {"keyword": params["keyword"], "repeat": queries.number(params["repeat"], context)}
    for iid in targets:
        _apply(state, iid, context, params.get("duration", "END_OF_TURN"), modify_effect=spec)
    return list(targets)


def extra_attacks(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
                  context: Context) -> list[str]:
    """Doralu's second swing for the creature that just triggered Conqueror. No duration is
    printed, and the turn is the only bound that makes sense for an extra attack."""
    from .. import queries

    count = queries.number(atom["params"]["count"], context)
    for iid in targets:
        _apply(state, iid, context, "END_OF_TURN", extra_attacks=count)
    return list(targets)


def extend_range(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
                 context: Context) -> list[str]:
    """Q47: **adds** the lent union to the card's own pattern rather than replacing it, so a card
    with no printed pattern ends up with exactly the lent one and a card that had one keeps it.
    Resolved to an 8-direction map here so nothing has to re-run the borrowing on every read."""
    lenders = selectors.candidates(atom["params"]["range_of"], context)
    lent = board.union_patterns([effective.attack_pattern(state, lender) for lender in lenders])
    for iid in targets:
        _apply(state, iid, context, atom["params"].get("duration", "END_OF_TURN"),
               extend_range=lent)
    return list(targets)


def prevent_summon(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
                   context: Context) -> list[str]:
    """Q41: targets a **card**, not a player, because the summon step belongs to the Harvester.
    Deliberately narrow -- one prohibition, one atom -- and it generalises when a second card
    prohibits a second thing, not before."""
    for iid in targets:
        _apply(state, iid, context, atom["params"].get("duration", "END_OF_TURN"),
               prevent_summon=True)
    return list(targets)


def trigger_effect(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
                   context: Context) -> list[str]:
    """*Resolve the named effect on the target card as though its own condition had been met.*

    The single constraint that shapes the whole effect model: firing another card's effect on
    demand means a trigger cannot be an internal step of the code that owns it -- it has to be an
    addressable object something else can invoke.

    The fired effect goes on the chain as its own frame, which is what gives it its own questions
    and its own resolution. **Q3 in one line:** `source` is the card that owns it, so the geometry
    is measured from there, while `resolver` is the player who fired it and therefore makes the
    choices. Coral Koi-Dragon firing an enemy Craxolobster is exactly that pair coming apart.
    """
    from .. import chain

    keyword = atom["params"]["keyword"]
    fired = []
    for iid in targets:
        index = _effect_index(state, iid, keyword)
        if index is None:
            continue
        chain.push_effect(state, iid, index, resolver=context.resolver, opens_window=False)
        fired.append(iid)
    return fired


def _effect_index(state: State, iid: str, keyword: str) -> int | None:
    """Which of the card's effects *is* the named keyword's. A keyword printed with an effect
    after it is written out as an effect record carrying that keyword's trigger, so the trigger
    is the handle -- `LIE_IN_WAIT` is the row triggered by `ON_ENEMY_ENTERS_RANGE`."""
    trigger = _keyword_trigger(keyword)
    for index, effect in enumerate(cards.effects(st.card_id(state, iid))):
        if trigger is not None and effect["trigger"] == trigger:
            return index
        if trigger is None and effect["trigger"] not in ("PERMANENT",):
            return index
    return None


def _keyword_trigger(keyword: str) -> str | None:
    from .. import registry

    return registry.trigger_of(keyword)
