"""The handful of numbers a person would look at first, handed to the network directly.

**Why this exists.** `tools/critic_probe.py` measured Harvester HP differential at 0.713 AUC and
both learned value heads below it -- 0.681 for PPO's, 0.668 for a net fitted on outcomes. A
subtraction beating a 10M-step network is not a statement about network capacity. It is a
statement about the INPUT.

`observation.py` does encode HP, but spatially: `planes[remaining_hp, y, x]` carries it on
whatever tile the card is standing on. So to compare two Harvesters' health a network must first
learn to find the `harvester` plane, locate the two ones in it, read the matching cells out of the
`remaining_hp` plane, and subtract -- from 8,349 mostly-zero inputs. That is a lot of machinery to
rediscover for a quantity a player reads off the table at a glance, and on 82k positions it did
not rediscover it.

**So this is a shortcut, not a replacement.** These scalars go alongside the full observation, not
instead of it. A beam ranks the CHILDREN of one position, and two children often differ only in
where a creature is standing -- which these numbers cannot see at all and the planes can. Dropping
the planes would trade the run-wide signal for the sibling signal, and the sibling signal is the
one the search is short of.

**Everything here is read from a VIEW.** Same rule as `analysis/quick_threat.py`: an evaluator
that reads a hidden zone makes an agent that cheats, and then the balance table measures the
cheat. The opponent's hand is a count here because a count is what the table shows.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .. import cards, effective, state as st

View = dict[str, Any]

#: Names in the order `encode` writes them, so a column can be identified when one turns out to
#: matter. Kept beside the code that fills them rather than in a doc that would drift.
NAMES = (
    "own_hp", "enemy_hp", "hp_diff",
    "own_root", "enemy_root",
    "own_hand", "enemy_hand", "own_deck", "enemy_deck",
    "own_creatures", "enemy_creatures",
    "own_attack", "enemy_attack", "attack_diff",
    "own_drained", "enemy_drained",
    "turn", "to_act",
)

#: Divisors, so every column lands roughly in [-1, 1]. The same reasoning as `observation._SCALE`:
#: a network fed a turn counter of 40 beside a flag of 1 spends its first epochs on the scale.
_SCALE = {
    "own_hp": 10.0, "enemy_hp": 10.0, "hp_diff": 10.0,
    "own_root": 10.0, "enemy_root": 10.0,
    "own_hand": 5.0, "enemy_hand": 5.0, "own_deck": 10.0, "enemy_deck": 10.0,
    "own_creatures": 5.0, "enemy_creatures": 5.0,
    "own_attack": 10.0, "enemy_attack": 10.0, "attack_diff": 10.0,
    "own_drained": 10.0, "enemy_drained": 10.0,
    "turn": 20.0, "to_act": 1.0,
}


def size() -> int:
    return len(NAMES)


def _count(side: dict[str, Any], zone: str) -> int:
    """A redacted zone is `{"hidden": True, "count": n}`; an own zone is still a list."""
    contents = side[zone]
    return contents["count"] if isinstance(contents, dict) else len(contents)


def encode(view: View) -> np.ndarray:
    """The scalars, from the perspective the view was built for."""
    me = view["perspective"]
    if me == "god":
        raise ValueError("value features must be read from a view, never the god state")
    them = st.opponent(me)

    raw: dict[str, float] = {
        "own_hp": float(effective.remaining_hp(view, st.harvester(view, me))),
        "enemy_hp": float(effective.remaining_hp(view, st.harvester(view, them))),
        "own_root": float(view["players"][me]["root"]),
        "enemy_root": float(view["players"][them]["root"]),
        "own_hand": float(_count(view["players"][me], "hand")),
        "enemy_hand": float(_count(view["players"][them], "hand")),
        "own_deck": float(_count(view["players"][me], "deck")),
        "enemy_deck": float(_count(view["players"][them], "deck")),
        "own_drained": float(_count(view["players"][me], "drained")),
        "enemy_drained": float(_count(view["players"][them], "drained")),
        "turn": float(view["turn"]),
        "to_act": 1.0 if view.get("active_player") == me else 0.0,
    }
    raw["hp_diff"] = raw["own_hp"] - raw["enemy_hp"]

    # Board presence, counted off the field rather than off a pile: a Fruit riding on a Consumer
    # shares its tile and is not a creature, and an attached card is not a body on the board.
    for side, prefix in ((me, "own"), (them, "enemy")):
        bodies = attack = 0
        for iid, inst in st.field(view):
            if inst["controller"] != side or inst.get("attached_to") is not None:
                continue
            if cards.is_type(inst["card_id"], "harvester"):
                continue
            bodies += 1
            attack += int((inst.get("effective") or {}).get("attack") or 0)
        raw[f"{prefix}_creatures"] = float(bodies)
        raw[f"{prefix}_attack"] = float(attack)
    raw["attack_diff"] = raw["own_attack"] - raw["enemy_attack"]

    return np.array([raw[name] / _SCALE[name] for name in NAMES], dtype=np.float32)
