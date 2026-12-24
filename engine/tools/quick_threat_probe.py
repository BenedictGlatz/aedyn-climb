"""How often can the opponent actually answer, and does the tracker know it?

**The measurement that decides whether the next two items are worth building.** `search.settle`
plans every turn as though the opponent will PASS, and `analysis/quick_threat.py` can say when
that is a fiction -- but teaching the search to discount a risked line only pays on the turns
where a risk exists. If that is 3% of turns, the discount is not worth its compute and this run
says so before anybody spends a week on it.

Two numbers come out, and they answer different questions:

* **live** -- the tracker cannot rule an answer out. This is the fraction of turns where any
  discount would apply at all, and it is the budget for everything downstream.
* **held** -- the opponent really was holding one, read off the god state. This is the ground
  truth the tracker is trying to predict, and it is the ceiling: a perfect tracker would fire on
  exactly these turns.

`chance` should land between them. Reported as a calibration line -- mean predicted probability
against the observed rate -- because a tracker that says 40% on turns where the card is there 15%
of the time would have the search flinching at nothing.

**A leak would show up as `held` outside the tracker's reach**, so the run also counts the turns
where the opponent held a Quick card the tracker had no idea existed. That number should be small
and it should be explainable: a card bought and drawn before this seat ever had a decision.
"""

from __future__ import annotations

import argparse
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aedyn_climb import bots, game, setup as game_setup, state as st  # noqa: E402
from aedyn_climb.analysis import quick_threat as qt  # noqa: E402

#: Matches `bots.match.TURN_CAP`. Two bots that never walk at each other are not a data point,
#: and this probe would otherwise sample thousands of turns from one such game.
TURN_CAP = 200
ACTION_CAP = 20_000


@dataclass
class Counts:
    """One row of the report. Summed across games, so every field is a count or a total."""

    turns: int = 0
    live: int = 0
    held: int = 0
    live_and_held: int = 0
    unseen_held: int = 0
    chance_total: float = 0.0
    owned_total: int = 0
    hand_total: int = 0
    empty_hand: int = 0
    games: int = 0
    winners: list[int | None] = field(default_factory=list)

    def add(self, other: "Counts") -> None:
        self.turns += other.turns
        self.live += other.live
        self.held += other.held
        self.live_and_held += other.live_and_held
        self.unseen_held += other.unseen_held
        self.chance_total += other.chance_total
        self.owned_total += other.owned_total
        self.hand_total += other.hand_total
        self.empty_hand += other.empty_hand
        self.games += other.games
        self.winners += other.winners


def truly_holds(state: dict, player: int) -> int:
    """How many Quick cards are in `player`'s hand right now, from the god state.

    The probe is allowed to look; the tracker is not. This is the same division `lethal.py` makes
    -- a diagnostic knows everything, and the thing being diagnosed knows what a seat knows.
    """
    return sum(1 for iid in st.pile(state, player, "hand")
               if qt.is_quick(st.card_id(state, iid)))


def play(seed: int, harvesters: tuple[str, str], policy: str) -> Counts:
    """One game, sampled once per turn from the perspective of whoever is about to take it.

    Sampled at the START of a turn rather than at every decision because that is where the
    question is asked: the search plans a turn, so what matters is what could answer it, once.
    """
    state = game.new_game(seed, harvesters, seed % 2, None)
    make = bots.POLICIES[policy]
    seats = (make(seed * 2), make(seed * 2 + 1))
    trackers = (qt.QuickTracker(0), qt.QuickTracker(1))
    counts = Counts(games=1)
    seen_turn: set[tuple[int, int]] = set()
    actions = 0

    while state["winner"] is None and state["turn"] <= TURN_CAP and actions < ACTION_CAP:
        offers = game.legal_actions(state)
        if not offers:
            break
        player = offers[0]["player"]
        # Both seats watch every position, which is what a table gives them. The tracker only
        # ever receives a view, so this cannot hand it anything a player could not see.
        views = (game.view(state, 0), game.view(state, 1))
        threats = (trackers[0].observe(views[0]), trackers[1].observe(views[1]))

        key = (state["turn"], state["active_player"])
        if key not in seen_turn and player == state["active_player"]:
            seen_turn.add(key)
            threat = threats[player]
            held = truly_holds(state, st.opponent(player))
            counts.turns += 1
            counts.live += threat.live
            counts.held += held > 0
            counts.live_and_held += threat.live and held > 0
            counts.unseen_held += held > threat.unaccounted
            counts.chance_total += threat.chance
            counts.owned_total += threat.owned
            counts.hand_total += threat.hand
            counts.empty_hand += threat.hand == 0

        envelope = seats[player](views[player], offers, player)
        state = game.apply(state, envelope, check=False)
        actions += 1

    counts.winners.append(state["winner"])
    return counts


def report(counts: Counts) -> str:
    turns = max(counts.turns, 1)
    lines = [
        f"{counts.games} games, {counts.turns} turns sampled",
        "",
        f"  live (tracker cannot rule an answer out)   {counts.live:6d}  "
        f"{counts.live / turns:6.1%}",
        f"  held (opponent really had one)             {counts.held:6d}  "
        f"{counts.held / turns:6.1%}",
        f"  both                                       {counts.live_and_held:6d}  "
        f"{counts.live_and_held / turns:6.1%}",
        "",
        f"  calibration   mean chance {counts.chance_total / turns:6.1%}"
        f"   vs observed {counts.held / turns:6.1%}",
        f"  quick cards owned per turn, mean           {counts.owned_total / turns:.2f}",
        f"  opponent hand size, mean                   {counts.hand_total / turns:.2f}",
        f"  opponent hand EMPTY                        {counts.empty_hand:6d}  "
        f"{counts.empty_hand / turns:6.1%}",
        f"  held but never known about                 {counts.unseen_held:6d}  "
        f"{counts.unseen_held / turns:6.1%}",
    ]
    if counts.held:
        # Of the turns where an answer really was available, how many did the tracker flag. A low
        # number here is the tracker missing threats; `live` far above `held` is it inventing them.
        lines.append(f"  recall (flagged | really held)             "
                     f"{counts.live_and_held / counts.held:6.1%}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20260905)
    parser.add_argument("--policy", default="greedy", choices=sorted(bots.POLICIES))
    args = parser.parse_args(argv)

    rng = random.Random(args.seed)
    harvesters = game_setup.playable_harvesters()
    total = Counts()
    for n in range(args.games):
        pair = (rng.choice(harvesters), rng.choice(harvesters))
        total.add(play(args.seed + n, pair, args.policy))
    print(report(total))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
