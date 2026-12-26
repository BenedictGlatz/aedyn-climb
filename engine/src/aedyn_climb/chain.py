"""The chain: links, windows, priority, and the loop that drives everything.

Q23 settled the model and `rules_in_depth.md` states it. The implementation is four rules:

1. **A link is added, then everyone gets a say.** Adding one opens a window: the active player
   is asked first, then the other. Adding another opens a new window on top. When a window
   completes with neither adding, the chain resolves **from the back**.
2. **Only Quick effects may join a chain.** A normal effect starts one and never joins one.
3. **A window with no legal response is not a window.** Where a player has nothing they could
   legally add, the engine does not ask -- invisible at a table, and what keeps the Phase 6
   action space from acquiring a decision point after every single move.
4. **Triggers wait for the chain to empty**, then go on together as a new chain with its own
   windows. Then the state-based checks run, and the cycle repeats until nothing changes.

`pending.priority` carries all of rule 1: null means no window is owed, so **null with a
non-empty chain means the chain is resolving**. Only a player's own action ever sets it, which is
why a repetition or a `TRIGGER_EFFECT` frame added mid-resolution does not re-open a window.
"""

from __future__ import annotations

from typing import Any

from . import effects, state as st
from .effects import triggering

State = dict[str, Any]

#: How many times the resolve/trigger/check cycle may go round before the engine calls it a loop.
#: Q23's cycle terminates in every real game; a bound turns a rules hole into a raised exception
#: during Phase 4's ten thousand games rather than a hang nobody can attach a state to.
_MAX_CYCLES = 500

#: Up to this many simultaneous triggers are ordered in one answer. Beyond it the player names
#: them one at a time until this many are left. The same orders are reachable either way; what
#: changes is the size of the list -- nine triggers, which a training game reached, have 362,880
#: orders, and the engine enumerates every legal answer. Matches `order_max` in
#: `action_index.json`, and a test holds the two together.
ORDER_AT_ONCE = 4


class ChainLoop(RuntimeError):
    """The resolve/trigger/check cycle did not settle. Always a rules hole, never a bad action."""


def push_effect(state: State, source: str, effect_index: int, *, resolver: int,
                opens_window: bool = True, event: dict[str, Any] | None = None,
                repeats_left: int = 0) -> None:
    """Add an effect link. `opens_window` is false for anything the engine adds during a
    resolution -- nobody added it, so nobody responds to it."""
    frame: dict[str, Any] = {"kind": "EFFECT", "source": source, "effect_index": effect_index,
                             "resolver": resolver}
    if event:
        frame["event"] = dict(event)
    if repeats_left:
        frame["repeats_left"] = repeats_left
    state["pending"]["chain"].append(frame)
    if opens_window:
        open_window(state)


def push_action(state: State, kind: str, source: str, *, resolver: int,
                **fields: Any) -> None:
    """Add a MOVE, SUMMON or STRIKE link. All three start a chain (rules_overview.md), and all
    three lock what they named when they were declared."""
    frame: dict[str, Any] = {"kind": kind, "source": source, "resolver": resolver}
    frame.update(fields)
    state["pending"]["chain"].append(frame)
    open_window(state)


def open_window(state: State) -> None:
    """Offer the new link to the active player first, then the other -- skipping anyone with
    nothing they could legally add (rule 3)."""
    state["pending"]["priority"] = _first_responder(state, state["active_player"])


def _first_responder(state: State, start: int) -> int | None:
    for player in (start, st.opponent(start)):
        if can_respond(state, player):
            return player
    return None


def can_respond(state: State, player: int) -> bool:
    from . import legal

    return bool(legal.quick_responses(state, player))


def pass_priority(state: State) -> None:
    """Declining the current window. Passing declines the current board, not the rest of the
    chain: a new link means a new window, including for a player who just passed."""
    pending = state["pending"]
    pending["decision"] = None
    holder = pending["priority"]
    if holder is None:
        return
    if holder == state["active_player"]:
        other = st.opponent(holder)
        pending["priority"] = other if can_respond(state, other) else None
    else:
        pending["priority"] = None


# --- the loop -------------------------------------------------------------------------------


def advance(state: State) -> State:
    """Drive the engine to the next point where a player must decide, and leave it there.

    Every path out of this function is one of: a decision waiting, a normal turn to act, or a
    finished game. Nothing else in the engine is allowed to leave the state part-way through a
    resolution.
    """
    for _ in range(_MAX_CYCLES):
        if state["winner"] is not None:
            state["pending"]["decision"] = None
            state["pending"]["priority"] = None
            return state
        if state["pending"]["decision"] is not None:
            return state
        if state["pending"]["chain"]:
            if _step_chain(state):
                return state
            continue
        if state["pending"]["triggers"]:
            _promote_triggers(state)
            continue
        from . import checks

        if checks.run(state):
            continue
        return state
    raise ChainLoop("the chain, trigger and state-based-check cycle did not settle")


