"""The queries a balance pass asks, separated from how they are printed.

Split from `balance_report.py` so the numbers can be tested without parsing a table, and so a new
question is a function here rather than an edit to a renderer.

**Two acceptance rules, and keeping them apart is the point (Q62).** A Harvester and a Starter Bag
are chosen BEFORE the game, so they carry skill and must CONVERGE toward 50%. The Aedyn is a
shared random pool neither player chooses from, so it carries variance and is allowed to SPREAD --
but spread is not the same thing as a ceiling, and a card winning ninety per cent of the games it
is bought in is not variance, it is a card that decides who reaches it first. So the Aedyn is
measured with the same statistics and read against a BAND.
"""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass
from typing import Any

#: The Aedyn band. A starting line to be argued with once there is a distribution to look at,
#: which is why the report prints the whole distribution beside it rather than only the breaches.
BAND_LOW, BAND_HIGH = 0.35, 0.65

#: A cost bucket needs this many cards before its own median means anything -- see
#: `cost_baselines`. There are only four 8-cost cards in the whole Aedyn.
MIN_PEERS = 3

#: Below this many decided games a rate is noise. A 100%-of-three cell is not a result, and the
#: report marks it rather than letting it sort to the top of a table.
MIN_SAMPLE = 30


@dataclass
class Rate:
    """A win rate that knows how thin it is."""

    wins: int
    total: int

    @property
    def rate(self) -> float | None:
        return self.wins / self.total if self.total else None

    @property
    def thin(self) -> bool:
        return self.total < MIN_SAMPLE

    def interval(self, z: float = 1.96) -> tuple[float, float] | None:
        """Wilson score interval. Used rather than the normal approximation because the counts
        here are small in the tails, which is exactly where a balance flag gets raised."""
        if not self.total:
            return None
        n, p = self.total, self.wins / self.total
        denominator = 1 + z * z / n
        centre = (p + z * z / (2 * n)) / denominator
        spread = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
        return max(0.0, centre - spread), min(1.0, centre + spread)

    def __str__(self) -> str:
        if not self.total:
            return "  -  "
        return f"{100 * self.wins / self.total:.1f}%"


def harvester_matrix(connection: sqlite3.Connection, run_id: str) -> dict[tuple[str, str], Rate]:
    """The N x N: `(seat 0 Harvester, seat 1 Harvester) -> seat 0's win rate`.

    Ordered pairs, mirrors included. The DIAGONAL is first-player advantage per Harvester, since a
    mirror is the one matchup whose result says something about going first and nothing about the
    Harvesters -- which is why `selfplay.py` round-robins ordered pairs rather than sampling.
    """
    rows = connection.execute(
        "SELECT harvester0, harvester1,"
        "       SUM(CASE WHEN winner = 0 THEN 1 ELSE 0 END) AS wins,"
        "       SUM(CASE WHEN winner IS NOT NULL THEN 1 ELSE 0 END) AS decided"
        " FROM matches WHERE run_id = ? GROUP BY harvester0, harvester1", (run_id,)).fetchall()
    return {(row["harvester0"], row["harvester1"]): Rate(row["wins"], row["decided"])
            for row in rows}


def harvester_overall(connection: sqlite3.Connection, run_id: str) -> dict[str, Rate]:
    """Each Harvester's win rate across both seats.

    Both seats deliberately: a Harvester measured only as player 0 has first-player advantage
    baked into its number, and the whole point of the matrix is to separate the two.
    """
    rows = connection.execute(
        "SELECT h AS harvester, SUM(won) AS wins, COUNT(*) AS decided FROM ("
        "  SELECT harvester0 AS h, CASE WHEN winner = 0 THEN 1 ELSE 0 END AS won"
        "    FROM matches WHERE run_id = ? AND winner IS NOT NULL"
        "  UNION ALL"
        "  SELECT harvester1 AS h, CASE WHEN winner = 1 THEN 1 ELSE 0 END AS won"
        "    FROM matches WHERE run_id = ? AND winner IS NOT NULL"
        ") GROUP BY h", (run_id, run_id)).fetchall()
    return {row["harvester"]: Rate(row["wins"], row["decided"]) for row in rows}


