"""Zones, the Observation, and the two rules that keep the piles apart.

**There are four decay piles and they never mix** (Q24) -- two Observation Decay, one per side,
and two Decay Zones, one per player. Which pile a card lands in depends on *where it decayed
from*, and only the two Observation Decay piles ever feed the Aedyn back. That is what makes mill
a tempo attack rather than a clock, and it is what stops a starter card ever entering the shared
deck: a starter can only decay out of a hand, deck or field, and that route ends in a Decay Zone
the Aedyn never draws from.
"""

from __future__ import annotations

import pytest

import boards
import aedyn_climb as ac
from aedyn_climb import cards, market, state as st, zones
from aedyn_climb.effects import cardflow
from conftest import assert_valid

TAUNT = "chomper"


def test_decaying_off_an_observation_goes_to_that_sides_observation_decay() -> None:
    state = boards.scenario(observation=(("buffo", "root_bat", "ice_golem"), ()),
                            aedyn=["warperry"])
    card = st.pile(state, 0, "observation")[0]

    zones.decay(state, card)
    assert card in st.pile(state, 0, "observation_decay")
    assert not st.pile(state, 0, "decay")


def test_decaying_off_the_field_goes_to_the_owners_decay_zone() -> None:
    state = boards.scenario(p0=[(TAUNT, (2, 1))])
    creature = boards.find(state, TAUNT, owner=0)

    zones.decay(state, creature)
    assert creature in st.pile(state, 0, "decay")
    assert not st.pile(state, 0, "observation_decay")


