"""The balance report as a page, because a 12 x 12 matrix is a scanning job.

The terminal tables are the primary output and this is the same numbers -- `balance_report.py`
passes its own rendered text in, so the page can never disagree with what was printed. What the
page adds is colour on the matrix, which is the one thing a monospace grid genuinely cannot do:
finding the 84% cell in a hundred and forty-four numbers is a search, and finding the red square
is a glance.

Self-contained by construction: one file, inline CSS, no fonts and no scripts. It gets opened from
a filesystem, mailed, or published as-is.
"""

from __future__ import annotations

import html
import sqlite3
from pathlib import Path

from .. import cards
from . import metrics

#: Diverging, centred on 50%. Blue is "seat 0 loses this cell", red is "seat 0 wins it" -- the
#: neutral middle is deliberately pale so a balanced matrix reads as empty and an outlier shouts.
def _colour(rate: float | None, thin: bool) -> str:
    if rate is None:
        return "var(--empty)"
    if thin:
        return "var(--thin)"
    span = (rate - 0.5) * 2  # -1 .. 1
    if span >= 0:
        return f"rgba(200, 60, 50, {min(abs(span), 1) * 0.85:.3f})"
    return f"rgba(50, 110, 200, {min(abs(span), 1) * 0.85:.3f})"


def _short(card_id: str) -> str:
    return card_id.replace("_root_induced", "*").replace("_apprentice", "")[:14]


def _matrix_html(connection: sqlite3.Connection, run_id: str) -> str:
    cells = metrics.harvester_matrix(connection, run_id)
    names = sorted({name for pair in cells for name in pair})
    rows = ["<table class='matrix'><thead><tr><th></th>"]
    rows += [f"<th class='vert'>{html.escape(_short(n))}</th>" for n in names]
    rows.append("</tr></thead><tbody>")
    for row_name in names:
        rows.append(f"<tr><th class='rowname'>{html.escape(_short(row_name))}</th>")
        for column_name in names:
            rate = cells.get((row_name, column_name))
            value = rate.rate if rate else None
            text = "-" if value is None else f"{100 * value:.0f}"
            title = (f"{row_name} (seat 0) vs {column_name} (seat 1): "
                     f"{text}% over {rate.total if rate else 0} decided games")
            mirror = " mirror" if row_name == column_name else ""
            rows.append(
                f"<td class='cell{mirror}' style='background:{_colour(value, rate.thin if rate else True)}' "
                f"title='{html.escape(title)}'>{text}</td>")
        rows.append("</tr>")
    rows.append("</tbody></table>")
    return "".join(rows)


def _overall_html(connection: sqlite3.Connection, run_id: str) -> str:
    overall = metrics.harvester_overall(connection, run_id)
    ordered = sorted(overall.items(), key=lambda kv: -(kv[1].rate or 0))
    rows = ["<table class='bars'><thead><tr><th>Harvester</th><th>win rate</th>"
            "<th>both seats</th><th>95% interval</th><th>n</th></tr></thead><tbody>"]
    for name, rate in ordered:
        value = rate.rate or 0
        low, high = rate.interval() or (0, 0)
        far = abs(value - 0.5) > 0.10
        rows.append(
            f"<tr><th>{html.escape(_short(name))}</th>"
            f"<td class='num {'off' if far else ''}'>{100 * value:.1f}%</td>"
            f"<td class='bar'><span class='track'>"
            f"<span class='fill' style='width:{100 * value:.1f}%;background:{_colour(value, False)}'></span>"
            f"<span class='mid'></span></span></td>"
            f"<td class='num small'>{100 * low:.0f}-{100 * high:.0f}%</td>"
            f"<td class='num small'>{rate.total}</td></tr>")
    rows.append("</tbody></table>")
    return "".join(rows)


