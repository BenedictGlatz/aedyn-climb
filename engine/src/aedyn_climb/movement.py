"""The Movement Step, and the Summon Step's placement.

Cards move **horizontally and vertically only, like a rook**. Each tile costs one movement point
and a card cannot move through an occupied tile. Two keywords change that:

* **Move Diagonally** adds diagonal steps at **1** point each -- not two -- and a diagonal may be
  taken *even when both tiles beside it are occupied*, because it is a step of its own rather
  than a shortcut through a corner.
* **Fly** lets a card move over other cards. It is explicitly **not** Moved by Effect: the move
  is still the card's own Movement Step, and the test is who decided rather than what was
  crossed (Q21).
* **Jump** lets a card move *onto* one of its own side's unexhausted cards -- otherwise a closed
  tile -- and from there into that card's range, free (Q57). One move, not two, and it **is**
  Moved by Effect.

Movement is calculated all at once, not tile by tile, so one card takes one MOVE in a turn. The
action carries the **path** and not the destination: two routes to the same tile can cost
different amounts and one of them can be illegal, so a destination alone would leave the engine
choosing a route on the player's behalf.

Enumerating routes and **offering** them are different jobs, though, and `offered_paths` is the
second one: every route is enumerated because legality needs them, and one route per
distinguishable outcome is offered because two routes ending on the same tile produce the same
board.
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
    return effective.stats(state, iid)["movement"] > 0


def legal_paths(state: State, iid: str) -> list[list[board.Tile]]:
    """Every route this card may take, as the list of tiles it ends up walking through.

    Routes are enumerated rather than destinations, and a tile is never revisited -- a path that
    doubles back costs more for no gain, and dropping it keeps the branching small enough that
    Phase 6 indexes a bounded space.

    A **Jump** appears here as an ordinary route with one extra tile on the end: the walk pays to
    reach a friendly card, and the landing is free. See `_launch` for why.
    """
    inst = st.find(state, iid)
    if not can_move(state, iid) or inst is None:
        return []

    points = effective.stats(state, iid)["movement"]
    flies = effective.has_keyword(state, iid, "FLY")
    jumps = effective.has_keyword(state, iid, "JUMP")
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
            occupant = st.occupant(state, nxt)
            step = path + [nxt]
            if occupant is None:
                found.append(step)
                walk(nxt, step, left - 1)
                continue
            if jumps:
                found.extend(step + [landing] for landing in _launch(state, iid, occupant))
            if flies:
                # Flying passes over and keeps going; jumping stops on the card and launches.
                walk(nxt, step, left - 1)

    walk(self_tile, [], points)
    return _deduplicate(found)


def offered_paths(state: State, iid: str) -> list[list[board.Tile]]:
    """One route per **distinguishable** move -- what `legal_actions` puts in front of a player.

    `legal_paths` enumerates every route, because legality needs them all: a destination is
    reachable only if some route reaches it, and routes to one tile differ in what they pass
    through. But two routes that end on the same tile produce **the same board**. `resolve_move`
    reads only the destination and, off the last two tiles, whether the move was a Jump -- so the
    single thing two same-destination routes can disagree about is `moved_by_effect_this_turn`,
    which a waiting Lie in Wait cares about and a player therefore chooses between.

    Nothing else survives the move. Movement is calculated all at once and a card moves once a
    turn (Q56), so a cheaper route buys nothing; no trigger in the vocabulary fires on a tile
    being *passed through*; and the route the state remembers lives in the pending chain frame,
    which is a record of the declaration and is gone once it resolves.

    So offering three ways to express one outcome is not a choice, it is **redundancy in the
    action space** -- which matters twice. A client cannot tell the meaningful pair from the
    meaningless ones, so it would either choose on the player's behalf or ask a question with no
    answer. And Phase 6 masks and indexes this list: duplicate actions split the probability mass
    of one move across several, and a uniform-random policy is quietly biased toward whichever
    destination happens to have the most routes.

    The **shortest** route is kept as the representative, since it is the one a player would
    describe and the one a client would draw. Ties keep the first enumerated, which is
    deterministic (hard rule 3).
    """
    best: dict[tuple[int, int, bool], list[board.Tile]] = {}
    for path in legal_paths(state, iid):
        key = (path[-1]["x"], path[-1]["y"], was_a_jump(state, iid, path))
        if key not in best or len(path) < len(best[key]):
            best[key] = path
    return list(best.values())


def _deduplicate(paths: list[list[board.Tile]]) -> list[list[board.Tile]]:
    seen: set[str] = set()
    unique = []
    for path in paths:
        key = "|".join(f"{t['x']},{t['y']}" for t in path)
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def _launch(state: State, mover: str, springboard: str) -> list[board.Tile]:
    """Where a Jump off `springboard` may land: any free tile inside that card's attack range.

    **Jump is one move, and the landing is free** (Q57). You move onto one of your own unexhausted
    cards -- which is the whole permission, since an occupied tile is otherwise closed -- and then
    into the range of the card you moved onto. The walk to the springboard costs movement points
    like any other; the hop costs nothing.

    That it is *one* action rather than two matters twice over. A player who moved onto a friendly
    card and then found every tile in its range occupied would have to be allowed to take the move
    back, and the engine only ever offers a jump that can complete. And the keyword is meant to be
    cheap: Jump is a frog's mobility, not a manoeuvre you save up for -- Nobb has one movement
    point, and under any reading that charged for the landing he could never use the word printed
    on his own card.

    Q32 still applies to the springboard: an exhausted card projects no range, so it is no help.
    Q21 applies to the mover: a jump **counts as Moved by Effect**, which is what a waiting Lie in
    Wait is looking for.
    """
    inst = st.find(state, springboard)
    mover_inst = st.find(state, mover)
    if inst is None or mover_inst is None:
        return []
    if inst["controller"] != mover_inst["controller"] or inst.get("exhausted"):
        return []
    return [tile for tile in effective.covered_tiles(state, springboard)
            if st.is_free(state, tile)]


def was_a_jump(state: State, iid: str, path: list[board.Tile]) -> bool:
    """Whether this route is a Jump: the mover has the keyword, the tile before the last holds one
    of their own unexhausted cards, and the landing is inside that card's range.

    Derived from the route rather than stored, because the route is what the action carries and
    the two cannot then disagree. A flier that happens to cross a friendly card and land in its
    range is counted as jumping, which is correct rather than convenient -- the same move was on
    offer as a jump, and the rules give no way to tell two identical routes apart.
    """
    if len(path) < 2 or not effective.has_keyword(state, iid, "JUMP"):
        return False
    springboard = st.occupant(state, path[-2])
    if springboard is None:
        return False
    return any(board.same_tile(tile, path[-1])
               for tile in _launch(state, iid, springboard))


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
    jumped = was_a_jump(state, iid, path)
    for fruit in st.attachments(state, iid):
        st.instance(state, fruit)["tile"] = dict(destination)
    inst["tile"] = dict(destination)
    inst["moved_this_turn"] = True
    if jumped:
        # Q21: Jump, Swap and Teleport each put a card somewhere because an effect said so. Fly
        # does not -- it changes what an ordinary move may pass over, and the move is still the
        # card's own Movement Step.
        inst["moved_by_effect_this_turn"] = True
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

    # No range snapshot: a summoned card did not move into anybody's range, it appeared there,
    # and Lie in Wait watches for movement. See `triggering.enemies_entering_range`.
    zones.enter_field(state, iid, tile, board.facing_for(frame["resolver"]), frame["resolver"],
                      exhausted=summoning.enters_exhausted(state, iid))
    st.instance(state, iid)["summoned_this_turn"] = True
    triggering.fire_on(state, iid, "ENTER")
    triggering.fire_on(state, st.harvester(state, frame["resolver"]), "ON_SUMMON",
                       {"source": iid})


def marker_check(state: State, iid: str) -> bool:
    """A diving card is untargetable by attacks and effects this turn, which is a state rather
    than a keyword any card prints -- see `markers`."""
    return effective.has_keyword(state, iid, markers.DIVING)
