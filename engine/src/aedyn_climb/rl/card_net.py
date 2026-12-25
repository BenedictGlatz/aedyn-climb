"""The layers that read `card_observation`, and the ones that rate moves from it.

Imports torch at the top, so only `card_policy.py` may import this at module level.

**One token per card.** Every card on the board, in hand and in the Observation becomes a short
list of numbers built from its learned card entry plus whatever stands beside it (HP, exhausted,
price). The same layer builds all tokens of a kind, so what is learned about a card on one tile
holds on every tile.

**`MoveScorer` rates a move from its parts.** The old head had 10,509 separate outputs, so
"strike from tile 7" and "strike from tile 8" shared nothing. Here a strike is rated from the
attacker's token and the target's token, a purchase from the token of the card on offer. The output
still has one number per index of the canonical action space, so masks, checkpoints and evaluation
work unchanged.
"""

from __future__ import annotations

import math

import torch
from stable_baselines3.common.torch_layers import BaseFeaturesExtractor
from torch import nn

from . import action_index as ai, card_observation as co
from .slots import offsets, sizes, space_size

TOKEN = 64
CARD = 32
CONTEXT = 512
HEAD = 128
PAIR = 64

TILES, HAND, SHELF = co.TILES, sizes()["own_hand"], 6
#: Field, attached, own hand and both Observation rows are the first regions of the slot space and
#: they lie next to each other. These get a token each.
NAMED = 2 * TILES + HAND + SHELF
#: Everything after them is a pile, where cards of the same name are interchangeable.
PILED = space_size() - NAMED
PILES = ("aedyn_top", "own_drained", "opponent_drained", "own_decay", "opponent_decay")


def _check_slots() -> None:
    """The slicing below depends on the region order in `action_index.json`. Fail here if it moves."""
    start = offsets()
    expected = {"field": 0, "attached": TILES, "own_hand": 2 * TILES,
                "own_observation": 2 * TILES + HAND, "opponent_observation": NAMED - 3,
                "aedyn_top": NAMED}
    wrong = {name: start[name] for name, at in expected.items() if start[name] != at}
    if wrong or tuple(list(start)[-len(PILES):]) != PILES:
        raise RuntimeError(f"the slot regions have moved, card_net.py must follow: {wrong}")