def _cards_html(connection: sqlite3.Connection, run_id: str) -> str:
    stats = metrics.card_stats(connection, run_id)
    index = {card["id"]: card for card in cards.card_index()}
    aedyn = {cid: s for cid, s in stats.items()
             if index.get(cid, {}).get("source") == "aedyn"}
    costs = {cid: index.get(cid, {}).get("cost") for cid in stats}
    baselines = metrics.cost_baselines(aedyn, costs)
    flagged = {card_id for card_id, *_ in metrics.breaches(aedyn, costs)}

    def adjusted(card_id: str, card: dict) -> float:
        rate = card["rate"].rate
        peer = baselines.get(costs.get(card_id))
        if rate is None:
            return -1.0
        return rate - peer + 0.5 if peer is not None else rate

    rows = ["<table class='cards'><thead><tr><th>card</th><th>cost</th><th>seen</th>"
            "<th>buys</th><th>median turn</th><th>win | bought</th>"
            "<th>vs cost peers</th><th>n</th></tr></thead><tbody>"]
    for card_id, card in sorted(aedyn.items(), key=lambda kv: -adjusted(*kv)):
        rate = card["rate"]
        versus = adjusted(card_id, card)
        cost = costs.get(card_id)
        turn = card["median_turn"]
        rows.append(
            f"<tr class='{'flagged' if card_id in flagged else ''}'>"
            f"<th>{html.escape(_short(card_id))}</th>"
            f"<td class='num'>{'-' if cost is None else cost}</td>"
            f"<td class='num small'>{card['seen']}</td>"
            f"<td class='num small'>{card['bought']}</td>"
            f"<td class='num small'>{'-' if turn is None else format(turn, '.0f')}</td>"
            f"<td class='num small'>{rate}</td>"
            f"<td class='num' style='background:{_colour(versus, rate.thin)}'>"
            f"{100 * versus:.1f}%</td>"
            f"<td class='num small'>{rate.total}</td></tr>")
    rows.append("</tbody></table>")
    return "".join(rows)


STYLE = """
:root{--bg:#fbfaf7;--ink:#1d1c1a;--muted:#6b6862;--rule:#ddd8ce;--empty:#f2efe9;--thin:#e8e4db;}
@media (prefers-color-scheme: dark){:root{--bg:#16151a;--ink:#eceae5;--muted:#9a958c;
  --rule:#33313a;--empty:#232128;--thin:#2b2932;}}
*{box-sizing:border-box}
body{margin:0;padding:2rem 1.5rem 4rem;background:var(--bg);color:var(--ink);
  font:15px/1.55 ui-sans-serif,-apple-system,"Segoe UI",Roboto,sans-serif;}
main{max-width:1080px;margin:0 auto}
h1{font-size:1.6rem;margin:0 0 .25rem;letter-spacing:-.01em}
h2{font-size:1.1rem;margin:2.5rem 0 .4rem;letter-spacing:-.005em}
p.note{color:var(--muted);margin:.2rem 0 1rem;max-width:62ch}
.meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:.6rem 1.5rem;
  padding:1rem 0;border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);margin:1rem 0}
.meta div span{display:block;color:var(--muted);font-size:.78rem;text-transform:uppercase;
  letter-spacing:.06em}
.meta div b{font-weight:600;font-variant-numeric:tabular-nums}
.warn{background:rgba(200,60,50,.12);border-left:3px solid rgb(200,60,50);padding:.7rem .9rem;
  margin:1rem 0;border-radius:0 4px 4px 0}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
table{border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:.82rem}
th{font-weight:600;text-align:left}
.matrix th.vert{writing-mode:vertical-rl;transform:rotate(180deg);padding:.3rem .1rem;
  font-weight:500;color:var(--muted);font-size:.72rem}
.matrix th.rowname{padding-right:.6rem;white-space:nowrap;font-size:.75rem}
.matrix td.cell{width:2.4rem;height:1.9rem;text-align:center;border:1px solid var(--bg);
  font-size:.72rem}
.matrix td.mirror{outline:1px dashed var(--muted);outline-offset:-2px}
.bars th{padding:.25rem .8rem .25rem 0;white-space:nowrap;font-weight:500}
.bars .track{position:relative;display:block;width:260px;height:.65rem;background:var(--empty);
  border-radius:2px;overflow:hidden}
.bars .fill{position:absolute;left:0;top:0;bottom:0}
.bars .mid{position:absolute;left:50%;top:0;bottom:0;width:1px;background:var(--muted);opacity:.6}
td.num{text-align:right;padding:.2rem .55rem;font-variant-numeric:tabular-nums}
td.num.small{color:var(--muted);font-size:.76rem}
td.num.off{font-weight:700}
.cards th{padding:.2rem .6rem .2rem 0;font-weight:500;white-space:nowrap}
.cards thead th{color:var(--muted);font-size:.72rem;text-transform:uppercase;letter-spacing:.05em;
  border-bottom:1px solid var(--rule);padding-bottom:.35rem}
.cards tr.flagged th{font-weight:700}
.cards tr.flagged{outline:1px solid rgba(200,60,50,.5)}
pre{overflow-x:auto;background:var(--empty);padding:1rem;border-radius:4px;font-size:.72rem;
  line-height:1.45}
details{margin-top:2rem}summary{cursor:pointer;color:var(--muted)}
"""


