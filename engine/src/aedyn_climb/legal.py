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

PROTOCOL_VERSION = "2.10"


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


def blocked_actions(state: State) -> list[Action]:
    """Actions the player could otherwise take that a rule is withholding, and which rule.

    **The counterpart of `legal_actions`, and it exists for the player rather than for the
    engine.** Nothing consumes it: `apply` refuses every entry here, and Phase 6 masks
    `legal_actions` alone. It is on the wire because a board that quietly stops offering a move
    looks exactly like a bug -- a Taunt card removes every other target an attacker had, and
    until this existed nothing could say so. The first person to hit it reported it as one.

    It is deliberately NOT "every illegal action". That list is enormous and says nothing. This
    one is the narrow case where geometry offered something and a rule took it back, which is the
    only kind a player is surprised by. Taunt is the one rule with that shape today; a future one
    belongs in this list rather than in a field of its own, which is why each entry carries its
    own reason.
    """
    player = st.player_to_act(state)
    if player is None or state["pending"]["decision"] is not None:
        return []
    if st.chain_is_open(state):
        return []
    found: list[Action] = []
    for iid, inst in st.field(state):
        if inst["controller"] != player or not combat.can_strike(state, iid):
            continue
        for target, reason in combat.withheld_targets(state, iid):
            action = {"type": "STRIKE", "attacker": iid, "target": target}
            found.append(_envelope(player, action) | {"reason": reason})
    return found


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
    """Which of the three Steps is under way. `state.open_step` says so outright.

    It used to be read off the board -- a card that had moved said the Movement Step was under
    way -- and that had two problems the explicit field does not. A player had no way to say *I
    am moving now* before moving, so the client could only ever explain the narrowing after the
    fact; and an effect that pushed a card during Preparation looked exactly like a Movement Step
    somebody had begun.
    """
    return st.open_step(state, player)


def _step_actions(state: State, player: int) -> list[Action]:
    """The open Step's actions, plus the door into every Step not yet taken.

    A Step is **entered**, not merely ended: nothing on the board is legal for a Step until the
    player has said they are in it, which is what stops a turn where a mis-drag moves a creature
    the player was only pointing at. Beginning a Step leaves whichever one was open, and a Step
    is spent the moment it is entered -- so the three are still any order, each once.
    """
    used = st.steps_used(state, player)
    current = open_step(state, player)
    actions: list[Action] = []
    if current is not None:
        actions += _actions_for_step(state, player, current)
    for step in ("movement", "summon", "strike"):
        if not used[step]:
            actions.append({"type": "BEGIN_STEP", "step": step})
    return actions


def actions_in_step(state: State, player: int, step: str) -> list[Action]:
    """What this Step would offer if it were entered. Not part of `legal_actions` -- it answers a
    question about a Step that is NOT open, which is what a bot needs to decide whether entering
    one is worth an action, and what a client would need if it ever previewed one."""
    return _actions_for_step(state, player, step)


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
    # Q71: `PREVENT_SUMMON` is player-level and asked here ONCE, against the Harvester. Dan's card
    # says "can't summon until end of turn", not "this card cannot summon", so it closes the whole
    # Step rather than removing one card's arrows -- `summoning.summon_tiles` deliberately does
    # not ask it a second time.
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