def test_a_starter_card_can_never_reach_the_aedyn() -> None:
    """By construction rather than by a rule saying so. The Aedyn reshuffles from the two
    Observation Decay piles only, and a starter card cannot decay into one of those -- it is
    never in an Observation to begin with."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], observation_decay=(("warperry",), ()))
    creature = boards.find(state, TAUNT, owner=0)
    zones.decay(state, creature)

    zones.reshuffle_aedyn(state)
    assert creature not in state["aedyn"]
    assert creature in st.pile(state, 0, "decay")


def test_the_aedyn_reshuffles_from_both_observation_decay_piles() -> None:
    """Q24: the Aedyn cannot run out permanently, which is what makes deck-out impossible and
    milling an attack on options rather than on the game."""
    state = boards.scenario(observation_decay=(("buffo",), ("root_bat",)))
    mine = st.pile(state, 0, "observation_decay")[0]
    theirs = st.pile(state, 1, "observation_decay")[0]

    assert state["aedyn"] == []
    drawn = zones.draw_from_aedyn(state)
    assert drawn in (mine, theirs), "the reshuffle happened on demand"
    assert st.pile(state, 0, "observation_decay") == []
    assert st.pile(state, 1, "observation_decay") == []


def test_the_reshuffle_is_a_seeded_random_event() -> None:
    """Which is why `rng.draws` is on the state at all: a snapshot has to resume exactly, not
    only replay from turn one."""
    state = boards.scenario(observation_decay=(("buffo", "root_bat"),
                                               ("ice_golem", "warperry")))
    before = state["rng"]["draws"]

    zones.reshuffle_aedyn(state)
    assert state["rng"]["draws"] > before


def test_a_token_that_leaves_the_field_enters_no_zone_at_all() -> None:
    """Q20. Bronn's Shieldog is summoned every opponent turn for a whole game, so a token that
    reached a Decay Zone would leave the pile full of cards nobody bought or drew, and every count
    over it would have to exclude them by hand."""
    state = boards.scenario(harvesters=("bronn", "bronn"), harvester_tiles=((2, 0), (3, 4)),
                            active=0)
    settled = boards.settle(ac.apply(state, boards.action(state, type="END_TURN")))
    tokens = [iid for iid, _inst in st.field(settled)
              if cards.is_type(st.card_id(settled, iid), "token")]
    assert tokens, "Bronn's Shieldog appears in the opponent's turn"

    token = tokens[0]
    zones.decay(settled, token)
    assert token not in settled["instances"]
    assert not st.pile(settled, 0, "decay") and not st.pile(settled, 1, "decay")


# --- buying ---------------------------------------------------------------------------------


def test_your_own_row_costs_the_printed_price() -> None:
    state = boards.scenario(observation=(("buffo",), ()), root=(9, 9), aedyn=["warperry"])
    printed = cards.card("buffo")["cost"]
    assert market.price(state, 0, 0, 0) == printed


def test_the_cross_buy_surcharge_is_flat_and_never_scales() -> None:
    """Early, when 1 Root is a third of a turn, it makes your own row the safe buy and reaching
    across a real decision. Late, when it is rounding, nothing on their side of the table is safe
    any more. Rising threat is the intended shape, not a side effect."""
    state = boards.scenario(observation=((), ("buffo",)), root=(9, 9), aedyn=["warperry"])
    printed = cards.card("buffo")["cost"]
    assert market.price(state, 0, 1, 0) == printed + market.CROSS_BUY_SURCHARGE
    assert market.CROSS_BUY_SURCHARGE == 1


def test_the_surcharge_is_waived_for_a_card_of_your_own_faction() -> None:
    """Q33 variant 1, and the reason the owner asked for this one first: it is what finally makes
    a Harvester's colour decide something. Your colour is what you reach across the table for,
    and the opponent watching their own row knows which of their cards are not safe.

    Nobb is Forest and Bronn is Mountain, so one card in Bronn's row is Nobb's colour and one is
    not -- which is the whole rule in a single position.
    """
    state = boards.scenario(observation=((), ("feastweaver", "buffo")), root=(9, 9),
                            aedyn=["warperry"])
    assert cards.card("feastweaver")["faction"] == market.faction_of(state, 0)
    assert cards.card("buffo")["faction"] != market.faction_of(state, 0)

    assert market.price(state, 0, 1, 0) == cards.card("feastweaver")["cost"], "your colour"
    assert market.price(state, 0, 1, 1) == cards.card("buffo")["cost"] + 1, "and theirs"


def test_your_own_row_is_printed_whatever_colour_it_is() -> None:
    """The exemption only ever matters ACROSS the table. Your own row was never surcharged, so a
    foreign card in it is still its printed price -- otherwise variant 1 would have quietly become
    variant 2, which is a discount and a second balance variable."""
    state = boards.scenario(observation=(("buffo",), ()), root=(9, 9), aedyn=["warperry"])
    assert cards.card("buffo")["faction"] != market.faction_of(state, 0)
    assert market.price(state, 0, 0, 0) == cards.card("buffo")["cost"]


def test_variant_0_is_still_runnable(monkeypatch) -> None:
    """Q33 is a balance question, and its answer named four variants to be measured in order. The
    baseline the Phase 4 numbers were taken against has to stay reachable, or a win-rate shift
    cannot be attributed to the rule rather than to everything else that changed since."""
    state = boards.scenario(observation=((), ("feastweaver",)), root=(9, 9), aedyn=["warperry"])
    monkeypatch.setattr(market, "CROSS_BUY_EXEMPTS_OWN_FACTION", False)
    assert market.price(state, 0, 1, 0) == cards.card("feastweaver")["cost"] + 1


def test_the_buyers_faction_is_their_harvesters() -> None:
    """Read off the Harvester rather than stored on the player, so a transformed Harvester keeps
    its colour without a special case -- Nobb Root-Induced is the same Forest as Nobb."""
    state = boards.scenario(harvesters=("nobb_apprentice", "bronn"))
    assert market.faction_of(state, 0) == cards.card("nobb_apprentice")["faction"]
    assert market.faction_of(state, 1) == cards.card("bronn")["faction"]
    assert (cards.card("nobb_root_induced")["faction"]
            == cards.card("nobb_apprentice")["faction"]), "transformation keeps the colour"


def test_a_bought_card_goes_to_the_drained_zone_and_the_slot_refills() -> None:
    """*You get it on your next reshuffle, not this turn.* And the Observation refills on demand
    -- a slot fills only when a card has left it, never on a timer."""
    state = boards.scenario(observation=(("buffo",), ()), root=(9, 9), aedyn=["warperry"])
    bought = st.pile(state, 0, "observation")[0]

    after = ac.apply(state, boards.action(state, type="BUY", row=0, slot=0))
    assert st.zone_of(after, bought) == "drained"
    assert st.pile(after, 0, "observation")[0] is not None, "the slot refilled from the Aedyn"


def test_mobilize_puts_the_next_card_acquired_on_top_of_the_deck() -> None:
    """Q42: `next_acquired` is the one selector naming a card that does not exist yet, and it
    resolves at the acquisition -- deliberately *acquired* and not *bought*, since Rayguard
    Beetle's Observe is free and still counts."""
    state = boards.scenario(observation=(("buffo",), ()), root=(9, 9), aedyn=["warperry"])
    state["pending_grants"].append({"player": 0, "source": st.harvester(state, 0),
                                    "keyword": "MOBILIZE", "duration": "END_OF_TURN"})
    bought = st.pile(state, 0, "observation")[0]

    after = ac.apply(state, boards.action(state, type="BUY", row=0, slot=0))
    assert st.zone_of(after, bought) == "deck"
    assert st.pile(after, 0, "deck")[0] == bought, "on top, not shuffled in"
    assert after["pending_grants"] == [], "the grant was consumed by the acquisition"


