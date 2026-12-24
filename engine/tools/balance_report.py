"""The balance log: the N x N Harvester matrix, the starter bag, and the Aedyn distribution.

    python engine/tools/balance_report.py --run phase4-greedy
    python engine/tools/balance_report.py --run agent-v1 --against phase4-greedy --html out.html

Three tables, and they are read against **different rules** (Q62):

* **Harvesters must converge.** Chosen before the game, so they carry skill; a spread is a design
  failure. The matrix is 12 x 12 ordered cells with the diagonal reading as first-player advantage.
* **The Starter Bag must converge**, for the same reason, and is compared across ratios.
* **The Aedyn is read against a band.** Shared and random, so spread is variance doing its job --
  but a card at ninety per cent is not variance, it is a card that decides who reaches it first.

**A run is never pooled with a run on a different card set.** That is what `card_set_hash` is for,
and the header says so out loud rather than the comparison quietly averaging two different games.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import cards  # noqa: E402
from aedyn_climb.analysis import metrics, results_db  # noqa: E402

DEFAULT_DB = REPO_ROOT / "engine" / "data" / "results.db"


def short(card_id: str) -> str:
    return card_id.replace("_root_induced", "*")[:12]


def header(connection, run_id: str) -> list[str]:
    row = connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if row is None:
        raise SystemExit(f"no run '{run_id}' in the database")
    summary = metrics.match_summary(connection, run_id)
    lines = [
        f"run            {run_id}  ({row['kind']})",
        f"players        {row['policy0']} vs {row['policy1']}",
        f"bag            {row['bag'] or 'engine default'}",
        f"card set       {row['card_set_hash']}"
        + ("   <-- LEGACY: not comparable with a current run"
           if row["card_set_hash"] == "legacy-unrecoverable" else ""),
        f"git            {row['git_sha']}{' (dirty)' if row['git_dirty'] else ''}",
        f"training steps {row['train_steps'] if row['train_steps'] else 'n/a'}",
        "",
        f"games          {summary['games']}  "
        f"({summary['unfinished']} unfinished, "
        f"{100 * summary['unfinished'] / max(summary['games'], 1):.1f}%)",
        f"median turns   {summary['median_turns']}",
        f"reshuffles     {summary['reshuffles']:.2f} per game",
        f"first player   {summary['first_player']}  "
        f"of {summary['first_player'].total} decided",
    ]
    if row["notes"]:
        lines.append(f"notes          {row['notes']}")
    return lines


def matrix_table(connection, run_id: str) -> list[str]:
    cells = metrics.harvester_matrix(connection, run_id)
    overall = metrics.harvester_overall(connection, run_id)
    names = sorted({name for pair in cells for name in pair})
    width = 7

    lines = [
        "",
        "HARVESTER MATRIX -- seat 0's win rate. Rows are seat 0, columns seat 1.",
        "The rule is CONVERGE: a Harvester is chosen before the game, so it carries skill.",
        "The diagonal is a mirror, so it reads as first-player advantage and not as a Harvester.",
        "",
    ]
    lines.append(" " * 13 + "".join(f"{short(n)[:width - 1]:>{width}}" for n in names))
    for row_name in names:
        cells_text = []
        for column_name in names:
            rate = cells.get((row_name, column_name))
            if rate is None or rate.rate is None:
                cells_text.append(f"{'-':>{width}}")
            elif rate.thin:
                cells_text.append(f"{'~' + str(rate):>{width}}")
            else:
                cells_text.append(f"{str(rate):>{width}}")
        lines.append(f"{short(row_name):<13}" + "".join(cells_text))

    lines += ["", "Overall, across BOTH seats (this is the number to balance on):"]
    ordered = sorted(overall.items(), key=lambda kv: -(kv[1].rate or 0))
    for name, rate in ordered:
        low, high = rate.interval() or (0, 0)
        bar = _bar(rate.rate or 0)
        lines.append(f"  {short(name):<14} {str(rate):>6}  {bar}  "
                     f"[{100 * low:.0f}-{100 * high:.0f}%]  n={rate.total}")
    if ordered:
        best, worst = ordered[0][1].rate or 0, ordered[-1][1].rate or 0
        lines.append(f"  spread {100 * (best - worst):.1f} points "
                     f"({100 * worst:.1f}% to {100 * best:.1f}%)")
    return lines


def _bar(rate: float, width: int = 20) -> str:
    """A 20-cell bar with 50% marked. Reading a matrix is a scanning job and a number column is
    the wrong shape for it."""
    filled = int(round(rate * width))
    cells = ["#" if i < filled else "." for i in range(width)]
    middle = width // 2
    if cells[middle] == ".":
        cells[middle] = "|"
    return "".join(cells)


def card_tables(connection, run_id: str) -> list[str]:
    stats = metrics.card_stats(connection, run_id)
    index = {card["id"]: card for card in cards.card_index()}
    starters = {cid: s for cid, s in stats.items()
                if index.get(cid, {}).get("source") == "starter"}
    aedyn = {cid: s for cid, s in stats.items()
             if index.get(cid, {}).get("source") == "aedyn"}

    costs = {cid: index.get(cid, {}).get("cost") for cid in stats}
    baselines = metrics.cost_baselines(aedyn, costs)

    lines = ["", "AEDYN -- the whole distribution, sorted by win rate given bought.",
             "The rule is a BAND, not convergence: spread is variance doing its job, and only a",
             f"breach of {100 * metrics.BAND_LOW:.0f}-{100 * metrics.BAND_HIGH:.0f}% is a problem."
             " A card inside the band is still printed.",
             "",
             "READ `vs peers`, NOT `win|bought`. Win rate given bought tracks COST almost exactly",
             "-- a player who can afford an 8-cost card on turn 40 was already winning, so the",
             "purchase is a symptom of the lead rather than its cause. `vs peers` recentres each",
             "card on the mean for its own printed cost, which is the comparison that means",
             "something. The rows are ordered by `win|bought`; judge down the `vs peers` column.",
             "The per-cost means for this run:",
             "    " + "  ".join(f"cost {cost}: {100 * mean:.0f}%"
                                for cost, mean in sorted(baselines.items())),
             "",
             f"  {'card':<26}{'seen':>7}{'buys':>7}{'per mt':>8}{'cross%':>8}"
             f"{'cost':>6}{'turn':>6}{'win|bought':>12}{'vs peers':>10}{'n':>7}"]
    # Sorted by raw `win|bought`. `vs peers` remains the column to judge on -- the paragraph above
    # says so -- but the ordering people scan by is the raw rate.
    for card_id, card in sorted(aedyn.items(), key=lambda kv: -(kv[1]["rate"].rate or -1.0)):
        lines.append(_card_line(card_id, card, baselines.get(costs.get(card_id))))

    flagged = metrics.breaches(aedyn, costs)
    lines += ["", "  Aedyn cards whose CONFIDENCE INTERVAL clears the band, cost-adjusted:"]
    if not flagged:
        lines.append("    none -- no card in the pool is outside the band at this sample.")
    for card_id, rate, direction, adjusted in flagged:
        low, high = rate.interval()
        lines.append(f"    {direction:<6} {short(card_id):<20} raw {str(rate):>6} "
                     f"vs peers {100 * adjusted:.1f}%  [{100 * low:.0f}-{100 * high:.0f}%]"
                     f"  n={rate.total}")

    lines += ["", "STARTER CARDS -- the rule is CONVERGE (chosen before the game)."]
    if not starters:
        lines += [
            "",
            "  Nothing to print, and that is the finding rather than a gap in the tooling.",
            "  A starter is never in the Observation, so it is never bought -- and with the pool",
            "  at eight cards (four factions x one creature, one Provisions) BOTH players hold",
            "  the same starters in every game. A card both sides have cannot separate them, so",
            "  win-rate-given-held is undefined for a starter by construction, not by omission.",
            "",
            "  What IS measurable today is the RATIO: Q26's 7/3 against 9/1 and 5/5, as three",
            "  equal-budget runs compared with --against. Per-CARD starter balance has to wait",
            "  for Q27 to widen the pool, which is the point at which a bag becomes a choice",
            "  between cards rather than a choice of how many.",
        ]
    else:
        lines += ["",
                  f"  {'card':<26}{'seen':>7}{'buys':>7}{'per mt':>8}{'cross%':>8}"
                  f"{'cost':>6}{'turn':>6}{'win|bought':>12}{'vs peers':>10}{'n':>7}"]
        for card_id, card in sorted(starters.items(), key=lambda kv: -(kv[1]["rate"].rate or -1)):
            lines.append(_card_line(card_id, card, None))
    return lines


def _card_line(card_id: str, card: dict, peer: float | None) -> str:
    """One row. `per mt` is buys per match the card appeared in -- it exceeds 1 routinely, because
    a card has several `copies` in the Aedyn and both players may buy one."""
    per_match = f"{card['buy_rate']:.2f}" if card["buy_rate"] is not None else "-"
    cross = f"{100 * card['cross'] / card['bought']:.0f}%" if card["bought"] else "-"
    cost = f"{card['median_cost']:.0f}" if card["median_cost"] is not None else "-"
    turn = f"{card['median_turn']:.0f}" if card["median_turn"] is not None else "-"
    rate = card["rate"]
    mark = "~" if rate.thin else " "
    if peer is not None and rate.rate is not None:
        versus = f"{100 * (rate.rate - peer) + 50:.1f}%"
    else:
        versus = "-"
    return (f"  {short(card_id):<26}{card['seen']:>7}{card['bought']:>7}{per_match:>8}"
            f"{cross:>8}{cost:>6}{turn:>6}{mark}{str(rate):>11}{versus:>10}{rate.total:>7}")


def comparison(connection, run_id: str, against: str) -> list[str]:
    """Two runs side by side, refusing to compare across card sets OR across rules (Q68)."""
    sets = results_db.card_sets_in(connection, [run_id, against])
    lines = ["", f"AGAINST {against}"]
    if len(sets) > 1:
        lines += [
            "  REFUSED: these runs were played on different card sets, so a difference between",
            "  them is not attributable to anything. This is what card_set_hash is for.",
            f"  {sorted(sets)}",
        ]
        return lines

    # Q68. The cards being identical is a weaker claim than the game being identical: Q67 changed
    # no card file and changed who a Fruit pays. Two different KNOWN hashes is a fact and refuses;
    # an unknown is an absence of evidence and warns, because refusing on it would block every
    # comparison between runs that predate the column.
    rules = results_db.rule_sets_in(connection, [run_id, against])
    known = rules - {"unknown"}
    if len(known) > 1:
        lines += [
            "  REFUSED: same cards, DIFFERENT RULES. A rules change moves the game under both",
            "  runs without touching a card file, so card_set_hash cannot see it and this can.",
            f"  {sorted(known)}",
        ]
        return lines
    if "unknown" in rules:
        lines += [
            "  WARNING: at least one of these runs predates the rules fingerprint, so whether",
            "  they were played under the same rules is unrecorded rather than confirmed. Check",
            "  the git shas by hand before drawing anything from a small difference.",
        ]
    mine = metrics.harvester_overall(connection, run_id)
    theirs = metrics.harvester_overall(connection, against)
    lines.append(f"  {'harvester':<16}{'this':>8}{'that':>8}{'delta':>9}")
    for name in sorted(set(mine) | set(theirs)):
        a, b = mine.get(name), theirs.get(name)
        if not (a and b and a.rate is not None and b.rate is not None):
            continue
        lines.append(f"  {short(name):<16}{str(a):>8}{str(b):>8}"
                     f"{100 * (a.rate - b.rate):>+8.1f}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", default=None,
                        help="the run to report on; not needed with --list")
    parser.add_argument("--against", default=None, help="a second run to diff against")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--list", action="store_true", help="list the runs and stop")
    parser.add_argument("--html", type=Path, default=None)
    parser.add_argument("--md", nargs="?", const="auto", default=None,
                        help="write a dated Markdown report; with no path it goes to "
                             "project_management/balance/<date>_<run>.md")
    args = parser.parse_args(argv)

    connection = results_db.connect(args.db)
    if args.list:
        # Listing is a different question from reporting, so it does not need a run named.
        for row in results_db.runs(connection):
            print(f"{row['run_id']:<28} {row['kind']:<9} {row['matches']:>6} matches  "
                  f"{row['policy0']} vs {row['policy1']}  cards {row['card_set_hash'][:12]}")
        return 0

    if not args.run:
        parser.error("--run is required unless you are listing")
    lines = header(connection, args.run)
    lines += matrix_table(connection, args.run)
    lines += card_tables(connection, args.run)
    if args.against:
        lines += comparison(connection, args.run, args.against)
    text = "\n".join(lines)
    print(text)
    if args.html:
        from aedyn_climb.analysis.report_html import write_html

        write_html(args.html, connection, args.run, text)
        print(f"\nwrote {args.html}")
    if args.md:
        from aedyn_climb.analysis import report_md

        target = (report_md.report_path(connection, args.run) if args.md == "auto"
                  else Path(args.md))
        report_md.write_markdown(target, connection, args.run)
        print(f"\nwrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
