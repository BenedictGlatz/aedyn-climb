"""One game, as something a policy can step through.

Deliberately **not** a Gymnasium env: this is the two-seat game itself, with no learning library
in sight, and `gym_env.py` wraps it. The split is the same one Phase 4 made between the renderer
and the bot -- rendering a state and choosing an action never intertwine -- and it buys the same
thing: this file can be tested, and a match between two arbitrary policies can be played, without
importing anything that needs a GPU.

Nothing here is a rule. `legal_actions` decides what may happen, `apply` decides what does, and
this only carries the turn between them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .. import game
from ..bots.match import ACTION_CAP, TURN_CAP, MatchSetup
from ..bots.telemetry import Tally
from . import action_index as ai

State = dict[str, Any]
Action = dict[str, Any]

#: Reward. Sparse, +-1 on the result, and nothing else -- `CLAUDE.md` is explicit that
#: HP-differential shaping "biases toward aggro and corrupts the balance conclusions this whole
#: exercise exists to produce". An unfinished game is zero for both, never half a win: Phase 4
#: settled that a capped game is a signal rather than a draw.
WIN, LOSS, DRAW = 1.0, -1.0, 0.0


class Stalled(RuntimeError):
    """The action cap inside one match. A loop, not a long game."""


@dataclass
class Step:
    """What one applied action produced, from the acting seat's point of view."""

    player: int
    reward: float
    done: bool
    outcome: str


class Match:
    """A game in progress, addressed by canonical action index.

    The invariant worth stating: **an index is only ever accepted if the mask allowed it.**
    `apply` would refuse an illegal action anyway, but refusing it here, against the very list the
    mask was built from, is what makes a masking bug a loud failure instead of a slow one.
    """

    def __init__(self, setup: MatchSetup, *, turn_cap: int = TURN_CAP,
                 action_cap: int = ACTION_CAP, telemetry: bool = False) -> None:
        self.setup = setup
        self.turn_cap = turn_cap
        self.action_cap = action_cap
        self.state: State = game.new_game(setup.seed, setup.harvesters,
                                          setup.starting_player, setup.bags)
        self.actions_taken = 0
        self.log: list[Action] = []
        self.tally = Tally() if telemetry else None
        if self.tally is not None:
            self.tally.start(self.state)
        self._legal: list[Action] | None = None
        self._indices: dict[int, Action] | None = None
        self._views: dict[int, State] = {}

    # --- reading the position ------------------------------------------------------------------

    @property
    def winner(self) -> int | None:
        return self.state["winner"]

    @property
    def over(self) -> bool:
        return self.winner is not None or self.state["turn"] > self.turn_cap \
            or not self.legal()

    def legal(self) -> list[Action]:
        if self._legal is None:
            self._legal = game.legal_actions(self.state)
        return self._legal

    def player_to_act(self) -> int | None:
        legal = self.legal()
        return legal[0]["player"] if legal else None

    def view(self, player: int | None = None) -> State:
        """What the seat to act can see. Never the god document -- see `observation`.

        Cached per position, like `legal` and `indices` beside it, and for a much bigger reason
        than either: `game.view` deep-copies the whole state, and a profile of eight full games
        put **47% of engine time in this one call** against 21% in `apply`. Every training step
        asks for the same view at least twice -- once to encode the observation and once to build
        the mask -- for a position that has not moved between the two.

        **The cached view is READ-ONLY**, which is the price of the cache: callers used to get a
        private copy and now share one. Everything that reads a view today only reads it -- the
        bots score it, `observation.encode` walks it, the server builds its own from `game.view`
        directly -- and a test asserts the identity so that a future mutating caller fails here
        rather than corrupting a neighbour's observation.
        """
        seat = self.player_to_act() if player is None else player
        if seat not in self._views:
            self._views[seat] = game.view(self.state, seat)
        return self._views[seat]

    def mask(self) -> list[bool]:
        flags = [False] * ai.space_size()
        for index in self.indices():
            flags[index] = True
        return flags

    def indices(self) -> dict[int, Action]:
        """`{index: envelope}`, computed once per position.

        Cached beside `_legal` and invalidated with it. Without this the table is rebuilt at least
        twice for every step -- once to build the mask and once to decode the chosen index -- and
        each rebuild re-encodes every offer. It is pure caching: the position has not changed
        between the two calls, and `_apply` drops both together.
        """
        if self._indices is None:
            self._indices = ai.lookup(self.state, self.legal())
        return self._indices

    # --- moving ------------------------------------------------------------------------------

    def step(self, index: int) -> Step:
        """Apply the action an index names. Raises if the mask did not offer it."""
        legal = self.legal()
        if not legal:
            raise Stalled("no legal action and no winner")
        player = legal[0]["player"]
        table = self.indices()
        if index not in table:
            # The mask exists to stop this; reaching it means mask and codec have come apart.
            raise ai.Unencodable(f"index {index} was not offered in this state")
        return self._apply(table[index], player)

    def step_envelope(self, envelope: Action) -> Step:
        """The same, for a policy that speaks envelopes -- the existing bots do."""
        player = envelope["player"]
        return self._apply(envelope, player)

    def _apply(self, envelope: Action, player: int) -> Step:
        if self.actions_taken >= self.action_cap:
            raise Stalled(f"{self.action_cap} actions without a result")
        before = self.state
        after = game.apply(before, envelope, check=False)
        if self.tally is not None:
            self.tally.record(before, envelope, after)
        self.state = after
        self._legal = None
        self._indices = None
        self._views.clear()
        self.log.append(envelope)
        self.actions_taken += 1
        return Step(player=player, reward=self.reward_for(player), done=self.over,
                    outcome=self.outcome())

    # --- the result ----------------------------------------------------------------------------

    def outcome(self) -> str:
        if self.winner is not None:
            return "win"
        if not self.over:
            return "playing"
        return "unfinished"

    def reward_for(self, player: int) -> float:
        """Sparse and terminal. Zero until somebody has actually won."""
        if self.winner is None:
            return DRAW
        return WIN if self.winner == player else LOSS


def play(setup: MatchSetup, policies: tuple[Callable, Callable], **kwargs) -> Match:
    """Play a whole game between two index-emitting policies.

    A policy is `(view, mask, player) -> index`. That signature is the point of this function: it
    is the shape a trained agent has, where `bots.match.play_match` takes the envelope-shaped
    policies the heuristic bots have. Keeping both means a checkpoint and the greedy bot can be
    put in the same match without either learning the other's language.
    """
    match = Match(setup, **kwargs)
    while not match.over:
        player = match.player_to_act()
        index = policies[player](match.view(player), match.mask(), player)
        match.step(index)
    return match
