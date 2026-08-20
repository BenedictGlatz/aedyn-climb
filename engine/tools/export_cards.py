"""Phase 1d: export `shared/cards/` back out to a spreadsheet for balance analysis.

    python engine/tools/export_cards.py [--out PATH]

The direction of travel reversed in 1d. `Stat Analysis.xlsx` was the authoring tool; the JSON is
now the source of truth, and this writes a **report** out of it. The report is a build product,
not an input -- nothing reads it back, and `import_cards.py` refuses to overwrite hand-modelled
cards precisely so nobody is tempted to make it one.

Two deliberate differences from the sheet it replaces:

  * **Ranges are written in the JSON encoding, not the ASCII art.** `N2 NE1 E2 W2` says the same
    thing as `<(1,2) \\ ^(1,2) / >(1,2)` and cannot be misread -- the art's `\\` means NW on the
    top row and SE on the bottom, which is exactly the ambiguity the radial map exists to kill.
  * **One row per distinct card**, with `copies` as a column. The old sheet printed one row per
    physical copy, which is what let three Feastweavers disagree with each other (Q15).

**Two sheets, because a card and an effect are different units.** The first pass collapsed every
effect on a card into one `triggers` cell, which threw away exactly what the old sheet kept and
what a balance or authoring pass needs: whether an effect is permanent, once per turn, or fires
when you exhaust the card, and what it costs. `Cards` therefore counts effects per frame row, and
`Effects` gives one row per printed effect with its glyph, its timing flags and its price. Both
are derived from the same card JSON -- the frame row is read off `trigger`, per Q30's glyph map,
never off which column the old spreadsheet happened to hold the text in.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import openpyxl

REPO_ROOT = Path(__file__).resolve().parents[2]
CARDS_DIR = REPO_ROOT / "shared" / "cards"
LOCALE_PATH = REPO_ROOT / "shared" / "locales" / "en.json"
REGISTRY_PATH = REPO_ROOT / "shared" / "protocol" / "keywords.json"
DEFAULT_OUT = REPO_ROOT / "project_management" / "card_export.xlsx"

DIRECTIONS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")

# Q30: the frame carries one glyph per effect row. THREE rows are drawn, and every effect lands
# in one of them:
#
#   permanent      ∞   nothing to activate -- `PERMANENT`, and the triggers printed inline as a
#                      word in front of the clause (`Strike:`, `Lie in Wait:`, `Frenzy:`)
#   once per turn  (1) you choose to use it, once a turn
#   spend the card ↻/⊘ you exhaust it, or you decay it
#
# The third row is where an activated effect with a `decay` price belongs, not the once-per-turn
# row: Q39 made decaying the alternative to exhausting, so the two share a row and differ by
# glyph. Reading the row off the trigger alone would file those five cards one row too high.
ROWS = ("permanent", "once_per_turn", "spend")
GLYPHS = {"permanent": "∞", "once_per_turn": "(1)", "exhaust": "↻", "decay": "⊘"}

CARD_HEADERS = [
    "id", "name", "source", "type", "faction", "cost", "copies",
    "attack", "hp", "movement", "attack_pattern", "summon_pattern", "keywords",
    "permanent", "once_per_turn", "spend", "quick", "costs", "atoms",
    "transforms_into", "open_todos", "unmodelled_text", "text",
]

EFFECT_HEADERS = [
    "card_id", "name", "source", "type", "card_cost", "row", "frame_row", "glyph",
    "trigger", "watches", "once_per_turn", "quick", "cost", "condition", "atoms", "atom_count",
    "text",
]


def pattern(value: dict[str, int] | None) -> str:
    """`N2 NE1 E2 W2`. Empty string for no pattern; `-` for one that reaches nowhere."""
    if value is None:
        return ""
    reach = [f"{d}{value[d]}" for d in DIRECTIONS if value[d]]
    return " ".join(reach) if reach else "-"


def frame_row(effect: dict[str, Any]) -> tuple[str, str]:
    """The printed row an effect sits in, and the glyph the frame draws beside it."""
    if (effect["cost"] or {}).get("decay"):
        return "spend", GLYPHS["decay"]
    if effect["trigger"] == "ON_EXHAUST":
        return "spend", GLYPHS["exhaust"]
    if effect["trigger"] == "ACTIVATED":
        return "once_per_turn", GLYPHS["once_per_turn"]
    return "permanent", GLYPHS["permanent"]


def selector(value: dict[str, Any]) -> str:
    """A selector as one short phrase, e.g. `one enemy creature nearby self`.

    Only ever read by a human scanning a column, so it is deliberately lossy where the JSON is
    precise -- the card file is the place to go for the exact shape.
    """
    parts = [str(value["select"])]
    if "count" in value:
        parts.append(str(value["count"]))
    if "role" in value:
        parts.append(value["role"])
    if "side" in value:
        parts.append(value["side"])
    if "of" in value:
        parts.append(value["of"])
    for key, predicate in (value.get("where") or {}).items():
        parts.append(f"{key}={predicate}")
    return " ".join(parts)


def cost(value: dict[str, Any] | None) -> str:
    """`decay self`, `drain one own creature nearby self`, `2 root`. Empty when free.

    Q39: a `(Decay)` price REPLACES exhausting rather than accompanying it, which is why a decay
    cost sits on an `ACTIVATED` effect here and not on an `ON_EXHAUST` one.
    """
    if not value:
        return ""
    parts = []
    for kind, detail in value.items():
        parts.append(f"{detail} root" if kind == "root" else f"{kind} {selector(detail)}")
    return ", ".join(parts)


def condition(value: dict[str, Any] | None) -> str:
    """Just the shape -- `compare`, `all_of`, `is_active_player` -- not the whole expression.

    Whether an effect is conditional at all is the thing a balance pass wants in a column; the
    condition itself is nested enough that a cell is the wrong place to read it.
    """
    return "" if not value else ", ".join(value)


def keyword_names(locale: dict[str, str]) -> dict[str, str]:
    """`{"TAUNT": "Taunt"}` -- the registry's own display names, which is where a declared
    keyword's printed form comes from now that no effect text repeats it."""
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    return {entry["id"]: locale[entry["name_key"]] for entry in registry["keywords"]}


