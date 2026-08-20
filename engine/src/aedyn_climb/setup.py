"""Setting up a game.

`rules_overview.md` gives the five steps: shuffle, decide who starts, place both Harvesters in
the centre of their first row, reveal three cards each into the two Observations, take turns.
This module does exactly those, in that order, because the order is what the seed reproduces --
`rng.draws` counts the numbers consumed, so shuffling the two bags in the other order would give
a different game from the same seed.

**The Starter Bag is ten cards and is not yet a choice** (Q26, Q27): three copies of the one
starter creature of the Harvester's faction, and seven copies of that faction's Provisions. Each
faction's bag holds *its own* Provisions, which is not cosmetic -- it decides whether "your
Forest cards" counts the seven Provisions sitting in a Forest bag, and a Forest bag is mostly
Provisions.

Instance ids are generated rather than random, and they are stable for a given setup: a bug
report quoting `p0_bag_03` means the same card on every replay.
"""

from __future__ import annotations

from typing import Any

from . import board, cards, rng, state as st, zones

State = dict[str, Any]

PROTOCOL_VERSION = "2.1"

#: Where a Harvester starts. Player 0 takes the centre of their first row and player 1 the same
#: tile rotated 180 degrees, which is what "their own first row" means on a board 6 wide -- there
#: is no exact centre, so the two are mirrors of each other rather than the same column.
_HARVESTER_TILE = board.tile(2, 0)


def _rotated(tile: board.Tile) -> board.Tile:
    return board.tile(board.BOARD_WIDTH - 1 - tile["x"], board.BOARD_HEIGHT - 1 - tile["y"])


def starter_bag(faction: str) -> list[str]:
    """The ten card ids of a faction's bag, expanded from each card's `copies`."""
    bag: list[str] = []
    for card in sorted(cards.card_index().of_source("starter"), key=lambda c: c["id"]):
        if card["faction"] != faction or card["type"] not in ("creature", "fruit"):
            continue
        bag += [card["id"]] * card["copies"]
    return bag


def _aedyn_cards() -> list[str]:
    """The shared 80, expanded from `copies` and in a fixed order before any shuffle. Sorted by
    id so the pre-shuffle sequence does not depend on the filesystem."""
    expanded: list[str] = []
    for card in sorted(cards.card_index().of_source("aedyn"), key=lambda c: c["id"]):
        expanded += [card["id"]] * card["copies"]
    return expanded


def _new_instance(state: State, iid: str, card_id: str, owner: int, zone: str) -> None:
    state["instances"][iid] = {
        "card_id": card_id,
        "owner": owner,
        "controller": owner,
        "zone": zone,
    }


def _empty_player(harvester_iid: str) -> dict[str, Any]:
    return {
        "root": 0,
        "hand": [],
        "deck": [],
        "drained": [],
        "decay": [],
        "observation": [None, None, None],
        "observation_decay": [],
        "harvester": harvester_iid,
        "refresh_used": False,
        "steps_used": {"movement": False, "summon": False, "strike": False},
    }


def new_game(seed: int, harvesters: tuple[str, str] = ("nobb_apprentice", "bronn"),
             starting_player: int = 0) -> State:
    """A game at the moment the starting player's first Preparation Phase is about to run.

    `starting_player` is the rock-paper-scissors winner's decision, which is an input to the game
    rather than something the engine rolls for -- the seed decides the cards, not who goes first,
    so Phase 4 can measure first-player advantage by holding one and varying the other.
    """
    state: State = {
        "protocol_version": PROTOCOL_VERSION,
        "perspective": "god",
        "turn": 1,
        "active_player": starting_player,
        "phase": "PREPARATION",
        "rng": rng.new_rng(seed),
        "winner": None,
        "instances": {},
        "players": [],
        "aedyn": [],
        "pending": {"chain": [], "triggers": [], "decision": None, "priority": None},
        "pending_grants": [],
        "event_log": [],
    }

    for player in (0, 1):
        harvester_iid = f"p{player}_harvester"
        _new_instance(state, harvester_iid, harvesters[player], player, "field")
        state["players"].append(_empty_player(harvester_iid))

    # 1. Shuffle all decks. The Aedyn first, then each bag in player order.
    for index, card_id in enumerate(_aedyn_cards(), start=1):
        iid = f"aedyn_{index:02d}"
        # An Aedyn card is unowned until a row turns it face up; `owner` carries player 0 as a
        # placeholder until then, because the schema requires one and nothing reads it in a
        # shared pile.
        _new_instance(state, iid, card_id, 0, "aedyn")
        state["aedyn"].append(iid)
    state["aedyn"] = rng.shuffled(state["rng"], state["aedyn"])

    for player in (0, 1):
        faction = cards.card(harvesters[player])["faction"]
        for index, card_id in enumerate(starter_bag(faction), start=1):
            iid = f"p{player}_bag_{index:02d}"
            _new_instance(state, iid, card_id, player, "deck")
            st.pile(state, player, "deck").append(iid)
        state["players"][player]["deck"] = rng.shuffled(
            state["rng"], state["players"][player]["deck"]
        )

    # 3. Both Harvesters take the centre of their own first row, facing the opponent.
    for player in (0, 1):
        tile = _HARVESTER_TILE if player == 0 else _rotated(_HARVESTER_TILE)
        zones.enter_field(state, f"p{player}_harvester", tile, board.facing_for(player),
                          player, exhausted=False)
        inst = st.instance(state, f"p{player}_harvester")
        inst["summoned_this_turn"] = False
        inst["transformed"] = False

    # 4. Each player reveals three cards into their own Observation.
    for player in (0, 1):
        zones.refill_observation(state, player)

    return state
