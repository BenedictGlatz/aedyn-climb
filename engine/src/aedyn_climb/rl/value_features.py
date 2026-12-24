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

from .. import board, cards, effective, state as st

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
    "own_threat", "enemy_threat", "threat_diff",
    "own_at_risk", "enemy_at_risk",
    "closing",
    "turn", "to_act",
)

#: The set as it stood before the reach block, kept so a net fitted on it can still be LOADED.
#: A saved net stores its input width and nothing about which columns produced it, so the width is
#: the only thing that can identify the feature set -- see `value_net.scalar_names_for`. Without
#: this, adding a column silently bricks every earlier net, `value3.pt` included, which is the one
#: the search currently runs on.
LEGACY_NAMES = (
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
    "own_threat": 10.0, "enemy_threat": 10.0, "threat_diff": 10.0,
    "own_at_risk": 5.0, "enemy_at_risk": 5.0,
    "closing": 6.0,
    "turn": 20.0, "to_act": 1.0,
}

#: The columns `_reach` produces, so a caller asking only for legacy columns can skip it.
_REACH_NAMES = frozenset(("own_threat", "enemy_threat", "threat_diff",
                          "own_at_risk", "enemy_at_risk", "closing"))

#: Chebyshev distance across the whole board, used when a side has no creature to measure from --
#: "as far away as it is possible to be" rather than zero, which would read as touching.
_FAR = 6


def size(names: tuple[str, ...] | None = None) -> int:
    return len(names or NAMES)


def _count(side: dict[str, Any], zone: str) -> int:
    """A redacted zone is `{"hidden": True, "count": n}`; an own zone is still a list."""
    contents = side[zone]
    return contents["count"] if isinstance(contents, dict) else len(contents)


def _reach(view: View, me: int, them: int) -> dict[str, float]:
    """What each side can hit, and how close the fight is.

    **The six numbers a MOVE changes, and the reason this exists.** The other eighteen scalars are
    blind to movement: two children of one position that differ only by where a creature is
    standing are identical in every one of them, so the critic had to read that difference out of
    8,349 mostly-zero planes -- which is the exact failure that made the HP scalars necessary in
    the first place. `critic_probe.py` measured the consequence: the critic's spread between the
    children of one position is 0.125 of its spread across a whole run, so it separates a won game
    from a lost one and cannot separate two moves.

    * `own_threat` / `enemy_threat` -- total attack of the unexhausted cards that can reach the
      opposing Harvester right now. This is what a sidestep onto a diagonal changes, and it went
      from invisible to explicit.
    * `own_at_risk` / `enemy_at_risk` -- how many of each side's bodies stand where one enemy
      strike would kill them. The same "one attacker whose attack is at least the remaining HP"
      test `analysis/exposure.py` scores a policy on, so the feature and the metric agree.
    * `closing` -- Chebyshev distance from the nearest own body to the enemy Harvester. Whether the
      fight is approaching or stalling, which nothing else here can express.

    **Pure geometry off `effective.covered_tiles`** -- the engine's own reach, the same call the
    threat planes and the exposure probe make, so this cannot disagree with the rules about what
    reaches what. Read from a VIEW like everything else in this module; an evaluator that read a
    hidden zone would make an agent that cheats.

    **Cost, because it is not free.** One pass over the field, one pattern read per card, which is
    the same work `rl/threat.py` already does for the planes -- so an encode now pays it twice.
    Measured on a seven-card mid-game board: this module went from a handful of dictionary lookups
    to 0.152 ms, against `observation.encode`'s 0.331 ms, so a full encode is about 42% dearer.
    A beam child costs roughly 1.65 ms all in, of which the observation is about a third, so the
    search pays about 8% more per child. Tolerable, and if it ever bites the fix is to compute
    coverage once in `value_net.encode` and hand it to both halves rather than to drop the
    features.
    """
    harvesters = {side: st.harvester(view, side) for side in (me, them)}
    tiles = {}
    for side, iid in harvesters.items():
        inst = st.find(view, iid)
        tiles[side] = inst["tile"] if inst is not None and inst["zone"] == "field" else None

    threat = {me: 0.0, them: 0.0}
    lethal_cover: dict[int, list[tuple[int, int, int]]] = {me: [], them: []}
    bodies: dict[int, list[tuple[str, dict]]] = {me: [], them: []}

    for iid, inst in st.field(view):
        if inst.get("attached_to") is not None:
            continue
        side = inst["controller"]
        attack = int((inst.get("effective") or {}).get("attack") or 0)
        if not cards.is_type(inst["card_id"], "harvester"):
            bodies.setdefault(side, []).append((iid, inst))
        target_tile = tiles.get(st.opponent(side))
        covered = effective.covered_tiles(view, iid) if attack else []
        for tile in covered:
            if target_tile is not None and board.same_tile(tile, target_tile):
                threat[side] = threat.get(side, 0.0) + attack
            lethal_cover.setdefault(side, []).append((tile["x"], tile["y"], attack))

    at_risk = {}
    for side in (me, them):
        cover = lethal_cover.get(st.opponent(side), [])
        count = 0
        for iid, inst in bodies.get(side, []):
            hp = effective.remaining_hp(view, iid)
            spot = (inst["tile"]["x"], inst["tile"]["y"])
            if hp > 0 and any(x == spot[0] and y == spot[1] and attack >= hp
                              for x, y, attack in cover):
                count += 1
        at_risk[side] = float(count)

    closing = float(_FAR)
    if tiles.get(them) is not None and bodies.get(me):
        closing = float(min(max(abs(inst["tile"]["x"] - tiles[them]["x"]),
                                abs(inst["tile"]["y"] - tiles[them]["y"]))
                            for _iid, inst in bodies[me]))
    return {
        "own_threat": threat.get(me, 0.0),
        "enemy_threat": threat.get(them, 0.0),
        "threat_diff": threat.get(me, 0.0) - threat.get(them, 0.0),
        "own_at_risk": at_risk[me],
        "enemy_at_risk": at_risk[them],
        "closing": closing,
    }


def encode(view: View, names: tuple[str, ...] | None = None) -> np.ndarray:
    """The scalars, from the perspective the view was built for.

    `names` selects the column set, defaulting to the current one. `LEGACY_NAMES` reproduces the
    eighteen that existed before the reach block, so a net fitted then still gets the input it was
    trained on rather than six columns it has never seen.
    """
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
    if any(name in _REACH_NAMES for name in (names or NAMES)):
        # Skipped entirely for the legacy set, so loading an old net costs what it always did.
        raw.update(_reach(view, me, them))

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

    return np.array([raw[name] / _SCALE[name] for name in (names or NAMES)], dtype=np.float32)
