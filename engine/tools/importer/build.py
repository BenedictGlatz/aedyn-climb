"""Assemble one card record from one sheet row group.

Everything structural is decided here: which folder a card lives in, whether it has a cost,
whether it has stats, and which of the four printed transformation conditions it carries.
Anything the effect parser could not read arrives as a `$todo` line rather than as a guess.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .effects import parse_cell
from .naming import card_id, effect_text_key, keys
from .patterns import EMPTY, parse_pattern
from .sheet import CardRow

REPO_ROOT = Path(__file__).resolve().parents[3]
SHAPES_PATH = REPO_ROOT / "shared" / "protocol" / "effect_shapes.json"

# The sheet's Type column mixes a type and a source. "Starter" is the source; the type is then
# decided by whether the row has combat stats, since a Fruit is the only card that has none.
SOURCES = {"harvester": "starter", "starter": "starter", "token": "starter",
           "creature": "aedyn", "fruit": "aedyn"}

# One folder per kind of card, so the set is navigable by hand rather than as 68 flat files.
FOLDERS = {
    ("starter", "harvester"): Path("harvesters"),
    ("starter", "creature"): Path("starter") / "creature",
    ("starter", "fruit"): Path("starter") / "fruit",
    ("starter", "token"): Path("tokens"),
    ("aedyn", "creature"): Path("aedyn") / "creature",
    ("aedyn", "fruit"): Path("aedyn") / "fruit",
}

# The printed transformation conditions, keyed by a phrase that identifies each one. The
# conditions themselves live in effect_shapes.json -- 1c wrote all four there precisely so 1d
# would copy them rather than re-derive them.
CONDITION_PHRASES = {
    "hp is 3 or less": "hp_at_most_3",
    "7+ card from the observation": "bought_a_seven_plus_card",
    "3+ symbiosis cards nearby": "three_symbiosis_cards_nearby",
    "enemy harvester does so too": "enemy_harvester_transformed",
}

COLUMN_TRIGGERS = (("permanent", "PERMANENT"), ("activated", "ACTIVATED"),
                   ("on_exhaust", "ON_EXHAUST"))

# `(2 Root)` on the frame is "Gain 2 Root" in a sentence. See `sentence`.
ROOT_NOTATION = re.compile(r"\((\d+|X) Root\)")


def _shapes() -> dict[str, Any]:
    return json.loads(SHAPES_PATH.read_text(encoding="utf-8"))["transformation_conditions"]


def classify(row: CardRow) -> tuple[str, str]:
    """(source, type) for a row. The sheet's Type column is not quite either on its own."""
    printed = str(row["type"]).strip().lower()
    source = SOURCES[printed]
    if printed == "starter":
        return source, "creature" if row["attack"] is not None else "fruit"
    return source, printed


def folder(source: str, card_type: str) -> Path:
    return FOLDERS[(source, card_type)]


def transformation(row: CardRow) -> dict[str, Any] | None:
    """The DNA condition, or None for a form that does not transform.

    Only the base form prints one, so a Root-Induced row falls through to None -- which the
    schema still requires it to state, since a Harvester declares the field either way.
    """
    text = (row["evolution"] or "").lower()
    for phrase, name in CONDITION_PHRASES.items():
        if phrase in text:
            # Derived from the printed first name rather than from this card's id, so the one
            # hand-kept override (`nobb_apprentice`) still points at `nobb_root_induced`.
            first = row["name"].split(",")[0].split()[0]
            into = card_id(f"{first} Root-Induced", "harvester", row.faction)
            return {"into": into, "condition": _shapes()[name]["condition"]}
    return None


