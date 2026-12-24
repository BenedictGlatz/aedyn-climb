"""Setting up a game.

`rules_overview.md` gives the five steps: shuffle, decide who starts, place both Harvesters in
the centre of their first row, reveal three cards each into the two Observations, take turns.
This module does exactly those, in that order, because the order is what the seed reproduces --
`rng.draws` counts the numbers consumed, so shuffling the two bags in the other order would give
a different game from the same seed.

**The Starter Bag is ten cards, and since Q26 it is an argument rather than a derivation**:
three copies of the one starter creature of the Harvester's faction, and seven copies of that
faction's Provisions, unless the caller says otherwise. Each faction's bag holds *its own*
Provisions, which is not cosmetic -- it decides whether "your Forest cards" counts the seven
Provisions sitting in a Forest bag, and a Forest bag is mostly Provisions.

The composition used to be read off each card's `copies`, which made a bag something you could
only change by editing the card set. A bot that picks its bag and a human who packs one need it
to be an input, so `copies` no longer decides it -- the numbers below do, and they happen to
agree with what `copies` says today. `test_engine_setup.py` pins that agreement, so a `copies`
edit that means to move the bag fails loudly instead of moving it silently.

Instance ids are generated rather than random, and they are stable for a given setup: a bug
report quoting `p0_bag_03` means the same card on every replay.
"""

from __future__ import annotations

from typing import Any

from . import board, cards, rng, state as st, zones

State = dict[str, Any]

PROTOCOL_VERSION = "2.10"

#: Where a Harvester starts: the exact centre of the owner's first row. Player 1's tile is this
#: one rotated 180 degrees, which on a five-wide board lands in the SAME column -- the two
#: Harvesters face each other down the middle, five rows apart.
#:
#: The rotation is kept rather than written as a second literal because the two players sit at
#: opposite ends of the table. Everything about player 1's half of the board is player 0's half
#: turned around, and saying that once is what keeps the two from drifting apart.
_HARVESTER_TILE = board.tile(2, 0)


def _rotated(tile: board.Tile) -> board.Tile:
    return board.tile(board.BOARD_WIDTH - 1 - tile["x"], board.BOARD_HEIGHT - 1 - tile["y"])


#: The default bag, as a count per card type. Ten cards, 7/3 -- the constant every Phase 4
#: number is measured against (Q26). A sweep passes `counts` instead of editing these.
DEFAULT_BAG: dict[str, int] = {"creature": 3, "fruit": 7}


#: How many cards a Starter Bag holds. **Fixed, and not merely conventional**: `new_game` shuffles
#: the two bags in player order off one seeded generator, so a bag of a different size would
#: consume a different number of draws and change the OTHER player's shuffle. Ten cards each is
#: what makes one seed mean one game whatever either player packed (hard rule 3).
BAG_SIZE = 10


def starter_pool(faction: str) -> list[str]:
    """The starter cards a bag of this faction may hold, by id.

    Today that is two -- the faction's creature and its own Provisions -- so "building a bag" is a
    ratio and nothing more. Q27 is whether the pool widens; it is a rule question rather than a UI
    one, and this function is where the answer will land, so nothing above it has to change when
    it does.
    """
    return sorted(card["id"] for card in cards.card_index().of_source("starter")
                  if card["faction"] == faction and card["type"] in DEFAULT_BAG)


def playable_harvesters() -> list[str]:
    """The Harvesters a game may START with, by id.

    Not every Harvester card is one. A `*_root_induced` form is a state a Harvester transforms
    INTO mid-game -- a real card with a real frame that nobody ever sits down as -- so offering it
    as a choice would deal a game from the middle of a transformation.

    Read off the transformations rather than off how the ids are spelled: `_root_induced` is a
    naming convention, and a rule that depends on one stops being true the first time somebody
    names a card sensibly. A Harvester nothing transforms into is a starting form.
    """
    index = cards.card_index()
    becomes = {card["transformation"]["into"] for card in index
               if card.get("transformation") is not None}
    return sorted(card["id"] for card in index
                  if card["type"] == "harvester" and card["id"] not in becomes)


def check_bag(faction: str, bag: object) -> str | None:
    """Why this bag may not be packed, as a locale key, or `None` if it may.

    **A rule, so it lives here and not in the server** (hard rule 1). The server relays the key it
    is given; it does not know what a bag is allowed to hold, and a second copy of these three
    conditions living next to the socket is exactly how a client and an engine come to disagree
    about a legal deck.
    """
    # `object` rather than `list[str]`, because this is what a client sent and the first thing
    # worth saying about it may be that it is not a list at all. A caller that pre-flattened a
    # malformed bag into an empty one would turn a client bug into a rules refusal.
    if not isinstance(bag, list) or not all(isinstance(card, str) for card in bag):
        return "error.bad_message"
    if len(bag) != BAG_SIZE:
        return "error.bag_size"
    allowed = set(starter_pool(faction))
    if not all(card in allowed for card in bag):
        return "error.bag_card"
    return None


def starter_bag(faction: str, counts: dict[str, int] | None = None) -> list[str]:
    """The card ids of a faction's bag, `counts` copies of each starter card of that type.

    Ordered by card id rather than by type, because the order is what the seed shuffles: two
    bags holding the same cards in a different order are different games from the same seed.
    """
    counts = DEFAULT_BAG if counts is None else counts
    bag: list[str] = []
    for card in sorted(cards.card_index().of_source("starter"), key=lambda c: c["id"]):
        if card["faction"] != faction or card["type"] not in counts:
            continue
        bag += [card["id"]] * counts[card["type"]]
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
        "open_step": None,
    }


def new_game(seed: int, harvesters: tuple[str, str] = ("nobb_apprentice", "bronn"),
             starting_player: int = 0,
             bags: tuple[list[str], list[str]] | None = None) -> State:
    """A game at the moment the starting player's first Preparation Phase is about to run.

    `starting_player` is the rock-paper-scissors winner's decision, which is an input to the game
    rather than something the engine rolls for -- the seed decides the cards, not who goes first,
    so Phase 4 can measure first-player advantage by holding one and varying the other.

    `bags` is each player's Starter Bag as a list of card ids, defaulting to `starter_bag` of the
    Harvester's faction (Q26). It is a list rather than a ratio because the bag is eventually a
    player's choice of *cards*, and a ratio could not express the pool Q27 will open.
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
        bag = starter_bag(faction) if bags is None else bags[player]
        for index, card_id in enumerate(bag, start=1):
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
