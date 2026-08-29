"""How each card actually performed, one row per card.

    python engine/tools/card_report.py --run greedy-current
    python engine/tools/card_report.py --run greedy-current --csv cards.csv
    python engine/tools/card_report.py --run greedy-current --card inferno_phoenix

**Read `vs peers`, never `win|bought`.** Win rate given bought tracks COST almost exactly -- a
player who can afford an 8-cost card on turn 40 was already winning, so the purchase is a symptom
of the lead rather than its cause. `vs peers` recentres a card on the median of its own printed
cost, which is the comparison that means something.

**The sample size is the other half of reading this.** Every rate carries its 95% interval, and a
card whose interval spans twenty points is not telling you anything yet. That is not a decoration:
this project has already built four causal stories on differences its samples could not carry.

Starters are absent, and that is a finding rather than a gap -- a starter is never in the
Observation, and with the pool at eight cards both players hold the same ones every game, so
win-rate-given-held is undefined for them by construction. See Q62.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb.analysis import card_metrics, metrics, results_db  # noqa: E402

DEFAULT_DB = REPO_ROOT / "engine" / "data" / "results.db"

COLUMNS = ["card", "cost", "faction", "copies", "eff", "seen", "buys", "per_mt", "cross%",
           "opened", "contested", "turn", "win_bought", "vs_peers", "n", "interval",
           "early", "mid", "late"]


def rows_for(connection, run_id: str):
    rows = card_metrics.per_card(connection, run_id)
    baselines, adjusted = card_metrics.with_peers(rows)
    return rows, baselines, adjusted


def _fmt(rate: metrics.Rate) -> str:
    return "-" if not rate.total else f"{100 * rate.rate:.0f}%"


def render(rows, baselines, adjusted, only: str | None) -> list[str]:
    out = [
        "PER-CARD PERFORMANCE -- Aedyn only (a starter is never bought; see Q62)",
        "",
        "  per_mt   buys per match the card appeared in; above 1 because a card has several copies",
        "  opened   times it was the FIRST card a player bought in a game",
        "  contest  games where BOTH players bought one -- excluded from win|bought, since a card",
        "           both sides hold cannot be what separated them",
        "  early / mid / late   win rate when first bought by turn 5, 15, or later",
        "",
        "  cost baselines (median win|bought per printed cost):",
        "    " + "  ".join(f"{cost}:{100 * value:.0f}%" for cost, value in sorted(baselines.items())),
        "",
        f"  {'card':<24}{'cost':>5}{'seen':>7}{'buys':>7}{'per':>6}{'crs':>5}{'opn':>5}"
        f"{'cnt':>5}{'turn':>5}{'w|b':>6}{'peers':>7}{'n':>6}  {'95%':<10}"
        f"{'early':>6}{'mid':>6}{'late':>6}",
    ]
    ordered = sorted(rows.items(), key=lambda kv: -adjusted[kv[0]])
    for card_id, row in ordered:
        if only and only not in card_id:
            continue
        out.append(_line(card_id, row, adjusted[card_id]))
    return out


def _line(card_id: str, row: dict, versus: float) -> str:
    """One card. Every optional value is resolved to a string FIRST, so a missing number cannot
    silently shift a column -- which is the failure mode of building this inline."""
    rate = row["rate"]
    low, high = rate.interval() or (0, 0)

    cost = "-" if row["cost"] is None else str(row["cost"])
    per_match = "-" if row["buy_rate"] is None else f"{row['buy_rate']:.2f}"
    cross = "-" if not row["bought"] else f"{100 * row['cross'] / row['bought']:.0f}"
    turn = "-" if row["median_turn"] is None else f"{row['median_turn']:.0f}"
    interval = "-" if not rate.total else f"{100 * low:.0f}-{100 * high:.0f}%"

    return (f"  {card_id[:24]:<24}{cost:>5}{row['seen']:>7}{row['bought']:>7}"
            f"{per_match:>6}{cross:>5}{row['opened']:>5}{row['contested']:>5}{turn:>5}"
            f"{_fmt(rate):>6}{100 * versus:>6.0f}%{rate.total:>6}  {interval:<10}"
            f"{_fmt(row['early']):>6}{_fmt(row['mid']):>6}{_fmt(row['late']):>6}")


def group_lines(rows) -> list[str]:
    out = ["", "BY GROUP -- a whole faction or cost drifting is a systematic problem, not a card"]
    for field in ("faction", "cost", "type"):
        out.append(f"  by {field}:")
        for key, rate in card_metrics.by_group(rows, field).items():
            low, high = rate.interval() or (0, 0)
            out.append(f"    {str(key):<12}{_fmt(rate):>7}  "
                       f"[{100 * low:.0f}-{100 * high:.0f}%]  n={rate.total}")
    return out


def write_csv(path: Path, rows, adjusted) -> None:
    """A spreadsheet, because this project came from one and a balance pass sorts columns."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        for card_id, row in sorted(rows.items(), key=lambda kv: -adjusted[kv[0]]):
            rate = row["rate"]
            low, high = rate.interval() or (0, 0)
            writer.writerow([
                card_id, row["cost"], row["faction"], row["copies"], row["effects"],
                row["seen"], row["bought"],
                None if row["buy_rate"] is None else round(row["buy_rate"], 3),
                None if not row["bought"] else round(100 * row["cross"] / row["bought"], 1),
                row["opened"], row["contested"], row["median_turn"],
                None if not rate.total else round(100 * rate.rate, 1),
                round(100 * adjusted[card_id], 1), rate.total,
                f"{100 * low:.0f}-{100 * high:.0f}",
                None if not row["early"].total else round(100 * row["early"].rate, 1),
                None if not row["mid"].total else round(100 * row["mid"].rate, 1),
                None if not row["late"].total else round(100 * row["late"].rate, 1),
            ])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--card", default=None, help="only cards whose id contains this")
    parser.add_argument("--csv", type=Path, default=None)
    args = parser.parse_args(argv)

    connection = results_db.connect(args.db)
    rows, baselines, adjusted = rows_for(connection, args.run)
    if not rows:
        raise SystemExit(f"no card data for run '{args.run}'")

    lines = render(rows, baselines, adjusted, args.card)
    if not args.card:
        lines += group_lines(rows)
    print("\n".join(lines))

    if args.csv:
        write_csv(args.csv, rows, adjusted)
        print(f"\nwrote {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
