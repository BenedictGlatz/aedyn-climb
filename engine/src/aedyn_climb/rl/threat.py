"""Threat geometry, as three feature planes.

Split out of `observation.py` only to keep that file under the 300-line limit; the plane NAMES stay
in `observation.BASE_PLANES`, because their order is the checkpoint contract and a contract should
be readable in one place.

**Why the planes exist.** A recorded self-play game showed the agent walking a Harvester on 2 HP
onto a tile a 2-attack Chomper covered -- with the Chomper on 0 Movement, so standing still was
safe. Every other board plane describes what is STANDING on a tile. None described what reaches
it. Attack and movement were encoded as numbers on the attacker's own tile, but reach is a
per-card pattern turned by that card's `facing`, and neither the pattern nor the facing was
encoded at all, so "am I inside that thing's range?" was not derivable from the observation
however long a network looked at it. The human at the terminal board has had these marks since
Phase 4 (`text/board.py:threatened`).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .. import effective

View = dict[str, Any]


def fill(view: View, planes: np.ndarray, index: dict[str, int], own: int,
         attack_scale: float) -> None:
    """Write `covered_by_own`, `covered_by_enemy` and `incoming_attack` into `planes`.

    Asked of `effective.covered_tiles` -- the engine's own geometry, the same call the terminal
    renderer and the exposure probe make -- rather than reimplemented from `attack_pattern` and
    `facing` here. That keeps `observation.py`'s rule intact: no rule is COMPUTED in the encoder.
    An exhausted card projects no range (Q32) and `attack_pattern` already returns empty for one,
    so tapped attackers drop out of these planes with no special case -- which is exactly what a
    policy deciding whether a tile is safe needs to know.

    `incoming_attack` is the strongest single enemy attack reaching a tile, not the sum. Weighed
    against the `remaining_hp` plane it then asks the same question the exposure probe scores a
    policy on -- would ONE strike kill what stands here -- and two attackers that must both
    connect is a line the defender gets a response window to answer.
    """
    incoming = index["incoming_attack"]
    for iid, inst in view["instances"].items():
        if inst["zone"] != "field" or inst.get("attached_to") is not None:
            continue
        mine = inst["controller"] == own
        plane = index["covered_by_own" if mine else "covered_by_enemy"]
        attack = (inst.get("effective") or {}).get("attack", 0)
        for tile in effective.covered_tiles(view, iid):
            y, x = tile["y"], tile["x"]
            planes[plane, y, x] = 1.0
            if not mine:
                planes[incoming, y, x] = max(planes[incoming, y, x], attack / attack_scale)
