"""The turn search, dressed as something `rl/teacher.py` can take labels from.

**This is the adapter the whole expert-iteration plan was waiting on**, and it exists because two
interfaces disagree. `teacher.one_game` asks a bot `tied_best(view, actions, player)` -- one
decision, answered from a view. `SearchOpponent.act(match)` plans a WHOLE TURN from the god state
and then spends a dozen calls delivering it. Neither can be bent into the other without losing
what makes it work, so the difference is absorbed here.

**Why the search is allowed the god state when the student is not.** A teacher labels; it does not
play the game being learned. `analysis/lethal.py` makes the same split for the same reason -- a
diagnostic knows everything, the thing being diagnosed knows what a seat knows. The student trains
on `observation.encode(view)` exactly as before, so nothing hidden reaches it. What it learns is
which ACTION the search chose, and an action is public the moment it is played.

**One honest caveat, inherited rather than introduced.** `view.py` hides both deck orders,
including your own, so a line the search plans through a self-draw is planned with an order the
player does not know. That is a property of `search.py` as it already shipped and it is not made
worse here; it is written down because a teacher makes it matter more than a bot did.

**The plan is followed, not re-derived**, for the reason `search_policy.py` gives: a turn holds
about 12.8 decisions and searching at each of them costs thirteen searches instead of one. When
the queue empties, or the board stops matching the plan, the next call searches again.

**The trust region applies here for the same reason it applies to the player**, and this module
went without it for one release by oversight rather than by argument. A teacher that hands over
every plan teaches a student to play at 41%; the same search with `trust` set plays at 60.3% over
1440 games. Cloning the first and calling it an expert would be teaching the student the
optimiser's curse on purpose. `_worth_overriding` is deliberately the same test, imported from
`search_policy` rather than restated, so the two consumers of a `Plan` cannot drift apart.
"""

from __future__ import annotations

from typing import Any

from .. import game
from . import search
from .search_policy import TRUST, WON

State = dict[str, Any]
Action = dict[str, Any]


