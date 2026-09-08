"""A seat that plans its turn, then plays the plan.

Kept apart from `policies.py` because the two answer different questions. `policies.py` is the
roster of things that can occupy a seat, all of which choose ONE action when asked. This one
chooses a whole turn and then spends several calls delivering it, which is a different lifecycle
and deserves its own file rather than a special case in the roster.

See `search.py` for why searching inside a turn is sound when searching across turns is not.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from . import observation as obs, search
from .env import Match

Action = dict[str, Any]


class SearchOpponent:
    """Plans the turn with a beam search, falls back to the policy when the plan runs out.

    **The plan is followed, not re-derived, and that is the point of the cost model.** A turn holds
    about 12.8 decisions; searching at each of them would cost thirteen searches per turn instead
    of one. Because the engine is deterministic, replaying the planned line reaches exactly the
    positions the search scored -- so re-searching would return the same answer at twelve times the
    price.

    **Except when the opponent interferes.** The search assumed they PASS every response window
    (`search.settle`). If they do something instead, the board is no longer the one the plan was
    built on and the rest of the line is stale, so the plan is thrown away and the turn replanned
    from where it actually stands. That check is the whole reason this holds a queue rather than
    returning a list.
    """

    def __init__(self, model: Any, name: str, *, device: str = "cpu",
                 width: int = 16, budget: int = 3000, expand: int | None = None,
                 deterministic: bool = True, rethink: bool = True,
                 prune_root: bool = False, promote_unlocks: bool = False,
                 evaluator: Any = None) -> None:
        self.name = name
        self._model = model
        self._device = device
        self._width = width
        self._budget = budget
        self._expand = expand
        self._deterministic = deterministic
        #: Whether `_outcome_appeared` runs. **An ablation switch, not a tuning knob.** The
        #: staleness detector is the one behaviour that changed between the measurement recorded
        #: in the roadmap and the code that was committed eight hours later, so being able to turn
        #: it off is what makes that difference testable rather than argued about.
        self._rethink = rethink
        #: Ablation only -- see `search.plan_turn`.
        self._prune_root = prune_root
        #: Whether a MOVE that puts something in range survives the `expand` cut. **Off**: it
        #: measured as a no-op on both the win rate and the reach metric. See
        #: `rl/expansion.expanded` for the numbers and for why the evaluator is the real limit.
        self._promote_unlocks = promote_unlocks
        # The evaluator can be swapped while the model stays: the PRIOR and the fallback
        # policy still come from the checkpoint, and only the leaf scoring changes. That
        # split is what lets a better value net be measured without also changing which
        # actions the beam considers -- two variables at once would explain nothing.
        self._evaluate = evaluator or search.CriticEvaluator(model, device)
        # The prior is only worth its own forward pass when it is actually pruning something.
        self._prior = search.PolicyPrior(model, device) if expand else None
        self._queue: list[Action] = []
        self._log_len = 0
        #: Cost, for anyone reporting it. Searches run and `apply` calls spent.
        self.searches = 0
        self.nodes = 0
        self.fallbacks = 0
        self.replans = 0
        self.rethinks = 0
        #: What the critic thought of each turn it planned. Kept because the search is only as
        #: good as the ranking underneath it: if these do not separate won games from lost ones,
        #: the beam is sorting noise and the answer is a better critic, not a wider beam.
        self.values: list[float] = []

    def act(self, match: Match) -> None:
        player = match.player_to_act()
        if self._stale(match, player) or (self._rethink
                                          and self._outcome_appeared(match, player)):
            self._queue = []
        if not self._queue:
            plan = search.plan_turn(match.state, player, self._evaluate,
                                    width=self._width, budget=self._budget,
                                    prior=self._prior, expand=self._expand,
                                    prune_root=self._prune_root,
                                    promote_unlocks=self._promote_unlocks)
            self.searches += 1
            self.nodes += plan.nodes
            self.values.append(plan.value)
            self._queue = list(plan.line)
        self._log_len = len(match.log)

        while self._queue:
            envelope = self._queue.pop(0)
            if any(envelope == offer for offer in match.legal()):
                match.step_envelope(envelope)
                self._log_len = len(match.log)
                return
            # The line is no longer playable. Nothing is salvageable behind an illegal step, so
            # drop the rest and let the policy answer this decision.
            self._queue = []

        self.fallbacks += 1
        self._policy_step(match, player)

    def _outcome_appeared(self, match: Match, player: int) -> bool:
        """Is there a forced win here that the plan in hand is not going for?

        **This is a staleness detector, not a finisher.** It never chooses the strike; it throws
        the plan away so the search runs again, and the search decides. That distinction is what
        keeps the agent one thing rather than a policy with a hand-written rule bolted on -- and
        the search was measured taking 25 of 25 forced wins when it is actually asked.

        It exists because a long turn outruns the beam. A 12-wide beam cannot keep a winning line
        alive through eighteen levels of pruning, and the critic has no way to know a win is
        fifteen actions away. Observed directly: on `seed 900000` the agent held an 18-action plan
        and played `ACTIVATE` past fourteen consecutive offers of an unanswerable win, because
        nothing ever reconsidered the position once the plan was committed.

        Cheap enough to run every decision -- `lethal_lines` filters on two dictionary lookups and
        only simulates where a Harvester is actually being swung at.
        """
        if not self._queue:
            return False
        from ..analysis import lethal

        offers = match.legal()
        forced = [line for line, answerable in lethal.lethal_lines(match.state, player, offers)
                  if not answerable]
        if not forced:
            return False
        if any(self._queue[0] == line for line in forced):
            return False  # the plan is already taking it
        self.rethinks += 1
        return True

    def _stale(self, match: Match, player: int) -> bool:
        """Did anybody but the searcher act since the plan was made?

        A PASS does not count: the search already assumed every opponent window was passed, so a
        board where they passed is exactly the board it planned against.
        """
        if not self._queue:
            return False
        for entry in match.log[self._log_len:]:
            if entry["player"] != player and entry["action"]["type"] != "PASS":
                self.replans += 1
                return True
        return False

    def _policy_step(self, match: Match, player: int) -> None:
        vector = obs.encode(match.view(player))
        mask = np.array(match.mask(), dtype=bool)
        index, _ = self._model.predict(vector, action_masks=mask,
                                       deterministic=self._deterministic)
        match.step(int(index))

    def __repr__(self) -> str:
        return (f"SearchOpponent({self.name}, width={self._width}, budget={self._budget}, "
                f"searches={self.searches}, nodes={self.nodes})")