def build(row: CardRow) -> tuple[dict[str, Any], dict[str, str]]:
    """One card record, and every `en.json` string it needs.

    The strings come back alongside rather than inside the record because of the i18n rule: a
    card stores keys, never display text. There is one key per effect, because the frame prints
    one row per effect, plus -- only where a column was refused -- the card-level key holding
    that column's printed text, which no effect can carry because no effect was made from it.
    """
    source, card_type = classify(row)
    card = card_id(row["name"], card_type, row.faction)
    name_key, text_key = keys(card)
    todo: list[str] = []
    keywords: list[str] = []
    effects: list[dict[str, Any]] = []
    texts: list[str] = []
    unmodelled: list[str] = []

    context = {"first_word": row["name"].split(",")[0].split()[0].lower()}
    for field, trigger in COLUMN_TRIGGERS:
        parsed = parse_cell(row[field] or "", trigger, context)
        for keyword in parsed.keywords:
            if keyword not in keywords:
                keywords.append(keyword)
        effects.extend(parsed.effects)
        texts.extend(parsed.texts)
        todo.extend(parsed.notes)
        for stub in parsed.stubs:
            unmodelled.append(stub)
            todo.append(
                f"UNPARSED [{trigger}] {stub!r} -- the importer has no shape for this and will "
                f"not guess one. Model it by hand, or raise it as a question if it needs a rule."
            )

    # A Harvester always has a summon step, even Nobb's, whose printed range reaches nowhere.
    # `null` there would say he has no summon step at all, which is a different card.
    summon = parse_pattern(row["summon"])
    if card_type == "harvester" and summon is None:
        summon = dict(EMPTY)

    # The text key sits straight after the trigger, so a card reads the way its frame prints:
    # which row this is, then what the row says.
    effects = [{"trigger": one["trigger"], "text_key": effect_text_key(card, index),
                **{k: v for k, v in one.items() if k != "trigger"}}
               for index, one in enumerate(effects, start=1)]

    record: dict[str, Any] = {
        "$comment": f"Imported in Phase 1d from 'Stat Analysis.xlsx' rows {list(row.rows)}.",
        "id": card,
        "name_key": name_key,
        # Only a card with text no effect carries yet keeps a card-level key. It is transitional
        # and disappears when the card is finished.
        **({"text_key": text_key} if unmodelled else {}),
        "source": source,
        "type": card_type,
        "faction": row.faction,
        # A starter's cost is null, not 0 (decided 1b): the sheet writes 0 for Harvesters too,
        # so the 0 means "not applicable" rather than "free".
        "cost": None if source == "starter" else row["cost"],
        "copies": row.copies,
        "stats": None if card_type == "fruit" else {
            "attack": row["attack"] or 0, "hp": row["hp"] or 1, "movement": row["movement"] or 0,
        },
        "attack_pattern": None if card_type == "fruit" else parse_pattern(row["attack_art"]),
        "summon_pattern": summon,
        "keywords": keywords,
        "effects": effects,
    }
    if card_type == "harvester":
        record["transformation"] = transformation(row)
    record["art"] = f"placeholder/{card}.png"

    if not any(row[field] for field, _ in COLUMN_TRIGGERS) and card_type != "token":
        todo.append(
            "No effect text in any of the three columns, which for anything but a token is more "
            "likely a gap in the sheet than a card that does nothing. Check the frame."
        )
    if card_type != "fruit" and record["attack_pattern"] is None and record["stats"]["attack"]:
        todo.append(
            f"Attack {record['stats']['attack']} with an EMPTY Range cell, so as imported this "
            f"card cannot attack anywhere. Confirm against the frame -- either the pattern is "
            f"missing from the sheet or the attack value is vestigial."
        )
    if todo:
        record["$todo"] = todo

    strings = {name_key: row["name"]}
    for one, text in zip(record["effects"], texts):
        strings[one["text_key"]] = sentence(text)
    if unmodelled:
        strings[text_key] = sentence(" ".join(unmodelled))
    return record, strings


def sentence(text: str) -> str:
    """Printed English, normalised the one way the sheet's wording needs.

    Text is authored rather than generated (Q7), and the sheet's wording is the first draft of
    the authoring. The only rewrite is the Root notation: `(2 Root)` is shorthand a frame can
    print and a sentence cannot, and the drift test reads the text for the words of every keyword
    an effect uses -- so the shorthand is spelled out as the gain it is.
    """
    return ROOT_NOTATION.sub(lambda m: f"Gain {m.group(1)} Root", text.rstrip(".") + ".")
