"""Geometry and movement.

Patterns are **card-local**: `N` means forward, toward the opponent, so one card serves both
sides of the table and the set holds no mirrored duplicates. Whirl is that ring rotated by half
its length, which is the whole reason the encoding is an ordered ring rather than a grid.

Movement is a rook's, one point per tile, and cannot pass through an occupied tile. Move
Diagonally and Fly are the two keywords that change it, and each changes exactly one thing.
"""

from __future__ import annotations

import json
from pathlib import Path

import boards
import aedyn_climb as ac
from aedyn_climb import board, effective, movement, state as st

LINE_2 = "supersonic_beetle"
REPO_ROOT = Path(__file__).resolve().parents[2]


def test_the_board_size_matches_the_protocol() -> None:
    """The bounds are a rule, not a state field -- a state that could declare its own would let a
    replay disagree with the game it came from. So the engine and the schema have to agree, and
    this is where."""
    schema = json.loads(
        (REPO_ROOT / "shared" / "protocol" / "state.json").read_text(encoding="utf-8")
    )
    tile = schema["$defs"]["tile"]["properties"]
    assert board.BOARD_WIDTH == tile["x"]["maximum"] + 1
    assert board.BOARD_HEIGHT == tile["y"]["maximum"] + 1


def test_whirl_is_the_ring_rotated_by_four() -> None:
    """`rotated[i] = pattern[(i + 4) % 8]`, stated in `CLAUDE.md` and implemented once."""
    pattern = {name: index for index, name in enumerate(board.DIRECTIONS)}
    rotated = board.rotate_pattern(pattern)
    for index, name in enumerate(board.DIRECTIONS):
        assert rotated[name] == (index + 4) % len(board.DIRECTIONS)
    assert board.rotate_pattern(rotated) == pattern, "whirling twice is the identity"


def test_a_card_facing_south_reads_its_own_north_down_the_board() -> None:
    """Card-local to world, which is what lets player 1 hold the same printed card as player 0."""
    assert board.step(board.tile(2, 2), "N", "N") == board.tile(2, 3)
    assert board.step(board.tile(2, 2), "N", "S") == board.tile(2, 1)


def test_whirling_a_card_turns_its_pattern_around() -> None:
    """Implemented by flipping the stored `facing`, because that is the same rotation applied
    once to the card rather than on every read -- and the identity above is what makes the two
    interchangeable."""
    state = boards.scenario(p0=[(LINE_2, (2, 2))])
    beetle = boards.find(state, LINE_2)
    forward = effective.covered_tiles(state, beetle)

    st.instance(state, beetle)["facing"] = "S"
    backward = effective.covered_tiles(state, beetle)

    assert forward == [board.tile(2, 3), board.tile(2, 4)]
    assert backward == [board.tile(2, 1), board.tile(2, 0)]


def test_nearby_is_the_eight_neighbours_and_never_the_card_itself() -> None:
    """Which is why *another* Symbiosis card nearby needs no not-self predicate: it falls out of
    the geometry."""
    around = board.neighbours(board.tile(2, 2))
    assert len(around) == 8
    assert board.tile(2, 2) not in around

    corner = board.neighbours(board.tile(0, 0))
    assert len(corner) == 3


# --- movement ------------------------------------------------------------------------------


def _destinations(state: dict, iid: str) -> set[tuple[int, int]]:
    return {(path[-1]["x"], path[-1]["y"]) for path in movement.legal_paths(state, iid)}


def test_movement_is_a_rooks_and_costs_one_point_a_tile() -> None:
    """Cards move horizontally and vertically only. A Supersonic Beetle has one movement point,
    so it reaches exactly the four tiles beside it."""
    state = boards.scenario(p0=[(LINE_2, (2, 2))])
    beetle = boards.find(state, LINE_2)
    assert _destinations(state, beetle) == {(2, 3), (2, 1), (1, 2), (3, 2)}


def test_a_card_cannot_move_through_an_occupied_tile() -> None:
    state = boards.scenario(p0=[("nobb_apprentice", (2, 2))], p1=[("chomper", (2, 3))],
                            harvester_tiles=((0, 0), (5, 4)))
    mover = boards.find(state, "nobb_apprentice", index=1)
    assert (2, 3) not in _destinations(state, mover)


def test_move_diagonally_is_a_step_of_its_own_at_one_point() -> None:
    """*A diagonal step costs 1 movement point, and may be taken even when the two tiles beside
    it are occupied* -- not a decomposed pair, which is the half an implementation gets wrong."""
    state = boards.scenario(p0=[(LINE_2, (2, 2))], p1=[("chomper", (2, 3)), ("chomper", (3, 2))])
    beetle = boards.find(state, LINE_2)
    assert (3, 3) not in _destinations(state, beetle)

    st.instance(state, beetle)["modifiers"] = [
        {"source": beetle, "duration": "PERMANENT", "keyword": "MOVE_DIAGONALLY"}
    ]
    assert (3, 3) in _destinations(state, beetle), "both orthogonal tiles are blocked, and the "\
        "diagonal is still legal"