def test_the_refresh_valve_is_once_a_turn_and_decays_out_of_your_own_row() -> None:
    """It exists so a row of three unaffordable cards cannot freeze. No `row` on the action at
    all, because it is never anybody else's row."""
    state = boards.scenario(observation=(("buffo", "root_bat", "ice_golem"), ()),
                            root=(2, 0), aedyn=["warperry", "razorback_boar"])
    discarded = st.pile(state, 0, "observation")[1]

    after = ac.apply(state, boards.action(state, type="REFRESH", slot=1))
    assert st.zone_of(after, discarded) == "observation_decay"
    assert st.root(after, 0) == 1
    assert after["players"][0]["refresh_used"] is True
    assert not boards.has_action(after, type="REFRESH")


def test_buying_is_not_a_link_and_cannot_happen_while_a_chain_is_open() -> None:
    """Q23 ruling 5. Buying is not an effect, so nothing responds to it and it cannot be done
    mid-chain."""
    state = boards.scenario(p0=[("supersonic_beetle", (2, 1))], p1=[(TAUNT, (2, 3))],
                            p1_hand=["vortex_bloom"],
                            observation=(("buffo",), ()), root=(9, 9), aedyn=["warperry"],
                            step="strike")
    assert boards.has_action(state, type="BUY")

    attacker = boards.find(state, "supersonic_beetle")
    target = boards.find(state, TAUNT, owner=1)
    after = ac.apply(state, boards.action(state, type="STRIKE", attacker=attacker,
                                          target=target))
    assert after["pending"]["chain"], "the chain is open"
    assert not boards.has_action(after, type="BUY")


# --- a token is a creature (Q58) --------------------------------------------------------------


def test_a_token_is_a_creature_for_everything_that_asks() -> None:
    """Q58. `of: creature` and `where: {type: creature}` both pick a token up, which is what
    stops Bronn's Shieldog walking through a board wipe over *enemy creatures*."""
    from aedyn_climb import selectors
    from aedyn_climb.context import Context

    state = boards.scenario(harvesters=("bronn", "bronn"), harvester_tiles=((2, 0), (3, 4)),
                            active=0)
    settled = boards.settle(ac.apply(state, boards.action(state, type="END_TURN")))
    token = [iid for iid, _inst in st.field(settled)
             if cards.is_type(st.card_id(settled, iid), "token")][0]

    # Whichever Bronn is *not* the active player is the one holding a Shieldog right now, so the
    # side is read off the token rather than assumed.
    side = st.controlled_by(settled, token)
    context = Context(state=settled, source=st.harvester(settled, side), resolver=side)
    creatures = selectors.candidates(
        {"select": "all", "of": "creature", "side": "own"}, context)
    assert token in creatures

    narrow = selectors.candidates({"select": "all", "of": "token", "side": "own"}, context)
    assert narrow == [token], "`of: token` is still the narrower word"


