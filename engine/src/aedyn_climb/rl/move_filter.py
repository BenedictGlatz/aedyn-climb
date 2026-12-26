"""Moves a checkpoint may be kept from choosing, because they cannot be right.

**A habit of one player, not a rule.** The engine still offers these moves and an opponent may
still play them. The filter only narrows what a trained agent picks from.

There is one such move so far: giving a Fruit that does nothing but make Root to an enemy card,
although one of the agent's own cards could eat it. The trained agents do that about ten times a
game. Leaving it out took `league3` from 75.8% to 80.2% against greedy on the same 1440 setups,
and from 4.3 to 5.4 bought cards a game. A second set of 1440 setups gave 75.8% and 79.0%.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .. import state as st
from ..analysis import feeding
from . import action_index as ai
from .env import Match

State = dict[str, Any]
Action = dict[str, Any]


def wasted_feeds(state: State, legal: list[Action]) -> list[Action]:
    """The offers that give a Root-only Fruit to an enemy card although an own card could eat it.

    Leaving them out never empties the offer list: each one has a twin on offer that feeds the
    same Fruit to one of the player's own cards.
    """
    wasted = []
    for entry in legal:
        action, player = entry["action"], entry["player"]
        if action["type"] != "EAT_FRUIT":
            continue
        if not feeding.is_root_only(st.card_id(state, action["fruit"])):
            continue
        if st.instance(state, action["consumer"])["controller"] == player:
            continue
        if feeding.own_consumer_offered(legal, state, action["fruit"], player):
            wasted.append(entry)
    return wasted


def purchases_of(state: State, legal: list[Action], card_id: str) -> list[Action]:
    """The offers that buy this card, from either row.

    For measuring what a card is worth: one side goes without it and the win rate says how much
    that cost. Leaving them out never empties the offer list, since buying is always optional.
    """
    bought = []
    for entry in legal:
        action = entry["action"]
        if action["type"] != "BUY":
            continue
        on_offer = st.pile(state, action["row"], "observation")[action["slot"]]
        if st.card_id(state, on_offer) == card_id:
            bought.append(entry)
    return bought


def play_mask(match: Match, block_waste: bool = False, never_buy: str | None = None) -> np.ndarray:
    """What a checkpoint chooses from. Unfiltered by default, so older numbers stay comparable."""
    mask = np.array(match.mask(), dtype=bool)
    if block_waste:
        wasted = wasted_feeds(match.state, match.legal())
        if wasted:
            mask[list(ai.lookup(match.state, wasted))] = False
    if never_buy:
        banned = purchases_of(match.state, match.legal(), never_buy)
        if banned:
            mask[list(ai.lookup(match.state, banned))] = False
    return mask
