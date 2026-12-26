"""The canonical action space, checked empirically rather than asserted.

`shared/protocol/action_index.json` claims a positional encoding names every action the engine
ever offers, uniquely. That claim cannot be proved by reading the schema -- it depends on what
`legal_actions` actually enumerates, which depends on every card in the set. So the central test
here PLAYS games and checks the round trip on every offer it sees.

This is the check the whole of Phase 6 rests on. An encoding that silently maps two different
moves onto one index trains an agent on a lie, and a bound quietly clamped instead of raised does
the same thing more slowly.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aedyn_climb import cards, game, state as st
from aedyn_climb.bots import POLICIES
from aedyn_climb.bots.match import TURN_CAP
from aedyn_climb.rl import action_index as ai
from aedyn_climb.rl import slots

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC = json.loads(
    (REPO_ROOT / "shared" / "protocol" / "action_index.json").read_text(encoding="utf-8"))

#: Games per policy for the sweep. Enough to walk into every decision kind and both reshuffles;
#: the schema's `observed` block records a much longer run made while designing the space.
SWEEP_GAMES = 6


def base_harvesters() -> list[str]:
    index = cards.card_index()
    transformed = {c["transformation"]["into"] for c in index if c.get("transformation")}
    return sorted(c["id"] for c in index
                  if c["type"] == "harvester" and c["id"] not in transformed)


def sweep(games: int = SWEEP_GAMES):
    """Play random and greedy games, yielding `(state, player, legal)` at every decision point."""
    harvesters = base_harvesters()
    pairs = [(a, b) for a in harvesters for b in harvesters]
    for policy in ("random", "greedy"):
        make = POLICIES[policy]
        for number in range(games):
            seed = 90_000 + number
            state = game.new_game(seed, pairs[number % len(pairs)], 0)
            bots = (make(seed * 2), make(seed * 2 + 1))
            steps = 0
            while state["winner"] is None and state["turn"] <= TURN_CAP and steps < 3000:
                legal = game.legal_actions(state)
                if not legal:
                    break
                player = legal[0]["player"]
                yield state, player, legal
                envelope = bots[player](game.view(state, player), legal, player)
                state = game.apply(state, envelope, check=False)
                steps += 1


# --- the space itself --------------------------------------------------------------------------


def test_space_is_the_size_the_schema_describes() -> None:
    """Offsets are derived from the ordered segment list, so the total is a consequence of the
    bounds rather than a number anybody typed."""
    total = sum(offset * 0 + _cells(shape) for offset, shape in ai.layout().values())
    assert total == ai.space_size()
    assert ai.space_size() == 10509


def _cells(shape: tuple[int, ...]) -> int:
    out = 1
    for axis in shape:
        out *= axis
    return out


def test_segments_do_not_overlap() -> None:
    spans = sorted((offset, offset + _cells(shape)) for offset, shape in ai.layout().values())
    for (_, end), (start, _) in zip(spans, spans[1:]):
        assert end == start, "segments must tile the space with no gap and no overlap"


def test_activatable_prefix_matches_the_regions_it_claims_to_be() -> None:
    """The schema says `activatable_slots` is the contiguous prefix field + attached + own hand.
    Derived here rather than trusted, because a region reordered in the schema would otherwise
    silently let an ACTIVATE address a Drained pile."""
    sizes = slots.sizes()
    prefix = sizes["field"] + sizes["attached"] + sizes["own_hand"]
    assert SPEC["bounds"]["activatable_slots"] == prefix
    assert slots.offsets()["field"] == 0


def test_every_slot_region_matches_the_bound_it_names() -> None:
    """The region sizes are written out in the schema so the file reads on its own, which makes
    them a SECOND copy of the bounds. This is what stops the two drifting -- the exact failure
    this repository keeps paying for, and the reason `keywords.md` is generated."""
    bounds = SPEC["bounds"]
    for region in SPEC["slots"]["regions"]:
        assert region["size"] == bounds[region["bound"]], (
            f"region {region['name']} says {region['size']} but bound "
            f"{region['bound']} says {bounds[region['bound']]}")


def test_owned_card_bounds_are_derived_from_the_rules_not_from_a_sample() -> None:
    """The most cards one player can ever hold is their Starter Bag plus every copy in the shared
    Aedyn -- nothing else can enter their zones. Hand, deck, Drained and Decay are all subsets of
    that, and CHOOSE_NUMBER's ceiling is deck+drained, so one bound above it covers all five.

    This exists because sampling failed TWICE. A 50-game probe put the hand at 15 so the bound was
    16, and a four-million-step run met a hand of 17 and died. The bound was raised by eye to 48,
    and the next run met a CHOOSE_NUMBER of 64. A bound set from a sample is not a bound.

    Recomputed here from the card set, so adding copies to the Aedyn fails in this test rather
    than four hours into a training run.
    """
    from aedyn_climb import setup as game_setup

    aedyn_copies = sum(card.get("copies") or 0 for card in cards.card_index()
                       if card.get("source") == "aedyn")
    ceiling = game_setup.BAG_SIZE + aedyn_copies
    bounds = SPEC["bounds"]
    assert bounds["owned_card_ceiling"] == ceiling, (
        f"the card set now allows a player to own {ceiling} cards; update owned_card_ceiling "
        f"and every bound derived from it in action_index.json")
    for name in ("hand_slots", "drained_slots", "decay_slots", "number_max"):
        assert bounds[name] >= ceiling, f"{name} is below the number of cards a player can own"


def test_bounds_still_clear_everything_actually_observed() -> None:
    bounds, observed = SPEC["bounds"], SPEC["observed"]
    assert bounds["hand_slots"] > observed["hand_size_max_in_training"]
    assert bounds["number_max"] > observed["choose_number_max_in_training"]
    assert bounds["drained_slots"] > observed["drained_index_max"]
    assert bounds["aedyn_slots"] > observed["aedyn_index_max"]


def test_protocol_version_is_in_step() -> None:
    from aedyn_climb.legal import PROTOCOL_VERSION

    assert SPEC["protocol_version"] == PROTOCOL_VERSION


# --- the round trip, over real games -----------------------------------------------------------


def test_every_offered_action_round_trips_uniquely() -> None:
    """The central claim: over real games, every offer encodes, no two offers collide, and the
    index reads back as exactly the envelope it came from."""
    offers = 0
    states = 0
    for state, player, legal in sweep():
        states += 1
        table = ai.lookup(state, legal)  # raises on a collision
        assert len(table) == len(legal), "two offers landed on one index"
        for envelope in legal:
            index = ai.encode(state, envelope["player"], envelope["action"])
            assert 0 <= index < ai.space_size()
            assert table[index] == envelope
            offers += 1
    assert states > 500, "the sweep did not actually play anything"
    assert offers > 5000


def test_mask_is_true_exactly_where_an_offer_sits() -> None:
    for state, player, legal in sweep(games=2):
        flags = ai.mask(state, legal)
        assert len(flags) == ai.space_size()
        assert sum(flags) == len(legal)
        for envelope in legal:
            assert flags[ai.encode(state, envelope["player"], envelope["action"])]


def test_decode_refuses_an_index_nobody_offered() -> None:
    """The mask exists to stop this happening; reaching it means the two have come apart, so it
    must raise rather than return something plausible."""
    for state, player, legal in sweep(games=1):
        flags = ai.mask(state, legal)
        unoffered = flags.index(False)
        with pytest.raises(ai.Unencodable):
            ai.decode(state, legal, unoffered)
        return


# --- the bounds, and the two exceptions the design admits to -----------------------------------


def test_observed_bounds_stay_inside_their_caps() -> None:
    """Every bound has headroom, and this is what says so. A bound being approached is a bound to
    raise deliberately -- which is a different act from discovering it was too small at hour six
    of a training run."""
    bounds = SPEC["bounds"]
    widest = {"hand": 0, "effect": 0, "drained": 0, "aedyn": 0, "number": 0, "order": 0}
    for state, player, legal in sweep(games=3):
        widest["hand"] = max(widest["hand"], len(st.pile(state, player, "hand")))
        for envelope in legal:
            action = envelope["action"]
            if action["type"] == "ACTIVATE":
                widest["effect"] = max(widest["effect"], action["effect_index"])
            if action["type"] == "CHOOSE":
                if "number" in action:
                    widest["number"] = max(widest["number"], action["number"])
                if "order" in action:
                    widest["order"] = max(widest["order"], len(action["order"]))
                for iid in action.get("targets", []):
                    inst = st.find(state, iid)
                    if inst is None:
                        continue
                    if inst["zone"] == "drained":
                        pile = st.pile(state, inst["owner"], "drained")
                        widest["drained"] = max(widest["drained"], pile.index(iid))
                    elif iid in state["aedyn"]:
                        widest["aedyn"] = max(widest["aedyn"], state["aedyn"].index(iid))
    assert widest["hand"] <= bounds["hand_slots"]
    assert widest["effect"] < bounds["effect_slots"]
    assert widest["drained"] < bounds["drained_slots"]
    assert widest["aedyn"] < bounds["aedyn_slots"]
    assert widest["number"] < bounds["number_max"]
    assert widest["order"] <= bounds["order_max"]


def test_activate_cost_choices_never_collide() -> None:
    """The one thing `ACTIVATE`'s key deliberately drops.

    `cost_options` may in principle return several ways to pay for one effect, and the index does
    not distinguish them. No card in the set does that today, which is why dropping it is safe --
    and this is the test that turns "today" into something that fails when it stops being true,
    rather than a comment nobody re-checks.
    """
    for state, player, legal in sweep(games=3):
        seen: dict[tuple[str, int], dict] = {}
        for envelope in legal:
            action = envelope["action"]
            if action["type"] != "ACTIVATE":
                continue
            key = (action["iid"], action["effect_index"])
            if key in seen:
                assert seen[key] == action, (
                    f"two ways to pay for {key} are offered at once; ACTIVATE's key drops "
                    f"cost_choices and can no longer tell them apart:\n"
                    f"  {seen[key]}\n  {action}")
            seen[key] = action


def test_apex_ibex_is_still_the_only_card_reaching_the_non_positional_segment() -> None:
    """`CHOOSE_TARGETS_MULTI` is the one index in the space that is an ordinal rather than a
    position, and it exists for exactly one card. A second card arriving here is a signal to
    design a real encoding for multi-target answers -- not to widen the bound quietly."""
    reached: set[str] = set()
    for state, player, legal in sweep(games=3):
        for envelope in legal:
            action = envelope["action"]
            if action["type"] != "CHOOSE" or len(action.get("targets", [])) <= 1:
                continue
            frame = state["pending"]["chain"][state["pending"]["decision"]["frame"]]
            reached.add(st.card_id(state, frame["source"]))
    assert reached <= {"apex_ibex"}, (
        f"a card other than Apex Ibex now needs a multi-target answer: {sorted(reached)}")


# --- the slot space ----------------------------------------------------------------------------


def test_slot_space_round_trips_every_tile_for_both_seats() -> None:
    """A tile must encode and read back as itself from either seat. The board is
    seat-independent, and this is what would catch a mirror creeping in through the slot space --
    the bug class Phase 4 found by eye and step 6 designed out of the renderer."""
    state = game.new_game(7, ("nobb_apprentice", "bronn"), 0)
    for index in range(30):
        tile = slots.tile_of_index(index)
        assert slots.tile_index(tile) == index
    for player in (0, 1):
        for iid, inst in st.field(state):
            if inst.get("attached_to") is not None:
                continue
            slot = slots.slot_of(state, player, iid)
            assert slots.instance_at(state, player, slot) == iid


def test_the_opponents_hand_has_no_slot() -> None:
    """Not an oversight: a policy reads the view, which hides it. The absence of a region is what
    makes naming a hidden card impossible rather than merely discouraged."""
    state = game.new_game(7, ("nobb_apprentice", "bronn"), 0)
    # Seat 1 has not had a Preparation Phase yet, so seat 0's hand is the one that exists.
    hidden = st.pile(state, 0, "hand")[0]
    assert slots.slot_of(state, 0, hidden) >= 0  # their own hand is addressable to them
    with pytest.raises(slots.Unaddressable):
        slots.slot_of(state, 1, hidden)


def test_an_unaddressable_instance_raises_rather_than_returning_a_sentinel() -> None:
    state = game.new_game(7, ("nobb_apprentice", "bronn"), 0)
    with pytest.raises(slots.Unaddressable):
        slots.slot_of(state, 0, "no_such_instance")


def test_a_pool_too_big_to_order_at_once_still_fits_the_space() -> None:
    """Six or more simultaneous triggers used to abandon the game in training and count as a crash
    in evaluation. Each pick has an index of its own, and the space did not grow for it."""
    from aedyn_climb import chain

    assert chain.ORDER_AT_ONCE == SPEC["bounds"]["order_max"]
    for size in (2, 4, 5, 9):
        state = game.new_game(1)
        source = st.harvester(state, 0)
        state["pending"]["triggers"] = [
            {"kind": "EFFECT", "source": source, "effect_index": 0, "resolver": 0}] * size
        state["pending"]["decision"] = {"player": 0, "kind": "ORDER_TRIGGERS"}
        legal = game.legal_actions(state)
        assert len(ai.lookup(state, legal)) == len(legal)
    assert ai.space_size() == 10_509
