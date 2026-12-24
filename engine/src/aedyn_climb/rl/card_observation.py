"""What a policy sees, with every visible card NAMED.

`observation.py` describes what stands on a tile -- attack, HP, keywords, reach -- and never says
which card it is. Checked by swapping cards on one tile: Doralu, Eery, Ember and Frost encode
exactly like their own Root-Induced forms, and Butch exactly like Bronn's. A policy cannot learn
what a card's effect is worth if it cannot tell the card is there. It also reports every hidden
pile as the same size, because it takes `len()` of the `{"hidden", "count"}` record.

**This sits beside the old encoder rather than replacing it.** Every checkpoint so far was trained
on the old numbers, both mistakes included, and they stay useful as opponents and as the baseline
the new network has to beat. `networks.py` decides which encoder a checkpoint gets.

Cards are written as one integer per slot (0 is "nothing, or not visible") and the network looks
the integer up in a learned table. The slots are the ones the action space names cards by, so "the
card in slot 63" means the same thing in the input and in the output.

The two rules of `observation.py` hold here too: built from the player's view and nothing else,
and no game rule is computed.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import numpy as np

from . import observation as obs
from .slots import offsets, sizes, space_size, tile_index

View = dict[str, Any]

FACINGS = ("N", "E", "S", "W")
FRAME_KINDS = ("EFFECT", "MOVE", "SUMMON", "STRIKE")

#: Effects waiting to resolve that get a row each: the one asking the open question, the top of
#: the chain, and the triggers queued behind it. Longer queues are cut; the pending block still
#: carries their true length.
CHAIN_ROWS, TRIGGER_ROWS = 3, 4
FRAME_ROWS = 1 + CHAIN_ROWS + TRIGGER_ROWS
EFFECT_SLOTS = 8
#: card, effect index one-hot, kind one-hot, is it mine, x, y, how many targets are locked in.
FRAME_WIDTH = 1 + EFFECT_SLOTS + len(FRAME_KINDS) + 4

#: Counts and flags in `_scalars`, before the phase and step one-hots.
_COUNTS = 13
SCALARS = _COUNTS + len(obs.PHASES) + 2 * len(obs.STEPS) + 1
PENDING = 5 + len(obs.DECISION_KINDS) + 2
PRICES = 12
TILES = 30


@lru_cache(maxsize=1)
def card_numbers() -> dict[str, int]:
    """Card id to its number. From 1, so that 0 can mean an empty slot."""
    return {card_id: number for number, card_id in enumerate(obs.card_ids(), start=1)}


def plane_count() -> int:
    return obs.board_shape()[0] + len(FACINGS)


@lru_cache(maxsize=1)
def layout() -> dict[str, slice]:
    """Where each block sits in the flat vector. The network reads this instead of repeating it."""
    blocks = {"planes": plane_count() * TILES, "scalars": SCALARS, "pending": PENDING,
              "prices": PRICES, "frames": FRAME_ROWS * FRAME_WIDTH, "slots": space_size()}
    out: dict[str, slice] = {}
    start = 0
    for name, width in blocks.items():
        out[name] = slice(start, start + width)
        start += width
    return out


def size() -> int:
    return layout()["slots"].stop


def count(zone: Any) -> int:
    """How many cards a zone holds, hidden or not. `len()` of a hidden zone is always 2."""
    return zone["count"] if isinstance(zone, dict) else len(zone)


def _number(view: View, iid: str | None) -> int:
    inst = view["instances"].get(iid) if iid else None
    return card_numbers().get(inst["card_id"], 0) if inst else 0


def _planes(view: View) -> np.ndarray:
    facing = np.zeros((len(FACINGS), *obs.board_shape()[1:]), dtype=np.float32)
    for inst in view["instances"].values():
        if inst["zone"] == "field" and inst.get("attached_to") is None:
            facing[FACINGS.index(inst["facing"]), inst["tile"]["y"], inst["tile"]["x"]] = 1.0
    return np.concatenate([obs.board_planes(view), facing]).reshape(-1)


def _slots(view: View) -> np.ndarray:
    """The card number in every slot the action space can name."""
    out = np.zeros(space_size(), dtype=np.float32)
    start, room = offsets(), sizes()
    for iid, inst in view["instances"].items():
        if inst["zone"] == "field":
            region = "attached" if inst.get("attached_to") is not None else "field"
            out[start[region] + tile_index(inst["tile"])] = _number(view, iid)

    own = view["perspective"]
    piles = {"own_hand": (own, "hand"),
             "own_observation": (own, "observation"),
             "opponent_observation": (1 - own, "observation"),
             "own_drained": (own, "drained"), "opponent_drained": (1 - own, "drained"),
             "own_decay": (own, "decay"), "opponent_decay": (1 - own, "decay")}
    for region, (seat, zone) in piles.items():
        # `aedyn_top` is left out on purpose: the view hides the Aedyn, so there is nothing to say.
        for position, iid in enumerate(view["players"][seat][zone][:room[region]]):
            out[start[region] + position] = _number(view, iid)
    return out


def _scalars(view: View) -> np.ndarray:
    own = view["perspective"]
    me, them = view["players"][own], view["players"][1 - own]
    values = [
        me["root"] / 20.0, them["root"] / 20.0,
        count(me["deck"]) / 40.0, count(me["drained"]) / 60.0, count(me["decay"]) / 20.0,
        count(them["deck"]) / 40.0, count(them["drained"]) / 60.0, count(them["decay"]) / 20.0,
        count(them["hand"]) / 10.0,
        count(view["aedyn"]) / 80.0,
        view["turn"] / 100.0,
        float(view["active_player"] == own),
        float(me["refresh_used"]),
    ]
    values += [float(view["phase"] == phase) for phase in obs.PHASES]
    values += [float(me["open_step"] == step) for step in obs.STEPS]
    values += [float(me["open_step"] is None)]
    values += [float(me["steps_used"][step]) for step in obs.STEPS]
    return np.array(values, dtype=np.float32)


def _pending(view: View) -> np.ndarray:
    """The old block, plus the range of a CHOOSE_NUMBER question."""
    decision = view["pending"]["decision"] or {}
    bounds = np.array([(decision.get("min") or 0) / 10.0, (decision.get("max") or 0) / 10.0],
                      dtype=np.float32)
    return np.concatenate([obs._pending(view), bounds])


def _prices(view: View) -> np.ndarray:
    """Price and "can I pay it now" for the six Observation slots, own row first."""
    own = view["perspective"]
    root = view["players"][own]["root"]
    out = []
    for seat in (own, 1 - own):
        for price in view["prices"][seat]:
            out += [(price or 0) / 10.0, float(price is not None and root >= price)]
    return np.array(out, dtype=np.float32)


def _frame(view: View, frame: dict[str, Any] | None) -> np.ndarray:
    out = np.zeros(FRAME_WIDTH, dtype=np.float32)
    if frame is None:
        return out
    out[0] = _number(view, frame["source"])
    effect = frame.get("effect_index")
    if effect is not None and effect < EFFECT_SLOTS:
        out[1 + effect] = 1.0
    out[1 + EFFECT_SLOTS + FRAME_KINDS.index(frame["kind"])] = 1.0
    source = view["instances"].get(frame["source"]) or {}
    # Column and row count from 1, so that (0, 0) can only mean "not on the board".
    tile = source.get("tile") if source.get("zone") == "field" else None
    out[-4:] = (float(frame.get("resolver") == view["perspective"]),
                (tile["x"] + 1) / 5.0 if tile else 0.0,
                (tile["y"] + 1) / 6.0 if tile else 0.0,
                len(frame.get("chosen_targets") or []) / 5.0)
    return out


def _frames(view: View) -> np.ndarray:
    """What is about to happen, and which card is asking. Without this row a policy choosing a
    target cannot know what the target is being chosen FOR."""
    pending = view["pending"]
    chain, decision = pending["chain"], pending["decision"] or {}
    waiting = decision.get("frame")
    asking = chain[waiting] if waiting is not None and waiting < len(chain) else None
    # A chain resolves from the back, so its top is its end.
    top = list(reversed(chain))[:CHAIN_ROWS]
    triggers = pending["triggers"][:TRIGGER_ROWS]
    rows = [asking]
    rows += top + [None] * (CHAIN_ROWS - len(top))
    rows += triggers + [None] * (TRIGGER_ROWS - len(triggers))
    return np.concatenate([_frame(view, row) for row in rows])


def encode(view: View) -> np.ndarray:
    return np.concatenate([_planes(view), _scalars(view), _pending(view), _prices(view),
                           _frames(view), _slots(view)])


__all__ = ["card_numbers", "count", "encode", "layout", "size"]
