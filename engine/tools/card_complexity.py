"""Where the card set sits on the design ladder.

    python engine/tools/card_complexity.py
    python engine/tools/card_complexity.py --rung 3      # list the reactive cards
    python engine/tools/card_complexity.py --headroom    # what is free to write today

Read `shared/docs/design-ladder.md` first: this counts, that argues. Re-run it after a card pass
and the question "did that make the game deeper" has an answer rather than an opinion.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb.analysis import complexity  # noqa: E402


def bar(count: int, total: int, width: int = 30) -> str:
    filled = int(round(width * count / total)) if total else 0
    return "#" * filled + "." * (width - filled)


def report(survey: dict, headroom: dict) -> list[str]:
    total = survey["cards"]
    lines = [
        f"{total} playable cards (tokens excluded -- a token is never drawn or bought)",
        "",
        "THE LADDER -- each card at the highest rung it reaches",
        "",
    ]
    for number, ids in sorted(survey["by_rung"].items()):
        lines.append(f"  {number}  {len(ids):>3}  {100 * len(ids) / total:>5.1f}%  "
                     f"{bar(len(ids), total)}  {complexity.RUNGS[number]}")

    reactive = len(survey["by_rung"][3])
    lines += [
        "",
        f"THE NUMBER THAT MATTERS: {reactive} of {total} cards "
        f"({100 * reactive / total:.0f}%) can do anything on the opponent's turn.",
        "  Everything else is resolved by its controller, on their own turn, unopposed.",
        "  That is the difference between two players taking turns and two players playing.",
        "",
        "  Quick effects (can join a chain):   " + ", ".join(survey["quick"]),
        "  Reactive triggers (fire on their move): " + ", ".join(survey["reactive"]),
        "",
        "EFFECTS PER CARD",
    ]
    for count, cards_at in sorted(survey["effect_counts"].items()):
        lines.append(f"  {count} effect(s): {cards_at:>3}  {bar(cards_at, total)}")

    lines += ["", "TRIGGERS, by how often they are printed"]
    for name, count in sorted(survey["triggers"].items(), key=lambda kv: -kv[1]):
        mark = ""
        if name in complexity.REACTIVE_TRIGGERS:
            mark = "  <- reactive"
        elif name in complexity.PROACTIVE_TRIGGERS:
            mark = "  <- on a board event"
        lines.append(f"  {str(name):<24}{count:>4}{mark}")

    lines += [
        "",
        "HEADROOM -- expressible today, with a handler already in the engine.",
        "A card written from these costs a DATA EDIT. A card needing a new atom costs an",
        "engine change plus a test, which is a different size of job.",
        "",
        f"  triggers with no card at all:  {', '.join(headroom['unused_triggers']) or 'none'}",
        f"  triggers on 1-2 cards:         {', '.join(headroom['rare_triggers']) or 'none'}",
        f"  effect atoms with no card:     {', '.join(headroom['unused_atoms']) or 'none'}",
        f"  atoms on 1-2 cards:            {', '.join(headroom['rare_atoms']) or 'none'}",
        "",
        "  keywords RESERVED -- a slot exists, no engine handler yet, so these cost an engine",
        f"  change rather than a data edit:  {', '.join(headroom['reserved_keywords'])}",
    ]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rung", type=int, default=None, help="list the cards at one rung")
    parser.add_argument("--headroom", action="store_true", help="only what is free to write")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    survey = complexity.survey()
    headroom = complexity.headroom()

    if args.json:
        print(json.dumps({"survey": survey, "headroom": headroom}, indent=2))
        return 0
    if args.rung is not None:
        ids = survey["by_rung"].get(args.rung, [])
        print(f"rung {args.rung}: {complexity.RUNGS.get(args.rung, '?')}  ({len(ids)} cards)")
        for card_id in sorted(ids):
            print(f"  {card_id}")
        return 0
    if args.headroom:
        print("\n".join(report(survey, headroom)[-12:]))
        return 0

    print("\n".join(report(survey, headroom)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
