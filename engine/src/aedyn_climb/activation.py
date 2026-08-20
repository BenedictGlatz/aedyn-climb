"""Activating an effect: what it costs, whether it may be done, and putting it on the chain.

**The cost is part of the activation** (Q5). An effect with no legal target is not activatable at
all, so what is being spent is known when the activation is declared and a refund can never
arise. Costs resolve **before** the atoms, so what a cost consumed is already gone when they run,
and a cost may name **either side's** cards -- Inferno Phoenix drains a nearby enemy Symbiosis
creature to pay.

**Decaying replaces exhausting** (Q39). A `(Decay)` price is paid *instead of* tapping, not on top
of it: five cards print it, and the card goes to the Decay Zone, so there is nothing left on the
table to turn sideways.

A cost only sits on `ACTIVATED` or `ON_EXHAUST`, because a price needs a window in which somebody
decides to pay it -- which the card schema enforces.
"""

from __future__ import annotations

from itertools import combinations
from typing import Any, Iterator

from . import cards, chain, effective, queries, selectors, state as st, zones
from .context import Context
from .effects import triggering

State = dict[str, Any]

#: How many ways of paying one selector cost the engine will enumerate. A cost naming three of
#: several nearby creatures is a real choice; a cost with dozens of combinations is not a card
#: that exists, and an unbounded enumeration would be a Phase 6 action space nobody can index.
_MAX_COST_COMBINATIONS = 40


def effect_of(state: State, iid: str, index: int) -> dict[str, Any] | None:
    from . import effects

    return effects.effect_record(state, iid, index)


def activatable(state: State, iid: str, index: int, player: int, *,
                during_chain: bool) -> bool:
    """Whether this effect may be activated right now, before any question is asked of it."""
    effect = effect_of(state, iid, index)
    inst = st.find(state, iid)
    if effect is None or inst is None:
        return False
    if effect["trigger"] not in ("ACTIVATED", "ON_EXHAUST"):
        return False
    if during_chain and not effect["quick"]:
        # Only Quick effects may join a chain (Q23 ruling 1). A normal effect may START one and
        # may never JOIN one, which is the whole difference the printed `(Quick)` buys.
        return False
    if st.controlled_by(state, iid) != player:
        return False
    if inst["zone"] != "field":
        return False
    if inst.get("exhausted"):
        # An exhausted card cannot activate effects at all.
        return False
    if effect["once_per_turn"] and inst.get("effect_uses", {}).get(str(index), 0) >= 1:
        # Q11: scoped to the card INSTANCE, not the player -- a hand of seven Provisions pays out
        # seven times, because a per-player counter would delete the starting economy.
        return False

    context = Context(state=state, source=iid, resolver=player, frame={})
    if not queries.condition_holds(effect["condition"], context):
        return False
    if not _has_a_target(state, effect, context):
        return False
    return any(True for _ in cost_options(state, effect, context))


def _has_a_target(state: State, effect: dict[str, Any], context: Context) -> bool:
    """Q5: an effect with no legal target is not activatable. Judged per atom -- an atom naming
    no target at all (`Gain 1 Root`) is always satisfiable, and an atom that must choose one
    needs at least one to choose from."""
    for atom in effect["atoms"]:
        selector = atom["target"]
        if selector["select"] in ("none", "next_acquired"):
            continue
        if selector["select"] == "up_to":
            continue
        if selectors.candidates(selector, context):
            return True
        return False
    return True


def cost_options(state: State, effect: dict[str, Any],
                 context: Context) -> Iterator[dict[str, list[str]]]:
    """Every way of paying. Yields `cost_choices` payloads exactly as the action envelope carries
    them, so `legal_actions` can hand them straight to a client."""
    cost = effect["cost"]
    if cost is None:
        yield {}
        return
    if "root" in cost and st.root(state, context.resolver) < cost["root"]:
        return

    kinds = [kind for kind in ("exhaust", "drain", "decay") if kind in cost]
    if not kinds:
        yield {}
        return

    per_kind: list[list[tuple[str, list[str]]]] = []
    for kind in kinds:
        ways = list(_ways_to_spend(cost[kind], context))
        if not ways:
            return
        per_kind.append([(kind, way) for way in ways])

    for combination in _product(per_kind):
        yield {kind: spent for kind, spent in combination}


def _product(groups: list[list[tuple[str, list[str]]]]) -> Iterator[list[tuple[str, list[str]]]]:
    if not groups:
        yield []
        return
    head, *rest = groups
    for choice in head:
        for tail in _product(rest):
            yield [choice, *tail]


def _ways_to_spend(selector: dict[str, Any], context: Context) -> Iterator[list[str]]:
    pool = selectors.candidates(selector, context)
    if not selectors.is_choice(selector):
        yield pool
        return
    low, high = selectors.choice_bounds(selector, context)
    if low > len(pool):
        return
    yielded = 0
    for size in range(low, high + 1):
        for pick in combinations(pool, size):
            yield list(pick)
            yielded += 1
            if yielded >= _MAX_COST_COMBINATIONS:
                return


def pay(state: State, effect: dict[str, Any], choices: dict[str, list[str]],
        context: Context) -> None:
    """Spend the price. Costs resolve before the atoms, which is why this runs at activation and
    not at resolution -- what a cost consumed is already gone when the effect resolves."""
    cost = effect["cost"] or {}
    if "root" in cost:
        state["players"][context.resolver]["root"] -= cost["root"]
    for iid in choices.get("exhaust", []):
        inst = st.find(state, iid)
        if inst is not None and inst["zone"] == "field":
            inst["exhausted"] = True
            if inst["controller"] == context.resolver:
                triggering.fire_exhaust(state, iid)
    for iid in choices.get("drain", []):
        zones.drain(state, iid)
    for iid in choices.get("decay", []):
        zones.decay(state, iid)


def activate(state: State, iid: str, index: int, player: int,
             choices: dict[str, list[str]] | None = None) -> None:
    """Declare an activation: pay, mark the use, and put the link on the chain.

    An `ON_EXHAUST` effect is activated by **exhausting the card**, which is the trigger rather
    than a price -- so no `(Decay)` card reaches this branch, decaying having replaced tapping
    (Q39). A `(Decay)` effect is `ACTIVATED` and pays through `cost`.
    """
    effect = effect_of(state, iid, index)
    if effect is None:
        return
    context = Context(state=state, source=iid, resolver=player, frame={})
    pay(state, effect, choices or {}, context)

    inst = st.instance(state, iid)
    if effect["trigger"] == "ON_EXHAUST":
        inst["exhausted"] = True
    if effect["once_per_turn"]:
        uses = inst.setdefault("effect_uses", {})
        uses[str(index)] = uses.get(str(index), 0) + 1

    keyword = triggering.keyword_of(effect)
    repeats = effective.repeat_count(state, iid, keyword) if keyword else 1
    if repeats <= 0:
        return
    chain.push_effect(state, iid, index, resolver=player, repeats_left=repeats - 1)


def fruit_effect_index(state: State, iid: str) -> int | None:
    """Which effect eating a Fruit activates. Every Fruit in the set prints exactly one activated
    row, so this is the first of them rather than a per-card table."""
    for index, effect in enumerate(cards.effects(st.card_id(state, iid))):
        if effect["trigger"] in ("ACTIVATED", "ON_EXHAUST"):
            return index
    return None
