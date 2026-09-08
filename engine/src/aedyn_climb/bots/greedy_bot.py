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
# The price list and the two board-reading scorers live next door -- see `greedy_scores.py`.
from .greedy_scores import (ACTIVATE, ADVANCE_PER_TILE, BUY_BASE, CHOOSE,  # noqa: F401
                            CROSS_BUY_PENALTY, DAMAGE_PER_POINT, DANGER_CREATURE,
                            DANGER_HARVESTER, EAT_FRUIT, END, KILL_CREATURE,
                            KILL_HARVESTER, REFRESH, ROOT_PER_POINT, SUMMON,
                            TRADE_PENALTY, UNLOCK_DISCOUNT, distance, swing, unlocks)

State = dict[str, Any]
Action = dict[str, Any]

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
        cache: dict[str, Any] = {}
        scored = [(self.score(view, envelope["action"], player, cache=cache), envelope)
                  for envelope in actions]
        best = max(score for score, _ in scored)
        tied = [envelope for score, envelope in scored if score == best]
        rest = [score for score, _ in scored if score != best]
        return tied, (float(best - max(rest)) if rest else 0.0)

    def score(self, state: State, action: Action, player: int, *,
              cache: dict[str, Any] | None = None) -> float:
        """What this action is worth. `cache` lives for exactly ONE decision.

        Keyword-only and optional so every existing caller and test is untouched. It exists
        because `_unlocks` reads an attack pattern per move offer and `effective.attack_pattern`
        re-derives auras on every read.

        **Never keyed on a state's identity.** It was, once -- `id(state)` -- and CPython recycles
        an id as soon as the object is freed, which `play_match` does on every action, so a new
        state landing on a dead one's address read back a cache full of instances that no longer
        existed. The failure surfaced thousands of games into a run. A cache keyed on identity
        needs the identity to be stable and a state's is not, so this one is passed in by the
        caller that knows how long it is valid for.
        """
        kind = action["type"]
        if kind == "STRIKE":
            return self._strike(state, action, player)
        if kind == "SUMMON":
            return SUMMON
        if kind == "BUY":
            return self._buy(state, action, player)
        if kind == "MOVE":
            return self._move(state, action, player, cache)
        if kind == "EAT_FRUIT":
            return self._eat_fruit(state, action, player)
        if kind == "ACTIVATE":
            return ACTIVATE
        if kind == "REFRESH":
            return REFRESH
        if kind == "CHOOSE":
            return CHOOSE
        if kind == "BEGIN_STEP":
            return self._begin_step(state, action, player, cache)
        # END_TURN and PASS: worth taking only when nothing else scores, which is what keeps the
        # bot from ending its turn with a free attack still on the table.
        return END

    def _begin_step(self, state: State, action: Action, player: int,
                    cache: dict[str, Any] | None = None) -> float:
        """A Step is worth exactly the best thing it would let the bot do.

        Without this the bot would never enter one: entering a Step does nothing by itself, so a
        flat score would leave it tied with ending the turn and it would spend whole games
        passing.

        **It also keeps the ORDER right -- move into range first, then strike -- and until
        `_unlocks` existed that claim was false.** This looks one ply ahead, so the Movement Step
        was worth the best MOVE and a move was worth advancing; a sideways step that put a
        Harvester on a diagonal scored `END`. The Strike Step, worth any connecting swing at six
        points or more, therefore won -- and a Step is spent the moment it is entered, which
        closed off move-then-strike for the rest of the turn. Measured over seven recorded games:
        113 of 308 turns opened with the Strike Step. Now that a move can be worth the strike it
        creates, the Movement Step inherits that too and the order falls out of the arithmetic.
        """
        unlocked = legal.actions_in_step(state, player, action["step"])
        if not unlocked:
            return END
        return max(self.score(state, candidate, player, cache=cache) for candidate in unlocked)

    def _strike(self, state: State, action: Action, player: int) -> float:
        return swing(state, action["attacker"], action["target"], player)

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

    def _move(self, state: State, action: Action, player: int,
              cache: dict[str, Any] | None = None) -> float:
        """Walk at the enemy Harvester. Crude, and the crudeness is the point: a bot that
        positions well would be measuring its own cleverness rather than the rules.

        `danger_aware` adds the one thing the crude version has no concept of -- **retreat**. The
        plain bot scores a move by advance alone, so it will walk a 1 HP creature onto a tile a
        Chomper covers and leave it there, and a policy cloned from it learns exactly that. The
        term is written as `danger(where it stands) - danger(where it is going)`, so walking into
        range and walking out of it are one expression with two signs.

        Coverage is recomputed per call and deliberately NOT memoised. It was, keyed on
        `id(state)` -- and CPython recycles an id once the object is freed, which `play_match`
        does on every action. A new state landing on a dead one's address then read back coverage
        full of instances that no longer existed, and the next lookup raised `KeyError` some
        thousands of games later. A cache keyed on identity needs the identity to be stable, and
        a state's is not.
        """
        inst = st.find(state, action["iid"])
        if inst is None or inst.get("tile") is None:
            return END
        enemy = st.find(state, st.harvester(state, 1 - player))
        if enemy is None or enemy.get("tile") is None:
            return END
        before = distance(inst["tile"], enemy["tile"])
        after = distance(action["path"][-1], enemy["tile"])
        value = END + ADVANCE_PER_TILE * (before - after)
        value += unlocks(state, action["iid"], action["path"][-1], player, cache)
        if self.danger_aware:
            value += (self._danger(state, action["iid"], inst["tile"], player)
                      - self._danger(state, action["iid"], action["path"][-1], player))
        return value

    def _eat_fruit(self, state: State, action: Action, player: int) -> float:
        """Score a feed by the Root the ACTOR gets, not by the Root the card prints.

        Q67 pays a Fruit's `GAIN_ROOT` to the **Consumer's controller**, and `turn.begin_turn`
        resets Root to 0, so Root handed to the opponent during your turn is never spent by
        anybody. Under the old flat score this bot rated the two feeds identically and its own
        tie-break then gave the enemy the Root about half the time: 76 of 808 feeds in seven
        recorded self-play games were the provably dominated version, and a policy cloned from
        this bot learnt exactly that. The derivation lives in `analysis/feeding.py` and is
        borrowed rather than restated, for the reason `_danger` borrows `exposure`.

        **Named limitation: what a Fruit does BESIDES making Root is not modelled at all.**
        Feeding a Vortex Bloom to an enemy card in order to Whirl it is a real play, and this
        scores it below feeding it to your own. That is not a regression -- the flat score valued
        the Whirl at zero too -- but it is one of the reasons this bot is a baseline, not a player.
        """
        from ..analysis import feeding

        gained = feeding.root_to_actor(state, action["fruit"], action["consumer"], player)
        return EAT_FRUIT + ROOT_PER_POINT * gained

    def _danger(self, state: State, iid: str, tile: board.Tile, player: int) -> float:
        """What this card standing on `tile` is worth to the opponent, if they can kill it there.

        Deliberately the same "one attacker in range whose attack is at least the remaining HP"
        test `analysis/exposure.py` measures with. A bot judged by that probe against a different
        definition would be measuring the gap between two definitions rather than the play.
        """
        cover = exposure.coverage(state, 1 - player)
        if not exposure.kills_here(state, iid, (tile["x"], tile["y"]), cover):
            return 0.0
        return DANGER_HARVESTER if iid == st.harvester(state, player) else DANGER_CREATURE

    def __repr__(self) -> str:
        careful = ", danger_aware=True" if self.danger_aware else ""
        return f"GreedyBot(seed={self.seed}{careful})"


class CautiousGreedyBot(GreedyBot):
    """`GreedyBot` with the danger term on, under its own name.

    A separate policy rather than a changed default, because `greedy` is doing three jobs at once:
    it is the cloning teacher, the evaluation opponent, and the Phase 4 baseline every published
    Harvester win rate was measured against. Editing it in place moves all three at once, and
    makes every recorded number incomparable. Under its own name the two can be run against each
    other and the difference measured before anything is pointed at it.

    **That trade was taken deliberately for the feeding and unlock scoring, and this paragraph is
    the record of it.** `greedy` itself was edited in place on 2026-09-08: it now prices a Fruit
    feed by the Root the actor receives, and a move by the strike it creates. The reason it was
    not done under a fourth name is that greedy is upstream of everything -- it teaches the
    clones and it generates the games `train_critic.py` fits the value net on -- so a better bot
    nobody uses by default would have fixed nothing. The cost is real and was accepted: every
    win rate in `engine/data/results.db` measured against `greedy` before that date is against a
    different opponent and is not comparable to one measured after it. Re-run the baseline rather
    than reading across the change.
    """

    def __init__(self, seed: int, tie_break: str = "random") -> None:
        super().__init__(seed, tie_break, danger_aware=True)