def test_fly_moves_over_cards_and_is_not_moved_by_effect() -> None:
    """Q21: the test is **who decided**, not how far the card went or what it crossed. Fly changes
    what an ordinary move may pass over, and the move is still the card's own Movement Step."""
    state = boards.scenario(p0=[("marco", (2, 2))], p1=[("chomper", (2, 3))],
                            harvesters=("marco", "bronn"), harvester_tiles=((2, 2), (5, 4)),
                            step="movement")
    flier = st.harvester(state, 0)
    st.instance(state, flier)["modifiers"] = [
        {"source": flier, "duration": "PERMANENT", "keyword": "FLY"},
        {"source": flier, "duration": "PERMANENT", "stats": {"attack": 0, "hp": 0,
                                                             "movement": 1}},
    ]
    assert (2, 4) in _destinations(state, flier), "it flew over the Chomper"

    after = ac.apply(state, boards.action(state, type="MOVE", iid=flier,
                                          path=[board.tile(2, 3), board.tile(2, 4)]))
    assert st.instance(after, flier)["moved_by_effect_this_turn"] is False


def test_an_exhausted_card_cannot_move() -> None:
    state = boards.scenario(p0=[(LINE_2, (2, 2))])
    beetle = boards.find(state, LINE_2)
    st.instance(state, beetle)["exhausted"] = True
    assert movement.legal_paths(state, beetle) == []


def test_a_move_carries_its_route_and_not_only_its_destination() -> None:
    """Two routes to the same tile can cost different amounts and one of them can be illegal, so
    a destination alone would leave the engine picking a route on the player's behalf."""
    state = boards.scenario(harvesters=("dan", "bronn"), harvester_tiles=((2, 2), (5, 4)))
    mover = st.harvester(state, 0)
    routes = {tuple((t["x"], t["y"]) for t in path)
              for path in movement.legal_paths(state, mover)
              if (path[-1]["x"], path[-1]["y"]) == (3, 3) and len(path) == 2}
    assert routes == {((3, 2), (3, 3)), ((2, 3), (3, 3))}, (
        "east-then-north and north-then-east reach one tile by two different routes, and the "
        "action envelope carries which"
    )


# --- what is enumerated, and what is offered --------------------------------------------------


def test_only_one_route_to_a_tile_is_offered_when_they_all_end_the_same_way() -> None:
    """Enumerating routes and offering them are different jobs.

    Both routes to (3,3) are enumerated -- legality needs them, and the test above pins that --
    but they produce the same board, so the player is offered one. Two actions that leave the game
    in the same state are redundancy, not a choice: a client cannot tell which pairs are
    meaningful and Phase 6 would split one move's probability mass across several entries.
    """
    state = boards.scenario(harvesters=("dan", "bronn"), harvester_tiles=((2, 2), (5, 4)))
    mover = st.harvester(state, 0)

    enumerated = [path for path in movement.legal_paths(state, mover)
                  if (path[-1]["x"], path[-1]["y"]) == (3, 3)]
    offered = [path for path in movement.offered_paths(state, mover)
               if (path[-1]["x"], path[-1]["y"]) == (3, 3)]
    assert len(enumerated) > 1 and len(offered) == 1

    destinations = [(path[-1]["x"], path[-1]["y"])
                    for path in movement.offered_paths(state, mover)]
    assert len(destinations) == len(set(destinations)), (
        "with no Jump on the card, one destination is one move and there is nothing to choose"
    )


def test_walking_and_jumping_to_one_tile_stay_two_offers() -> None:
    """The one thing two same-destination routes CAN disagree about, and so the one case where
    both survive: a Jump is Moved by Effect (Q21) and a walk is not, which a waiting Lie in Wait
    is looking for. Collapsing these would delete a real decision."""
    state = boards.scenario(p0=[(LINE_2, (2, 2))], harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((2, 1), (5, 4)), step="movement")
    nobb = st.harvester(state, 0)
    # Enough movement to walk the long way ROUND the Beetle as well as hop over it. Nobb prints
    # one point, which reaches the springboard and nothing past it -- so without this the two
    # routes never compete and the case cannot be built.
    st.instance(state, nobb)["modifiers"] = [
        {"source": nobb, "duration": "PERMANENT",
         "stats": {"attack": 0, "hp": 0, "movement": 3}}
    ]
    landing = board.tile(2, 3)

    offered = [path for path in movement.offered_paths(state, nobb) if path[-1] == landing]
    verdicts = {movement.was_a_jump(state, nobb, path) for path in offered}
    assert verdicts == {True, False}, (
        f"a tile Nobb can both walk to and jump to should be offered twice, got {offered}"
    )


