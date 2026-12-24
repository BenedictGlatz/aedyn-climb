"""Where a creature may be placed.

Two different rules wear the word "summon", and Q51 is the ruling that keeps them apart:

* **The Summon Step** is bounded by summon arrows. You place a creature from hand on a free tile
  shown by a summon arrow on *any of your cards* -- so the number of summons you get is the
  number of free summon tiles you control, and it is not a Harvester privilege: some creatures
  carry an arrow too.
* **An effect that says where a card goes is not bound by that.** If a card's text names a
  destination, that destination is legal whether or not any arrow reaches it. The only thing that
  stops it is the tile being occupied.

Bronn shows why the two never conflicted: his printed arrow points west, while his effect summons
a Shieldog *in front*. Both are true at once.
"""

from __future__ import annotations

from typing import Any

from . import board, cards, effective, state as st

State = dict[str, Any]


def summon_tiles(state: State, player: int) -> list[board.Tile]:
    """Every free tile a summon arrow of this player's reaches.

    An exhausted card projects no range (Q32), and its summon arrows are range -- so an exhausted
    creature offers no summon tile, the same way it offers no attack. A card whose summon pattern
    is all zeroes has a Summon Step that reaches nowhere, which is not the same as having none.

    **`PREVENT_SUMMON` is not asked here** (Q71). It is a player-level effect, checked once in
    `legal._summons` against that player's Harvester, because Dan's text is *"can't summon until
    end of turn"* and not *"this card cannot summon"*. Asking it per card as well made the same
    atom mean the player-level thing on a Harvester and a card-level thing on a creature, with
    nothing saying which was intended -- and a Harvester-targeted prevention silently deleted the
    tiles offered by that player's CREATURES, which the docstring above says are not a Harvester
    privilege.
    """
    tiles: list[board.Tile] = []
    for iid, inst in st.field(state):
        if inst["controller"] != player or inst.get("exhausted"):
            continue
        pattern = cards.card(st.card_id(state, iid))["summon_pattern"]
        if pattern is None:
            continue
        for _direction, _distance, tile in board.pattern_rays(inst["tile"], pattern,
                                                             inst["facing"]):
            if st.is_free(state, tile) and not any(board.same_tile(tile, seen) for seen in tiles):
                tiles.append(tile)
    return tiles


def enters_exhausted(state: State, iid: str) -> bool:
    """Creatures enter the field exhausted unless the card says otherwise. Swift is that
    otherwise, and Beetle Matriarch grants it to all your creatures -- so the question is asked of
    the card's *current* keywords, not its printed ones."""
    return not effective.has_keyword(state, iid, "SWIFT")


def in_front_of(state: State, iid: str) -> board.Tile | None:
    """The tile directly ahead of a card, in **that card's** orientation (Q47's `in_front_of`).
    Chronowraith's teleport lands in front of the enemy creature you pick, which is why the
    orientation has to come from the named card and not from the card doing the teleporting."""
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field":
        return None
    ahead = board.step(inst["tile"], "N", inst["facing"])
    return ahead if board.in_bounds(ahead) else None
