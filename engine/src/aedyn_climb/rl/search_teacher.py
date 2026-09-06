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
"""

from __future__ import annotations

from typing import Any

from .. import game
from . import search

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
                 prior: Any = None) -> None:
        self.name = "search"
        self._seed = seed
        self._tie_break = tie_break
        self._evaluate = evaluator
        self._prior = prior
        self._width = width
        self._budget = budget
        self._expand = expand
        self._state: State | None = None
        self._queue: list[Action] = []
        self._planned_for: int | None = None
        #: Cost and behaviour, for a manifest to record. A teacher whose searches per decision
        #: creeps towards one is a teacher that is replanning constantly and costing what it was
        #: designed not to.
        self.searches = 0
        self.nodes = 0
        self.decisions = 0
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

        if self._planned_for != player or not self._queue or not self._playable(actions):
            plan = search.plan_turn(self._state, player, self._evaluate,
                                    width=self._width, budget=self._budget,
                                    prior=self._prior, expand=self._expand)
            self.searches += 1
            self.nodes += plan.nodes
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

    def build(seed: int, tie_break: str = "first") -> SearchTeacher:
        return SearchTeacher(seed, tie_break, evaluator=evaluator, prior=prior,
                             width=width, budget=budget, expand=expand)

    return build