def first_player(connection: sqlite3.Connection, run_id: str) -> Rate:
    row = connection.execute(
        "SELECT SUM(CASE WHEN winner = starting_player THEN 1 ELSE 0 END) AS wins,"
        "       COUNT(*) AS decided"
        " FROM matches WHERE run_id = ? AND winner IS NOT NULL", (run_id,)).fetchone()
    return Rate(row["wins"] or 0, row["decided"] or 0)


def card_stats(connection: sqlite3.Connection, run_id: str) -> dict[str, dict[str, Any]]:
    """Per card: seen, bought, cross-bought, median buy turn, and win rate GIVEN BOUGHT.

    "Win rate when in deck" is the clean metric the design frame names, and it is clean here for a
    structural reason: the Aedyn is fixed and shared, so every game draws from the same 80 cards
    and per-card numbers are comparable across every logged match.

    A card bought by BOTH players in one game contributes to neither side's tally. That is not a
    rounding-away of an inconvenience -- when both players hold a copy the card cannot be what
    separated them, and counting it for the winner would credit it for a game it did not decide.
    """
    seen = {row["card_id"]: row["matches"] for row in connection.execute(
        "SELECT card_id, COUNT(DISTINCT match_id) AS matches FROM card_seen"
        " WHERE run_id = ? GROUP BY card_id", (run_id,)).fetchall()}

    rows = connection.execute(
        "SELECT b.card_id, b.match_id, b.player, b.cross, b.cost, b.turn, m.winner"
        " FROM buys b JOIN matches m ON m.run_id = b.run_id AND m.match_id = b.match_id"
        " WHERE b.run_id = ?", (run_id,)).fetchall()

    holders: dict[tuple[str, int], set[int]] = {}
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        card = out.setdefault(row["card_id"], {
            "seen": seen.get(row["card_id"], 0), "bought": 0, "cross": 0,
            "turns": [], "costs": [], "wins": 0, "decided": 0})
        card["bought"] += 1
        card["cross"] += int(row["cross"])
        card["turns"].append(row["turn"])
        if row["cost"] is not None:
            card["costs"].append(row["cost"])
        holders.setdefault((row["card_id"], row["match_id"]), set()).add(row["player"])

    winners = {row["match_id"]: row["winner"] for row in connection.execute(
        "SELECT match_id, winner FROM matches WHERE run_id = ?", (run_id,)).fetchall()}
    for (card_id, match_id), players in holders.items():
        winner = winners.get(match_id)
        if winner is None or len(players) != 1:
            continue  # unfinished, or both players held it -- see the docstring
        out[card_id]["decided"] += 1
        out[card_id]["wins"] += int(winner in players)

    for card_id, card in out.items():
        card["rate"] = Rate(card["wins"], card["decided"])
        card["median_turn"] = _median(card["turns"])
        card["median_cost"] = _median(card["costs"])
        card["buy_rate"] = card["bought"] / card["seen"] if card["seen"] else None
    for card_id, matches in seen.items():
        out.setdefault(card_id, {
            "seen": matches, "bought": 0, "cross": 0, "turns": [], "costs": [],
            "wins": 0, "decided": 0, "rate": Rate(0, 0), "median_turn": None,
            "median_cost": None, "buy_rate": 0.0})
    return out


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2