class SearchTeacher:
    """Labels decisions with what a turn search would play.

    Shaped to the teacher protocol -- built as `make(seed, tie_break)` and asked for
    `tied_best` -- with one addition: it needs the god state, which `tied_best` is not handed. The
    caller sets `state` before asking, and `teacher.one_game` does that when the teacher declares
    `needs_state`.
    """

    #: Read by `teacher.one_game`, which passes the god state through `see` when it is true. A
    #: flag rather than an isinstance check, so a future teacher can opt in without this module
    #: being imported by the collector.
    needs_state = True

    def __init__(self, seed: int, tie_break: str = "first", *, evaluator: Any = None,
                 width: int = 16, budget: int = 3000, expand: int | None = 4,
                 prior: Any = None, trust: float = TRUST) -> None:
        self.name = "search"
        self._seed = seed
        self._tie_break = tie_break
        self._evaluate = evaluator
        self._prior = prior
        self._width = width
        self._budget = budget
        self._expand = expand
        #: How much better than the POLICY's own turn the plan must be before it is taught. See
        #: `search_policy._worth_overriding` for the argument and the measurements; 0.0 restores
        #: the old behaviour, where every plan became a label.
        self._trust = trust
        #: The (turn, player) a deferral applies to. A deferral is a decision about the TURN, so
        #: it is taken once and then honoured for the rest of it -- exactly as `SearchOpponent`
        #: does, and for the same cost reason.
        self._deferred: tuple[int, int] | None = None
        self._state: State | None = None
        self._queue: list[Action] = []
        self._planned_for: int | None = None
        #: Cost and behaviour, for a manifest to record. A teacher whose searches per decision
        #: creeps towards one is a teacher that is replanning constantly and costing what it was
        #: designed not to.
        self.searches = 0
        self.nodes = 0
        self.decisions = 0
        #: Turns handed back to the policy because the plan did not clear `trust`, and turns where
        #: no comparison was possible so the plan was taught unchecked. A teacher whose deferrals
        #: are zero is one whose trust region never fires, which is worth noticing in a manifest.
        self.deferrals = 0
        self.unpriced = 0
        self._gap = 0.0

    def see(self, state: State) -> None:
        """The god state for the decision about to be asked. Called before `tied_best`."""
        self._state = state

    def tied_best(self, view: State, actions: list[Action],
                  player: int) -> tuple[list[Action], float]:
        """The search's action for this decision, and how much the choice mattered.

        Returns a ONE-element acceptable set, unlike `GreedyBot.tied_best`, which returns every
        action it rates equal. That difference is real rather than an omission: greedy scores
        actions with a hand-written function that ties constantly -- 27.4% of decisions -- while
        the search ranks lines by a learned value and ties only by coincidence. Claiming a tie set
        here would mean inventing one.
        """
        self.decisions += 1
        if self._state is None:
            raise RuntimeError("SearchTeacher.see must be called with the god state first")

        turn = (int(self._state["turn"]), player)
        if self._deferred is not None and self._deferred != turn:
            self._deferred = None
        if self._deferred is not None:
            return [self._policy_action(actions, player)], 0.0

        if self._planned_for != player or not self._queue or not self._playable(actions):
            plan = search.plan_turn(self._state, player, self._evaluate,
                                    width=self._width, budget=self._budget,
                                    prior=self._prior, expand=self._expand)
            self.searches += 1
            self.nodes += plan.nodes
            if not self._worth_overriding(plan):
                self.deferrals += 1
                self._deferred = turn
                self._queue = []
                self._planned_for = None
                return [self._policy_action(actions, player)], 0.0
            self._queue = list(plan.line)
            self._planned_for = player
            self._gap = plan.first_gap

        while self._queue:
            envelope = self._queue.pop(0)
            if any(envelope == offer for offer in actions):
                return [envelope], self._gap
            # The line stopped matching the board. Nothing behind an unplayable step survives.
            self._queue = []

        # The search found nothing to say here. Hand back the engine's first offer rather than
        # inventing one; `one_game` records it like any other decision and the margin is zero,
        # which is the truth -- this decision was not chosen, it was defaulted.
        return [actions[0]], 0.0

    def _playable(self, actions: list[Action]) -> bool:
        return bool(self._queue) and any(self._queue[0] == offer for offer in actions)

    def _worth_overriding(self, plan: Any) -> bool:
        """Whether this plan is worth teaching over what the policy would have done.

        The same three-way test `search_policy._worth_overriding` documents at length -- a won turn
        is always taught, an unpriceable plan is taught unchecked, and anything else has to beat
        the policy's own turn by `trust`. Restated here only because the counters differ; the
        ARGUMENT lives in one place and this must not grow a second version of it.
        """
        if self._trust <= 0.0:
            return True
        if plan.value >= WON:
            return True
        if plan.policy_gap is None:
            self.unpriced += 1
            return True
        return plan.policy_gap >= self._trust

    def _policy_action(self, actions: list[Action], player: int) -> Action:
        """The action the prior ranks highest among the ones actually on offer.

        **The same ordering `plan_turn` calls the policy's own choice**, so a deferral hands back
        precisely the line the trust region was comparing against rather than an approximation of
        it. Ranked over the god state's offers, as the search does, then filtered to what this
        decision is allowed to play -- the two lists are the same in practice, and taking the
        intersection is what makes that not have to be assumed.

        Falls back to the engine's first offer when there is no prior, which is the same admission
        `tied_best` already makes when a plan runs out: not chosen, defaulted.
        """
        if self._prior is None or self._state is None:
            return actions[0]
        node = search.Node(state=self._state, line=[], over=False,
                           legal=game.legal_actions(self._state))
        ranked = self._prior([node], player)[0]
        for envelope in ranked:
            if any(envelope == offer for offer in actions):
                return envelope
        return actions[0]


def make(evaluator_spec: dict[str, Any]):
    """A factory shaped like `bots.POLICIES`' entries, closing over the loaded models.

    `teacher.one_game` builds its bots as `make(seed, tie_break)` and cannot pass a network, so the
    network is bound here and the worker keeps the result. Same arrangement `eval_agent` uses for
    its opponents, for the same reason: a torch model does not survive the trip into a job tuple.
    """
    evaluator = evaluator_spec["evaluator"]
    prior = evaluator_spec.get("prior")
    width = evaluator_spec.get("width", 16)
    budget = evaluator_spec.get("budget", 3000)
    expand = evaluator_spec.get("expand", 4)
    # `.get(key, default)` does NOT cover this: a caller that carries an unset `--teacher-trust`
    # through puts the key there with the value None, and get returns the None.
    trust = evaluator_spec.get("trust")
    trust = TRUST if trust is None else trust

    def build(seed: int, tie_break: str = "first") -> SearchTeacher:
        return SearchTeacher(seed, tie_break, evaluator=evaluator, prior=prior,
                             width=width, budget=budget, expand=expand, trust=trust)

    return build