def test_a_token_regenerates_at_the_end_phase_like_any_creature() -> None:
    """Creatures clear all damage at end of turn, both players'. A token is a creature."""
    state = boards.scenario(harvesters=("bronn", "bronn"), harvester_tiles=((2, 0), (3, 4)),
                            active=0)
    settled = boards.settle(ac.apply(state, boards.action(state, type="END_TURN")))
    token = [iid for iid, _inst in st.field(settled)
             if cards.is_type(st.card_id(settled, iid), "token")][0]
    st.instance(settled, token)["damage"] = 1

    after = ac.apply(settled, boards.action(settled, type="END_TURN"))
    if st.on_field(after, token):
        assert boards.damage_on(after, token) == 0


# --- one card, one place ----------------------------------------------------------------------

def _placements(state) -> dict[str, list[str]]:
    """Every zone each instance is listed in. A card is in exactly one place; anything else is
    state corruption, and the interesting thing about it is that it is silent."""
    where: dict[str, list[str]] = {}
    for player in (0, 1):
        for zone in ("hand", "deck", "drained", "decay", "observation", "observation_decay"):
            for iid in st.pile(state, player, zone):
                if iid is not None:
                    where.setdefault(iid, []).append(f"p{player}.{zone}")
    for iid in state["aedyn"]:
        where.setdefault(iid, []).append("aedyn")
    for iid, inst in st.field(state):
        where.setdefault(iid, []).append("field")
    return where


def assert_one_place(state, note: str = "") -> None:
    doubled = {iid: places for iid, places in _placements(state).items() if len(places) > 1}
    assert not doubled, f"a card is in two zones at once {note}: {doubled}"


def test_scout_puts_the_chosen_card_in_the_hole_it_made(state_validator) -> None:
    """The Phase 4 bug, as a rule rather than as a repro.

    Scout decays a card out of your Observation and puts the card it revealed in the gap. The
    gap has to stay open in between: refilling it on the way past would draw the top of the
    Aedyn -- which is the card Scout just revealed -- and leave the chosen card with nowhere to
    go. It ended up listed in the Observation *and* in the Aedyn, which is invisible in the god
    state and blows up the moment anything reads a view.
    """
    from aedyn_climb import zones

    state = boards.scenario(observation=(("venomplum", "warperry", "aquagem"), ()),
                            aedyn=["fire_berries", "zenzon", "buffo"])
    row = st.pile(state, 0, "observation")
    discarded, kept = row[0], state["aedyn"][0]

    zones.decay(state, discarded, refill=False)
    assert st.pile(state, 0, "observation")[0] is None, "the hole stays open"
    assert kept == state["aedyn"][0], "and the refill did not eat the revealed card"

    cardflow._place_in_observation(state, 0, kept)
    assert st.pile(state, 0, "observation")[0] == kept
    assert kept not in state["aedyn"]
    assert_one_place(state, "after a Scout")
    assert_valid(state_validator, state)


def test_decay_out_of_an_observation_still_refills_by_default() -> None:
    """The refresh valve and the DECAY atom rely on it, so the fix must not turn it off for
    everyone -- only for the one effect that is about to fill the slot itself."""
    from aedyn_climb import zones

    state = boards.scenario(observation=(("venomplum", "warperry", "aquagem"), ()),
                            aedyn=["fire_berries", "zenzon"])
    zones.decay(state, st.pile(state, 0, "observation")[1])
    assert all(slot is not None for slot in st.pile(state, 0, "observation"))
    assert_one_place(state, "after an ordinary Observation decay")


@pytest.mark.parametrize("policy_name,seed", [("random", 5), ("greedy", 5), ("greedy", 12)])
def test_no_card_is_ever_in_two_zones_across_a_whole_game(policy_name: str, seed: int) -> None:
    """The invariant the bug broke, checked every step of a whole game rather than at the end.

    Ten thousand random games missed it because nothing dereferences an Observation card through
    a *view* -- the god state still held the instance, so the corruption was silent. This is the
    check that does not depend on somebody happening to look.
    """
    from aedyn_climb import game
    from aedyn_climb.bots import POLICIES

    bot = POLICIES[policy_name](seed)
    state = game.new_game(seed, ("nobb_apprentice", "bronn"))
    for step in range(600):
        if state["winner"] is not None:
            break
        actions = game.legal_actions(state)
        if not actions:
            break
        player = actions[0]["player"]
        state = game.apply(state, bot(game.view(state, player), actions, player), check=False)
        assert_one_place(state, f"{policy_name} seed {seed}, step {step}")
