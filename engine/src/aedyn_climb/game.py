"""The engine's public surface.

Four functions and one exception, which is the whole API a client, a bot or an RL environment
ever needs:

    new_game(seed, harvesters, starting_player) -> state
    legal_actions(state)                        -> list of action envelopes
    apply(state, action)                        -> state
    view(state, player)                         -> state, redacted

Plus `replay(seed, harvesters, actions)`, which is hard rule 3 made usable: **every game is
replayable from `(seed, action_log)`**. That underpins the tests, the RL training and any bug
report -- a state on its own is a symptom, while a seed and a list of actions is the disease.
"""

from __future__ import annotations

from typing import Any, Iterable

from . import chain, setup
from .apply import IllegalAction, apply as _apply
from .legal import legal_actions as _legal_actions
from .view import view as _view

State = dict[str, Any]
Action = dict[str, Any]

__all__ = ["new_game", "legal_actions", "apply", "view", "replay", "IllegalAction", "ChainLoop"]

ChainLoop = chain.ChainLoop


def new_game(seed: int, harvesters: tuple[str, str] = ("nobb_apprentice", "bronn"),
             starting_player: int = 0) -> State:
    """A fresh game, already advanced to the first decision the starting player has to make."""
    state = setup.new_game(seed, harvesters, starting_player)
    from . import turn

    turn.begin_turn(state, starting_player)
    return chain.advance(state)


def legal_actions(state: State) -> list[Action]:
    return _legal_actions(state)


def apply(state: State, action: Action, *, check: bool = True) -> State:
    return _apply(state, action, check=check)


def view(state: State, player: int) -> State:
    return _view(state, player)


def replay(seed: int, actions: Iterable[Action],
           harvesters: tuple[str, str] = ("nobb_apprentice", "bronn"),
           starting_player: int = 0) -> State:
    """Rebuild a game from its seed and its action log. The same inputs give the same state,
    every time and on every machine -- which is what `rng.draws` in the state is counting."""
    state = new_game(seed, harvesters, starting_player)
    for action in actions:
        state = apply(state, action)
    return state
