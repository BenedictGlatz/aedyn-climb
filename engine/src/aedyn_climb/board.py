"""Board geometry. Pure arithmetic -- nothing here reads a game state.

The field is **5 wide and 6 deep** -- five columns, six rows. `x` runs across, `y` runs from
player 0's first row to player 1's, so player 0 advances by increasing `y` and player 1 by
decreasing it.

Five columns is not a detail: the rules place each Harvester "in the centre of their first row",
and a row of five has an exact centre where a row of six has none. The engine read the printed
"6x5" the other way round until Phase 4, and the tell was that the placement code had to invent a
mirror rule to explain why the two Harvesters sat in different columns. They do not.

**Patterns are card-local.** `N` means *forward, toward the opponent*, so one card serves both
sides of the table and there are no mirrored duplicates in the set (effect-model.md). A card's
stored `facing` is what turns local into world: `N` for a card fighting up the board, `S` for one
fighting down it. Facing is stored rather than derived from the owner because `in_front_of` reads
the orientation of the card it names -- Chronowraith's teleport lands in front of the *enemy*
creature you pick, in that creature's facing.

Whirl is that rotation applied to the card itself: `rotated[i] = pattern[(i + 4) % 8]` over the
array form, which is the whole reason the encoding is an ordered ring rather than a dictionary.
"""

from __future__ import annotations

from typing import Iterator

BOARD_WIDTH = 5
BOARD_HEIGHT = 6

#: The ring, in order. Rotating by half its length is Whirl.
DIRECTIONS: tuple[str, ...] = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")

#: World offsets for a card facing `N`. A card facing `S` is this ring rotated by four, which is
#: the same as negating both components -- the identity that makes `whirl` and `facing` one idea.
_OFFSETS_FACING_N: dict[str, tuple[int, int]] = {
    "N": (0, 1),
    "NE": (1, 1),
    "E": (1, 0),
    "SE": (1, -1),
    "S": (0, -1),
    "SW": (-1, -1),
    "W": (-1, 0),
    "NW": (-1, 1),
}

Tile = dict[str, int]
Pattern = dict[str, int]


def tile(x: int, y: int) -> Tile:
    return {"x": x, "y": y}


def in_bounds(t: Tile) -> bool:
    return 0 <= t["x"] < BOARD_WIDTH and 0 <= t["y"] < BOARD_HEIGHT


def same_tile(a: Tile | None, b: Tile | None) -> bool:
    return a is not None and b is not None and a["x"] == b["x"] and a["y"] == b["y"]


def all_tiles() -> Iterator[Tile]:
    for y in range(BOARD_HEIGHT):
        for x in range(BOARD_WIDTH):
            yield tile(x, y)


def offset(direction: str, facing: str) -> tuple[int, int]:
    """One step in a card-local direction, in world coordinates."""
    dx, dy = _OFFSETS_FACING_N[direction]
    return (dx, dy) if facing == "N" else (-dx, -dy)


def step(origin: Tile, direction: str, facing: str, distance: int = 1) -> Tile:
    """`distance` steps along a card-local direction. May land off the board; callers that care
    check `in_bounds`, because a pattern reaching past the edge is ordinary and not an error."""
    dx, dy = offset(direction, facing)
    return tile(origin["x"] + dx * distance, origin["y"] + dy * distance)


def rotate_pattern(pattern: Pattern) -> Pattern:
    """Whirl: `rotated[i] = pattern[(i + 4) % 8]`.

    Kept as a function of its own even though whirling a card on the board is implemented by
    flipping its `facing` -- the two are the same rotation, and having the named operation makes
    that claim testable rather than merely asserted in a comment.
    """
    return {
        name: pattern[DIRECTIONS[(i + 4) % len(DIRECTIONS)]]
        for i, name in enumerate(DIRECTIONS)
    }


def orient(pattern: Pattern, facing: str) -> Pattern:
    """A card-local pattern read as world directions. A card facing `S` has its ring rotated by
    four, so its printed `N` arrow points down the board."""
    return pattern if facing == "N" else rotate_pattern(pattern)


def pattern_rays(origin: Tile, pattern: Pattern, facing: str) -> Iterator[tuple[str, int, Tile]]:
    """Every tile the pattern covers, as `(direction, distance, tile)`, nearest first per
    direction. Ranges are always contiguous -- `N: 2` means distance 1 *and* 2 -- because the
    frame's border chevrons cannot draw a gap, which is the frame-legibility principle. A range
    with a hole is a keyword instead (Blind Spot), never a pattern."""
    for direction in DIRECTIONS:
        reach = pattern.get(direction, 0)
        for distance in range(1, reach + 1):
            target = step(origin, direction, facing, distance)
            if not in_bounds(target):
                break
            yield direction, distance, target


def neighbours(origin: Tile) -> list[Tile]:
    """The eight tiles around a card, and never the card's own tile. `nearby` in a card's `where`
    means exactly this, which is why *another* Symbiosis card nearby needs no not-self predicate
    (effect-model.md)."""
    found = []
    for direction in DIRECTIONS:
        # Facing is irrelevant for a full ring: rotating the whole set gives the same set back.
        candidate = step(origin, direction, "N")
        if in_bounds(candidate):
            found.append(candidate)
    return found


def empty_pattern() -> Pattern:
    return {direction: 0 for direction in DIRECTIONS}


def union_patterns(patterns: list[Pattern]) -> Pattern:
    """Q47: `in_range_of` over a *selector* unions the ranges its cards project, and EXTEND_RANGE
    adds the union to the borrower's own pattern rather than replacing it. Reach is a maximum per
    direction, so the union is the largest of them."""
    combined = empty_pattern()
    for pattern in patterns:
        for direction in DIRECTIONS:
            combined[direction] = max(combined[direction], pattern.get(direction, 0))
    return combined


def facing_for(player: int) -> str:
    """Which way a player's cards point by default. Player 0 starts on the low rows and fights
    up the board."""
    return "N" if player == 0 else "S"


def home_row(player: int) -> int:
    return 0 if player == 0 else BOARD_HEIGHT - 1
