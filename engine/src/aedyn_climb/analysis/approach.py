"""Could this card walk somewhere that puts the enemy Harvester in its range?

The question `analysis/reach.py` counts the answers to, kept in its own module because it is a
different kind of thing: this asks the ENGINE, and the probe next door only tallies. Splitting them
also keeps both under the 300-line limit, but the seam is real either way -- a bot wanting to know
whether a move is worth taking wants this half and none of the counting.

**Nothing here is a rule.** It asks `combat.legal_targets`, which is what applies Taunt (Q38) and
the nearest-card rule, and it opens Steps through `game.apply` rather than reimplementing what a
Step allows. Where it has an opinion of its own it is a *filter* deciding what is worth simulating,
never the answer.

**Two costs, deliberately far apart.** `conceivably_reachable` is a subtraction and a pattern read,
meant to be called on everything. `verified_move` opens a Step and plays moves, and is meant to be
called only on what survives the cheap half.
"""

from __future__ import annotations

from typing import Any

from .. import board, combat, effective, game, movement, state as st

State = dict[str, Any]
Action = dict[str, Any]

#: How many response windows to pass through before abandoning a probe line. Same value and same
#: reasoning as `lethal.PASS_CAP`.
PASS_CAP = 32

#: How many geometrically-promising destinations to confirm with the engine before giving up.
#: Bounds the tail the way `rl/search.plan_turn`'s budget does: a flier with Movement 3 offers
#: dozens of destinations, and a probe must never be able to dominate the run it is measuring.
MOVE_PROBE_CAP = 12


def enemy_harvester(state: State, player: int) -> str | None:
    """The Harvester this player is trying to kill, or `None` if it is somehow off the field.

    Asked of the player's own record rather than assembled from the seat number, the same way
    `lethal.py` insists on it.
    """
    iid = st.harvester(state, 1 - player)
    return iid if st.on_field(state, iid) else None


def already_in_range(state: State, player: int, target: str) -> list[str]:
    """This player's cards that could strike `target` right now, without moving at all.

    **`combat.legal_targets`, not raw geometry.** It is the call that applies Taunt and the
    nearest-card rule, so a Harvester standing behind a Taunt creature was never a legal target,
    and counting it would make the metric next door measure something other than what it claims.
    """
    return [iid for iid, inst in st.field(state)
            if inst["controller"] == player and combat.can_strike(state, iid)
            and target in combat.legal_targets(state, iid)]


def conceivably_reachable(state: State, iid: str, tile: board.Tile) -> bool:
    """Could this card possibly bring `tile` into its range this turn -- **the cheap gate**.

    No `apply`, no `legal_actions`, one pattern read. Chebyshev distance must be within movement
    points plus the pattern's longest ray. That is a sound upper bound: every legal step covers at
    most one Chebyshev tile per movement point -- a rook's move, Move Diagonally, Fly and a Jump's
    landing all included -- and a ray of length `r` reaches at most `r` Chebyshev tiles from where
    it starts.

    It over-admits: it ignores blockers, board edges, and which direction the pattern actually
    points. That is the correct direction for a gate to be wrong in. It can waste an `apply`; it
    cannot miss a case.
    """
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field":
        return False
    reach = max(effective.attack_pattern(state, iid).values(), default=0)
    if reach == 0:
        return False
    budget = effective.stats(state, iid)["movement"] + reach
    here = inst["tile"]
    return max(abs(here["x"] - tile["x"]), abs(here["y"] - tile["y"])) <= budget


def candidates(state: State, player: int, target: str) -> list[str]:
    """Cards worth spending an `apply` on: they can still move, can still strike, and the cheap
    bound does not rule the target out. Three predicates in increasing order of cost, so the
    expensive one runs least often."""
    tile = st.instance(state, target)["tile"]
    return [iid for iid, inst in st.field(state)
            if inst["controller"] == player and movement.can_move(state, iid)
            and combat.can_strike(state, iid) and conceivably_reachable(state, iid, tile)]


def settled(state: State) -> State | None:
    """Pass every window that is open, until somebody has a real decision again.

    **This is why a move cannot simply be applied and read.** `movement.declare_move` only pushes a
    frame onto the chain: the card has not moved until `chain.advance` has run it, and a Lie in
    Wait can exhaust the mover on the way. So the line is played out exactly as `lethal.would_win`
    plays one, on the same assumption -- that the opponent passes -- and a window that cannot
    honestly be passed makes the line unusable rather than guessed at.
    """
    for _ in range(PASS_CAP):
        if state["winner"] is not None:
            return None
        passes = [entry for entry in game.legal_actions(state)
                  if entry["action"]["type"] == "PASS"]
        if not passes:
            return state
        state = game.apply(state, passes[0], check=False)
    return None


def verified_move(state: State, player: int, target: str,
                  able: list[str]) -> tuple[dict[str, Any] | None, int]:
    """Open the Movement Step on a copy and ask the engine whether one move creates the strike.

    Returns the move that does it -- card, from, to -- and how many `apply` calls it took, so a
    caller can report its own cost rather than have it estimated for it.

    `None` when the Step is unavailable, which includes the case that matters: **a Movement Step
    already entered cannot be re-opened on a copy**, the same caveat `exposure._escape_exists`
    carries, so a caller must treat what this finds as a floor rather than a total.

    The geometric filter decides what is worth an `apply`; **the engine decides the answer.** That
    split is the discipline `lethal.py` keeps by playing the line rather than computing the damage
    itself, and it is why a loose filter costs time and not accuracy.
    """
    opening = next((entry for entry in game.legal_actions(state)
                    if entry["action"].get("type") == "BEGIN_STEP"
                    and entry["action"].get("step") == "movement"), None)
    if opening is None:
        return None, 0
    after_step = game.apply(state, opening, check=False)
    spent = 1

    tile = st.instance(state, target)["tile"]
    tried = 0
    for entry in game.legal_actions(after_step):
        action = entry["action"]
        if action.get("type") != "MOVE" or action.get("iid") not in able:
            continue
        destination = action["path"][-1]
        covered = effective.covered_tiles_from(state, action["iid"], destination)
        if not any(board.same_tile(seen, tile) for seen in covered):
            continue
        if tried >= MOVE_PROBE_CAP:
            break
        tried += 1
        moved = settled(game.apply(after_step, entry, check=False))
        spent += 1
        if moved is None:
            continue
        iid = action["iid"]
        if combat.can_strike(moved, iid) and target in combat.legal_targets(moved, iid):
            return {"card": st.card_id(state, iid),
                    "from": st.instance(state, iid)["tile"], "to": destination}, spent
    return None, spent
