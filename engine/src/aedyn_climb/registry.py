"""The keyword registry, as the engine reads it.

`shared/protocol/keywords.json` is the source of truth for the words (its own README says so), so
the engine loads it rather than restating any of it. Two things are read: which trigger a keyword
fires on, and which keywords are live in v1 -- a card naming a `reserved` keyword is a card the
engine must not silently do nothing about.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
REGISTRY_PATH = REPO_ROOT / "shared" / "protocol" / "keywords.json"


@lru_cache(maxsize=1)
def registry() -> dict[str, Any]:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _by_id() -> dict[str, dict[str, Any]]:
    return {entry["id"]: entry for entry in registry()["keywords"]}


def entry(keyword: str) -> dict[str, Any] | None:
    return _by_id().get(keyword)


def trigger_of(keyword: str) -> str | None:
    """Which board event a keyword fires on. `None` for the ones that are not triggers at all --
    Taunt, Fly and Swift are flags the legality, movement and summon code read, and forcing them
    into a trigger would be a lie about when they happen. Symbiosis is `None` too, for the
    opposite reason: it is a continuous condition rather than an event."""
    found = entry(keyword)
    return found["trigger"] if found else None


def vocabulary(name: str) -> list[str]:
    return registry()["vocabularies"][name]


def status(keyword: str) -> str | None:
    found = entry(keyword)
    return found["status"] if found else None