def card_text(card: dict[str, Any], locale: dict[str, str], names: dict[str, str]) -> str:
    """The whole card as a player reads it: declared keywords, then one line per effect row.

    Composed rather than stored. The card used to carry this as a single string and the rows had
    to be guessed back out of it; now the rows are the data and the blob is the derived thing.
    """
    lines = [", ".join(names[keyword] for keyword in card["keywords"])]
    lines += [locale[effect["text_key"]] for effect in card["effects"]]
    return "\n".join(line for line in lines if line)


def watches(effect: dict[str, Any]) -> str:
    """`CONQUEROR own` -- the keyword an ON_KEYWORD_TRIGGERED effect fires on, and whose (Q40).

    Its own column because it is the whole condition for the effect firing; folded into the
    trigger cell it would read as part of the trigger's name.
    """
    params = effect.get("trigger_params")
    return "" if not params else f"{params['keyword']} {params['side']}"


def card_row(card: dict[str, Any], locale: dict[str, str],
             names: dict[str, str]) -> list[Any]:
    stats = card["stats"] or {}
    transformation = card.get("transformation") or {}
    effects = card["effects"]
    counts: dict[str, int] = {name: 0 for name in ROWS}
    for effect in effects:
        counts[frame_row(effect)[0]] += 1
    return [
        card["id"],
        locale[card["name_key"]],
        card["source"],
        card["type"],
        card["faction"],
        card["cost"],
        card["copies"],
        stats.get("attack"),
        stats.get("hp"),
        stats.get("movement"),
        pattern(card["attack_pattern"]),
        pattern(card["summon_pattern"]),
        ", ".join(card["keywords"]),
        counts["permanent"],
        counts["once_per_turn"],
        counts["spend"],
        sum(1 for effect in effects if effect["quick"]),
        "; ".join(cost(effect["cost"]) for effect in effects if effect["cost"]),
        sum(len(effect["atoms"]) for effect in effects),
        transformation.get("into", ""),
        len(card.get("$todo", [])),
        # Printed text no effect carries yet. A non-empty cell means the card is not print-ready.
        locale[card["text_key"]] if "text_key" in card else "",
        card_text(card, locale, names),
    ]


def effect_rows(card: dict[str, Any], locale: dict[str, str]) -> list[list[Any]]:
    rows = []
    for index, effect in enumerate(card["effects"], start=1):
        name, glyph = frame_row(effect)
        rows.append([
            card["id"],
            locale[card["name_key"]],
            card["source"],
            card["type"],
            card["cost"],
            index,
            name,
            glyph,
            effect["trigger"],
            watches(effect),
            effect["once_per_turn"],
            effect["quick"],
            cost(effect["cost"]),
            condition(effect["condition"]),
            ", ".join(atom["effect"] for atom in effect["atoms"]),
            len(effect["atoms"]),
            locale[effect["text_key"]],
        ])
    return rows


def write_sheet(sheet: Any, headers: list[str], rows: list[list[Any]]) -> None:
    """Header, rows, frozen top row, and columns wide enough to read without dragging one."""
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    sheet.freeze_panes = "A2"
    for index, header in enumerate(headers, start=1):
        width = {"text": 60, "unmodelled_text": 40, "atoms": 30, "cost": 34,
                 "keywords": 24, "costs": 34}
        letter = sheet.cell(row=1, column=index).column_letter
        sheet.column_dimensions[letter].width = width.get(header, max(10, len(header) + 4))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    locale = json.loads(LOCALE_PATH.read_text(encoding="utf-8"))
    cards = [json.loads(path.read_text(encoding="utf-8"))
             for path in sorted(CARDS_DIR.rglob("*.json"))]
    # Cost first, then name: a balance pass reads down a cost curve, not down an alphabet.
    cards.sort(key=lambda card: (card["type"], card["cost"] if card["cost"] is not None else -1,
                                 card["id"]))

    names = keyword_names(locale)
    workbook = openpyxl.Workbook()
    write_sheet(workbook.active, CARD_HEADERS,
                [card_row(card, locale, names) for card in cards])
    workbook.active.title = "Cards"
    effects = [row for card in cards for row in effect_rows(card, locale)]
    write_sheet(workbook.create_sheet("Effects"), EFFECT_HEADERS, effects)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(args.out)
    # `--out` may point anywhere, so the repo-relative form is a nicety rather than a guarantee.
    written = args.out.resolve()
    shown = written.relative_to(REPO_ROOT) if written.is_relative_to(REPO_ROOT) else written
    print(f"wrote {shown} ({len(cards)} cards, "
          f"{sum(card['copies'] for card in cards)} copies, {len(effects)} effects)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
