"""What a match is worth measuring, measured from the outside.

Every number here is **derived by watching states go past**, never by adding an event to the
engine. That is deliberate: `event_log` is part of the state, it exists to answer four cards
(Phase 2), and growing it for a statistic would change the thing being measured and break every
golden replay along the way.

The design frame calls "win rate when in deck" a clean metric here, because the Aedyn is fixed
and shared -- so the two numbers a card needs are how often it was *seen* in an Observation and
how often it was *bought*, and both are collected per card id rather than per instance.
"""

from __future__ import annotations

from typing import Any

from .. import market, state as st

State = dict[str, Any]
Action = dict[str, Any]


class Tally:
    """One match's counters. Fed a state before and after each action, in order."""

    def __init__(self) -> None:
        self.buys: list[dict[str, Any]] = []
        self.refreshes = [0, 0]
        self.seen: dict[str, int] = {}
        self.reshuffles = 0
        self.actions = 0
        self._seen_instances: set[str] = set()
        self._aedyn_left: int | None = None

    def start(self, state: State) -> None:
        self._observe(state)

    def record(self, before: State, envelope: Action, after: State) -> None:
        self.actions += 1
        action, player = envelope["action"], envelope["player"]
        if action["type"] == "BUY":
            self._buy(before, action, player)
        elif action["type"] == "REFRESH":
            self.refreshes[player] += 1
        self._observe(after)

    def _buy(self, before: State, action: Action, player: int) -> None:
        row, slot = action["row"], action["slot"]
        iid = st.pile(before, row, "observation")[slot]
        if iid is None:
            return
        self.buys.append({
            "card_id": st.card_id(before, iid),
            "player": player,
            "cross": row != player,
            "cost": market.price(before, player, row, slot),
            "turn": before["turn"],
        })

    def _observe(self, state: State) -> None:
        """Two things a state says only by comparison with the last one: which cards have newly
        turned face up, and whether the Aedyn has just been reshuffled.

        The reshuffle is detected as the pile getting *larger*, which nothing but a reshuffle
        does -- drawing only ever shrinks it. That is the Aedyn burn rate the roadmap asks for,
        and the count is per match so a farming loop shows up as an outlier rather than an
        average."""
        left = len(state["aedyn"])
        if self._aedyn_left is not None and left > self._aedyn_left:
            self.reshuffles += 1
        self._aedyn_left = left
        for player in (0, 1):
            for iid in st.pile(state, player, "observation"):
                if iid is None or iid in self._seen_instances:
                    continue
                self._seen_instances.add(iid)
                card_id = st.card_id(state, iid)
                self.seen[card_id] = self.seen.get(card_id, 0) + 1

    def summary(self) -> dict[str, Any]:
        return {
            "actions": self.actions,
            "reshuffles": self.reshuffles,
            "refreshes": self.refreshes,
            "buys": self.buys,
            "seen": self.seen,
        }
