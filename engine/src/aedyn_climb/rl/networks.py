"""Which encoder and which network go together, and which encoder a checkpoint needs.

Three networks, one step apart, so that a difference in win rate has one cause:

| name         | sees which card is where | how it rates a move                        |
|--------------|--------------------------|--------------------------------------------|
| `planes`     | no                       | one output per action index                |
| `cards-flat` | yes                      | one output per action index                |
| `cards`      | yes                      | from the cards and tiles the move involves |

Nothing here imports torch until a network is actually built, so the bots, the tests and the
workers that only encode stay free of it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import numpy as np

from . import card_observation, observation

NETWORKS = ("planes", "cards-flat", "cards")
DEFAULT = "planes"


@dataclass(frozen=True)
class Encoder:
    name: str
    encode: Callable[[dict[str, Any]], np.ndarray]
    size: Callable[[], int]
    #: The largest value a gymnasium Box should expect. Card numbers go past the old limit of 10.
    high: float


PLANES = Encoder("planes", observation.encode, observation.size, 10.0)
CARDS = Encoder("cards", card_observation.encode, card_observation.size, 100.0)


def encoder_named(name: str) -> Encoder:
    return {"planes": PLANES, "cards": CARDS}[name]


def encoder_for_network(network: str) -> Encoder:
    if network not in NETWORKS:
        raise ValueError(f"no network called {network!r}; choose from {', '.join(NETWORKS)}")
    return PLANES if network == "planes" else CARDS


def encoder_for_model(model: Any) -> Encoder:
    """The encoder a loaded checkpoint was trained on, read from the width of its input.

    A model that declares no input width gets the old encoder, which is what the stand-ins in the
    tests expect. A width nobody recognises raises: a network handed the wrong numbers does not
    fail, it plays confident nonsense.
    """
    space = getattr(model, "observation_space", None)
    if space is None:
        return PLANES
    width = space.shape[0]
    for encoder in (PLANES, CARDS):
        if width == encoder.size():
            return encoder
    raise ValueError(f"no encoder produces {width} numbers; the card set or the encoding has "
                     f"changed since this checkpoint was trained")


def policy_for(network: str) -> tuple[Any, dict[str, Any]]:
    """The policy class and its arguments, in the form `MaskablePPO` takes them."""
    encoder_for_network(network)
    if network == "planes":
        return "MlpPolicy", {"net_arch": [512, 512]}
    from .card_policy import CardPolicy

    return CardPolicy, {"scores_moves": network == "cards"}


def network_of(model: Any) -> str:
    """Which of `NETWORKS` a model is, for the manifest. Read off the model, never the arguments."""
    if encoder_for_model(model) is PLANES:
        return "planes"
    return "cards" if model.policy.scores_moves else "cards-flat"
