"""How a leaf position is turned into a number.

Split out of `search.py`, which was over the 300-line limit and holding two things: the beam, and
the ways of scoring what the beam reaches. The `Evaluator` protocol next door is the contract
between them, and a beam that does not know how a leaf is scored is the point of having one -- it
is what lets a better value net be measured without also changing which actions get looked at.

Both are re-exported from `search`, so `search.CriticEvaluator` and `search.terminal_evaluator`
still resolve and every existing caller is untouched.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .. import game
from . import networks

State = dict[str, Any]

class CriticEvaluator:
    """Leaf values from a trained checkpoint's value head.

    **A finished game is scored exactly, not estimated.** The critic is an approximation and a
    win is not, so short-circuiting terminal positions to +-1 is both cheaper and strictly more
    accurate -- and it is what makes the search reliably take a forced win, which is the whole
    reason this was built.

    **Known approximation:** at a leaf the turn has usually passed to the opponent, while the
    critic was trained on positions where the encoding seat was the one to act. The value is still
    read from `player`'s seat, so it answers "how do my prospects look", but it is being asked
    slightly off the distribution it was fitted on. Worth watching rather than assuming away.
    """

    def __init__(self, model: Any, device: str = "cpu") -> None:
        self._model = model
        self._device = device
        self._encode = networks.encoder_for_model(model).encode

    def __call__(self, states: list[State], player: int) -> np.ndarray:
        import torch

        out = np.zeros(len(states), dtype=np.float32)
        vectors: list[np.ndarray] = []
        where: list[int] = []
        for i, state in enumerate(states):
            winner = state["winner"]
            if winner is not None:
                out[i] = 1.0 if winner == player else -1.0
            else:
                vectors.append(self._encode(game.view(state, player)))
                where.append(i)
        if vectors:
            with torch.no_grad():
                batch = torch.as_tensor(np.asarray(vectors, dtype=np.float32),
                                        device=self._device)
                values = self._model.policy.predict_values(batch)
            out[where] = values.cpu().numpy().reshape(-1)
        return out


def terminal_evaluator(states: list[State], player: int) -> np.ndarray:
    """An evaluator with no network: +-1 for a finished game, 0 otherwise.

    Useless as a player -- it cannot tell a good position from a bad one -- but it turns the beam
    into a pure forced-win finder, which is exactly what the tests need to assert that the search
    machinery works without dragging a checkpoint into the test suite.
    """
    out = np.zeros(len(states), dtype=np.float32)
    for i, state in enumerate(states):
        winner = state["winner"]
        if winner is not None:
            out[i] = 1.0 if winner == player else -1.0
    return out