def test_the_offer_is_a_route_that_was_actually_enumerated() -> None:
    """The representative is picked from the enumeration, never rebuilt -- a shortened route the
    engine never checked could pass through an occupied tile."""
    state = boards.scenario(p0=[(LINE_2, (2, 2))], harvesters=("dan", "bronn"),
                            harvester_tiles=((2, 1), (5, 4)))
    mover = st.harvester(state, 0)
    enumerated = movement.legal_paths(state, mover)

    for path in movement.offered_paths(state, mover):
        assert path in enumerated


# --- Jump (Q57) -----------------------------------------------------------------------------


def test_jump_moves_onto_a_friendly_card_and_lands_in_its_range_for_free() -> None:
    """Q57. Moving onto your own unexhausted card is the whole permission -- an occupied tile is
    otherwise closed -- and the hop into that card's range costs nothing.

    Nobb is the case that decides it: one movement point, and Jump printed on his own card. Any
    reading that charged for the landing would make the word unusable on the only Harvester that
    prints it.
    """
    state = boards.scenario(p0=[(LINE_2, (2, 2))], harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((2, 1), (5, 4)))
    nobb = st.harvester(state, 0)
    assert effective.has_keyword(state, nobb, "JUMP")
    assert effective.stats(state, nobb)["movement"] == 1

    springboard = boards.find(state, LINE_2)
    covered = {(t["x"], t["y"]) for t in effective.covered_tiles(state, springboard)}
    reached = _destinations(state, nobb)

    assert covered and covered <= reached, "one point reached the Beetle, and the landing was free"


def test_a_jump_is_one_move_and_the_engine_never_offers_one_that_cannot_land() -> None:
    """*A two-step movement would be too complicated, since you would also have to be able to undo
    it if you can't jump.* So the route the action carries already includes the landing, and a
    springboard whose whole range is occupied offers nothing at all."""
    state = boards.scenario(p0=[(LINE_2, (2, 2))], p1=[("chomper", (2, 3)), ("chomper", (2, 4))],
                            harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((2, 1), (5, 4)))
    nobb = st.harvester(state, 0)
    springboard = boards.find(state, LINE_2)
    assert not [t for t in effective.covered_tiles(state, springboard)
                if st.is_free(state, t)], "the Beetle's whole range is occupied"

    onto_the_beetle = [path for path in movement.legal_paths(state, nobb)
                       if any(t == {"x": 2, "y": 2} for t in path)]
    assert onto_the_beetle == [], "no jump is offered, rather than one that would need taking back"


def test_a_jump_counts_as_moved_by_effect_and_an_ordinary_move_does_not() -> None:
    """Q21: the test is who decided. Jump puts a card somewhere because a keyword said so, which
    is what a waiting Lie in Wait is looking for."""
    state = boards.scenario(p0=[(LINE_2, (2, 2))], harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((2, 1), (5, 4)), step="movement")
    nobb = st.harvester(state, 0)
    landing = [t for t in effective.covered_tiles(state, boards.find(state, LINE_2))
               if st.is_free(state, t)][0]

    jumped = ac.apply(state, boards.action(state, type="MOVE", iid=nobb,
                                           path=[board.tile(2, 2), landing]))
    assert st.instance(jumped, nobb)["moved_by_effect_this_turn"] is True

    walked = ac.apply(state, boards.action(state, type="MOVE", iid=nobb,
                                           path=[board.tile(1, 1)]))
    assert st.instance(walked, nobb)["moved_by_effect_this_turn"] is False


def test_an_exhausted_card_is_no_springboard() -> None:
    """Q32 applies to the card being jumped from as much as to anything else: an exhausted card
    projects no range, so it lends none to land in."""
    state = boards.scenario(p0=[(LINE_2, (2, 2))], harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((2, 1), (5, 4)))
    nobb = st.harvester(state, 0)
    st.instance(state, boards.find(state, LINE_2))["exhausted"] = True

    assert not [path for path in movement.legal_paths(state, nobb)
                if any(t == {"x": 2, "y": 2} for t in path)]


def test_an_enemy_card_is_no_springboard() -> None:
    state = boards.scenario(p1=[(LINE_2, (2, 2))], harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((2, 1), (5, 4)))
    nobb = st.harvester(state, 0)
    assert not [path for path in movement.legal_paths(state, nobb)
                if any(t == {"x": 2, "y": 2} for t in path)]
