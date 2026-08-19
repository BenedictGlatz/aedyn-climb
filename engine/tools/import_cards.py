"""Phase 1d: import `project_management/Stat Analysis.xlsx` into `shared/cards/` and `en.json`.

    python engine/tools/import_cards.py            # write cards that do not exist yet
    python engine/tools/import_cards.py --check     # write nothing; report what would change
    python engine/tools/import_cards.py --force     # rewrite everything, hand edits included

This is a **one-shot migration**, which is why the default refuses to overwrite. After 1d the
JSON is the source of truth and the spreadsheet is a report generated back out of it by
`export_cards.py`; re-running the importer over hand-modelled effects would undo the phase it
belongs to. `--check` stays useful forever: it says whether the sheet has drifted from the JSON,
without touching either.

The hard stop is in `importer/sheet.py`: two rows claiming to be the same card and disagreeing
fails the whole run (Q16). Everything else the importer cannot read lands on the card as a
`$todo` and is fixed by hand.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from importer import locale as locale_io
from importer.build import build, folder
from importer.sheet import read_rows

REPO_ROOT = Path(__file__).resolve().parents[2]
SHEET_PATH = REPO_ROOT / "project_management" / "Stat Analysis.xlsx"
CARDS_DIR = REPO_ROOT / "shared" / "cards"
LOCALE_PATH = REPO_ROOT / "shared" / "locales" / "en.json"


def existing_paths() -> dict[str, Path]:
    """Every card already on disk, wherever in the tree it sits."""
    return {path.stem: path for path in CARDS_DIR.rglob("*.json")}


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report only, write nothing")
    parser.add_argument("--force", action="store_true", help="overwrite cards that exist")
    args = parser.parse_args()

    rows = read_rows(SHEET_PATH)
    built = [build(row) for row in rows]
    cards = [card for card, _ in built]
    # One card contributes several strings now -- its name, one per effect, and the transitional
    # card-level key where a column went unmodelled.
    strings = {key: value for _, card_strings in built for key, value in card_strings.items()}

    on_disk = existing_paths()
    written, kept, stubs, noted = [], [], [], []
    for card in cards:
        destination = CARDS_DIR / folder(card["source"], card["type"]) / f"{card['id']}.json"
        todo = card.get("$todo", [])
        # A stub is text the parser REFUSED; a note is text it read but read with a caveat. Only
        # the first kind means the card is unfinished, so the run log keeps them apart.
        if any(line.startswith("UNPARSED") for line in todo):
            stubs.append(card["id"])
        elif todo:
            noted.append(card["id"])
        if card["id"] in on_disk and not args.force:
            kept.append(card["id"])
            continue
        written.append(card["id"])
        if not args.check:
            write_json(destination, card)

    locale = locale_io.load(LOCALE_PATH)
    added = 0
    for key, value in strings.items():
        # Never overwrite a string somebody has already worded. Card text is authored (Q7), and
        # the sheet's phrasing is only a starting draft of it.
        if key not in locale:
            locale[key] = value
            added += 1
    if not args.check and added:
        locale_io.save(LOCALE_PATH, locale)

    verb = "would write" if args.check else "wrote"
    print(f"{len(cards)} distinct cards from {sum(c['copies'] for c in cards)} rows")
    print(f"{verb} {len(written)}, kept {len(kept)} already on disk, {added} new locale strings")
    if noted:
        print(f"{len(noted)} cards read with a caveat recorded as a $todo")
    if stubs:
        print(f"{len(stubs)} cards carry text the importer refused to guess at:")
        for card_id in stubs:
            print(f"  {card_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
