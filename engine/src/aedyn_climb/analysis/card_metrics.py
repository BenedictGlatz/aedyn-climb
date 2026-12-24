"""Per-card numbers, in more depth than the balance summary prints.

`metrics.card_stats` answers the one question the Harvester report needs -- is this card outside
its band. This answers the questions asked when you are looking at ONE card and deciding whether
to change it: when does it get bought, who reaches across the table for it, does it win early or
late, and how often do both players end up holding one.

**Everything here is derived from the buy log**, which is `Tally` watching states go past rather
than the engine reporting on itself. Nothing in the engine had to grow an event for any of it.

The reading rule from Q62 carries over unchanged and is worth repeating where the numbers are:
`win | bought` tracks COST, because affording an expensive card late is a symptom of already being
ahead. Judge a card against `vs peers`, never against 50%.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from .. import cards
from . import metrics

#: Buy-turn buckets. Chosen against the measured game, not by taste: greedy self-play has a median
#: game of 12 turns and a p90 of 32, so "early" is the opening, "late" is past the median game.
EARLY, MID = 5, 15


def _bucket(turn: int) -> str:
    if turn <= EARLY:
        return "early"
    return "mid" if turn <= MID else "late"


def per_card(connection: sqlite3.Connection, run_id: str) -> dict[str, dict[str, Any]]:
    """Everything the buy log can say about each card, one row per card id."""
    index = {card["id"]: card for card in cards.card_index()}
    base = metrics.card_stats(connection, run_id)

    winners = {row["match_id"]: row["winner"] for row in connection.execute(
        "SELECT match_id, winner FROM matches WHERE run_id = ?", (run_id,))}

    rows = connection.execute(
        "SELECT card_id, match_id, player, cross, cost, turn FROM buys WHERE run_id = ?"
        " ORDER BY match_id, turn", (run_id,)).fetchall()

    holders: dict[tuple[str, int], set[int]] = {}
    #: (card, match) -> the earliest turn it was bought in that game. Built in the SAME pass as
    #: everything else: the first version re-scanned every buy row for each holder, which is
    #: quarter of a million rows times a hundred thousand holders and does not finish.
    first_turn: dict[tuple[str, int], int] = {}
    first_buy: dict[int, tuple[str, int]] = {}
    detail: dict[str, dict[str, Any]] = {}

    for row in rows:
        card = detail.setdefault(row["card_id"], {
            "by_bucket": {"early": [0, 0], "mid": [0, 0], "late": [0, 0]},
            "prices": [], "contested": 0, "opened": 0,
        })
        card["prices"].append(row["cost"])
        key_cm = (row["card_id"], row["match_id"])
        holders.setdefault(key_cm, set()).add(row["player"])
        if key_cm not in first_turn or row["turn"] < first_turn[key_cm]:
            first_turn[key_cm] = row["turn"]
        key = (row["match_id"], row["player"])
        if key not in first_buy:
            first_buy[key] = (row["card_id"], row["turn"])

    for (match_id, _player), (card_id, _turn) in first_buy.items():
        detail.setdefault(card_id, {
            "by_bucket": {"early": [0, 0], "mid": [0, 0], "late": [0, 0]},
            "prices": [], "contested": 0, "opened": 0})["opened"] += 1

    # A game where both players bought a copy tells you nothing about which side it helped, so it
    # is counted separately rather than silently dropped -- a high contested count is itself a
    # statement that the card is wanted by everybody.
    for (card_id, match_id), players in holders.items():
        winner = winners.get(match_id)
        if len(players) != 1:
            detail[card_id]["contested"] += 1
            continue
        if winner is None:
            continue
        holder = next(iter(players))
        bucket = _bucket(first_turn.get((card_id, match_id), MID))
        tally = detail[card_id]["by_bucket"][bucket]
        tally[1] += 1
        if winner == holder:
            tally[0] += 1

    out: dict[str, dict[str, Any]] = {}
    for card_id, stats in base.items():
        card = index.get(card_id, {})
        if card.get("source") != "aedyn":
            continue
        extra = detail.get(card_id, {"by_bucket": {"early": [0, 0], "mid": [0, 0], "late": [0, 0]},
                                     "prices": [], "contested": 0, "opened": 0})
        out[card_id] = {
            **stats,
            "cost": card.get("cost"),
            "faction": card.get("faction"),
            "type": card.get("type"),
            "copies": card.get("copies"),
            "keywords": card.get("keywords") or [],
            "effects": len(card.get("effects") or []),
            "contested": extra["contested"],
            "opened": extra["opened"],
            "early": metrics.Rate(*extra["by_bucket"]["early"]),
            "mid": metrics.Rate(*extra["by_bucket"]["mid"]),
            "late": metrics.Rate(*extra["by_bucket"]["late"]),
        }
    return out


def with_peers(rows: dict[str, dict[str, Any]]) -> tuple[dict[str, float], dict[str, float]]:
    """`(baseline per cost, adjusted rate per card)`.

    The adjustment is the whole reason this table is readable -- see `metrics.cost_baselines`.
    """
    costs = {card_id: row["cost"] for card_id, row in rows.items()}
    baselines = metrics.cost_baselines(rows, costs)
    adjusted = {}
    for card_id, row in rows.items():
        rate = row["rate"].rate
        peer = baselines.get(row["cost"])
        adjusted[card_id] = (rate - peer + 0.5) if (rate is not None and peer is not None) \
            else (rate if rate is not None else -1.0)
    return baselines, adjusted


def by_group(rows: dict[str, dict[str, Any]], field: str) -> dict[Any, metrics.Rate]:
    """Aggregate win-given-bought by a card field -- faction, cost, type.

    Useful for the question a per-card table cannot answer: is a whole FACTION winning, which
    would be a systematic problem rather than a card to nudge.
    """
    out: dict[Any, list[int]] = {}
    for row in rows.values():
        tally = out.setdefault(row.get(field), [0, 0])
        tally[0] += row["rate"].wins
        tally[1] += row["rate"].total
    return {key: metrics.Rate(*value) for key, value in sorted(
        out.items(), key=lambda kv: str(kv[0]))}
