"""The canonical flat action space: what a policy emits.

`shared/protocol/action_index.json` is the contract; this is the codec. Every size is read from
that file, so a bound cannot be raised in one place and left alone in the other.

**Encoding is total; decoding is against the offer.** `encode` turns any action into its index.
`lookup` builds `{index: envelope}` from the list `legal_actions` returned, and `decode` reads
that map. It is deliberately NOT a free-standing inverse, for two reasons:

* a MOVE index names `(source, destination, jumped)` and the ACTUAL path is `offered_paths`'
  business -- reconstructing one here would be a second, competing answer to a question the
  engine already answers (hard rule 1);
* an index a policy emits is only ever meaningful as a choice among what was offered, and the
  mask guarantees it was. An inverse that could name an unoffered action would be a way to
  smuggle an illegal move past the mask.

So the round trip that matters, and the one the test asserts, is
`lookup(state, legal)[encode(state, player, a)] is a` for every offered `a`.
"""

from __future__ import annotations

from functools import lru_cache
from itertools import permutations
from math import factorial
from typing import Any

from .. import movement, state as st
from .slots import Unaddressable, slot_of, space_size as slot_space_size, spec, tile_index

State = dict[str, Any]
Action = dict[str, Any]

STEPS = ("movement", "summon", "strike")


class Unencodable(ValueError):
    """An action the space has no index for. Always a bug or a bound that needs raising."""


@lru_cache(maxsize=1)
def _bounds() -> dict[str, Any]:
    return spec()["bounds"]


def _size(axis: Any) -> int:
    """One axis of a segment: a literal, or the name of a bound."""
    if isinstance(axis, int):
        return axis
    if axis == "order_permutations":
        return sum(factorial(n) for n in range(_bounds()["order_max"] + 1))
    if axis == "slots":
        # The whole instance-slot space, not a bound of its own -- a CHOOSE may name a card
        # anywhere the space can address, including a Drained pile.
        return slot_space_size()
    return _bounds()[axis]


@lru_cache(maxsize=1)
def layout() -> dict[str, tuple[int, tuple[int, ...]]]:
    """`{segment name: (offset, shape)}`, offsets derived from the ordered segment list.

    Cached for the same reason `slots.offsets` is: every encode walks it, and a training run does
    millions of encodes.
    """
    out: dict[str, tuple[int, tuple[int, ...]]] = {}
    running = 0
    for segment in spec()["segments"]:
        shape = tuple(_size(axis) for axis in segment["shape"])
        out[segment["name"]] = (running, shape)
        running += _product(shape)
    return out


@lru_cache(maxsize=1)
def space_size() -> int:
    offset, shape = list(layout().values())[-1]
    return offset + _product(shape)


def _product(shape: tuple[int, ...]) -> int:
    total = 1
    for axis in shape:
        total *= axis
    return total


def _flat(segment: str, *position: int) -> int:
    """Row-major index into one segment, offset into the whole space."""
    offset, shape = layout()[segment]
    if len(position) != len(shape):
        raise Unencodable(f"{segment} takes {len(shape)} coordinates, got {len(position)}")
    running = 0
    for value, axis in zip(position, shape):
        if not 0 <= value < axis:
            raise Unencodable(f"{segment} coordinate {value} is beyond its bound of {axis}")
        running = running * axis + value
    return offset + running


# --- the orderings, enumerated the same way every time -----------------------------------------


def _order_ordinal(order: list[int]) -> int:
    """Where this permutation sits in the lexicographic enumeration of all permutations of every
    length up to `order_max`. Lengths are laid out shortest first, so a two-trigger answer never
    moves because a card that makes three appears in the set."""
    length = len(order)
    if length > _bounds()["order_max"]:
        raise Unencodable(f"{length} simultaneous triggers exceeds the bound of "
                          f"{_bounds()['order_max']}")
    base = sum(factorial(n) for n in range(length))
    members = sorted(order)
    for position, candidate in enumerate(permutations(members)):
        if list(candidate) == order:
            return base + position
    raise Unencodable(f"{order} is not a permutation of its own members")


def segment_of(index: int) -> str:
    """Which segment -- and therefore which ACTION TYPE -- an index falls in.

    The inverse of the layout, and the only inverse this file offers on purpose: `decode` refuses
    to invert an index into an action because an unoffered action must never be nameable, but the
    *kind* of thing an index refers to is a property of the space itself and needs no offer.

    Wanted by anything measuring a policy rather than running one. Exact agreement with a teacher
    understates a clone badly, because interchangeable Fruits make an exact match unattainable;
    agreement on the KIND of action is the number that says whether it is doing the right thing.
    """
    for name, (offset, shape) in layout().items():
        size = 1
        for axis in shape:
            size *= axis
        if offset <= index < offset + size:
            return name
    raise Unencodable(f"index {index} is outside the action space")


# --- encoding ----------------------------------------------------------------------------------


def encode(state: State, player: int, action: Action) -> int:
    """The canonical index of one action, in the state it was offered in."""
    kind = action["type"]
    handler = _ENCODERS.get(kind)
    if handler is None:
        raise Unencodable(f"no segment for action type {kind}")
    return handler(state, player, action)


def _encode_move(state: State, player: int, action: Action) -> int:
    source = st.instance(state, action["iid"])["tile"]
    path = action["path"]
    jumped = movement.was_a_jump(state, action["iid"], path)
    return _flat("MOVE", tile_index(source), tile_index(path[-1]), int(jumped))


