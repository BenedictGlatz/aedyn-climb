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

from . import networks, search
from .env import Match

Action = dict[str, Any]

#: A leaf value at or above this is a won game rather than an opinion about one. `CriticEvaluator`
#: short-circuits a finished game to exactly +-1, so the margin is only for float comparison.
WON = 0.99

#: How much better than the policy's own turn the search's has to be, by default.
#: **Measured, at 144 games against greedy with the policy's line reserved**: 51.4% at 0.0, 56.2%
#: at 0.07, 55.6% at 0.30 -- a plateau rather than a knife-edge, against the plain policy's 51.4%.
#: The critic's own within-position resolution is 0.125 of its run-wide spread, so a margin this
#: size is roughly "the critic can actually see this difference".
TRUST = 0.07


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
                 trust: float = TRUST, keep_policy_line: bool = True,
                 evaluator: Any = None) -> None:
        self.name = name
        self._model = model
        self._device = device
        self._width = width
        self._budget = budget
        self._expand = expand
        self._deterministic = deterministic
        self._encode = networks.encoder_for_model(model).encode
        #: Whether `_outcome_appeared` runs. **An ablation switch, not a tuning knob.** The
        #: staleness detector is the one behaviour that changed between the measurement recorded
        #: in the roadmap and the code that was committed eight hours later, so being able to turn
        #: it off is what makes that difference testable rather than argued about.
        self._rethink = rethink
        #: How much better than the POLICY's own turn the search's turn has to be before the
        #: plan is played at all. See `_worth_overriding`. 0.0 keeps the old behaviour, where the
        #: search always wins.
        self._trust = trust
        #: Reserve a beam slot for the policy's own line so `policy_gap` can be measured at all.
        #: Independent of `trust` so the two can be measured apart -- reserving a slot changes what
        #: the search explores, and bundling it with the gate would confound the two.
        self._keep_policy_line = keep_policy_line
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
        #: Turns where the plan did not clear `trust` and the policy played instead.
        self.deferrals = 0
        #: The turn a deferral applies to, so the decision is taken ONCE per turn rather than
        #: re-litigated at every decision in it. See `act`.
        self._deferred: tuple[int, int] | None = None
        #: Turns where no comparison was possible, so the plan was played unchecked. Watched
        #: because a trust region that is never able to fire is not a trust region.
        self.unpriced = 0
        #: Why, split: the search agreed with the policy, or the beam killed the policy's line.
        self.agreed = 0
        self.unfinished = 0
        #: Plans played because they win outright, regardless of the trust region.
        self.cashed = 0
        #: What the critic thought of each turn it planned. Kept because the search is only as
        #: good as the ranking underneath it: if these do not separate won games from lost ones,
        #: the beam is sorting noise and the answer is a better critic, not a wider beam.
        self.values: list[float] = []

    def act(self, match: Match) -> None:
        player = match.player_to_act()
        turn = (match.state["turn"], player)
        if self._deferred is not None and self._deferred != turn:
            self._deferred = None
        if self._deferred is not None:
            # **Deferring is a decision about the TURN, not about one action in it.** Re-searching
            # at every decision would cost thirteen searches a turn instead of one -- the exact
            # price `SearchOpponent`'s docstring exists to avoid -- and would ask the same question
            # of the same board thirteen times. The one thing that reopens it is a forced win
            # appearing, which is worth an exact +-1 and clears any threshold.
            if not (self._rethink and self._forced_win(match, player)):
                self._policy_step(match, player)
                return
            self._deferred = None
        if self._stale(match, player) or (self._rethink
                                          and self._outcome_appeared(match, player)):
            self._queue = []
        if not self._queue:
            plan = search.plan_turn(match.state, player, self._evaluate,
                                    width=self._width, budget=self._budget,
                                    prior=self._prior, expand=self._expand,
                                    prune_root=self._prune_root,
                                    promote_unlocks=self._promote_unlocks,
                                    keep_policy_line=self._keep_policy_line)
            self.searches += 1
            self.nodes += plan.nodes
            self.values.append(plan.value)
            if not self._worth_overriding(plan):
                self.deferrals += 1
                self._deferred = turn
                self._log_len = len(match.log)
                self._policy_step(match, player)
                return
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

    def _worth_overriding(self, plan: Any) -> bool:
        """Did the search show it can tell its own turn from the one the policy wanted?

        **The beam is a maximiser sitting on top of a noisy evaluator, and that is a bad
        combination in a specific, measurable way.** Choosing the argmax over thousands of
        candidate turns does not find the best line; it finds the line whose evaluation error
        happens to be most positive. `critic_probe.py` puts the critic's spread between the
        children of ONE position at 0.125 of its spread across a whole run -- so the errors are the
        size of the differences being ranked, and more search is not obviously better search.

        The evidence that this is what is happening is the split in what the search is good at.
        Against greedy over 144 games it took **52 of 52** unanswerable forced wins where the plain
        policy missed 8.1% of them -- and lost the run anyway, 41.7% against the policy's 51.4%.
        Where the evaluator is EXACT, because `CriticEvaluator` short-circuits a finished game to
        +-1, searching helps. Where it is an estimate, searching hurts. A search that is winning
        exactly where its evaluator cannot be wrong is not being let down by its depth.

        So the plan has to beat the policy's own turn by more than the critic's own resolution
        before it is allowed to override it. `plan.policy_gap` is that difference, measured between
        two finished turns. **A forced win clears any sane threshold by a mile** -- an exact +-1
        against a fraction -- which is the point: the two things the search is good at and bad at
        are separated by orders of magnitude, so one number can keep the first and drop the second.

        `trust=0.0` keeps every plan and is the old behaviour. A very large `trust` defers every
        override and is the plain policy. Both ends are known -- 41.7% and 51.4% -- so this knob
        cannot do worse than the better of the two things already on the shelf, and the interesting
        question is only whether the middle beats both.
        """
        if self._trust <= 0.0:
            return True
        if plan.value >= WON:
            # **A found win is never withheld, whatever the margin says.** `policy_gap` compares
            # the search's turn against the best turn STARTING with the policy's action -- a line
            # the search found and the policy has no obligation to follow. When both win, the gap
            # is zero and the plan is handed to a policy that may not execute the win at all.
            # Measured: forced wins missed went from 0% to 8.3% the moment the comparison started
            # working. The gate exists to stop the search over-trusting an ESTIMATE, and +-1 from
            # a finished game is not one.
            self.cashed += 1
            return True
        if plan.policy_gap is None:
            # No prior to ask, the search agreed with the policy anyway, or the beam killed the
            # policy's line before it finished. Nothing to price, so nothing to withhold.
            self.unpriced += 1
            note = getattr(plan, "policy_note", "")
            if note == "agreed":
                self.agreed += 1
            elif note == "unfinished":
                self.unfinished += 1
            return True
        return plan.policy_gap >= self._trust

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
        forced = self._forced_lines(match, player)
        if not forced:
            return False
        if any(self._queue[0] == line for line in forced):
            return False  # the plan is already taking it
        self.rethinks += 1
        return True

    @staticmethod
    def _forced_lines(match: Match, player: int) -> list[Action]:
        from ..analysis import lethal

        return [line for line, answerable
                in lethal.lethal_lines(match.state, player, match.legal()) if not answerable]

    def _forced_win(self, match: Match, player: int) -> bool:
        """Is an unanswerable win on the table right now?

        The one thing that reopens a deferred turn. Same call and same cost as the staleness
        detector above -- two dictionary lookups, and an `apply` only where a Harvester is actually
        being swung at -- and it decides nothing on its own: it hands the turn back to the search,
        which then has to clear `trust` like any other plan. A forced win is worth an exact +-1, so
        it does.
        """
        if self._forced_lines(match, player):
            self.rethinks += 1
            return True
        return False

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
        vector = self._encode(match.view(player))
        mask = np.array(match.mask(), dtype=bool)
        index, _ = self._model.predict(vector, action_masks=mask,
                                       deterministic=self._deterministic)
        match.step(int(index))

    def __repr__(self) -> str:
        return (f"SearchOpponent({self.name}, width={self._width}, budget={self._budget}, "
                f"trust={self._trust}, searches={self.searches}, nodes={self.nodes}, "
                f"deferrals={self.deferrals})")
