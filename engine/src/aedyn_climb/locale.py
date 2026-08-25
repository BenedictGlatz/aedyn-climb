"""Resolving a display string from a key.

`CLAUDE.md`'s i18n rule is a constraint rather than a framework: **no user-facing string is
hardcoded**. The text renderer is the first thing in the project that shows words to a person, so
it is the first thing that has to obey it -- card names come from each card's `name_key`, keyword
names from the registry, and the renderer's own labels from `ui.*` keys added alongside them.

A missing key raises. That is deliberate and slightly uncomfortable: a renderer that quietly
prints `ui.action.strike` ships a broken string, and one that raises fails a test instead. The
Phase 4 harness therefore renders a board only when it is about to report a crash anyway.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import cards, registry

REPO_ROOT = Path(__file__).resolve().parents[3]
LOCALES_DIR = REPO_ROOT / "shared" / "locales"

#: The locale the engine renders in. The client will carry the player's choice; nothing in the
#: engine's own output is worth a per-call parameter, so this is a module default.
DEFAULT_LANGUAGE = "en"


@lru_cache(maxsize=4)
def strings(language: str = DEFAULT_LANGUAGE) -> dict[str, str]:
    """Every string in one locale file, by key. `$comment` is metadata, not a string."""
    raw = json.loads((LOCALES_DIR / f"{language}.json").read_text(encoding="utf-8"))
    return {key: value for key, value in raw.items() if not key.startswith("$")}


def text(key: str, language: str = DEFAULT_LANGUAGE, **fields: object) -> str:
    """The string behind `key`, with `{placeholders}` filled in.

    Placeholders rather than concatenation, because word order is exactly what differs between
    the two target locales -- German puts the verb where English does not.
    """
    table = strings(language)
    if key not in table:
        raise KeyError(f"no string for {key!r} in {language}")
    return table[key].format(**fields) if fields else table[key]


def card_name(card_id: str, language: str = DEFAULT_LANGUAGE) -> str:
    """A card's printed name. Read through its `name_key`, never stored on the card."""
    return text(cards.card(card_id)["name_key"], language)


def card_subtitle(card_id: str, language: str = DEFAULT_LANGUAGE) -> str | None:
    """A card's epithet -- the second line of the frame's name bar -- or None if it has none.

    The one lookup here that does NOT raise on a missing key, because most cards genuinely have
    no subtitle: only the twenty-four Harvesters carry one. A card without a `subtitle_key` is
    saying so, which is different from a card whose key points at nothing -- and that second case
    still raises, from `text()`.
    """
    key = cards.card(card_id).get("subtitle_key")
    return None if key is None else text(key, language)


def keyword_name(keyword: str, language: str = DEFAULT_LANGUAGE) -> str:
    entry = registry.entry(keyword)
    if entry is None:
        raise KeyError(f"no keyword {keyword!r} in the registry")
    return text(entry["name_key"], language)