def _encode_summon(state: State, player: int, action: Action) -> int:
    return _flat("SUMMON", _hand_slot(state, player, action["iid"]),
                 tile_index(action["tile"]))


def _encode_strike(state: State, player: int, action: Action) -> int:
    return _flat("STRIKE", _field_tile(state, action["attacker"]),
                 _field_tile(state, action["target"]))


def _encode_eat(state: State, player: int, action: Action) -> int:
    return _flat("EAT_FRUIT", _hand_slot(state, player, action["fruit"]),
                 _field_tile(state, action["consumer"]))


def _encode_activate(state: State, player: int, action: Action) -> int:
    slot = slot_of(state, player, action["iid"])
    limit = _bounds()["activatable_slots"]
    if slot >= limit:
        # The prefix is field + attached + own hand. Nothing else can hold an activatable card,
        # so this is a real contradiction rather than a bound to raise.
        raise Unencodable(f"an ACTIVATE source in slot {slot} is outside the activatable prefix")
    return _flat("ACTIVATE", slot, action["effect_index"])


def _encode_buy(state: State, player: int, action: Action) -> int:
    return _flat("BUY", int(action["row"] != player), action["slot"])


def _encode_choose(state: State, player: int, action: Action) -> int:
    if "number" in action:
        return _flat("CHOOSE_NUMBER", action["number"])
    if "tile" in action:
        return _flat("CHOOSE_TILE", tile_index(action["tile"]))
    if "order" in action:
        if len(action["order"]) == 1:
            # One trigger alone is never ordered, so a single entry always means "this one goes on
            # next" out of a pool too big to order at once. A place in a list, so it is a number
            # -- and the space keeps its size, which is what keeps old checkpoints loadable.
            return _flat("CHOOSE_NUMBER", action["order"][0])
        return _flat("CHOOSE_ORDER", _order_ordinal(action["order"]))
    if "targets" in action:
        targets = action["targets"]
        if not targets:
            return _flat("CHOOSE_NO_TARGETS", 0)
        if len(targets) == 1:
            return _flat("CHOOSE_TARGET", slot_of(state, player, targets[0]))
        return _flat("CHOOSE_TARGETS_MULTI", _multi_ordinal(state, player, action))
    # A question with no answer to give still has to be answerable; `legal_answers` emits a bare
    # CHOOSE for it, and PASS's segment is the wrong home for something that is not a pass.
    return _flat("CHOOSE_NO_TARGETS", 0)


def _multi_ordinal(state: State, player: int, action: Action) -> int:
    """The one non-positional index in the space -- see the schema's comment on
    CHOOSE_TARGETS_MULTI. Its ordinal is a position in `legal_answers`' own enumeration, which is
    deterministic, so the same board always produces the same index."""
    from .. import legal_answers

    decision = state["pending"]["decision"]
    answers = legal_answers.answers(state, decision, player)
    multi = [a["action"] if "action" in a else a for a in answers]
    multi = [a for a in multi if a.get("type") == "CHOOSE" and len(a.get("targets", [])) > 1]
    for position, candidate in enumerate(multi):
        if candidate == action:
            if position >= _bounds()["multi_target_slots"]:
                raise Unencodable(f"multi-target answer {position} is beyond its bound")
            return position
    raise Unencodable("a multi-target answer the engine did not enumerate")


def _hand_slot(state: State, player: int, iid: str) -> int:
    pile = st.pile(state, player, "hand")
    try:
        return pile.index(iid)
    except ValueError as error:
        raise Unencodable(f"{iid} is not in the acting player's hand") from error


def _field_tile(state: State, iid: str) -> int:
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field":
        raise Unencodable(f"{iid} is not on the field")
    return tile_index(inst["tile"])


_ENCODERS = {
    "MOVE": _encode_move,
    "SUMMON": _encode_summon,
    "STRIKE": _encode_strike,
    "EAT_FRUIT": _encode_eat,
    "ACTIVATE": _encode_activate,
    "BUY": _encode_buy,
    "REFRESH": lambda s, p, a: _flat("REFRESH", a["slot"]),
    "BEGIN_STEP": lambda s, p, a: _flat("BEGIN_STEP", STEPS.index(a["step"])),
    "END_TURN": lambda s, p, a: _flat("END_TURN", 0),
    "PASS": lambda s, p, a: _flat("PASS", 0),
    "CHOOSE": _encode_choose,
}


# --- the mask, and reading an index back -------------------------------------------------------


def lookup(state: State, legal: list[Action]) -> dict[int, Action]:
    """`{index: envelope}` for everything on offer. Two offers landing on one index is a
    contract violation rather than a tie to break, so it raises."""
    out: dict[int, Action] = {}
    for envelope in legal:
        index = encode(state, envelope["player"], envelope["action"])
        if index in out and out[index] != envelope:
            raise Unencodable(
                f"index {index} names two different offers:\n  {out[index]}\n  {envelope}")
        out[index] = envelope
    return out


def mask(state: State, legal: list[Action]) -> list[bool]:
    """A boolean of `space_size()`, true exactly where an offer sits."""
    flags = [False] * space_size()
    for index in lookup(state, legal):
        flags[index] = True
    return flags


def decode(state: State, legal: list[Action], index: int) -> Action:
    """The offered envelope an index names. Raises if the index was not offered -- which the mask
    is there to prevent, so reaching it means the mask and the codec have come apart."""
    table = lookup(state, legal)
    if index not in table:
        raise Unencodable(f"index {index} was not offered in this state")
    return table[index]


__all__ = ["Unaddressable", "Unencodable", "decode", "encode", "layout", "lookup", "mask",
           "space_size"]
