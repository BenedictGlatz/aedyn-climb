"""The feeding probe: which Fruit feeds could not possibly have been right.

Feeding a Fruit to an enemy card is legal for every Fruit and is frequently the point of the card
-- Vortex Bloom Whirls whatever eats it. So the whole value of this probe is the line it draws
between that and setting your Provisions on the enemy Harvester, and these tests are about the
line rather than the arithmetic:

* the dominated set is **derived from card data**, so a new Fruit needs no edit to be judged;
* a Fruit that only pays Root is dominated; one whose row mentions the Consumer **anywhere**,
  however deeply, is a real decision;
* and a feed the rules FORCED -- Abyssal Tempora with no friendly water card in the game -- is not
  a blunder, which is a runtime condition and not a card shape.

Hand-made boards throughout, for the reason `test_exposure.py` gives.
"""

from __future__ import annotations

from typing import Any

import boards
from aedyn_climb import cards, legal, state as st
from aedyn_climb.analysis import feeding

#: Gain 1 Root and nothing else. The card 76 of 808 feeds in the recorded games threw away.
PLAIN = "provisions_valley"
#: Gain 4 Root and Whirl the Consumer -- so WHO eats it is the whole decision.
AIMED = "vortex_bloom"
#: Gain 3 Root, and drain every creature on the field. Says nothing about its Consumer, but
#: `eaten_by` restricts it to water cards, so the enemy may be the only legal Consumer there is.
WATERY = "abyssal_tempora"
#: A water creature, so `WATERY` has somebody to be fed to.
WATER_BODY = "coral_koi_dragon"


def _watch(state: dict[str, Any], **body: Any) -> feeding.FeedProbe:
    """Run the probe over the one legal action matching `body`, without applying it."""
    probe = feeding.FeedProbe()
    probe.watch(state, legal.legal_actions(state), boards.action(state, **body))
    return probe


# --- the derivation ---------------------------------------------------------------------------


def test_the_dominated_set_is_exactly_the_provisions() -> None:
    """**A derivation check, not a fixture.** If a fifth Fruit whose only atom is `GAIN_ROOT` is
    ever printed it joins this list with no edit to `feeding.py`, and this assertion changing is
    the correct outcome rather than a failure.

    The three deliberate exclusions are worth naming, because each is a different reason:

    * `crowngourd` -- its DRAW is conditional on the CONSUMER having triggered Conqueror this
      turn, buried inside a `count_of_events`. Who eats it changes what happens.
    * `valorheart_berries` -- pays the resolver twice over (`next_acquired` is the eater's own
      acquisition), so it IS dominated, but not by the conservative rule, which is why the wider
      `root_wasted` counter exists.
    * `abyssal_tempora` -- `eaten_by` may leave no own-controlled Consumer at all.
    """
    assert sorted(card["id"] for card in cards.card_index()
                  if feeding.is_root_only(card["id"])) == [
        "provisions_forest", "provisions_mountain", "provisions_valley", "provisions_water"]


def test_a_creature_that_exhausts_for_root_is_not_a_dominated_fruit() -> None:
    """Five creatures print an `ON_EXHAUST` row whose only atom is `GAIN_ROOT`. Without the type
    check in `eaten_row` they would answer this question with a confident yes, and a caller would
    be told that tapping a Chomper for Root is a blunder."""
    for creature in ("chomper", "feastweaver", "razorback_boar"):
        assert feeding.eaten_row(creature) is None
        assert not feeding.is_root_only(creature)


def test_a_reference_to_the_consumer_is_found_however_deep_it_is_buried() -> None:
    """The reason the scan is recursive rather than a check on `target["select"]`. Crowngourd
    names its Consumer three levels down, inside the condition on its DRAW -- a shallow check
    reads that card as pure economy and starts calling a real decision a blunder."""
    assert feeding.references_consumer(feeding.eaten_row("crowngourd"))
    for aimed in (AIMED, "warperry", "bulwark_shieldfruit", "fire_berries"):
        assert feeding.references_consumer(feeding.eaten_row(aimed))
    for economy in (PLAIN, WATERY, "valorheart_berries"):
        assert not feeding.references_consumer(feeding.eaten_row(economy))


def test_a_second_activated_row_is_not_part_of_the_feed() -> None:
    """Enigma Berries prints a second activated row (`GAIN_ROOT: 6`, paid with a decay) that
    eating never runs. `eaten_row` takes the first, matching `activation.fruit_effect_index`."""
    row = feeding.eaten_row("enigma_berries")
    assert [atom["effect"] for atom in row["atoms"]] == ["GAIN_ROOT", "MOVE"]


