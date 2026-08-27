"""Aedyn Climb rules engine.

Source of truth for game state and legality (see CLAUDE.md, "Hard architectural rules"). Pure
functions over plain data shaped exactly like `shared/protocol/state.json`; deterministic given a
seed; no game logic anywhere else.

    from aedyn_climb import new_game, legal_actions, apply, view

The layout follows the rules rather than the code: `board` and `movement` are geometry, `combat`
is striking, `chain` is Q23's windows, `checks` is what the board settles into afterwards,
`market` is the Observation, and `effects/` is one handler per atom. `game` is the front door.
"""

from .game import (ChainLoop, IllegalAction, apply, blocked_actions, legal_actions,
                   new_game, replay, view)

__all__ = ["new_game", "legal_actions", "blocked_actions", "apply", "view", "replay",
           "IllegalAction", "ChainLoop"]
