"""The card set, as the engine reads it.

`shared/cards/` is the source of truth (CLAUDE.md hard rule 2), so this module does nothing but
load it and answer questions about a card *type* -- never about a card in a game, which is an
instance and lives in the state.

The index is cached at module level and never mutated. That is not the "hidden mutable global"
hard rule 4 forbids: the card set is content, identical for every game, and threading it through
every selector and predicate as a parameter would put a card lookup in the signature of half the
engine. `load_cards()` exists so a test can build an index over a fabricated set.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

REPO_ROOT = Path(__file__).resolve().parents[3]
CARDS_DIR = REPO_ROOT / "shared" / "cards"

Card = dict[str, Any]


class CardIndex:
    """Every card in the set, by id. Read-only."""

    def __init__(self, cards: dict[str, Card]) -> None:
        self._cards = cards

    def __getitem__(self, card_id: str) -> Card:
        return self._cards[card_id]

    def __contains__(self, card_id: object) -> bool:
        return card_id in self._cards

    def __iter__(self) -> Iterator[Card]:
        return iter(self._cards.values())

    def __len__(self) -> int:
        return len(self._cards)

    def get(self, card_id: str) -> Card | None:
        return self._cards.get(card_id)

    def of_source(self, source: str) -> list[Card]:
        return [c for c in self._cards.values() if c["source"] == source]


def load_cards(directory: Path | None = None) -> CardIndex:
    """Read every card JSON under `directory`. One file per card, and the folder layout is a
    function of `source` and `type` (shared/cards/README.md) -- so nothing here needs to know
    which folder a card came out of."""
    directory = directory or CARDS_DIR
    cards: dict[str, Card] = {}
    for path in sorted(directory.rglob("*.json")):
        card = json.loads(path.read_text(encoding="utf-8"))
        cards[card["id"]] = card
    return CardIndex(cards)


@lru_cache(maxsize=1)
def card_index() -> CardIndex:
    return load_cards()


def card(card_id: str) -> Card:
    return card_index()[card_id]


# --- questions about a card type -----------------------------------------------------------


def is_tribe(card_id: str, tribe: str) -> bool:
    """Q6: a tribe is a word in the card's NAME -- readable straight off the printed card. The
    engine matches the stable id instead, which is what keeps tribe membership working in any
    locale; a translator's job is to keep the word visible on the face (CLAUDE.md, i18n)."""
    return tribe.lower() in card_id.split("_")


def printed_keywords(card_id: str) -> tuple[str, ...]:
    """The bare words on the frame. Keywords printed *with* an effect after them live in
    `effects` instead and are not repeated here (effect-model.md)."""
    return tuple(card(card_id)["keywords"])


def effects(card_id: str) -> list[dict[str, Any]]:
    return card(card_id)["effects"]


def base_stat(card_id: str, stat: str) -> int:
    """A Fruit has no stats at all, which is not the same as having zeroes -- but every caller
    that asks a Fruit for its attack is asking a question about combat, and 0 is the answer that
    keeps it out of the fight."""
    stats = card(card_id)["stats"]
    return 0 if stats is None else stats[stat]


def is_type(card_id: str, card_type: str) -> bool:
    """The card's printed `type`, exactly. Use `is_creature` for the rules question."""
    return card(card_id)["type"] == card_type


def is_creature(card_id: str) -> bool:
    """**A token is a sub-category of creature** (Q58), so anything that asks about creatures
    means tokens too: a board wipe over enemy creatures takes a Shieldog, Venomous kills one, and
    Lie in Wait fires when one steps into range.

    The `type` field keeps `token` as its own word, because a token *is* different -- it is
    created rather than drawn, and it enters no zone when it leaves the field (Q20). What it is
    not is a different kind of body on the board.
    """
    return card(card_id)["type"] in ("creature", "token")


def transformation(card_id: str) -> dict[str, Any] | None:
    """Only a Harvester carries one, and only its base form has a non-null value."""
    return card(card_id).get("transformation")
