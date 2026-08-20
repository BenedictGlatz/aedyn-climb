"""Generate shared/docs/keywords.md from the keyword registry and the English locale.

The registry (shared/protocol/keywords.json) is the source of truth; the markdown is a build
product so the glossary can never drift from the data the engine reads. This is also a small
dry run of the Phase 1c question about generating effect text from effect atoms rather than
authoring it by hand.

Run from anywhere:  python engine/tools/gen_keyword_doc.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO_ROOT / "shared" / "protocol" / "keywords.json"
LOCALE_PATH = REPO_ROOT / "shared" / "locales" / "en.json"
OUTPUT_PATH = REPO_ROOT / "shared" / "docs" / "keywords.md"

# Order and headings for the status sections. Anything not listed here would be a vocabulary
# violation, which test_keywords.py catches before this script ever runs.
STATUS_SECTIONS: list[tuple[str, str, str]] = [
    (
        "v1",
        "Implemented in v1",
        "Defined in the rules and required by the engine. These are the keywords Phase 1c must "
        "express as `{trigger, effect, target, params}` with no special cases.",
    ),
    (
        "proposed",
        "Proposed definitions — awaiting sign-off",
        "Used by real cards but **never defined in the rules**. The wording below was authored "
        "during Phase 1a and is a rules decision to accept or reject, not settled rules.",
    ),
    (
        "reserved",
        "Reserved — slot exists, no handler",
        "No current card uses these. The effect model reserves a trigger or flag slot so they "
        "cost nothing to add later, but the engine implements nothing until a card needs one.",
    ),
    (
        "deferred",
        "Deferred — documented, not shaped for",
        "Recorded so the names are not silently reused. Adding any of these is a deliberate "
        "decision with a real cost, not an incremental one.",
    ),
]

KIND_LABEL = {
    "static": "static",
    "trigger": "trigger",
    "activated": "activated",
    "modifier": "modifier",
    "combat": "combat",
    "movement": "movement",
    "term": "term (not a card keyword)",
}


def format_params(params: list[dict[str, Any]]) -> str:
    """Render the parameter contract, e.g. `count: int` or `target: target (optional)`."""
    if not params:
        return "—"
    parts = []
    for param in params:
        suffix = " *(optional)*" if param.get("optional") else ""
        parts.append(f"`{param['name']}: {param['type']}`{suffix}")
    return ", ".join(parts)


def render_keyword(entry: dict[str, Any], locale: dict[str, str]) -> list[str]:
    name = locale[entry["name_key"]]
    lines = [f"#### {name} — `{entry['id']}`", ""]
    lines.append(locale[entry["text_key"]])
    lines.append("")

    facts = [f"**Kind:** {KIND_LABEL[entry['kind']]}"]
    if entry.get("trigger"):
        facts.append(f"**Trigger:** `{entry['trigger']}`")
    facts.append(f"**Params:** {format_params(entry['params'])}")
    facts.append(f"**Source:** {entry['defined_in']}")
    lines.append(" · ".join(facts))
    lines.append("")

    used_by = entry.get("used_by") or []
    if used_by:
        lines.append(f"**Used by ({len(used_by)}):** {', '.join(used_by)}")
    else:
        lines.append("**Used by:** no card in the First Set")
    lines.append("")

    if entry.get("notes"):
        lines.append(f"> {entry['notes']}")
        lines.append("")

    return lines


def render(registry: dict[str, Any], locale: dict[str, str]) -> str:
    keywords = registry["keywords"]
    lines = [
        "# Keywords",
        "",
        "**Generated file — do not edit.** Produced by `engine/tools/gen_keyword_doc.py` from",
        "`shared/protocol/keywords.json` and `shared/locales/en.json`. Edit those and regenerate.",
        "",
        "This is the glossary. [`rules_overview.md`](rules_overview.md) holds the game procedure —",
        "zones, turn structure, the chain, Fruits — and [`rules_in_depth.md`](rules_in_depth.md) the",
        "edge cases. Neither duplicates a keyword definition.",
        "",
        f"Registry version {registry['version']} · {len(keywords)} entries.",
        "",
        "| Status | Count | Meaning |",
        "|---|---|---|",
    ]
    for status, heading, _ in STATUS_SECTIONS:
        count = sum(1 for entry in keywords if entry["status"] == status)
        lines.append(f"| `{status}` | {count} | {heading} |")
    lines.append("")

    for status, heading, blurb in STATUS_SECTIONS:
        entries = [entry for entry in keywords if entry["status"] == status]
        if not entries:
            continue
        lines.extend(["---", "", f"## {heading}", "", blurb, ""])
        # Sort by display name so the doc stays stable when registry order shifts.
        for entry in sorted(entries, key=lambda e: locale[e["name_key"]]):
            lines.extend(render_keyword(entry, locale))

    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    locale = json.loads(LOCALE_PATH.read_text(encoding="utf-8"))
    OUTPUT_PATH.write_text(render(registry, locale), encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT_PATH.relative_to(REPO_ROOT)} ({len(registry['keywords'])} keywords)")


if __name__ == "__main__":
    main()
