"""Read and write `shared/locales/*.json` without reformatting them.

A locale file is a flat key -> string map, but it is grouped by blank lines -- one group per
keyword or card, so a human scanning it sees pairs rather than a wall. `json.dump` would erase
that grouping on the first write, so the writer lives here and reproduces it.
"""

from __future__ import annotations

import json
from pathlib import Path


def load(path: Path) -> dict[str, str]:
    return json.loads(path.read_text(encoding="utf-8"))


def group_of(key: str) -> str:
    """The thing a key belongs to: `card.venomplum`, `keyword.draw`, `faction.forest`.

    The first two segments rather than everything before the last, so that a card's several
    effect keys (`card.venomplum.effect.1.text`) stay in one group with its name instead of each
    becoming a group of one.
    """
    return ".".join(key.split(".")[:2])


def dumps(locale: dict[str, str]) -> str:
    """Serialise in the repo's house style: 2-space indent, a blank line between groups."""
    items = list(locale.items())
    lines = ["{"]
    previous: str | None = None
    for index, (key, value) in enumerate(items):
        group = group_of(key)
        if previous is not None and group != previous:
            lines.append("")
        previous = group
        tail = "," if index < len(items) - 1 else ""
        lines.append(
            f"  {json.dumps(key, ensure_ascii=False)}: "
            f"{json.dumps(value, ensure_ascii=False)}{tail}"
        )
    lines.append("}")
    return "\n".join(lines) + "\n"


def save(path: Path, locale: dict[str, str]) -> None:
    path.write_text(dumps(locale), encoding="utf-8", newline="\n")
