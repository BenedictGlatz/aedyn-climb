"""Resolving one link.

An effect is `{trigger, condition, cost, atoms}` and an atom is `{effect, target, params}`, so
resolving one is: work out the targets, run the atoms in order, and remember what each landed on
for the next one (Q43's `previous_target`).

Two things about *when* are settled elsewhere and enforced here:

* **A link's answers are locked when it is added** (Q23). This module asks its questions, one at
  a time, and refuses to resolve until every one has an answer on the frame.
* **A repetition is a fresh resolution** (Q2). A doubled effect is two separate resolutions and
  the second reads the board again, so the repeat is not this frame run twice -- it creates the
  next frame as it finishes, which is then asked its own questions.
"""

from __future__ import annotations

from typing import Any, Callable

from .. import effective, queries, selectors, state as st
from ..context import Context
from . import cardflow, condition_atoms, lasting, placement, questions

State = dict[str, Any]

#: One handler per atom. A keyword with no entry is one the engine does not run -- the seven
#: `reserved` keywords have a slot in the vocabulary and no handler until a card needs one, which
#: is exactly the arrangement Phase 1a asked for.
HANDLERS: dict[str, Callable[..., list[str]]] = {
    "GAIN_ROOT": cardflow.gain_root,
    "DRAW": cardflow.draw,
    "DRAIN": cardflow.drain,
    "DECAY": cardflow.decay,
    "SCOUT": cardflow.scout,
    "OBSERVE": cardflow.observe,
    "SUMMON": cardflow.summon,
    "DAMAGE": condition_atoms.damage,
    "HEAL": condition_atoms.heal,
    "EXHAUST": condition_atoms.exhaust,
    "UNTAP": condition_atoms.untap,
    "ABSORB": condition_atoms.absorb,
    "DIVE": condition_atoms.dive,
    "MOVE": placement.move,
    "TELEPORT": placement.teleport,
    "PUSH": placement.push,
    "SWAP": placement.swap,
    "WHIRL": placement.whirl,
    "MODIFY_STATS": lasting.modify_stats,
    "GRANT_KEYWORD": lasting.grant_keyword,
    "GRANT_EFFECT": lasting.grant_effect,
    "MODIFY_EFFECT": lasting.modify_effect,
    "EXTRA_ATTACKS": lasting.extra_attacks,
    "EXTEND_RANGE": lasting.extend_range,
    "PREVENT_SUMMON": lasting.prevent_summon,
    "TRIGGER_EFFECT": lasting.trigger_effect,
}


def context_for(state: State, frame: dict[str, Any]) -> Context:
    return Context(
        state=state,
        source=frame["source"],
        resolver=frame.get("resolver", st.controlled_by(state, frame["source"])),
        event=frame.get("event"),
        frame=frame,
    )


def effect_record(state: State, iid: str, index: int) -> dict[str, Any] | None:
    """The effect a frame points at. `effective.all_effects` owns the numbering -- printed rows,
    then the canonical shapes of bare keywords, then granted effects -- because an index on a
    chain frame has to mean the same thing to everything that reads it."""
    for candidate, effect in effective.all_effects(state, iid):
        if candidate == index:
            return effect
    return None


def next_question(state: State, frame: dict[str, Any]) -> dict[str, Any] | None:
    """The next thing this link has to be told, or `None` when it is ready to resolve."""
    effect = effect_record(state, frame["source"], frame["effect_index"])
    if effect is None:
        return None
    question, _grouped = questions.walk(state, effect["atoms"], context_for(state, frame))
    return question


def resolve(state: State, frame: dict[str, Any]) -> None:
    """Run the link. Every question must already be answered; the chain guarantees that."""
    context = context_for(state, frame)
    effect = effect_record(state, frame["source"], frame["effect_index"])
    if effect is None:
        return

    _question, grouped = questions.walk(state, effect["atoms"], context)
    previous: list[str] = []
    for atom, answers in zip(effect["atoms"], grouped):
        frame["previous_target"] = previous
        if not queries.condition_holds(atom.get("condition"), context):
            continue
        handler = HANDLERS.get(atom["effect"])
        if handler is None:
            continue
        targets = _targets(state, atom, answers, context)
        previous = handler(state, atom, targets, answers, context) or []

    _queue_repetition(state, frame)


def _targets(state: State, atom: dict[str, Any], answers: list[dict[str, Any]],
             context: Context) -> list[str]:
    """The atom's targets. A choice mode reads the answer the link locked; everything else is
    read off the board now. A locked target that has gone is dropped rather than raising -- Q23
    says a stale target is skipped and nothing is refunded, which is what a 1-Root Vortex Bloom
    is buying."""
    selector = atom["target"]
    if not selectors.is_choice(selector):
        return selectors.resolve(selector, context)
    chosen: list[str] = []
    for answer in answers:
        if "targets" in answer:
            chosen = answer["targets"]
            break
    return selectors.resolve(selector, context, chosen)


def _queue_repetition(state: State, frame: dict[str, Any]) -> None:
    """Q2 again. The next repetition is a new frame with no answers and no bindings, so it asks
    its own questions against the board this one left behind -- which is the whole content of
    *the second resolution sees what the first did*."""
    remaining = frame.get("repeats_left", 0)
    if remaining <= 0:
        return
    successor = {
        "kind": "EFFECT",
        "source": frame["source"],
        "effect_index": frame["effect_index"],
        "resolver": frame.get("resolver", st.controlled_by(state, frame["source"])),
        "repeats_left": remaining - 1,
    }
    if frame.get("event") is not None:
        successor["event"] = frame["event"]
    state["pending"]["chain"].append(successor)
