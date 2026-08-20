"""The canonical expansion of a keyword printed as a bare word.

`effect-model.md` puts a keyword in one of two places on a card, decided by whether it takes a
payload. A keyword printed *with* an effect after it -- `Strike: …`, `Lie in Wait: …` -- is
written out as an effect record carrying that keyword's trigger, and the payload is the atoms. A
keyword printed as a **bare word** is in `keywords`, and the card gains the keyword's canonical
effect from `shared/protocol/effect_shapes.json`.

So `Strike: Exhaust the attacked creature` and the bare word `Conqueror` are the same kind of
object; only the printing differs. This module is the second half of that sentence -- without it
Chomper's printed `Conqueror` would be a word the engine never ran.

Not every keyword has a shape and none is missing: Taunt, Fly, Swift, Blind Spot and Venomous
have none and need none. They are flags the legality, movement and combat code read, and forcing
them into a trigger would be a lie about when they happen.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
SHAPES_PATH = REPO_ROOT / "shared" / "protocol" / "effect_shapes.json"


@lru_cache(maxsize=1)
def _shapes() -> dict[str, dict[str, Any]]:
    document = json.loads(SHAPES_PATH.read_text(encoding="utf-8"))
    return {keyword: entry["effect"] for keyword, entry in document["shapes"].items()}


def shape_of(keyword: str) -> dict[str, Any] | None:
    return _shapes().get(keyword)


def keywords_with_shapes() -> frozenset[str]:
    return frozenset(_shapes())
