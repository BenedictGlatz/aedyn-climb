"""Generate client/locale/strings.csv -- shared/locales/*.json in Godot's translation format.

    python engine/tools/gen_translations.py

Q54's second obligation. The card scene resolves `name_key`, `subtitle_key` and one `text_key`
per printed row, and Godot resolves a key through its own compiled `.translation` resources
rather than through a JSON file. Godot builds those on import from a CSV whose first column is
the key and whose remaining columns are one locale each, so the CSV is what this writes and
`*.translation` stays gitignored as the build product of a build product.

**One source, two consumers**, the same arrangement as `keywords.md` and `protocol.gd`:
`shared/locales/` stays authoritative, the engine reads it through `aedyn_climb.locale` and the
client reads this. The CSV is tracked and `engine/tests/test_translations.py` regenerates and
diffs it, because a locale file edited without regenerating would leave the client printing the
old string -- or, for a key added since, printing the key.

`$`-prefixed keys are metadata and are dropped, exactly as `locale.strings()` drops them.
`{named}` placeholders pass through untouched: Godot's `String.format` takes the same `{name}`
syntax, so `tr(key).format({"directions": ...})` says what `locale.text(key, directions=...)`
says.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCALES_DIR = REPO_ROOT / "shared" / "locales"
OUTPUT_PATH = REPO_ROOT / "client" / "locale" / "strings.csv"

#: English first, then every other locale alphabetically. `en` leads because it is the source
#: language and because Godot's fallback wants to be the column a translator reads across from.
SOURCE_LANGUAGE = "en"


def languages() -> list[str]:
    found = sorted(path.stem for path in LOCALES_DIR.glob("*.json"))
    if SOURCE_LANGUAGE not in found:
        raise SystemExit(f"no {SOURCE_LANGUAGE}.json in {LOCALES_DIR}")
    return [SOURCE_LANGUAGE] + [name for name in found if name != SOURCE_LANGUAGE]


def strings(language: str) -> dict[str, str]:
    raw = json.loads((LOCALES_DIR / f"{language}.json").read_text(encoding="utf-8"))
    return {key: value for key, value in raw.items() if not key.startswith("$")}


def render() -> str:
    tables = {language: strings(language) for language in languages()}
    # Key order follows the source language's file, which is hand-ordered by faction and by card.
    # Sorting it would scatter a card's name away from its own effect text and make the CSV
    # useless to read, which is half of what a translator does with it.
    keys = list(tables[SOURCE_LANGUAGE])

    buffer = io.StringIO()
    # QUOTE_MINIMAL and \n: Godot's CSV importer accepts quoted fields, and pinning the newline
    # keeps the staleness test comparing content rather than the checkout's line endings.
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["keys", *tables])
    for key in keys:
        # A locale missing a key falls back to the source string rather than to the key itself: a
        # half-translated build should read as English, not as `card.chomper.name`.
        writer.writerow([key] + [tables[lang].get(key, tables[SOURCE_LANGUAGE][key])
                                 for lang in tables])
    return buffer.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()

    text = render()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")
    rows = text.count("\n") - 1
    print(f"wrote {args.out.relative_to(REPO_ROOT)} ({rows} strings, {len(languages())} locale(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
