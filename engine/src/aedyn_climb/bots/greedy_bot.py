"""The greedy heuristic bot: attack if profitable, buy the biggest thing you can afford.

It exists to answer a **different question** from the random bot, and that difference is the whole
reason both are kept. Random play presses every button and finds rules holes; it cannot answer
anything about the economy, because it does not want anything. The Root economy is only a
constraint on a player who is trying to spend Root, and first-player advantage is only real if
somebody is trying to win.

So this bot is deliberately shallow -- one ply, no lookahead, no plan. It is not meant to play
well. It is meant to be a player *at all*, which is the least that makes an economic measurement
mean anything, and it is the baseline the Phase 6 policy has to beat to have learned anything.

Everything it reads comes from the **view**, so it never sees a hidden hand.
"""

from __future__ import annotations

import random
from typing import Any

from .. import board, effective, legal, state as st
from ..analysis import exposure

State = dict[str, Any]
Action = dict[str, Any]

#: Scores. Written as one table rather than an if-ladder so the bot's priorities can be read off
#: in one place -- and so a balance question ("what if it valued Root more?") is an edit here.
KILL_HARVESTER = 1000.0
KILL_CREATURE = 60.0
DAMAGE_PER_POINT = 6.0
TRADE_PENALTY = 4.0
SUMMON = 30.0
BUY_BASE = 22.0
CROSS_BUY_PENALTY = 3.0
EAT_FRUIT = 12.0
ACTIVATE = 9.0
ADVANCE_PER_TILE = 4.0
REFRESH = 1.0
END = 0.5
CHOOSE = 1.0

#: What standing somewhere that kills you is worth, for a bot that has been told to care. Just
#: under the matching kill score in each case, so retreating is never worth more to this bot than
#: the kill it is retreating from -- a bot that would rather run than win the game is not a
#: baseline anybody wants. Losing the Harvester loses the game, hence the gap between the two.
DANGER_CREATURE = 50.0
DANGER_HARVESTER = 900.0


