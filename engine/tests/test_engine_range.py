"""Range read from somewhere the card is not standing.

`effective.covered_tiles` answers "what does this card reach from where it is". `covered_tiles_from`
answers "what would it reach from over there", which is a different question with one trap in it: a
pattern is **card-local** and turned by `facing`, so the covered set is not a rigid shape that may
be slid across the board. A caller that translated `covered_tiles`' output would get the right
answer for every symmetric pattern and the wrong one for every asymmetric pattern held by player 1,
which is the worst way for a helper to be wrong.

These tests are its own file rather than more of `test_engine_board.py` only because that file is
at the 300-line limit. The subject belongs beside it.
"""

from __future__ import annotations

import boards
from aedyn_climb import board, effective, state as st

#: Diagonals only, range 1 -- NE/SE/SW/NW. The card the reach probe exists because of: it cannot
#: strike the tile directly in front of it, so standing behind a Harvester it can never hit it.
DIAGONAL = "crimson_nightstalker"

#: A straight-ahead pattern, range 2. Asymmetric front-to-back, which is what makes the facing
#: test below able to fail.
FORWARD = "supersonic_beetle"


def _tiles(covered: list[dict]) -> set[tuple[int, int]]:
    return {(tile["x"], tile["y"]) for tile in covered}


def test_asking_from_the_cards_own_tile_is_the_same_question() -> None:
    """The delegation, asserted rather than assumed: `covered_tiles` is this function anchored at
    where the card is, so the two must agree there or one of them is a second definition."""
    state = boards.scenario(p0=[(DIAGONAL, (2, 2))])
    stalker = boards.find(state, DIAGONAL)
    here = st.instance(state, stalker)["tile"]

    assert effective.covered_tiles_from(state, stalker, here) == \
        effective.covered_tiles(state, stalker)


def test_the_pattern_travels_with_the_card_to_wherever_it_is_asked_about() -> None:
    """The four diagonals of the origin given, not the four diagonals of the card's own tile."""
    state = boards.scenario(p0=[(DIAGONAL, (2, 2))])
    stalker = boards.find(state, DIAGONAL)

    assert _tiles(effective.covered_tiles_from(state, stalker, board.tile(2, 2))) == \
        {(1, 1), (3, 1), (1, 3), (3, 3)}
    assert _tiles(effective.covered_tiles_from(state, stalker, board.tile(2, 3))) == \
        {(1, 2), (3, 2), (1, 4), (3, 4)}


def test_the_tile_straight_ahead_is_never_covered_by_a_diagonal_pattern() -> None:
    """The Crimson Nightstalker case in one line. Whatever tile it is asked about, the tile in
    front of that one is not in the answer -- which is why sitting behind a Harvester is a
    position it can hold forever without ever threatening anything."""
    state = boards.scenario(p0=[(DIAGONAL, (2, 2))])
    stalker = boards.find(state, DIAGONAL)

    for origin in (board.tile(2, 2), board.tile(2, 4), board.tile(0, 1)):
        ahead = board.step(origin, "N", "N")
        assert (ahead["x"], ahead["y"]) not in _tiles(
            effective.covered_tiles_from(state, stalker, origin))


def test_facing_is_read_from_the_card_and_not_from_the_origin() -> None:
    """**The trap this function exists to avoid.** Player 1's cards face S, so the same printed
    pattern covers world tiles in the opposite direction. A caller that took player 0's covered
    set and translated it by the difference in tiles would get this backwards, and a symmetric
    pattern would never have told them."""
    state = boards.scenario(p0=[(FORWARD, (2, 2))], p1=[(FORWARD, (2, 3))])
    mine, theirs = boards.find(state, FORWARD, owner=0), boards.find(state, FORWARD, owner=1)
    origin = board.tile(1, 2)

    assert _tiles(effective.covered_tiles_from(state, mine, origin)) == {(1, 3), (1, 4)}
    assert _tiles(effective.covered_tiles_from(state, theirs, origin)) == {(1, 1), (1, 0)}


def test_an_exhausted_card_covers_nothing_from_anywhere() -> None:
    """Q32, and this gets it for free by asking `attack_pattern`, which returns an empty pattern
    for an exhausted card. No special case here, which is the point of asking rather than reading
    the printed pattern."""
    state = boards.scenario(p0=[(DIAGONAL, (2, 2))])
    stalker = boards.find(state, DIAGONAL)
    st.instance(state, stalker)["exhausted"] = True

    assert effective.covered_tiles_from(state, stalker, board.tile(3, 3)) == []


def test_a_card_that_is_not_on_the_field_covers_nothing() -> None:
    """A card in hand has no facing to turn a pattern by, so there is no honest answer to give."""
    state = boards.scenario(p0_hand=[DIAGONAL])
    stalker = boards.find(state, DIAGONAL)

    assert effective.covered_tiles_from(state, stalker, board.tile(2, 2)) == []
