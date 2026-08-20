"""Playing one match to the end, or to a limit.

Three ways a match stops, and Phase 4 cares about the difference between them:

* **a winner** -- the ordinary case, and the only one that counts towards a win rate;
* **the turn cap** (`unfinished`) -- two random players may simply never walk at each other, so
  this is a signal rather than a bug. It is excluded from win rates instead of counted as half a
  win, because half a win from a game nobody was trying to win is a made-up number;
* **the action cap** (`Stalled`) -- the same turn producing actions without end. That *is* a
  bug: an infinite loop inside a turn, which the turn cap would never catch.

And one way it fails outright: **`Deadlock`**, no legal action with no winner. That is the
"unresolvable state" in the exit criteria, and it raises rather than being recorded, because a
game that cannot continue is not a data point.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .. import game
from ..apply import IllegalAction
from .telemetry import Tally

State = dict[str, Any]
Action = dict[str, Any]
Policy = Callable[[State, list[Action], int], Action]

#: Turns before a match is called `unfinished`. Settled at Phase 4 entry.
TURN_CAP = 200

#: Actions within one match before it is called stalled. Generous by design -- it exists to catch
#: a loop, not to cut a long game short, and a real game is a few hundred actions.
ACTION_CAP = 20_000


class Deadlock(RuntimeError):
    """No legal action, and nobody has won."""


class Stalled(RuntimeError):
    """The action cap was reached: something inside a turn is looping."""


class MatchFailure(RuntimeError):
    """A match that could not be played to a stop, carrying everything needed to look at it.

    The `cause` is the real error; this wrapper exists so the harness gets the setup, the actions
    taken so far and the state they landed in without having to guess at a reproduction. Every
    field is exactly what a bug report needs, which is the point of hard rule 3.
    """

    def __init__(self, setup: "MatchSetup", log: list[Action], state: State,
                 cause: BaseException) -> None:
        super().__init__(f"{type(cause).__name__}: {cause}")
        self.setup = setup
        self.log = log
        self.state = state
        self.cause = cause


@dataclass(frozen=True)
class MatchSetup:
    """Everything that decides a match before anyone acts. Enough, with the policies' seeds, to
    reproduce it exactly -- which is what a crash report quotes."""

    seed: int
    harvesters: tuple[str, str]
    starting_player: int = 0
    bags: tuple[list[str], list[str]] | None = None

    def as_json(self) -> dict[str, Any]:
        return {
            "seed": self.seed,
            "harvesters": list(self.harvesters),
            "starting_player": self.starting_player,
            "bags": None if self.bags is None else [list(b) for b in self.bags],
        }


@dataclass
class MatchRecord:
    """One finished match. `log` is kept only when asked for, because ten thousand action logs
    held at once is the one thing in this harness that would actually cost memory."""

    setup: MatchSetup
    outcome: str
    winner: int | None
    turns: int
    stats: dict[str, Any] = field(default_factory=dict)
    log: list[Action] | None = None

    @property
    def winner_went_first(self) -> bool | None:
        """The first-player-advantage number, per match. `None` when nobody won, so an unfinished
        game cannot quietly become evidence either way."""
        if self.winner is None:
            return None
        return self.winner == self.setup.starting_player

    def as_json(self) -> dict[str, Any]:
        return {
            "setup": self.setup.as_json(),
            "outcome": self.outcome,
            "winner": self.winner,
            "winner_went_first": self.winner_went_first,
            "turns": self.turns,
            **self.stats,
        }


def play_match(setup: MatchSetup, policies: tuple[Policy, Policy], *,
               turn_cap: int = TURN_CAP, action_cap: int = ACTION_CAP,
               keep_log: bool = False) -> MatchRecord:
    """Play until somebody wins or a cap is hit.

    Each policy is handed `view(state, player)` and the engine's legal actions. Splitting those
    two is what makes the run double as a redaction test: a policy that needed something the view
    hides would fail here rather than in Phase 5.
    """
    state = game.new_game(setup.seed, setup.harvesters, setup.starting_player, setup.bags)
    tally = Tally()
    tally.start(state)
    # The log is always collected, whatever `keep_log` says: it is what a failure has to carry,
    # and a failure is not something the caller gets to ask for in advance.
    log: list[Action] = []

    try:
        while state["winner"] is None and state["turn"] <= turn_cap:
            if tally.actions >= action_cap:
                raise Stalled(f"{action_cap} actions without a result")
            actions = game.legal_actions(state)
            if not actions:
                raise Deadlock("no legal action and no winner")
            player = actions[0]["player"]
            envelope = policies[player](game.view(state, player), actions, player)
            if envelope not in actions:
                # The membership check replaces `apply`'s own, which recomputes the entire legal
                # set to re-derive what this loop already knows -- a third of the run time. It is
                # not an optimisation with a hole in it: without this line a policy returning an
                # action nobody offered would be applied in silence, which is how a bot bug would
                # get filed as a rules bug.
                raise IllegalAction("policy returned an action that was not offered")
            after = game.apply(state, envelope, check=False)
            tally.record(state, envelope, after)
            log.append(envelope)
            state = after
    except Exception as error:  # noqa: BLE001 -- re-raised, wrapped, with the reproduction
        raise MatchFailure(setup, log, state, error) from error

    outcome = "win" if state["winner"] is not None else "unfinished"
    return MatchRecord(
        setup=setup,
        outcome=outcome,
        winner=state["winner"],
        turns=state["turn"],
        stats=tally.summary(),
        log=log if keep_log else None,
    )
