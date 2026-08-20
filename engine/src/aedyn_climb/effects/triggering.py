"""Deciding which effects fired, and pooling them.

**Triggers wait for the chain to empty** (Q23 ruling 7). An effect that fires while a chain is
resolving does not interrupt it: it is collected here, and when the chain is empty the pool goes
on together as a *new* chain, which has its own windows and can therefore be responded to. Then
the state-based checks run, and the whole cycle repeats until a pass changes nothing.

The loop is load-bearing rather than defensive -- Turtle Lion watches Lie in Wait fire and both
Doralu forms watch Conqueror, so one trigger firing is routinely the thing that fires the next.

**A trigger fires for the events of the card that carries it**, which is why every function below
names a subject: `ON_STRIKE` is the striker's, `ON_DAMAGED` is the victim's, and
`ON_ENEMY_ENTERS_RANGE` belongs to whoever was watching. `ON_KEYWORD_TRIGGERED` is the exception
and the reason it takes a parameter: it watches *another effect firing* rather than a board event.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from .. import cards, effective, queries, registry, state as st
from ..context import Context

State = dict[str, Any]


@lru_cache(maxsize=1)
def _keyword_by_trigger() -> dict[str, str]:
    """Which keyword an effect row *is*, read off its trigger. A keyword printed with an effect
    after it is written out as an effect record carrying that keyword's trigger, so the trigger
    is the handle -- and it is one-to-one in the registry."""
    found: dict[str, str] = {}
    for entry in registry.registry()["keywords"]:
        if entry["trigger"]:
            found.setdefault(entry["trigger"], entry["id"])
    return found


def keyword_of(effect: dict[str, Any]) -> str | None:
    return _keyword_by_trigger().get(effect["trigger"])


def _effects_of(state: State, iid: str) -> list[tuple[int, dict[str, Any]]]:
    """Printed effects, then granted ones, in the index order `effects.effect_record` uses."""
    printed = list(enumerate(cards.effects(st.card_id(state, iid))))
    granted = effective.granted_effects(state, iid)
    offset = len(printed)
    return printed + [(offset + i, effect) for i, effect in enumerate(granted)]


def fire_on(state: State, iid: str, trigger: str, event: dict[str, Any] | None = None) -> None:
    """Pool every effect on `iid` that watches `trigger`.

    A suppressed effect does not fire at all: `repeat: 0` says it resolves zero times, and
    Crimson Nightstalker's *Lie in Wait doesn't trigger this turn* is exactly that (Q2). A
    doubled one is pooled once carrying its remaining repetitions, because a repetition is a
    fresh resolution rather than a second entry in the pool.
    """
    if not st.on_field(state, iid):
        return
    resolver = st.controlled_by(state, iid)
    for index, effect in _effects_of(state, iid):
        if effect["trigger"] != trigger:
            continue
        keyword = keyword_of(effect)
        repeats = effective.repeat_count(state, iid, keyword) if keyword else 1
        if repeats <= 0:
            continue
        context = Context(state=state, source=iid, resolver=resolver, event=event)
        if not queries.condition_holds(effect["condition"], context):
            continue
        frame: dict[str, Any] = {"kind": "EFFECT", "source": iid, "effect_index": index,
                                 "resolver": resolver}
        if event:
            frame["event"] = dict(event)
        if repeats > 1:
            frame["repeats_left"] = repeats - 1
        state["pending"]["triggers"].append(frame)
        _announce(state, iid, keyword, resolver)


def _announce(state: State, iid: str, keyword: str | None, player: int) -> None:
    """A keyword firing is an observable event, not an internal step -- the query vocabulary has
    carried `count_of_events {event: keyword_triggered}` since 1c, and `ON_KEYWORD_TRIGGERED` is
    the trigger half of the same idea (Q40)."""
    if keyword is None:
        return
    st.log_event(state, "keyword_triggered", player, by=iid,
                 card_id=st.card_id(state, iid), keyword=keyword)
    _watchers(state, keyword, iid)


def _watchers(state: State, keyword: str, fired_on: str) -> None:
    """Every card watching this keyword fire. `side` is required on `trigger_params` for the same
    reason a filtered selector must state one: Doralu watches `own`, because handing the
    opponent's conquering creature a second attack would be a card that harms its owner, while
    Turtle Lion watches `any`."""
    side_of_fired = st.controlled_by(state, fired_on)
    for iid, _inst in list(st.field(state)):
        for index, effect in _effects_of(state, iid):
            if effect["trigger"] != "ON_KEYWORD_TRIGGERED":
                continue
            params = effect["trigger_params"]
            if params["keyword"] != keyword:
                continue
            watcher_side = st.controlled_by(state, iid)
            if params["side"] == "own" and side_of_fired != watcher_side:
                continue
            if params["side"] == "enemy" and side_of_fired == watcher_side:
                continue
            context = Context(state=state, source=iid, resolver=watcher_side,
                              event={"source": fired_on})
            if not queries.condition_holds(effect["condition"], context):
                continue
            state["pending"]["triggers"].append({
                "kind": "EFFECT", "source": iid, "effect_index": index,
                "resolver": watcher_side, "event": {"source": fired_on},
            })


def fire_exhaust(state: State, iid: str) -> None:
    """Q31: a staple fires only when its own controller exhausts the card. The caller has already
    made that judgement; this is what happens once it has."""
    fire_on(state, iid, "ON_EXHAUST")


def fire(state: State, trigger: str, event: dict[str, Any], *, actor: str | None = None,
         victim_side: int | None = None) -> None:
    """Pool a trigger on the card that caused the event. `victim_side` is accepted and unused by
    design: the drain routing already knows whose card it was, and the trigger belongs to the
    drainer either way."""
    del victim_side
    if actor is not None:
        fire_on(state, actor, trigger, event)


def enemies_entering_range(state: State, before: dict[str, set[str]]) -> None:
    """Lie in Wait: *whenever an opponent's creature moves or is moved into this card's range*.
    It does not trigger if that creature was already in range, so the check is a comparison
    against a snapshot taken before the move -- `range_snapshot` below is the other half.

    One Swap can therefore fire two of these, since both cards moved.
    """
    for watcher, previously in before.items():
        if not st.on_field(state, watcher):
            continue
        watcher_side = st.controlled_by(state, watcher)
        for iid, inst in list(st.field(state)):
            if inst["controller"] == watcher_side or iid in previously:
                continue
            if not cards.is_type(st.card_id(state, iid), "creature"):
                continue
            if effective.in_range_of(state, watcher, iid):
                fire_on(state, watcher, "ON_ENEMY_ENTERS_RANGE", {"intruder": iid})


def range_snapshot(state: State) -> dict[str, set[str]]:
    """Who each Lie in Wait card can currently see. Taken before anything moves."""
    snapshot: dict[str, set[str]] = {}
    for iid, _inst in st.field(state):
        watches = any(effect["trigger"] == "ON_ENEMY_ENTERS_RANGE"
                      for _index, effect in _effects_of(state, iid))
        if not watches:
            continue
        snapshot[iid] = {
            other for other, _o in st.field(state)
            if effective.in_range_of(state, iid, other)
        }
    return snapshot