class GreedyBot:
    """Scores every legal action and takes the best, breaking ties with its own seeded RNG.

    `tie_break="first"` makes it a **function instead of a distribution**, and that is only ever
    for teaching. Behaviour cloning asks a network "what would greedy do here?" and scores it
    against greedy's actual choice -- so when five identical Provisions produce five tied actions
    and greedy rolls a die, the student is marked wrong four times out of five on a question with
    no answer. That is not a hard target, it is an impossible one, and a measurable share of the
    training signal is noise the network spends capacity fitting.

    Taking the first tied action instead costs nothing in strength: the actions are tied under
    this bot's own scoring, so they are interchangeable by the only standard it has. It does make
    play an artefact of `legal_actions`' ordering, which is exactly why it is NOT the default --
    a bot used as a baseline or as an opponent keeps the die.
    """

    def __init__(self, seed: int, tie_break: str = "random",
                 danger_aware: bool = False) -> None:
        if tie_break not in ("random", "first"):
            raise ValueError(f"tie_break is 'random' or 'first', not {tie_break!r}")
        self.seed = seed
        self.tie_break = tie_break
        self.danger_aware = danger_aware
        self._rng = random.Random(seed)
        #: Coverage is the same for every move scored against one board, and `_move` runs once per
        #: offered path -- dozens in an open Movement Step. Keyed on the state's identity, because
        #: scoring never mutates it and a new decision is a new object.
        self._cover: tuple[int, int, dict] | None = None

    def __call__(self, view: State, actions: list[Action], player: int) -> Action:
        return self.choose(view, actions, player)[0]

    def choose(self, view: State, actions: list[Action],
               player: int) -> tuple[Action, float]:
        """The chosen action, and **how much the choice mattered**.

        The margin is `best - best of the rest`: zero when several actions tie, and about a
        thousand when one of them ends the game, because `KILL_HARVESTER` is scored at 1000
        against a normal action's handful of points.

        It is returned because an imitation loss badly needs it. Agreement with a teacher averages
        over every decision as though they weighed the same, and they do not: a game is ~200
        decisions, one missed lethal loses it, and a thousand arbitrary Provisions choices lose
        nothing. A clone at 94.4% agreement still declined 47.5% of the unanswerable wins it was
        offered, because those were 0.16% of its decisions and the average could not see them.

        The margin is this bot's own opinion of what is at stake, computed anyway on the way to a
        decision, and it is the natural weight for the loss.
        """
        tied, margin = self.tied_best(view, actions, player)
        if self.tie_break == "first":
            return tied[0], margin
        return tied[self._rng.randrange(len(tied))], margin

    def tied_best(self, view: State, actions: list[Action],
                  player: int) -> tuple[list[Action], float]:
        """**Every** action this bot rates highest, not just the one it takes, plus the margin.

        The set matters because a quarter of this game's decisions are ties -- measured at 27.4%,
        and `CHOOSE_TARGET` is tied 100% of the time, `END_TURN` 84%, `BEGIN_STEP` 53%. On all of
        those the bot is picking between things it considers equal, and *which* one it names is
        decided by `legal_actions`' ordering.

        Scoring a student against that single name asks it to predict an ordering that is
        deliberately not in its observation. It is not a hard question, it is a meaningless one,
        and it was a quarter of the imitation target. Anything comparing a policy to this bot
        should ask "did it pick one of these" rather than "did it pick that one".
        """
        scored = [(self.score(view, envelope["action"], player), envelope) for envelope in actions]
        best = max(score for score, _ in scored)
        tied = [envelope for score, envelope in scored if score == best]
        rest = [score for score, _ in scored if score != best]
        return tied, (float(best - max(rest)) if rest else 0.0)

    def score(self, state: State, action: Action, player: int) -> float:
        kind = action["type"]
        if kind == "STRIKE":
            return self._strike(state, action, player)
        if kind == "SUMMON":
            return SUMMON
        if kind == "BUY":
            return self._buy(state, action, player)
        if kind == "MOVE":
            return self._move(state, action, player)
        if kind == "EAT_FRUIT":
            return EAT_FRUIT
        if kind == "ACTIVATE":
            return ACTIVATE
        if kind == "REFRESH":
            return REFRESH
        if kind == "CHOOSE":
            return CHOOSE
        if kind == "BEGIN_STEP":
            return self._begin_step(state, action, player)
        # END_TURN and PASS: worth taking only when nothing else scores, which is what keeps the
        # bot from ending its turn with a free attack still on the table.
        return END

    def _begin_step(self, state: State, action: Action, player: int) -> float:
        """A Step is worth exactly the best thing it would let the bot do.

        Without this the bot would never enter one: entering a Step does nothing by itself, so a
        flat score would leave it tied with ending the turn and it would spend whole games
        passing. Scoring the Step by what it unlocks also keeps the ORDER right -- move into
        range first, then strike -- which the old engine gave the bot for free by offering
        everything at once.
        """
        unlocked = legal.actions_in_step(state, player, action["step"])
        if not unlocked:
            return END
        return max(self.score(state, candidate, player) for candidate in unlocked)

    def _strike(self, state: State, action: Action, player: int) -> float:
        attacker, target = action["attacker"], action["target"]
        damage = effective.stats(state, attacker)["attack"]
        remaining = effective.remaining_hp(state, target)
        value = DAMAGE_PER_POINT * min(damage, remaining)
        if damage >= remaining:
            value += (KILL_HARVESTER if target == st.harvester(state, 1 - player)
                      else KILL_CREATURE)
        # Retaliation is simultaneous, so a swing that kills you back is worth less than one that
        # does not -- but never worth nothing, because trading up is still a trade.
        if effective.in_range_of(state, target, attacker):
            back = effective.stats(state, target)["attack"]
            if back >= effective.remaining_hp(state, attacker):
                value -= TRADE_PENALTY * back
        return value

    def _buy(self, state: State, action: Action, player: int) -> float:
        """Highest cost affordable, per the roadmap. Cost stands in for power, which is exactly
        the assumption Phase 7 is going to test -- a card that is cheap and strong is a balance
        bug, and this bot will not notice it."""
        iid = st.pile(state, action["row"], "observation")[action["slot"]]
        if iid is None:
            return END
        from .. import cards

        cost = cards.card(st.card_id(state, iid))["cost"] or 0
        across = CROSS_BUY_PENALTY if action["row"] != player else 0.0
        return BUY_BASE + cost - across

    def _move(self, state: State, action: Action, player: int) -> float:
        """Walk at the enemy Harvester. Crude, and the crudeness is the point: a bot that
        positions well would be measuring its own cleverness rather than the rules.

        `danger_aware` adds the one thing the crude version has no concept of -- **retreat**. The
        plain bot scores a move by advance alone, so it will walk a 1 HP creature onto a tile a
        Chomper covers and leave it there, and a policy cloned from it learns exactly that. The
        term is written as `danger(where it stands) - danger(where it is going)`, so walking into
        range and walking out of it are one expression with two signs.
        """
        inst = st.find(state, action["iid"])
        if inst is None or inst.get("tile") is None:
            return END
        enemy = st.find(state, st.harvester(state, 1 - player))
        if enemy is None or enemy.get("tile") is None:
            return END
        before = _distance(inst["tile"], enemy["tile"])
        after = _distance(action["path"][-1], enemy["tile"])
        value = END + ADVANCE_PER_TILE * (before - after)
        if self.danger_aware:
            value += (self._danger(state, action["iid"], inst["tile"], player)
                      - self._danger(state, action["iid"], action["path"][-1], player))
        return value

    def _danger(self, state: State, iid: str, tile: board.Tile, player: int) -> float:
        """What this card standing on `tile` is worth to the opponent, if they can kill it there.

        Deliberately the same "one attacker in range whose attack is at least the remaining HP"
        test `analysis/exposure.py` measures with. A bot judged by that probe against a different
        definition would be measuring the gap between two definitions rather than the play.
        """
        cover = self._coverage(state, 1 - player)
        if not exposure.kills_here(state, iid, (tile["x"], tile["y"]), cover):
            return 0.0
        return DANGER_HARVESTER if iid == st.harvester(state, player) else DANGER_CREATURE

    def _coverage(self, state: State, side: int) -> dict:
        cached = self._cover
        if cached is not None and cached[0] == id(state) and cached[1] == side:
            return cached[2]
        cover = exposure.coverage(state, side)
        self._cover = (id(state), side, cover)
        return cover

    def __repr__(self) -> str:
        careful = ", danger_aware=True" if self.danger_aware else ""
        return f"GreedyBot(seed={self.seed}{careful})"


class CautiousGreedyBot(GreedyBot):
    """`GreedyBot` with the danger term on, under its own name.

    A separate policy rather than a changed default, because `greedy` is doing three jobs at once:
    it is the cloning teacher, the evaluation opponent, and the Phase 4 baseline every published
    Harvester win rate was measured against. Editing it in place would move all three at once and
    silently, and make every recorded number incomparable. Under its own name the two can be run
    against each other and the difference measured before anything is pointed at it.
    """

    def __init__(self, seed: int, tie_break: str = "random") -> None:
        super().__init__(seed, tie_break, danger_aware=True)


def _distance(a: board.Tile, b: board.Tile) -> int:
    """Chebyshev, because a diagonal is one step on this board and costs the same as a straight
    one -- so it is the number of moves between two tiles, not the number of tiles between them."""
    return max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"]))
