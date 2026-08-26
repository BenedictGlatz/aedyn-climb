"""`legal_actions(state)` -- every action the player to move may take, right now.

Hard rule 1: the client renders state and emits action ids, and every legality question is
answered here. Nothing in this module changes anything.

The roadmap calls the return a *mask*; it is a **list of action envelopes**, and the mask is
Phase 6 indexing that list. The action schema says the same thing in its own words -- the space
is flat so Phase 6 can index it without reshaping it, though the index itself is deliberately
not part of the protocol.
"""

from __future__ import annotations

from typing import Any

from . import (activation, cards, combat, effective, legal_answers, market, movement,
               queries, state as st, summoning)
from .context import Context

State = dict[str, Any]
Action = dict[str, Any]

PROTOCOL_VERSION = "2.2"


def legal_actions(state: State) -> list[Action]:
    player = st.player_to_act(state)
    if player is None:
        return []
    decision = state["pending"]["decision"]
    if decision is not None:
        answers = legal_answers.answers(state, decision, player)
        return [_envelope(player, action) for action in answers]
    return [_envelope(player, action) for action in _turn_actions(state, player)]


def _envelope(player: int, action: Action) -> Action:
    return {"protocol_version": PROTOCOL_VERSION, "player": player, "action": action}


# --- responding to a chain -------------------------------------------------------------------


def quick_responses(state: State, player: int) -> list[Action]:
    """What a player could legally add to an open chain: Quick effects, and nothing else.

    This is also what decides whether a window opens at all (Q23 ruling 9) -- where a player has
    nothing they could add, the engine does not ask. Invisible at a table, and it is what keeps
    the Phase 6 action space from acquiring a decision point after every single move.
    """
    found: list[Action] = []
    for iid in list(st.pile(state, player, "hand")):
        if not _is_quick_fruit(state, iid):
            continue
        found += _eat_actions(state, iid, player)
    for iid, inst in st.field(state):
        if inst["controller"] != player:
            continue
        for index, _effect in effective.all_effects(state, iid):
            if activation.activatable(state, iid, index, player, during_chain=True):
                found += _activate_actions(state, iid, index, player)
    return found


def _is_quick_fruit(state: State, iid: str) -> bool:
    card = cards.card(st.card_id(state, iid))
    return card["type"] == "fruit" and any(effect["quick"] for effect in card["effects"])


# --- an ordinary turn --------------------------------------------------------------------------


def _turn_actions(state: State, player: int) -> list[Action]:
    actions: list[Action] = []
    chain_open = st.chain_is_open(state)

    for iid, inst in st.field(state):
        if inst["controller"] != player:
            continue
        for index, _effect in effective.all_effects(state, iid):
            if activation.activatable(state, iid, index, player, during_chain=chain_open):
                actions += _activate_actions(state, iid, index, player)

    for iid in list(st.pile(state, player, "hand")):
        if cards.is_type(st.card_id(state, iid), "fruit"):
            if not chain_open or _is_quick_fruit(state, iid):
                actions += _eat_actions(state, iid, player)

    if chain_open:
        # Buying is not a link and cannot be done while a chain is open (Q23 ruling 5), and the
        # three Steps belong to a turn rather than to a resolution.
        return actions

    actions += _buys(state, player)
    actions += _step_actions(state, player)
    actions.append({"type": "END_TURN"})
    return actions


def _buys(state: State, player: int) -> list[Action]:
    actions: list[Action] = []
    for row in (0, 1):
        for slot in range(3):
            if market.can_buy(state, player, row, slot):
                actions.append({"type": "BUY", "row": row, "slot": slot})
    for slot in range(3):
        if market.can_refresh(state, player, slot):
            actions.append({"type": "REFRESH", "slot": slot})
    return actions


