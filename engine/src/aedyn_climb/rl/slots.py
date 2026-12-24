"""The instance-slot space: naming a card by where it stands rather than by its id.

An action names instances by `iid`, which is a per-game string -- `p1_bag_01`, `aedyn_43`. A
policy cannot learn anything from that, and an index built on it would mean something different
in every game. So a card is named by its POSITION, in regions laid out by
`shared/protocol/action_index.json`.

**Agent-relative throughout.** `own` is the player being asked to act, never seat 0. That is what
lets one policy play both seats, and it is the same decision the 3D board made when it gave the
seat to the camera and left the grid alone.

Two rules this module keeps, and both are about failing loudly:

* An instance in a place the space cannot address raises `Unaddressable` rather than returning a
  sentinel. A silently dropped target is an agent trained on a lie.
* The opponent's hand and both decks have no region **on purpose**. A policy reads
  `view(state, player)`, which does not contain them, so a slot for one could only ever be filled
  by cheating -- and the absence is what makes that impossible rather than merely discouraged.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .. import board, state as st

State = dict[str, Any]

_SPEC_PATH = Path(__file__).resolve().parents[4] / "shared" / "protocol" / "action_index.json"


def spec() -> dict[str, Any]:
    """The space definition, read from the protocol rather than restated here.

    Loaded once. The sizes live in one file so a bound cannot be raised in the schema and left
    alone in the code -- the same division of labour `keywords.json` has with the engine.
    """
    global _SPEC
    if _SPEC is None:
        _SPEC = json.loads(_SPEC_PATH.read_text(encoding="utf-8"))
    return _SPEC


_SPEC: dict[str, Any] | None = None


class Unaddressable(ValueError):
    """An instance the slot space has no name for. Always a bug or an unraised bound."""


def _regions() -> list[dict[str, Any]]:
    return spec()["slots"]["regions"]


@lru_cache(maxsize=1)
def offsets() -> dict[str, int]:
    """Where each region starts. Derived from the ordered list, never written down twice.

    Cached: this sits in the innermost loop of every mask, and rebuilding the table per call cost
    more than the encoding it serves. The spec is read-only for the life of a process.
    """
    out: dict[str, int] = {}
    running = 0
    for region in _regions():
        out[region["name"]] = running
        running += region["size"]
    return out


@lru_cache(maxsize=1)
def sizes() -> dict[str, int]:
    return {region["name"]: region["size"] for region in _regions()}


@lru_cache(maxsize=1)
def space_size() -> int:
    return sum(region["size"] for region in _regions())


def tile_index(tile: dict[str, int]) -> int:
    return tile["x"] + board.BOARD_WIDTH * tile["y"]


def tile_of_index(index: int) -> dict[str, int]:
    return {"x": index % board.BOARD_WIDTH, "y": index // board.BOARD_WIDTH}


def _placed(region: str, position: int) -> int:
    size = sizes()[region]
    if not 0 <= position < size:
        raise Unaddressable(f"{region} position {position} is beyond its bound of {size}")
    return offsets()[region] + position


def slot_of(state: State, player: int, iid: str) -> int:
    """Where this instance sits, as a slot index in the agent-relative space."""
    inst = st.find(state, iid)
    if inst is None:
        raise Unaddressable(f"{iid} is not in the state")
    zone = inst["zone"]
    own = inst["owner"] == player

    if zone == "field":
        region = "attached" if inst.get("attached_to") is not None else "field"
        return _placed(region, tile_index(inst["tile"]))

    if zone == "hand":
        if not own:
            # Deliberate: the view hides the opponent's hand, so nothing may name a card in it.
            raise Unaddressable(f"{iid} is in the opponent's hand, which a policy cannot see")
        return _placed("own_hand", _position(st.pile(state, player, "hand"), iid))

    if zone == "observation":
        region = "own_observation" if own else "opponent_observation"
        pile = st.pile(state, inst["owner"], "observation")
        return _placed(region, _position(pile, iid))

    if zone in ("drained", "decay"):
        region = f"{'own' if own else 'opponent'}_{zone}"
        return _placed(region, _position(st.pile(state, inst["owner"], zone), iid))

    if zone == "aedyn" or iid in state.get("aedyn", []):
        # Scout is the one atom that asks about cards on top of the shared deck.
        return _placed("aedyn_top", _position(state["aedyn"], iid))

    raise Unaddressable(f"{iid} is in {zone}, which the slot space does not address")


def _position(pile: list[str | None], iid: str) -> int:
    try:
        return pile.index(iid)
    except ValueError as error:
        raise Unaddressable(f"{iid} is not in the pile it claims to be in") from error


def instance_at(state: State, player: int, slot: int) -> str | None:
    """The inverse: which instance a slot names right now, or None if it names nothing.

    None is a legitimate answer -- an empty tile, an Observation slot awaiting a refill -- and it
    is how a decoded action that names nothing becomes an illegal action rather than a crash.
    """
    start = offsets()
    size = sizes()
    for name in size:
        low = start[name]
        if not low <= slot < low + size[name]:
            continue
        position = slot - low
        return _lookup(state, player, name, position)
    raise Unaddressable(f"slot {slot} is outside the space of {space_size()}")


def _lookup(state: State, player: int, region: str, position: int) -> str | None:
    if region == "field":
        return st.occupant(state, tile_of_index(position))
    if region == "attached":
        tile = tile_of_index(position)
        for iid, inst in st.field(state):
            if inst.get("attached_to") is not None and board.same_tile(inst["tile"], tile):
                return iid
        return None
    if region == "aedyn_top":
        aedyn = state["aedyn"]
        return aedyn[position] if position < len(aedyn) else None

    owner, zone = _owner_and_zone(player, region)
    pile = st.pile(state, owner, zone)
    return pile[position] if position < len(pile) else None


def _owner_and_zone(player: int, region: str) -> tuple[int, str]:
    side, _, zone = region.partition("_")
    owner = player if side == "own" else st.opponent(player)
    return owner, zone
