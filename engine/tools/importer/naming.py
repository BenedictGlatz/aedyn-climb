"""Names, ids, locale keys and the two vocabulary renames the sheet needs on the way in.

Ids are stable forever -- tribe membership is read off the id (Q6) and every locale key is
derived from it -- so the slug rules live here alone and nothing else invents one.
"""

from __future__ import annotations

import re
import unicodedata

# The sheet says Steppe, the canon says Valley (Q17); the sheet says Jungle, the canon says
# Forest, which is what the cards print. Mapped on the way in rather than fixed in the
# spreadsheet, so re-importing an older copy of the sheet still lands on the right word.
FACTIONS = {
    "jungle": "forest",
    "forest": "forest",
    "water": "water",
    "ocean": "water",
    "mountain": "mountain",
    "valley": "valley",
    "steppe": "valley",
}

# Q12: Root is canonical and "Mana" is a spreadsheet-only word. It has to be caught inside effect
# TEXT as well as in the cost notation, which is the half of a rename that usually gets skipped.
MANA = re.compile(r"\bmana\b", re.IGNORECASE)

# Ids that are NOT the slug of the printed name. Each one needs a reason; "it reads better" is
# not one, because every entry here is a place the id and the name can drift apart.
ID_OVERRIDES = {
    # Written by hand in 1b under this id, and referenced by that id from closed-questions.md,
    # en.json and CLAUDE.md. Renaming it to `nobb` for symmetry with the other eleven Harvesters
    # would churn all three to buy nothing the engine can see.
    "Nobb, the Forest's Apprentice": "nobb_apprentice",
}

# A Harvester's printed name carries a title ("Dalora the Tactician", "Marco, Outer Ring Hunter")
# and its Root-Induced form does not ("Dalora Root-Induced"). Slugging both in full would give
# the pair two unrelated ids, so a Harvester is identified by its first word plus, if present,
# the Root-Induced suffix. That also makes `transformation.into` derivable rather than a table.
ROOT_INDUCED = "root_induced"


def clean(text: str | None) -> str:
    """Normalise a cell: NFC, real apostrophes, collapsed whitespace, Mana -> Root."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFC", str(text))
    # The workbook stores a few apostrophes as U+FFFD (a cp1252 round-trip that went wrong).
    # They only ever sit where an apostrophe belongs, so restoring one is transcription, not a
    # guess -- and getting it wrong would show up immediately in a printed card name.
    text = text.replace("\ufffd", "'").replace("\u2019", "'")
    text = MANA.sub(lambda m: "Root" if m.group(0)[0].isupper() else "root", text)
    return re.sub(r"\s+", " ", text).strip()


def slug(name: str) -> str:
    """`Coral Koi-Dragon` -> `coral_koi_dragon`. Matches the schema's `^[a-z][a-z0-9_]*$`."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", ascii_name.lower())).strip("_")


def card_id(name: str, card_type: str, faction: str) -> str:
    """The stable id for one card. `faction` only participates where it has to."""
    if name in ID_OVERRIDES:
        return ID_OVERRIDES[name]
    if card_type == "harvester":
        first = slug(name.split(",")[0].split()[0])
        return f"{first}_{ROOT_INDUCED}" if "root-induced" in name.lower() else first
    if name.lower() == "provisions":
        # Four faction variants of 7, not one card of 28 (Q15's neighbour in CLAUDE.md). All four
        # print the same name, so the faction is the only thing that can tell the ids apart.
        return f"provisions_{faction}"
    return slug(name)


def base_harvester_id(root_induced_id: str) -> str:
    return root_induced_id[: -len(f"_{ROOT_INDUCED}")]


def keys(card: str) -> tuple[str, str]:
    """The name key, and the card-level text key.

    The text key is **transitional**: a finished card carries its printed English on its effects,
    one key each (`effect_text_key`), because the frame prints one row per effect. This one holds
    text no modelled effect carries yet, and goes away when the card is finished.
    """
    return f"card.{card}.name", f"card.{card}.text"


def effect_text_key(card: str, index: int) -> str:
    """`card.venomplum.effect.2.text` -- the printed text of one effect. `index` is 1-based."""
    return f"card.{card}.effect.{index}.text"
