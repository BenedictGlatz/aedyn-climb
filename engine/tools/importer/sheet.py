"""Read the First Set sheet into one record per distinct card.

The sheet is a print list: one row per physical copy, so `copies` is a row count rather than a
column. Grouping them is where the one hard stop lives -- if two rows share a name and disagree
about anything, the import **fails** rather than picking a winner (Q16). Q15 is why: Feastweaver's
two bad copies were resolved by looking at the card, and the owner explicitly refused a
"most specific copy wins" heuristic invented from that one data point.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import openpyxl

from .naming import FACTIONS, clean

SHEET = "First Set"

# Column letters would rot the first time a column moves; the header row is the contract.
COLUMNS = {
    "type": "Type",
    "cost": "Cost",
    "name": "Name",
    "faction": "Attr.",
    "summon": "Summon",
    "attack_art": "Range",
    "attack": "Attack",
    "hp": "Health",
    "movement": "Move",
    "permanent": "Effect 1 (Permanent)",
    "activated": "Effect 2 (Once per turn)",
    "on_exhaust": "Effect 3 (Triggered when Exhausted=Staple)",
    "evolution": "Effect 4 (Evolution, Harvester specific)",
}

# Fields that must agree across the copies of one card. `cost` and the stats are included even
# though a mismatch there is far likelier to be a real balance edit than a typo -- the point of
# the stop is that a human looks, not that the importer knows which it was.
COMPARED = tuple(field for field in COLUMNS if field != "name")

# Disagreements the owner has already adjudicated. Anything not listed here still stops the
# import. Each entry names the question that settled it, so none of them is a silent preference.
ADJUDICATED: dict[tuple[str, str], str] = {
    # Q15: `<\ />` is a four-way fan with no forward attack -- a real shape, not an artefact.
    # The `<^>` of copies 2 and 3 drops the diagonals and adds the one direction the card is
    # defined by not having, which is what a transcription mistake looks like.
    ("Feastweaver", "attack_art"): "<\\ />",
}


class ConflictingRows(ValueError):
    """Two rows claim to be the same card and disagree. Deliberately fatal."""


@dataclass(frozen=True)
class CardRow:
    """One distinct card: the agreed cell values, plus how many rows carried them."""

    values: dict[str, Any]
    copies: int
    rows: tuple[int, ...]

    def __getitem__(self, field: str) -> Any:
        return self.values[field]

    @property
    def faction(self) -> str:
        return FACTIONS[str(self["faction"]).strip().lower()]


def _cell(value: Any, field: str) -> Any:
    """Numbers stay numbers; everything else is normalised text (and Mana becomes Root)."""
    if field in ("cost", "attack", "hp", "movement"):
        return None if value is None or value == "" else int(value)
    return clean(value) or None


def read_rows(path: Path) -> list[CardRow]:
    workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
    worksheet = workbook[SHEET]
    rows = list(worksheet.iter_rows(values_only=True))
    header = {clean(title): index for index, title in enumerate(rows[0]) if title}
    missing = [title for title in COLUMNS.values() if title not in header]
    if missing:
        raise ValueError(f"{SHEET} is missing expected columns: {missing}")

    groups: dict[tuple[str, str], list[tuple[int, dict[str, Any]]]] = {}
    for number, raw in enumerate(rows[1:], start=2):
        values = {field: _cell(raw[header[title]], field) for field, title in COLUMNS.items()}
        if not values["name"]:
            continue
        # Keyed by name AND faction: Provisions is four faction variants of seven copies, not
        # one card of twenty-eight, and nothing else in the set shares a name across factions.
        groups.setdefault((values["name"], values["faction"]), []).append((number, values))

    return [_merge(name, members) for (name, _), members in groups.items()]


def _merge(name: str, members: list[tuple[int, dict[str, Any]]]) -> CardRow:
    first_number, agreed = members[0]
    agreed = dict(agreed)
    for field in COMPARED:
        settled = ADJUDICATED.get((name, field))
        if settled is not None:
            agreed[field] = settled
            continue
        for number, other in members[1:]:
            if other[field] != agreed[field]:
                raise ConflictingRows(
                    f"{name!r}: rows {first_number} and {number} disagree on {field!r} "
                    f"({agreed[field]!r} vs {other[field]!r}). Look at the printed card, then "
                    f"record the ruling in sheet.ADJUDICATED with the question that settled it."
                )
    return CardRow(agreed, len(members), tuple(number for number, _ in members))
