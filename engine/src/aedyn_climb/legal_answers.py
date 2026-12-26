"""Enumerating the legal answers to an open decision.

Split out of `legal` because the two halves ask different questions. That one asks *what may this
player do on their turn*; this one asks *what may this player say in reply to the question the
engine has already put to them*, which is a different shape of answer -- a CHOOSE payload rather
than a move.

The engine could get away with returning the question and letting a client work out the answers,
and deliberately does not: hard rule 1 says a client that could compute the options is one step
from computing the rules. So the legal answers are enumerated here, in full.
"""

from __future__ import annotations

from itertools import combinations, permutations
from typing import Any

from . import chain, queries, selectors, state as st
from .context import Context
from .effects import questions as question_lib

State = dict[str, Any]
Action = dict[str, Any]


def answers(state: State, decision: dict[str, Any], player: int) -> list[Action]:
    """Every legal answer to the question currently on the table."""
    from . import legal  # deferred: `legal` calls into here, and only a window needs it back

    kind = decision["kind"]
    if kind == "RESPOND":
        return [{"type": "PASS"}] + legal.quick_responses(state, player)
    if kind == "ORDER_TRIGGERS":
        return _orderings(state, player)
    frame = state["pending"]["chain"][decision["frame"]]
    question = _open_question(state, frame)
    if question is None:
        return [{"type": "CHOOSE"}]
    if kind == "CHOOSE_NUMBER":
        low = decision.get("min", 0)
        high = decision.get("max", low + _number_ceiling(state, player))
        return [{"type": "CHOOSE", "number": n} for n in range(low, high + 1)]
    if kind == "CHOOSE_TILE":
        context = _frame_context(state, frame)
        tiles = question_lib.legal_tiles(state, question["atom"], context)
        if not tiles:
            return [{"type": "CHOOSE"}]
        return [{"type": "CHOOSE", "tile": tile} for tile in tiles]
    return _target_answers(state, frame, question)


def _number_ceiling(state: State, player: int) -> int:
    """An unbounded `choose` still has a practical ceiling: Apex Ibex prints no maximum, and what
    can actually be drawn is a legality question rather than a card one. The bag is the bound."""
    side = state["players"][player]
    return len(side["deck"]) + len(side["drained"])


def _target_answers(state: State, frame: dict[str, Any],
                    question: dict[str, Any]) -> list[Action]:
    """Every legal set of targets for the open question, as CHOOSE actions.

    Enumerated as *single* picks plus, where the question wants more than one, the exact
    combinations -- the sets in the First Set are small enough that this stays a short list, and
    a client would rather be handed the legal answers than compute them.
    """
    context = _frame_context(state, frame)
    atom = question["atom"]
    pool = _question_pool(state, atom, context)
    low, high = question.get("min", 1), question.get("max", 1)
    answers: list[Action] = []
    for size in range(low, min(high, len(pool)) + 1):
        for pick in combinations(pool, size):
            answers.append({"type": "CHOOSE", "targets": list(pick)})
    if not answers:
        answers.append({"type": "CHOOSE", "targets": []})
    return answers


def _question_pool(state: State, atom: dict[str, Any], context: Context) -> list[str]:
    """Which instances the open question is asking about. Scout is the one atom whose pool is not
    its target selector -- it asks about the cards on top of the Aedyn, then about the player's
    own Observation."""
    if atom["effect"] == "SCOUT":
        answered = len((context.frame or {}).get("choices", []))
        count = queries.number(atom["params"]["count"], context)
        revealed = state["aedyn"][:count]
        row = [slot for slot in st.pile(state, context.resolver, "observation") if slot]
        return revealed if answered == 0 else row
    if atom["effect"] == "OBSERVE":
        return [slot for slot in st.pile(state, context.resolver, "observation") if slot]
    return selectors.candidates(atom["target"], context)


def _frame_context(state: State, frame: dict[str, Any]) -> Context:
    from . import effects

    return effects.context_for(state, frame)


def _open_question(state: State, frame: dict[str, Any]) -> dict[str, Any] | None:
    from . import effects

    return effects.next_question(state, frame)


def _orderings(state: State, player: int) -> list[Action]:
    """Q23 ruling 8: each player orders their own simultaneous triggers, answered by one CHOOSE
    carrying the whole permutation rather than one pick at a time -- so a player with three costs
    the chain one decision instead of three.

    Beyond `chain.ORDER_AT_ONCE` it IS one pick at a time, because the permutations explode."""
    mine = [i for i, frame in enumerate(state["pending"]["triggers"])
            if frame["resolver"] == player]
    if len(mine) > chain.ORDER_AT_ONCE:
        return [{"type": "CHOOSE", "order": [i]} for i in mine]
    return [{"type": "CHOOSE", "order": list(order)} for order in permutations(mine)]


