"""One-shot migration: give every effect its own printed text.

    python engine/tools/split_text.py            # report what it would do
    python engine/tools/split_text.py --write    # write the cards and en.json

Card text used to be one flat string per card. The frame prints **one row per effect**, so a
renderer could not tell which sentence belonged to which row. This splits the blob.

**It does not split the blob.** Splitting printed English by sentence gets 37 of 56 cards right
and quietly mis-files the rest -- one effect often prints as two sentences (`Scout (4). Gain 2
Root.` is one activated effect with two atoms), and bare keywords sit in front of the text. The
exact split already exists inside the importer: `parse_cell` knows which substring of a
spreadsheet cell produced which effect, and now records it. So this re-reads the sheet, rebuilds
each card in memory, and copies the text across **only where the rebuilt effects match the
committed ones exactly**. Anything else is listed and left alone, for a hand split.

Like `import_cards.py` this is a migration, not a tool that stays useful: after it runs, the JSON
is the source of truth for the text too.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from importer import locale as locale_io
from importer.build import build
from importer.naming import effect_text_key
from importer.sheet import read_rows

REPO_ROOT = Path(__file__).resolve().parents[2]
SHEET_PATH = REPO_ROOT / "project_management" / "Stat Analysis.xlsx"
CARDS_DIR = REPO_ROOT / "shared" / "cards"
LOCALE_PATH = REPO_ROOT / "shared" / "locales" / "en.json"

# What makes two effects "the same effect". Not `text_key`, obviously, and not `$comment`.
SHAPE = ("trigger", "once_per_turn", "quick", "cost", "condition", "atoms")


def shape(effect: dict[str, Any]) -> str:
    return json.dumps([effect.get(field) for field in SHAPE], sort_keys=True)


def same_effects(committed: list[dict[str, Any]], rebuilt: list[dict[str, Any]]) -> bool:
    """Same effects, same order. A hand-modelled card will fail this, which is the point."""
    return [shape(one) for one in committed] == [shape(one) for one in rebuilt]


def text_keys(card: dict[str, Any]) -> list[str]:
    """Every locale key a card points at for TEXT -- one per effect, plus the transitional one."""
    keys = [one["text_key"] for one in card["effects"] if "text_key" in one]
    return keys + ([card["text_key"]] if "text_key" in card else [])


def after(card: dict[str, Any], anchor: str, key: str, value: Any) -> dict[str, Any]:
    """`card` with `key` inserted straight after `anchor`. Key order is read by humans here."""
    placed: dict[str, Any] = {}
    for existing, current in card.items():
        placed[existing] = current
        if existing == anchor:
            placed[key] = value
    return placed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write; otherwise report only")
    args = parser.parse_args()

    rebuilt = {}
    for row in read_rows(SHEET_PATH):
        card, strings = build(row)
        rebuilt[card["id"]] = (card, strings)

    locale = locale_io.load(LOCALE_PATH)
    done: list[str] = []
    refused: list[tuple[str, str]] = []

    final: list[dict[str, Any]] = []
    for path in sorted(CARDS_DIR.rglob("*.json")):
        card = json.loads(path.read_text(encoding="utf-8"))
        final.append(card)
        source, strings = rebuilt.get(card["id"], (None, None))
        # Settled means every row has its key AND the card-level key, if there is one, has
        # already been narrowed to the columns the parser refused. Checking the value rather than
        # just the presence is what makes a second run a no-op instead of re-widening it.
        settled = all("text_key" in one for one in card["effects"]) and (
            "text_key" not in card
            or (source is not None and locale.get(card["text_key"]) == strings[card["text_key"]])
        )
        if settled:
            continue
        if source is None:
            refused.append((card["id"], "hand-written: not in the spreadsheet"))
            continue
        if not same_effects(card["effects"], source["effects"]):
            refused.append((card["id"], "effects differ from the import: modelled by hand since"))
            continue

        # The committed effect is kept as it stands -- only the key is added, straight after the
        # trigger so the card reads the way the frame prints. Copying the rebuilt effect over it
        # would quietly revert any hand edit the shape check happens not to see.
        card["effects"] = [
            {"trigger": one["trigger"], "text_key": effect_text_key(card["id"], index),
             **{k: v for k, v in one.items() if k != "trigger"}}
            for index, one in enumerate(card["effects"], start=1)
        ]
        for index, one in enumerate(source["effects"], start=1):
            locale[effect_text_key(card["id"], index)] = strings[one["text_key"]]

        # The card-level key narrows to the columns the parser refused, and disappears entirely
        # where it refused none. Leaving the old blob behind would be the same words in two
        # places, which is precisely the drift the per-effect keys exist to end.
        card.pop("text_key", None)
        if "text_key" in source:
            locale[source["text_key"]] = strings[source["text_key"]]
            card = after(card, "name_key", "text_key", source["text_key"])
        final[-1] = card
        done.append(card["id"])
        if args.write:
            path.write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8", newline="\n")

    # A card that no longer names `card.<id>.text` leaves the string behind in `en.json`, where
    # a translator would go on translating it. Prune whatever nothing on disk points at.
    referenced = {key for card in final for key in text_keys(card)}
    orphans = [key for key in locale
               if key.startswith("card.") and not key.endswith(".name")
               and key not in referenced]
    for key in orphans:
        del locale[key]

    if args.write and (done or orphans):
        locale_io.save(LOCALE_PATH, locale)

    print(f"{'split' if args.write else 'would split'} {len(done)} cards, "
          f"pruned {len(orphans)} superseded locale strings")
    print(f"{len(refused)} left for a hand split:")
    for card_id, why in refused:
        print(f"  {card_id:26} {why}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