def _step_chain(state: State) -> bool:
    """One step of chain handling. Returns True when a decision is now waiting."""
    pending = state["pending"]
    top = pending["chain"][-1]

    if top["kind"] == "EFFECT":
        question = effects.next_question(state, top)
        if question is not None:
            _ask(state, question, len(pending["chain"]) - 1)
            return True

    if pending["priority"] is not None:
        pending["decision"] = {"player": pending["priority"], "kind": "RESPOND"}
        return True

    pending["chain"].pop()
    _resolve(state, top)
    return False


def _ask(state: State, question: dict[str, Any], frame_index: int) -> None:
    decision: dict[str, Any] = {"player": question["player"], "kind": question["kind"],
                                "frame": frame_index}
    for bound in ("min", "max"):
        if bound in question:
            decision[bound] = question[bound]
    state["pending"]["decision"] = decision


def _resolve(state: State, frame: dict[str, Any]) -> None:
    from . import combat, movement, turn

    if frame["kind"] == "EFFECT":
        effects.resolve(state, frame)
        # A Fruit is spent the moment its own link has resolved (Q19). The last repetition is
        # the one that spends it: a doubled effect is two separate resolutions and the second
        # reads the board again (Q2), so draining after the first would take the card out from
        # under a link that has not run yet.
        if frame.get("repeats_left", 0) <= 0:
            turn.spend_fruit(state, frame["source"])
    elif frame["kind"] == "STRIKE":
        combat.resolve_strike(state, frame)
    elif frame["kind"] == "MOVE":
        movement.resolve_move(state, frame)
    elif frame["kind"] == "SUMMON":
        movement.resolve_summon(state, frame)


def _promote_triggers(state: State) -> None:
    """Q23 ruling 8: the active player's triggers go on the chain first, then the other player's,
    and **each player orders their own**. Two Lie in Wait creatures both seeing the same enemy
    step into range is an ordinary board state, and which fires first can decide whether the
    second still has a target.

    Draining the pool one side at a time is what keeps the ordering decision honest: a player
    with two or more is asked, their answer moves exactly their frames onto the chain, and the
    other side is then handled the same way. Only when the pool is empty does the new chain get
    its window.
    """
    pending = state["pending"]
    for player in (state["active_player"], st.opponent(state["active_player"])):
        mine = [i for i, frame in enumerate(pending["triggers"])
                if frame["resolver"] == player]
        if not mine:
            continue
        if len(mine) > 1:
            pending["decision"] = {"player": player, "kind": "ORDER_TRIGGERS"}
            return
        # No return here: the other side's triggers join the SAME chain. Leaving now would hand a
        # half-built chain back to `advance`, which would resolve it without a window.
        _promote(state, mine)
    open_window(state)


def _promote(state: State, order: list[int]) -> None:
    """Move the named pooled triggers onto the chain, in the order given."""
    pending = state["pending"]
    moving = [pending["triggers"][i] for i in order]
    pending["triggers"] = [frame for i, frame in enumerate(pending["triggers"])
                           if i not in set(order)]
    pending["chain"] += moving


def order_triggers(state: State, player: int, order: list[int]) -> None:
    """Answer an ORDER_TRIGGERS decision. Indices rather than instance ids, because one card can
    hold two rows that fire at once and an id could not tell them apart.

    With more than `ORDER_AT_ONCE` waiting, the answer names only the next one to go on.
    """
    mine = [i for i, frame in enumerate(state["pending"]["triggers"])
            if frame["resolver"] == player]
    chosen = [i for i in order if i in mine]
    if len(mine) > ORDER_AT_ONCE:
        chosen = (chosen or mine)[:1]
    else:
        chosen += [i for i in mine if i not in chosen]
    state["pending"]["decision"] = None
    _promote(state, chosen)
    # Whatever is still pooled goes on before anything resolves: the rest of this player's, then
    # the other side's. Opens the window once the pool is empty.
    _promote_triggers(state)


def answer(state: State, payload: dict[str, Any]) -> None:
    """Record an answer to the open CHOOSE_* decision on the frame that asked it."""
    decision = state["pending"]["decision"]
    frame = state["pending"]["chain"][decision["frame"]]
    frame.setdefault("choices", []).append(payload)
    state["pending"]["decision"] = None


def snapshot_ranges(state: State) -> "triggering.RangeSnapshot":
    return triggering.range_snapshot(state)


def note_movement(state: State, before: "triggering.RangeSnapshot") -> None:
    triggering.enemies_entering_range(state, before)
