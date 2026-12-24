"""What a policy sees: the per-player view, as numbers.

**Built from `game.view(state, player)` and nothing else.** Phase 4 made that a rule for the bots
-- "the bots read the per-player view, not full state, so 10k games double as a redaction test" --
and it is what found the Scout bug. A policy that could read a hidden hand would train against
information no player has, and every balance number it produced would be about a game nobody is
playing.

**Agent-relative, like the action space.** `own` is the perspective the view was built for, so one
policy plays both seats. The board itself is never mirrored: tile (x, y) is the same tile for both
players, exactly as the 3D client decided in step 6, and for the same reason -- a mirror is
invisible on a near-symmetric opening and is the bug class Phase 4 found by eye.

**No rule is computed here.** Effective attack and remaining HP come off `instance.effective`,
which protocol 2.5 put on the wire precisely because summing modifiers outside the engine is
holding a rule (hard rule 1). The same discipline the client obeys applies to a policy.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .. import board, cards, effective
from . import threat
from .slots import tile_index

View = dict[str, Any]

#: Per-tile planes that are not keywords. Order is the contract; append, never insert.
#:
#: The last three are **threat geometry**, added after a recorded game showed the agent walking a
#: Harvester on 2 HP onto a tile a 0-Movement Chomper covered. Everything before them describes
#: what is standing on a tile; nothing described what *reaches* it. Attack and movement were on
#: the board as numbers, but reach is a per-card pattern turned by the card's `facing`, and
#: neither the pattern nor the facing was encoded at all -- so "am I inside that thing's range?"
#: was not derivable from the observation however long a network looked at it. The human at the
#: terminal board has had these marks since Phase 4 (`text/board.py:threatened`).
BASE_PLANES = (
    "own", "enemy", "harvester",
    "attack", "remaining_hp", "max_hp", "damage", "movement",
    "exhausted", "moved", "struck", "summoned_this_turn", "moved_by_effect", "carries_fruit",
    "covered_by_own", "covered_by_enemy", "incoming_attack",
)

#: Scales. A plane is roughly 0..1 so no single feature dominates the first layer; they are
#: deliberately round numbers rather than measured maxima, because a scale that moves when a card
#: changes would silently invalidate every checkpoint trained before it.
_SCALE = {"attack": 10.0, "remaining_hp": 10.0, "max_hp": 10.0, "damage": 10.0, "movement": 5.0,
          "incoming_attack": 10.0}

PHASES = ("PREPARATION", "ACTION", "END")
STEPS = ("movement", "summon", "strike")
DECISION_KINDS = ("RESPOND", "ORDER_TRIGGERS", "CHOOSE_TARGETS", "CHOOSE_TILE",
                  "CHOOSE_NUMBER", "CHOOSE_CONSUMER")

_CARD_IDS: tuple[str, ...] | None = None
_KEYWORDS: tuple[str, ...] | None = None


def card_ids() -> tuple[str, ...]:
    """Every card, in one fixed order. Sorted rather than listed, so adding a card cannot put the
    set into an order that depends on how the files happened to be read."""
    global _CARD_IDS
    if _CARD_IDS is None:
        _CARD_IDS = tuple(sorted(card["id"] for card in cards.card_index()))
    return _CARD_IDS


def keyword_planes() -> tuple[str, ...]:
    """The keywords a card can actually have, DERIVED from the set rather than listed.

    Three sources, and missing any one of them would leave a plane permanently zero: the words a
    card prints in `keywords`, the ones implied by printing a keyword's row (Craxolobster prints
    `Lie in Wait:` without repeating the word -- the bug Phase 3 found), and the ones another card
    can hand out with `GRANT_KEYWORD`.
    """
    global _KEYWORDS
    if _KEYWORDS is None:
        found: set[str] = set()
        for card in cards.card_index():
            found |= set(card.get("keywords") or [])
            found |= effective._implied_by_effects(card["id"])
            found |= _granted_by(card)
        _KEYWORDS = tuple(sorted(found))
    return _KEYWORDS


def _granted_by(node: Any) -> set[str]:
    if isinstance(node, dict):
        found: set[str] = set()
        if node.get("effect") == "GRANT_KEYWORD":
            keyword = node.get("params", {}).get("keyword")
            if isinstance(keyword, str):
                found.add(keyword)
        for value in node.values():
            found |= _granted_by(value)
        return found
    if isinstance(node, list):
        found = set()
        for value in node:
            found |= _granted_by(value)
        return found
    return set()


def plane_names() -> tuple[str, ...]:
    return BASE_PLANES + tuple(f"kw:{name}" for name in keyword_planes())


def board_shape() -> tuple[int, int, int]:
    return len(plane_names()), board.BOARD_HEIGHT, board.BOARD_WIDTH


def board_planes(view: View) -> np.ndarray:
    """The 5x6 feature planes. Channel-first, so a convolutional trunk is a change of policy
    rather than a change of encoding."""
    names = plane_names()
    index = {name: position for position, name in enumerate(names)}
    planes = np.zeros(board_shape(), dtype=np.float32)
    own = view["perspective"]
    keywords = keyword_planes()

    for iid, inst in view["instances"].items():
        if inst["zone"] != "field":
            continue
        tile = inst["tile"]
        y, x = tile["y"], tile["x"]
        if inst.get("attached_to") is not None:
            planes[index["carries_fruit"], y, x] = 1.0
            continue
        planes[index["own" if inst["controller"] == own else "enemy"], y, x] = 1.0
        if cards.is_type(inst["card_id"], "harvester"):
            planes[index["harvester"], y, x] = 1.0
        stats = inst.get("effective") or {}
        for stat in ("attack", "remaining_hp", "max_hp", "movement"):
            planes[index[stat], y, x] = stats.get(stat, 0) / _SCALE[stat]
        planes[index["damage"], y, x] = inst.get("damage", 0) / _SCALE["damage"]
        planes[index["exhausted"], y, x] = float(inst.get("exhausted", False))
        planes[index["moved"], y, x] = float(inst.get("moved_this_turn", False))
        planes[index["struck"], y, x] = float(bool(inst.get("attacks_used", 0)))
        planes[index["summoned_this_turn"], y, x] = float(inst.get("summoned_this_turn", False))
        planes[index["moved_by_effect"], y, x] = float(
            inst.get("moved_by_effect_this_turn", False))
        for keyword in effective.keywords(view, iid):
            plane = index.get(f"kw:{keyword}")
            if plane is not None:
                planes[plane, y, x] = 1.0

    threat.fill(view, planes, index, own, _SCALE["incoming_attack"])
    return planes


# --- the vector half ---------------------------------------------------------------------------


def _one_hot(card_id: str | None) -> np.ndarray:
    out = np.zeros(len(card_ids()) + 1, dtype=np.float32)
    if card_id is None:
        return out
    try:
        out[card_ids().index(card_id)] = 1.0
    except ValueError:
        pass
    out[-1] = 1.0  # the slot is occupied at all
    return out


def _hand(view: View) -> np.ndarray:
    """Per SLOT, not as a bag of cards. The action space names a card in hand by its slot, so a
    policy that knew only which cards it held could not tell which index summons which."""
    from .slots import spec

    limit = spec()["bounds"]["hand_slots"]
    pile = view["players"][view["perspective"]]["hand"]
    rows = [_one_hot(view["instances"][iid]["card_id"] if iid in view["instances"] else None)
            for iid in pile[:limit]]
    rows += [_one_hot(None)] * (limit - len(rows))
    return np.concatenate(rows)


def _observation_row(view: View, seat: int) -> np.ndarray:
    """One Observation row, with the price THIS seat would pay.

    `prices` is on the wire (protocol 2.4) because once the number on the card and the number you
    pay come apart, which one applies is a rule. The encoder reads it for the same reason the
    client prints it and works nothing out.
    """
    own = view["perspective"]
    root = view["players"][own]["root"]
    rows = []
    for slot in range(3):
        iid = view["players"][seat]["observation"][slot]
        card_id = view["instances"][iid]["card_id"] if iid and iid in view["instances"] else None
        price = view["prices"][seat][slot]
        rows.append(np.concatenate([
            _one_hot(card_id),
            np.array([(price or 0) / 10.0, float(price is not None and root >= price)],
                     dtype=np.float32),
        ]))
    return np.concatenate(rows)


def _scalars(view: View) -> np.ndarray:
    own = view["perspective"]
    foe = 1 - own
    me, them = view["players"][own], view["players"][foe]
    values = [
        me["root"] / 20.0, them["root"] / 20.0,
        len(me["deck"]) / 40.0, len(me["drained"]) / 60.0, len(me["decay"]) / 20.0,
        len(them["deck"]) / 40.0, len(them["drained"]) / 60.0, len(them["decay"]) / 20.0,
        len(view["aedyn"]) / 80.0,
        view["turn"] / 100.0,
        float(view["active_player"] == own),
        float(me["refresh_used"]),
    ]
    values += [float(view["phase"] == phase) for phase in PHASES]
    values += [float(me["open_step"] == step) for step in STEPS]
    values += [float(me["open_step"] is None)]
    values += [float(me["steps_used"][step]) for step in STEPS]
    return np.array(values, dtype=np.float32)


def _pending(view: View) -> np.ndarray:
    """The chain, which is where a policy's timing decisions live. Without it a RESPOND window
    looks exactly like an ordinary turn with fewer options."""
    own = view["perspective"]
    pending = view["pending"]
    decision = pending["decision"]
    values = [
        len(pending["chain"]) / 5.0,
        len(pending["triggers"]) / 5.0,
        float(decision is not None),
        float(decision is not None and decision.get("player") == own),
        float(pending["priority"] == own),
    ]
    kind = decision["kind"] if decision else None
    values += [float(kind == name) for name in DECISION_KINDS]
    return np.array(values, dtype=np.float32)


def vector(view: View) -> np.ndarray:
    own = view["perspective"]
    return np.concatenate([
        _hand(view),
        _observation_row(view, own),
        _observation_row(view, 1 - own),
        _scalars(view),
        _pending(view),
    ])


def encode(view: View) -> np.ndarray:
    """The whole observation, flat.

    Flat rather than a Dict of board and vector because the board is 5x6: too small for the
    convolutional trunks the usual policies ship with, so an MLP over the concatenation is the
    honest starting point. `board_planes` stays separate so putting a small conv trunk on it later
    is a change of POLICY and not of encoding -- the checkpoints would not transfer either way,
    which is the thing worth being deliberate about.
    """
    return np.concatenate([board_planes(view).reshape(-1), vector(view)])


def size() -> int:
    total = 1
    for axis in board_shape():
        total *= axis
    return total + _VECTOR_SIZE()


def _VECTOR_SIZE() -> int:
    from .. import game

    global _VEC
    if _VEC is None:
        probe = game.view(game.new_game(1, ("nobb_apprentice", "bronn"), 0), 0)
        _VEC = int(vector(probe).shape[0])
    return _VEC


_VEC: int | None = None