class CardExtractor(BaseFeaturesExtractor):
    """The flat observation, turned into `[tokens | summary | pile card numbers]`."""

    def __init__(self, observation_space) -> None:
        _check_slots()
        pooled = 2 * TOKEN + (len(PILES) - 1) * CARD
        rest = co.SCALARS + co.PENDING + co.PRICES
        frames = co.FRAME_ROWS * (CARD + co.FRAME_WIDTH - 1)
        self.summary = (TILES + SHELF) * TOKEN + pooled + rest + frames
        super().__init__(observation_space, NAMED * TOKEN + self.summary + PILED)
        self.card = nn.Embedding(len(co.card_numbers()) + 1, CARD, padding_idx=0)
        self.place = nn.Parameter(torch.randn(TILES, 16) * 0.1)
        self.tile = nn.Sequential(nn.Linear(co.plane_count() + CARD + 16, TOKEN), nn.ReLU(),
                                  nn.Linear(TOKEN, TOKEN), nn.ReLU())
        self.loose = nn.Sequential(nn.Linear(CARD, TOKEN), nn.ReLU())
        self.shelf = nn.Sequential(nn.Linear(CARD + 3, TOKEN), nn.ReLU())
        self.register_buffer("row", torch.tensor([0.0] * 3 + [1.0] * 3).view(1, SHELF, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        at, batch = co.layout(), x.shape[0]
        numbers = x[:, at["slots"]].long()
        named = self.card(numbers[:, :NAMED])
        present = (numbers[:, :NAMED] > 0).unsqueeze(-1).to(x.dtype)

        planes = x[:, at["planes"]].view(batch, -1, TILES).transpose(1, 2)
        place = self.place.expand(batch, -1, -1)
        # An empty tile keeps its token: it is still somewhere to move to.
        field = self.tile(torch.cat([planes, named[:, :TILES], place], dim=2))
        loose = self.loose(named[:, TILES:-SHELF]) * present[:, TILES:-SHELF]
        prices = x[:, at["prices"]].view(batch, SHELF, 2)
        shelf = self.shelf(torch.cat([named[:, -SHELF:], prices,
                                      self.row.expand(batch, -1, -1)], dim=2))
        shelf = shelf * present[:, -SHELF:]

        # Piles and hands are summed: how MANY of a card are there is the information.
        piled = numbers[:, NAMED:]
        piles, start = [], sizes()[PILES[0]]
        for name in PILES[1:]:
            piles.append(self.card(piled[:, start:start + sizes()[name]]).sum(dim=1) / 8.0)
            start += sizes()[name]
        frames = x[:, at["frames"]].view(batch, co.FRAME_ROWS, co.FRAME_WIDTH)
        frames = torch.cat([self.card(frames[:, :, 0].long()), frames[:, :, 1:]], dim=2)

        summary = torch.cat([
            field.flatten(1), shelf.flatten(1),
            loose[:, :TILES].sum(dim=1) / 8.0, loose[:, TILES:].sum(dim=1) / 8.0, *piles,
            x[:, at["scalars"]], x[:, at["pending"]], x[:, at["prices"]], frames.flatten(1),
        ], dim=1)
        tokens = torch.cat([field, loose, shelf], dim=1)
        return torch.cat([tokens.flatten(1), summary, piled.to(x.dtype)], dim=1)


class CardTrunk(nn.Module):
    """Thinks about the whole position, once for choosing and once for judging who is ahead."""

    def __init__(self, summary: int) -> None:
        super().__init__()
        self._from, self._to = NAMED * TOKEN, NAMED * TOKEN + summary
        self.latent_dim_pi = CONTEXT + NAMED * TOKEN + PILED
        self.latent_dim_vf = CONTEXT
        self.actor, self.critic = self._stack(summary), self._stack(summary)

    @staticmethod
    def _stack(width: int) -> nn.Module:
        return nn.Sequential(nn.Linear(width, CONTEXT), nn.LayerNorm(CONTEXT), nn.ReLU(),
                             nn.Linear(CONTEXT, CONTEXT), nn.ReLU())

    def forward(self, features: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        return self.forward_actor(features), self.forward_critic(features)

    def forward_actor(self, features: torch.Tensor) -> torch.Tensor:
        """The context first, then the tokens and piles untouched, for the scorer to pick from."""
        context = self.actor(features[:, self._from:self._to])
        return torch.cat([context, features[:, :self._from], features[:, self._to:]], dim=1)

    def forward_critic(self, features: torch.Tensor) -> torch.Tensor:
        return self.critic(features[:, self._from:self._to])


class FlatHead(nn.Module):
    """One output per action index, as the old network had. The control for `MoveScorer`."""

    def __init__(self) -> None:
        super().__init__()
        self.out = nn.Linear(CONTEXT, ai.space_size())
        nn.init.orthogonal_(self.out.weight, 0.01)

    def forward(self, latent: torch.Tensor) -> torch.Tensor:
        return self.out(latent[:, :CONTEXT])


class Pair(nn.Module):
    """Rates every (first, second) combination of two lists of tokens."""

    def __init__(self) -> None:
        super().__init__()
        self.first, self.second = nn.Linear(HEAD, PAIR), nn.Linear(HEAD, PAIR)
        self.first_alone, self.second_alone = nn.Linear(HEAD, 1), nn.Linear(HEAD, 1)

    def forward(self, a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
        together = self.first(a) @ self.second(b).transpose(1, 2) / math.sqrt(PAIR)
        return together + self.first_alone(a) + self.second_alone(b).transpose(1, 2)


class MoveScorer(nn.Module):
    """A rating for every index of the action space, built from the cards and tiles it names."""

    #: Segments that name no card and no tile, so the whole position is all there is to go on.
    PLAIN = ("BEGIN_STEP", "END_TURN", "PASS", "CHOOSE_NUMBER", "CHOOSE_NO_TARGETS",
             "CHOOSE_ORDER", "CHOOSE_TARGETS_MULTI")

    def __init__(self) -> None:
        super().__init__()
        self.token, self.context = nn.Linear(TOKEN, HEAD), nn.Linear(CONTEXT, HEAD)
        self.pairs = nn.ModuleDict({name: Pair() for name in
                                    ("WALK", "JUMP", "SUMMON", "STRIKE", "EAT_FRUIT")})
        self.activate = nn.Linear(HEAD, co.EFFECT_SLOTS)
        self.single = nn.ModuleDict({name: nn.Linear(HEAD, 1) for name in
                                     ("BUY", "REFRESH", "CHOOSE_TILE", "CHOOSE_TARGET")})
        self.plain = nn.ModuleDict({name: nn.Linear(CONTEXT, math.prod(ai.layout()[name][1]))
                                    for name in self.PLAIN})
        self.kind = nn.Linear(CONTEXT, len(ai.layout()))
        # Rating a card in a pile: same name, same pile, same rating.
        self.pile_card = nn.Embedding(len(co.card_numbers()) + 1, CARD)
        self.pile_query = nn.Linear(CONTEXT, len(PILES) * CARD)
        pile_of = torch.cat([torch.full((sizes()[name],), i) for i, name in enumerate(PILES)])
        self.register_buffer("pile_of", pile_of)
        # Moves and strikes also depend on the step between the two tiles, wherever they are.
        x, y = torch.arange(TILES) % 5, torch.arange(TILES) // 5
        step = (x[None] - x[:, None] + 4) + 9 * (y[None] - y[:, None] + 5)
        self.register_buffer("step", step)
        self.by_step = nn.Embedding(9 * 11, 3)
        nn.init.zeros_(self.by_step.weight)
        for layer in [*self.plain.values(), self.kind, self.pile_query]:
            nn.init.orthogonal_(layer.weight, 0.1)

    def forward(self, latent: torch.Tensor) -> torch.Tensor:
        batch = latent.shape[0]
        context = latent[:, :CONTEXT]
        tokens = latent[:, CONTEXT:CONTEXT + NAMED * TOKEN].view(batch, NAMED, TOKEN)
        piled = latent[:, CONTEXT + NAMED * TOKEN:].long()
        # Each card is judged in the light of the whole position.
        lit = torch.relu(self.token(tokens) + self.context(context).unsqueeze(1))
        tile, hand = lit[:, :TILES], lit[:, 2 * TILES:2 * TILES + HAND]
        shelf, step = lit[:, -SHELF:], self.by_step(self.step)

        scores = {name: layer(context) for name, layer in self.plain.items()}
        scores["MOVE"] = torch.stack([self.pairs["WALK"](tile, tile) + step[..., 0],
                                      self.pairs["JUMP"](tile, tile) + step[..., 1]], dim=3)
        scores["STRIKE"] = self.pairs["STRIKE"](tile, tile) + step[..., 2]
        scores["SUMMON"] = self.pairs["SUMMON"](hand, tile)
        scores["EAT_FRUIT"] = self.pairs["EAT_FRUIT"](hand, tile)
        scores["ACTIVATE"] = self.activate(lit[:, :-SHELF])
        scores["BUY"] = self.single["BUY"](shelf)
        scores["REFRESH"] = self.single["REFRESH"](shelf[:, :3])
        scores["CHOOSE_TILE"] = self.single["CHOOSE_TILE"](tile)
        query = self.pile_query(context).view(batch, len(PILES), CARD)
        by_card = query @ self.pile_card.weight.t()
        scores["CHOOSE_TARGET"] = torch.cat([
            self.single["CHOOSE_TARGET"](lit).flatten(1),
            by_card[:, self.pile_of].gather(2, piled.unsqueeze(2)).flatten(1)], dim=1)

        # `layout()` is the contract: its order is the order of the indices.
        kind = self.kind(context)
        return torch.cat([scores[name].reshape(batch, -1) + kind[:, i:i + 1]
                          for i, name in enumerate(ai.layout())], dim=1)