def write_html(path: Path, connection: sqlite3.Connection, run_id: str, text: str) -> Path:
    row = connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    summary = metrics.match_summary(connection, run_id)
    legacy = row["card_set_hash"] == "legacy-unrecoverable"

    meta = "".join(
        f"<div><span>{label}</span><b>{html.escape(str(value))}</b></div>"
        for label, value in [
            ("players", f"{row['policy0']} vs {row['policy1']}"),
            ("bag", row["bag"] or "engine default"),
            ("games", f"{summary['games']} ({summary['unfinished']} unfinished)"),
            ("median turns", summary["median_turns"]),
            ("first player", str(summary["first_player"])),
            ("card set", row["card_set_hash"][:16]),
            ("training steps", row["train_steps"] or "n/a"),
        ])

    warning = ""
    if legacy:
        warning = ("<div class='warn'><b>Legacy run.</b> These games were played on a card set "
                   "that cannot be recovered, so this run must never be pooled or diffed with a "
                   "current one. It is kept only as a baseline of its own.</div>")

    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Balance report - {html.escape(run_id)}</title><style>{STYLE}</style></head><body><main>
<h1>{html.escape(run_id)}</h1>
<p class="note">Harvesters and the Starter Bag are chosen before the game, so they carry skill and
must <b>converge</b> toward 50%. The Aedyn is shared and random, so it carries variance and is read
against a <b>band</b>. Two rules, one report.</p>
<div class="meta">{meta}</div>
{warning}

<h2>Harvester matrix</h2>
<p class="note">Seat 0's win rate. Rows are seat 0, columns seat 1. Red is seat 0 winning, blue is
seat 0 losing, pale is balanced. The dashed diagonal is a mirror, so it reads as first-player
advantage rather than as a Harvester.</p>
<div class="scroll">{_matrix_html(connection, run_id)}</div>

<h2>Across both seats</h2>
<p class="note">The number to balance on: a Harvester measured only as player 0 has first-player
advantage baked into it. Bold is more than ten points from even.</p>
<div class="scroll">{_overall_html(connection, run_id)}</div>

<h2>The Aedyn</h2>
<p class="note">Read <b>vs cost peers</b>, not <b>win | bought</b>. Win rate given bought tracks
cost almost exactly, because a player who can afford an expensive card late was already winning --
the purchase is a symptom of the lead rather than its cause. The last column recentres each card on
the median of its own cost. Outlined rows breach the band with a confidence interval that clears
it.</p>
<div class="scroll">{_cards_html(connection, run_id)}</div>

<details><summary>The same report as text</summary><pre>{html.escape(text)}</pre></details>
</main></body></html>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
    return path
