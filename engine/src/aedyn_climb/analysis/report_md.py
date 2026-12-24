"""The balance report as Markdown, written to a dated file rather than a terminal.

A balance pass is a thing you come back to. The terminal tables were fine while a run was being
watched and useless a day later, so a report is now a **file with a date on it**, kept beside the
other project-management documents and diffable against the last one.

Markdown rather than fixed-width text for a small reason that mattered in practice: a monospace
table has to truncate a card name to keep its columns, and `trunkswingin` and `crimson_nigh` are
not names anybody can act on. A Markdown table sizes itself.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from .. import cards
from . import card_metrics, metrics, results_db

#: Tracked, unlike `engine/data/`. A report is a record of what the game looked like on a date --
#: the same kind of artefact as a closed question -- so it belongs in the project's history.
REPORTS_DIR = Path(__file__).resolve().parents[4] / "project_management" / "balance"


def report_path(connection: sqlite3.Connection, run_id: str,
                directory: Path | None = None) -> Path:
    """`2026-08-28_1132_greedy-current.md`. Date first so the folder sorts chronologically, and
    the run id carries what kind of player produced it."""
    row = connection.execute("SELECT created FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    stamp = (row["created"] if row else "") or datetime.now().isoformat()
    when = datetime.fromisoformat(stamp).strftime("%Y-%m-%d_%H%M")
    return (directory or REPORTS_DIR) / f"{when}_{run_id}.md"


def _pct(rate: metrics.Rate) -> str:
    return "-" if not rate.total else f"{100 * rate.rate:.1f}%"


def _interval(rate: metrics.Rate) -> str:
    if not rate.total:
        return "-"
    low, high = rate.interval()
    return f"{100 * low:.0f}-{100 * high:.0f}%"


def _header(connection: sqlite3.Connection, run_id: str) -> list[str]:
    row = connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if row is None:
        raise SystemExit(f"no run '{run_id}' in the database")
    summary = metrics.match_summary(connection, run_id)
    # The subject's own record, when there is a subject. Every other number here is per SEAT,
    # which is right for a balance question and useless for "did the agent beat greedy" -- an eval
    # alternates the subject between seats, so seat 0's rate averages the two policies.
    subject = results_db.subject_record(connection, run_id)
    out = [
        f"# Balance report — `{run_id}`",
        "",
        f"| | |",
        f"|---|---|",
        f"| players | {row['policy0']} vs {row['policy1']} |",]
    if subject:
        rate = "-" if subject["rate"] is None else f"{100 * subject['rate']:.1f}%"
        out.append(f"| **{row['policy0']} vs {row['policy1']}** | **{rate}** "
                   f"({subject['wins']}-{subject['losses']} of {subject['decided']} decided) |")
    out += [
        f"| bag | {row['bag'] or 'engine default'} |",
        f"| games | {summary['games']} ({summary['unfinished']} unfinished) |",
        f"| median turns | {summary['median_turns']} |",
        f"| Aedyn reshuffles | {summary['reshuffles']:.2f} per game |",
        f"| first player | {summary['first_player']} of {summary['first_player'].total} decided |",
        f"| card set | `{row['card_set_hash']}` |",
        f"| git | `{row['git_sha']}`{' (dirty)' if row['git_dirty'] else ''} |",
        f"| training steps | {row['train_steps'] or 'n/a'} |",
        f"| recorded | {row['created']} |",
    ]
    if row["notes"]:
        out += ["", f"> {row['notes']}"]
    if row["card_set_hash"] == "legacy-unrecoverable":
        out += ["", "> **Legacy run.** These games were played on a card set that cannot be "
                    "recovered, so this report must never be compared with a current one."]
    out += [
        "",
        "**Two rules, because they are different rules (Q62).** A Harvester and a Starter Bag are",
        "chosen before the game, so they carry skill and must **converge** toward 50%. The Aedyn is",
        "shared and random, so it carries variance and is read against a **band** — spread is fine,",
        "a card that wins ninety per cent of the games it is bought in is not.",
    ]
    return out


def _matrix(connection: sqlite3.Connection, run_id: str) -> list[str]:
    cells = metrics.harvester_matrix(connection, run_id)
    overall = metrics.harvester_overall(connection, run_id)
    names = sorted({name for pair in cells for name in pair})

    out = ["", "## The Harvester matrix", "",
           "Seat 0's win rate. Rows are seat 0, columns seat 1. `~` marks a cell too thin to read.",
           "",
           "| seat 0 \\ seat 1 | " + " | ".join(names) + " |",
           "|---" * (len(names) + 1) + "|"]
    for row_name in names:
        cells_text = []
        for column in names:
            rate = cells.get((row_name, column))
            if rate is None or rate.rate is None:
                cells_text.append("–")
            else:
                mark = "~" if rate.thin else ""
                bold = "**" if row_name == column else ""
                cells_text.append(f"{bold}{mark}{100 * rate.rate:.0f}%{bold}")
        out.append(f"| **{row_name}** | " + " | ".join(cells_text) + " |")

    out += ["", "### The diagonal is not first-player advantage", "",
            "The bold diagonal is a mirror — the same Harvester on both sides — so the only",
            "asymmetry is who moves first. It is worth reading on its own, because the aggregate",
            "first-player figure above averages very large effects in both directions.", "",
            "| mirror | seat 0 wins | mean turns |", "|---|---|---|"]
    mirror_rows = connection.execute(
        "SELECT harvester0 h, COUNT(*) n,"
        " SUM(CASE WHEN winner=0 THEN 1 ELSE 0 END) w, AVG(turns) t"
        " FROM matches WHERE run_id=? AND harvester0=harvester1 AND winner IS NOT NULL"
        " GROUP BY harvester0 ORDER BY 1.0*w/n", (run_id,)).fetchall()
    for row in mirror_rows:
        out.append(f"| {row['h']} | {100 * row['w'] / row['n']:.1f}% "
                   f"({row['w']}/{row['n']}) | {row['t']:.1f} |")

    out += ["", "## Each Harvester, across both seats", "",
            "The number to balance on: a Harvester measured only as player 0 has first-player",
            "advantage baked into it.", "",
            "| Harvester | win rate | 95% interval | games |", "|---|---|---|---|"]
    for name, rate in sorted(overall.items(), key=lambda kv: -(kv[1].rate or 0)):
        out.append(f"| {name} | {_pct(rate)} | {_interval(rate)} | {rate.total} |")
    ordered = sorted((r.rate or 0) for r in overall.values())
    if ordered:
        out += ["", f"**Spread: {100 * (ordered[-1] - ordered[0]):.1f} points** "
                    f"({100 * ordered[0]:.1f}% to {100 * ordered[-1]:.1f}%)."]
    return out


def _cards(connection: sqlite3.Connection, run_id: str) -> list[str]:
    rows = card_metrics.per_card(connection, run_id)
    if not rows:
        return ["", "## Cards", "", "No buy data in this run."]
    baselines, adjusted = card_metrics.with_peers(rows)

    out = ["", "## The Aedyn, card by card", "",
           "**Read `vs peers`, not `win / bought`.** Win rate given bought tracks *cost* almost",
           "exactly, because a player who can afford an expensive card late was already winning —",
           "the purchase is a symptom of the lead rather than its cause. `vs peers` recentres each",
           "card on the median for its own printed cost. The table is sorted by `win / bought`;",
           "read down the `vs peers` column to judge it.", "",
           "Median `win / bought` per cost in this run: "
           + ", ".join(f"**{cost}** → {100 * value:.0f}%" for cost, value in sorted(baselines.items())),
           "",
           "| card | cost | faction | seen | buys | per match | cross | opened | contested "
           "| median turn | win / bought | vs peers | games | 95% |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    # Sorted by raw `win / bought`, which is the ordering asked for at the table -- `vs peers` is
    # still the column to JUDGE on, and the note above says so. Ordering and reading are separate
    # jobs: the sort answers "which cards won most when bought", the column answers "is that a
    # problem or is it just the cost".
    for card_id, row in sorted(rows.items(), key=lambda kv: -(kv[1]["rate"].rate or -1.0)):
        rate = row["rate"]
        per = "-" if row["buy_rate"] is None else f"{row['buy_rate']:.2f}"
        cross = "-" if not row["bought"] else f"{100 * row['cross'] / row['bought']:.0f}%"
        turn = "-" if row["median_turn"] is None else f"{row['median_turn']:.0f}"
        out.append(
            f"| `{card_id}` | {row['cost']} | {row['faction']} | {row['seen']} | {row['bought']} "
            f"| {per} | {cross} | {row['opened']} | {row['contested']} | {turn} "
            f"| {_pct(rate)} | **{100 * adjusted[card_id]:.1f}%** | {rate.total} "
            f"| {_interval(rate)} |")

    flagged = metrics.breaches(rows, {cid: r["cost"] for cid, r in rows.items()})
    out += ["", "### Cards whose interval clears the band", ""]
    if not flagged:
        out.append("None — no card in the pool is outside the band at this sample size.")
    for card_id, rate, direction, value in flagged:
        out.append(f"- **{direction}** `{card_id}` — {_pct(rate)} raw, "
                   f"{100 * value:.1f}% against its cost peers, {rate.total} games")

    out += ["", "### By group", "",
            "A whole faction or cost drifting is a systematic problem rather than a card to nudge.",
            ""]
    for field in ("faction", "cost", "type"):
        out += [f"**By {field}**", "", f"| {field} | win / bought | 95% | games |", "|---|---|---|---|"]
        for key, rate in card_metrics.by_group(rows, field).items():
            out.append(f"| {key} | {_pct(rate)} | {_interval(rate)} | {rate.total} |")
        out.append("")
    return out


def _footer() -> list[str]:
    return [
        "---",
        "",
        "## How to read a rate here",
        "",
        "Every rate carries its 95% interval, and it is there to be used. A rate over 400 games is",
        "worth about **five points either way**, so two numbers differing by four points may not",
        "differ at all. This project has already built four causal explanations on differences its",
        "samples could not carry; two of them turned out to be nothing.",
        "",
        "Regenerate with `python engine/tools/balance_report.py --run <id> --md`.",
    ]


def write_markdown(path: Path, connection: sqlite3.Connection, run_id: str) -> Path:
    lines = _header(connection, run_id)
    lines += _matrix(connection, run_id)
    lines += _cards(connection, run_id)
    lines += _footer()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