def open_step(state: State, player: int) -> str | None:
    """Which of the three Steps is part-way through.

    The steps are taken in any order, each once, and a player may move two cards and then a
    third -- so a Step is not finished until they say so with `END_STEP`. Read off the board
    rather than stored: a card that has moved says the Movement Step is under way, which is the
    same fact from the other side.
    """
    used = st.steps_used(state, player)
    mine = [inst for _iid, inst in st.field(state) if inst["controller"] == player]
    if not used["movement"] and any(inst.get("moved_this_turn") for inst in mine):
        return "movement"
    if not used["summon"] and any(inst.get("summoned_this_turn") for inst in mine):
        return "summon"
    if not used["strike"] and any(inst.get("attacks_used", 0) for inst in mine):
        return "strike"
    return None


def _step_actions(state: State, player: int) -> list[Action]:
    used = st.steps_used(state, player)
    current = open_step(state, player)
    allowed = [current] if current else [s for s in ("movement", "summon", "strike")
                                         if not used[s]]
    actions: list[Action] = []
    for step in allowed:
        actions += _actions_for_step(state, player, step)
        actions.append({"type": "END_STEP", "step": step})
    return actions


def _actions_for_step(state: State, player: int, step: str) -> list[Action]:
    if step == "movement":
        return _moves(state, player)
    if step == "summon":
        return _summons(state, player)
    return _strikes(state, player)


def _moves(state: State, player: int) -> list[Action]:
    actions: list[Action] = []
    for iid, inst in st.field(state):
        if inst["controller"] != player:
            continue
        # `offered_paths`, not `legal_paths`: one entry per distinguishable move rather than one
        # per route. See the docstring there -- the difference is a redundant action space.
        for path in movement.offered_paths(state, iid):
            actions.append({"type": "MOVE", "iid": iid, "path": path})
    return actions


def _summons(state: State, player: int) -> list[Action]:
    if effective.summon_prevented(state, st.harvester(state, player)):
        return []
    tiles = summoning.summon_tiles(state, player)
    actions: list[Action] = []
    for iid in list(st.pile(state, player, "hand")):
        if not cards.is_type(st.card_id(state, iid), "creature"):
            continue
        for tile in tiles:
            actions.append({"type": "SUMMON", "iid": iid, "tile": tile})
    return actions


def _strikes(state: State, player: int) -> list[Action]:
    actions: list[Action] = []
    for iid, inst in st.field(state):
        if inst["controller"] != player or not combat.can_strike(state, iid):
            continue
        for target in combat.legal_targets(state, iid):
            actions.append({"type": "STRIKE", "attacker": iid, "target": target})
    return actions


def _eat_actions(state: State, iid: str, player: int) -> list[Action]:
    """**Every Fruit needs a Consumer**, including Provisions, whose text never mentions one
    (Q11). A Fruit may restrict who eats it -- Abyssal Tempora's `can only be eaten by blue
    cards` is an eligibility rule the legality code reads, not an effect (Q41) -- and the Consumer
    may still be the opponent's card, because a restriction names a kind and never a side."""
    card = cards.card(st.card_id(state, iid))
    index = activation.fruit_effect_index(state, iid)
    if index is None:
        return []
    context = Context(state=state, source=iid, resolver=player, frame={})
    eligible = card.get("eaten_by")
    actions = []
    for consumer, _inst in st.field(state):
        if st.instance(state, consumer).get("attached_to") is not None:
            continue
        if not queries.where_matches(consumer, eligible, context):
            continue
        actions.append({"type": "EAT_FRUIT", "fruit": iid, "consumer": consumer})
    return actions


def _activate_actions(state: State, iid: str, index: int, player: int) -> list[Action]:
    effect = activation.effect_of(state, iid, index)
    context = Context(state=state, source=iid, resolver=player, frame={})
    actions = []
    for choices in activation.cost_options(state, effect, context):
        action: dict[str, Any] = {"type": "ACTIVATE", "iid": iid, "effect_index": index}
        if choices:
            action["cost_choices"] = choices
        actions.append(action)
    return actions