def cost_baselines(stats: dict[str, dict[str, Any]],
                   costs: dict[str, int | None]) -> dict[int, float]:
    """MEDIAN win-rate-given-bought per printed cost.

    **This is the correction that makes the Aedyn table readable at all**, and the raw numbers are
    what showed it was needed: over the Phase 4 baseline, `win|bought` tracks COST almost
    perfectly -- cost-8 cards sit near 63%, cost-1 cards near 49%. That is not a statement about
    those cards. It is reverse causation: a player who can afford an 8-cost card on turn 40 was
    already winning, and the purchase is a symptom of the lead rather than its cause.

    So a card is judged against **its own cost peers**, not against 50%. An expensive card at 62%
    when every expensive card sits at 63% is unremarkable; a 2-cost at 62% is the outlier.

    **The median, not the mean, and that is not a detail.** A cost bucket holds only a handful of
    cards -- there are four 8-costs in the whole Aedyn -- so a genuine outlier drags the mean far
    enough to hide itself: two cards at 50% and 70% give a mean of 60%, and the 70% card then
    reads as merely +10 instead of as the outlier it is. The median moves hardly at all, which is
    the entire reason to use it here. Found by a test that set out to check something else.
    """
    buckets: dict[int, list[float]] = {}
    everything: list[float] = []
    for card_id, card in stats.items():
        cost = costs.get(card_id)
        rate = card["rate"]
        if cost is None or rate.thin or rate.rate is None:
            continue
        buckets.setdefault(cost, []).append(rate.rate)
        everything.append(rate.rate)

    overall = _median(everything)
    out: dict[int, float] = {}
    for cost, values in buckets.items():
        # A bucket of one or two cards cannot supply a baseline: with two cards the median IS the
        # midpoint, so a single outlier still drags it halfway and hides itself. Below MIN_PEERS
        # the pool-wide median is the better estimate -- it is at least not contaminated by the
        # card being judged.
        out[cost] = _median(values) if len(values) >= MIN_PEERS else overall
    return out


def breaches(stats: dict[str, dict[str, Any]],
             costs: dict[str, int | None] | None = None) -> list[tuple[str, Rate, str, float]]:
    """Cards outside the band, at a sample worth believing.

    Both tails, and the second is the easier to forget: a card nobody ever wins with is dead
    weight in an eighty-card pool, which is a different failure from a card that wins on sight but
    a failure all the same.

    When `costs` is given the comparison is made against the card's **cost peers** rather than
    against a flat 50% -- see `cost_baselines` for why the flat version is misleading. The band is
    then applied to the card's distance from its peers, recentred on 50%.
    """
    baselines = cost_baselines(stats, costs) if costs else {}
    found = []
    for card_id, card in sorted(stats.items()):
        rate = card["rate"]
        if rate.thin or rate.rate is None:
            continue
        peer = baselines.get((costs or {}).get(card_id))
        adjusted = rate.rate - peer + 0.5 if peer is not None else rate.rate
        # Flagged on the INTERVAL, not the point estimate: a card whose confidence interval still
        # straddles the band has not been SHOWN to breach it.
        low, high = rate.interval()
        shift = adjusted - rate.rate
        if low + shift > BAND_HIGH:
            found.append((card_id, rate, "above", adjusted))
        elif high + shift < BAND_LOW:
            found.append((card_id, rate, "below", adjusted))
    return sorted(found, key=lambda entry: -entry[3])


def match_summary(connection: sqlite3.Connection, run_id: str) -> dict[str, Any]:
    row = connection.execute(
        "SELECT COUNT(*) AS games,"
        "       SUM(CASE WHEN winner IS NULL THEN 1 ELSE 0 END) AS unfinished,"
        "       AVG(turns) AS mean_turns, AVG(reshuffles) AS reshuffles"
        " FROM matches WHERE run_id = ?", (run_id,)).fetchone()
    turns = [r["turns"] for r in connection.execute(
        "SELECT turns FROM matches WHERE run_id = ? AND winner IS NOT NULL", (run_id,))]
    return {
        "games": row["games"] or 0,
        "unfinished": row["unfinished"] or 0,
        "median_turns": _median(turns),
        "reshuffles": row["reshuffles"] or 0.0,
        "first_player": first_player(connection, run_id),
    }
