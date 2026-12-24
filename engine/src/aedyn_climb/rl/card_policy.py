"""`card_net`'s layers in the shape `MaskablePPO` expects a policy to have.

Everything PPO does with a policy -- sampling, masking, saving -- is inherited. The only thing
replaced is which layers get built, so this file should stay this short.
"""

from __future__ import annotations

from typing import Any

from sb3_contrib.common.maskable.policies import MaskableActorCriticPolicy
from torch import nn

from .card_net import CardExtractor, CardTrunk, FlatHead, MoveScorer


class CardPolicy(MaskableActorCriticPolicy):
    """Sees which card is where. `scores_moves` picks the head: rate a move from its parts, or
    keep one output per action index as the control."""

    def __init__(self, *args: Any, scores_moves: bool = True, **kwargs: Any) -> None:
        self.scores_moves = scores_moves
        kwargs["features_extractor_class"] = CardExtractor
        super().__init__(*args, **kwargs)

    def _build(self, lr_schedule: Any) -> None:
        self.mlp_extractor = CardTrunk(self.features_extractor.summary)
        self.action_net = MoveScorer() if self.scores_moves else FlatHead()
        self.value_net = nn.Linear(self.mlp_extractor.latent_dim_vf, 1)
        self.optimizer = self.optimizer_class(self.parameters(), lr=lr_schedule(1),
                                              **self.optimizer_kwargs)

    def _get_constructor_parameters(self) -> dict[str, Any]:
        return {**super()._get_constructor_parameters(), "scores_moves": self.scores_moves}
