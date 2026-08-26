"""`apply(state, action) -> state`.

Pure over plain data (hard rule 4): the state that comes in is never touched, and the state that
goes out is a new document. Internally the copy is mutated, which is the readable way to write a
rules engine -- the purity that matters is at this boundary, because that is where replay,
testing and any future port depend on it.

Every action lands in `advance()` afterwards, which drives the chain, the trigger pool and the
state-based checks until a player has a decision to make again. So `apply` never leaves a state
part-way through a resolution: the caller always gets a board somebody can act on.
"""

from __future__ import annotations

import copy
from typing import Any

from . import (activation, chain, combat, legal, market, movement, state as st, turn,
               zones)

State = dict[str, Any]
Action = dict[str, Any]


class IllegalAction(ValueError):
    """The action is not in `legal_actions(state)`. Always a caller error -- the engine never
    reaches this from its own decisions."""


def apply(state: State, action: Action, *, check: bool = True) -> State:
    """Take one action and return the state that follows it."""
    if check and not _is_legal(state, action):
        raise IllegalAction(f"not legal in this state: {action.get('action')}")

    working = copy.deepcopy(state)
    player = action["player"]
    body = action["action"]
    if body["type"] != "CHOOSE":
        # Taking any other action answers the open question by doing something instead. A player
        # offered a response window who eats a Quick Fruit has answered it, and leaving the
        # decision standing would stop `advance` on a question nobody still owes an answer to.
        # CHOOSE is the exception because it reads the decision to know which frame it belongs to.
        working["pending"]["decision"] = None
    if body["type"] in _STEP_ACTIONS:
        # Taking a Step is what ends the Preparation Phase -- there is no action that ends it,
        # because there is nothing in it to end (see `turn.py`). Only the three Step actions and
        # the one that ends a Step do this: activating an exhaust effect and buying are legal on
        # both sides of the line and so say nothing about which side we are on.
        turn.enter_action_phase(working)
    _HANDLERS[body["type"]](working, player, body)
    return chain.advance(working)


def _is_legal(state: State, action: Action) -> bool:
    return any(candidate["action"] == action["action"]
               and candidate["player"] == action["player"]
               for candidate in legal.legal_actions(state))


#: The actions that put a player into the Action Phase. `phase` is display only -- no rule reads
#: it -- but the client's phase bar prints it, and a bar that still said PREPARATION while a
#: creature was walking would be telling the player something the engine does not believe.
_STEP_ACTIONS = frozenset({"MOVE", "SUMMON", "STRIKE", "END_STEP"})


# --- the eleven action types ------------------------------------------------------------------


def _move(state: State, player: int, body: Action) -> None:
    movement.declare_move(state, body["iid"], body["path"], player)


def _summon(state: State, player: int, body: Action) -> None:
    movement.declare_summon(state, body["iid"], body["tile"], player)


def _strike(state: State, player: int, body: Action) -> None:
    combat.declare(state, body["attacker"], body["target"], player)


def _eat_fruit(state: State, player: int, body: Action) -> None:
    """The Consumer is **always** named, including for Provisions, whose text never refers to one
    (Q11). Attaching happens now rather than at resolution, so `{select: consumer}` answers and so
    the Fruit goes with the Consumer if the Consumer dies first (Q35)."""
    fruit, consumer = body["fruit"], body["consumer"]
    inst = st.instance(state, fruit)
    tile = st.instance(state, consumer)["tile"]
    zones.to_zone(state, fruit, "field")
    inst["zone"] = "field"
    inst["attached_to"] = consumer
    inst["tile"] = dict(tile)
    inst["facing"] = st.instance(state, consumer)["facing"]
    inst["exhausted"] = False
    inst["damage"] = 0
    inst["moved_this_turn"] = False
    inst["attacks_used"] = 0
    inst.setdefault("effect_uses", {})
    inst.setdefault("modifiers", [])

    index = activation.fruit_effect_index(state, fruit)
    if index is not None:
        activation.activate(state, fruit, index, player)


def _activate(state: State, player: int, body: Action) -> None:
    activation.activate(state, body["iid"], body["effect_index"], player,
                        body.get("cost_choices"))


def _buy(state: State, player: int, body: Action) -> None:
    market.buy(state, player, body["row"], body["slot"])


def _refresh(state: State, player: int, body: Action) -> None:
    market.refresh(state, player, body["slot"])


def _end_step(state: State, player: int, body: Action) -> None:
    st.steps_used(state, player)[body["step"]] = True


def _end_turn(state: State, player: int, body: Action) -> None:
    turn.end_turn(state)


def _pass(state: State, player: int, body: Action) -> None:
    chain.pass_priority(state)


def _choose(state: State, player: int, body: Action) -> None:
    decision = state["pending"]["decision"]
    if decision is None:
        return
    if decision["kind"] == "ORDER_TRIGGERS":
        chain.order_triggers(state, player, body.get("order", []))
        return
    payload = {key: body[key] for key in ("targets", "tile", "number", "consumer")
               if key in body}
    chain.answer(state, payload)


_HANDLERS = {
    "MOVE": _move,
    "SUMMON": _summon,
    "STRIKE": _strike,
    "EAT_FRUIT": _eat_fruit,
    "ACTIVATE": _activate,
    "BUY": _buy,
    "REFRESH": _refresh,
    "END_STEP": _end_step,
    "END_TURN": _end_turn,
    "PASS": _pass,
    "CHOOSE": _choose,
}