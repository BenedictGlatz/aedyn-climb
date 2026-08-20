"""The Movement Step, and the Summon Step's placement.

Cards move **horizontally and vertically only, like a rook**. Each tile costs one movement point
and a card cannot move through an occupied tile. Two keywords change that:

* **Move Diagonally** adds diagonal steps at **1** point each -- not two -- and a diagonal may be
  taken *even when both tiles beside it are occupied*, because it is a step of its own rather
  than a shortcut through a corner.
* **Fly** lets a card move over other cards. It is explicitly **not** Moved by Effect: the move
  is still the card's own Movement Step, and the test is who decided rather than what was
  crossed (Q21).

Movement is calculated all at once, not tile by tile, so one card takes one MOVE in a turn. The
action carries the **path** and not the destination: two routes to the same tile can cost
different amounts and one of them can be illegal, so a destination alone would leave the engine
choosing a route on the player's behalf.
"""

from __future__ import annotations

from typing import Any

from . import board, chain, effective, markers, state as st

State = dict[str, Any]

#: Cardinal steps -- the rook move every card has.
_ORTHOGONAL = ("N", "E", "S", "W")
_DIAGONAL = ("NE", "SE", "SW", "NW")


def can_move(state: State, iid: str) -> bool:
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field" or inst.get("exhausted"):
        return False
    if inst.get("moved_this_turn"):
        return False
    if effective.has_keyword(state, iid, "IMMOVABLE"):
        return False
    return effective.stats(state, iid)["movement"] > 0 or _jump_landings(state, iid)


def legal_paths(state: State, iid: str) -> list[list[board.Tile]]:
    """Every route this card may take, as the list of tiles it ends up walking through.

    Routes are enumerated rather than destinations, and a tile is never revisited -- a path that
    doubles back costs more for no gain, and dropping it keeps the branching small enough that
    Phase 6 indexes a bounded space.
    """
    inst = st.find(state, iid)
    if not can_move(state, iid) or inst is None:
        return []

    points = effective.stats(state, iid)["movement"]
    flies = effective.has_keyword(state, iid, "FLY")
    diagonally = effective.has_keyword(state, iid, "MOVE_DIAGONALLY")
    directions = _ORTHOGONAL + (_DIAGONAL if diagonally else ())

    found: list[list[board.Tile]] = []
    self_tile = inst["tile"]

    def walk(at: board.Tile, path: list[board.Tile], left: int) -> None:
        if left == 0:
            return
        for direction in directions:
            # Facing is irrelevant: movement is world-oriented, only patterns are card-local.
            nxt = board.step(at, direction, "N")
            if not board.in_bounds(nxt) or board.same_tile(nxt, self_tile):
                continue
            if any(board.same_tile(nxt, seen) for seen in path):
                continue
            occupied = st.occupant(state, nxt) is not None
            if occupied and not flies:
                continue
            step = path + [nxt]
            if not occupied:
                found.append(step)
            walk(nxt, step, left - 1)

    walk(self_tile, [], points)
    found += [[tile] for tile in _jump_landings(state, iid)]
    return _deduplicate(found)


def _deduplicate(paths: list[list[board.Tile]]) -> list[list[board.Tile]]:
    seen: set[str] = set()
    unique = []
    for path in paths:
        key = "|".join(f"{t['x']},{t['y']}" for t in path)
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def _jump_landings(state: State, iid: str) -> list[board.Tile]:
    """Jump: *this card can move onto one of your own unexhausted cards and then into that card's
    attack range, landing only on a free tile. It may move over other cards.*

    **Read as one step to a covered tile**, at a cost of one movement point, ignoring anything in
    between. The alternative reading -- walk to the friendly card, then hop -- makes Jump unusable
    on the only Harvester that prints it, since Nobb has one movement point and would need at
    least two. The registry already flags Jump's interaction with occupied tiles as unsettled;
    this is the reading that makes the printed cards work, and it is recorded as a question rather
    than treated as decided.
    """
    inst = st.find(state, iid)
    if inst is None or not effective.has_keyword(state, iid, "JUMP"):
        return []
    side = inst["controller"]
    landings: list[board.Tile] = []
    for other, other_inst in st.field(state):
        if other == iid or other_inst["controller"] != side or other_inst.get("exhausted"):
            continue
        for tile in effective.covered_tiles(state, other):
            if st.is_free(state, tile) and not any(board.same_tile(tile, t) for t in landings):
                landings.append(tile)
    return landings


def declare_move(state: State, iid: str, path: list[board.Tile], resolver: int) -> None:
    chain.push_action(state, "MOVE", iid, resolver=resolver, path=[dict(t) for t in path])


def resolve_move(state: State, frame: dict[str, Any]) -> None:
    """Walk the route. The card may have been moved, exhausted or killed by a response since the
    move was declared, in which case the link simply does nothing -- a stale link is skipped, and
    the Movement Step is spent either way."""
    iid = frame["source"]
    inst = st.find(state, iid)
    path = frame.get("path") or []
    if inst is None or inst["zone"] != "field" or not path:
        return
    destination = path[-1]
    if not st.is_free(state, destination):
        return

    before = chain.snapshot_ranges(state)
    for fruit in st.attachments(state, iid):
        st.instance(state, fruit)["tile"] = dict(destination)
    inst["tile"] = dict(destination)
    inst["moved_this_turn"] = True
    from . import damage as dmg

    dmg.cap_all(state)
    chain.note_movement(state, before)


def declare_summon(state: State, iid: str, tile: board.Tile, resolver: int) -> None:
    chain.push_action(state, "SUMMON", iid, resolver=resolver, tile=dict(tile))


def resolve_summon(state: State, frame: dict[str, Any]) -> None:
    """Place the creature. **Creatures enter the field exhausted**, unless the card says
    otherwise -- Swift is that otherwise, and it may be granted rather than printed."""
    from . import summoning, zones
    from .effects import triggering

    iid = frame["source"]
    tile = frame.get("tile")
    if tile is None or not st.is_free(state, tile) or st.zone_of(state, iid) != "hand":
        return

    before = chain.snapshot_ranges(state)
    zones.enter_field(state, iid, tile, board.facing_for(frame["resolver"]), frame["resolver"],
                      exhausted=summoning.enters_exhausted(state, iid))
    st.instance(state, iid)["summoned_this_turn"] = True
    triggering.fire_on(state, iid, "ENTER")
    triggering.fire_on(state, st.harvester(state, frame["resolver"]), "ON_SUMMON",
                       {"source": iid})
    chain.note_movement(state, before)


def marker_check(state: State, iid: str) -> bool:
    """A diving card is untargetable by attacks and effects this turn, which is a state rather
    than a keyword any card prints -- see `markers`."""
    return effective.has_keyword(state, iid, markers.DIVING)