# --- who the Root reaches ---------------------------------------------------------------------


def test_root_goes_to_the_consumers_side() -> None:
    """Q67 in one assertion, re-derived here rather than called, so the two definitions are
    pinned together."""
    state = boards.scenario(p0_hand=[PLAIN], harvester_tiles=((2, 2), (2, 4)))
    fruit = boards.find(state, PLAIN, owner=0)

    assert feeding.root_to_actor(state, fruit, st.harvester(state, 0), 0) == 1
    assert feeding.root_to_actor(state, fruit, st.harvester(state, 1), 0) == 0


# --- the counters -----------------------------------------------------------------------------


def test_feeding_your_own_card_is_counted_and_nothing_else_is() -> None:
    state = boards.scenario(p0_hand=[PLAIN], harvester_tiles=((2, 2), (2, 4)))
    probe = _watch(state, type="EAT_FRUIT", fruit=boards.find(state, PLAIN, owner=0),
                   consumer=st.harvester(state, 0))

    assert (probe.feeds, probe.to_the_enemy, probe.strictly_dominated) == (1, 0, 0)


def test_feeding_provisions_to_the_enemy_is_dominated() -> None:
    """The 76. One Root forfeited, an own Consumer was on offer, and nothing about the Fruit
    depended on who ate it."""
    state = boards.scenario(p0_hand=[PLAIN], harvester_tiles=((2, 2), (2, 4)))
    probe = _watch(state, type="EAT_FRUIT", fruit=boards.find(state, PLAIN, owner=0),
                   consumer=st.harvester(state, 1))

    assert probe.to_the_enemy == 1
    assert probe.with_an_own_option == 1
    assert probe.strictly_dominated == 1
    assert probe.root_wasted == 1
    assert probe.root_forfeited == 1
    assert probe.first_feed["fruit"] == PLAIN


def test_feeding_a_fruit_that_acts_on_its_consumer_is_never_dominated() -> None:
    """The 86. Aiming a Whirl at the enemy is the card working as printed, and a probe that
    called it a blunder would be measuring its own opinion."""
    state = boards.scenario(p0_hand=[AIMED], harvester_tiles=((2, 2), (2, 4)))
    probe = _watch(state, type="EAT_FRUIT", fruit=boards.find(state, AIMED, owner=0),
                   consumer=st.harvester(state, 1))

    assert probe.to_the_enemy == 1
    assert probe.with_an_own_option == 1
    assert (probe.strictly_dominated, probe.root_wasted, probe.root_forfeited) == (0, 0, 0)


def test_a_feed_the_rules_forced_is_not_counted() -> None:
    """**The case the narrow card-shape rule gets wrong on its own.** Abyssal Tempora may only be
    eaten by a water card; with the only water card on the board belonging to the opponent, there
    is no own Consumer to prefer and the feed is forced. `with_an_own_option` is read off the
    offer table, which is what makes this exact rather than a card exclusion."""
    state = boards.scenario(p0_hand=[WATERY], p1=[(WATER_BODY, (2, 3))],
                            harvester_tiles=((2, 0), (2, 5)))
    fruit = boards.find(state, WATERY, owner=0)
    body = boards.find(state, WATER_BODY, owner=1)
    assert not feeding.own_consumer_offered(legal.legal_actions(state), state, fruit, 0)

    probe = _watch(state, type="EAT_FRUIT", fruit=fruit, consumer=body)
    assert probe.to_the_enemy == 1
    assert probe.with_an_own_option == 0
    assert (probe.strictly_dominated, probe.root_wasted) == (0, 0)


def test_the_summary_survives_the_round_trip_through_plain_dicts() -> None:
    """`merge` is fed dicts that have crossed a process boundary, so it must rebuild from them
    and keep the first worked example."""
    state = boards.scenario(p0_hand=[PLAIN], harvester_tiles=((2, 2), (2, 4)))
    probe = _watch(state, type="EAT_FRUIT", fruit=boards.find(state, PLAIN, owner=0),
                   consumer=st.harvester(state, 1))

    total = feeding.merge([probe.summary(), probe.summary(), None, {}])
    assert total.strictly_dominated == 2
    assert total.root_forfeited == 2
    assert total.first_feed["fruit"] == PLAIN
    assert "dominated: 2" in feeding.report(total)
    assert "no Fruit was ever eaten" in feeding.report(feeding.FeedProbe())
