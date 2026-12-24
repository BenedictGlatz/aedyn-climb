"""The Quick-response tracker: what it may read, what it counts, and what it refuses to fear.

The tracker exists so an agent can reach from a redacted view the judgement `analysis/lethal.py`
reaches from the god state. Two failure modes matter and they are not symmetric:

* **reading something it may not see** makes an agent that cheats, and a balance table that
  measures the cheat. There is a test for the refusal, and it is the one that must never be
  relaxed.
* **fearing a card nobody owns** makes an agent that flinches at nothing, which this project has
  already measured the cost of -- Harvester numbers moved fifteen points when the opponent merely
  learnt to retreat. Hence the tests for the Observation row and the empty hand.

Built from hand-made boards for the reason `test_lethal.py` gives: a recording is a build product,
and a test that needs one stops running the day nobody regenerates it.
"""

from __future__ import annotations

from typing import Any

import pytest

import boards
from aedyn_climb import game, market, state as st, zones
from aedyn_climb.analysis import quick_threat as qt

State = dict[str, Any]

#: A Quick Fruit, and the one that actually answers a strike -- `ABSORB` on its Consumer. If this
#: card ever loses `quick: true` these tests should fail rather than quietly pass on a card that
#: can no longer respond.
QUICK = "bulwark_shieldfruit"

#: Not Quick, so the tracker must never count it however many the opponent buys.
SLOW = "razorback_boar"


def test_the_fixture_cards_are_what_the_tests_assume() -> None:
    assert qt.is_quick(QUICK)
    assert not qt.is_quick(SLOW)


def put(state: State, card_id: str, owner: int, zone: str) -> str:
    """Mint one card straight into a pile. `boards.scenario` places the field and the hands; the
    Drained pile and the deck have no parameter, and inventing one for two tests is worse than
    this."""
    iid = f"x{len(state['instances']):02d}_{card_id}"
    state["instances"][iid] = {"card_id": card_id, "owner": owner,
                               "controller": owner, "zone": zone}
    st.pile(state, owner, zone).append(iid)
    return iid


def bought(state: State, player: int, card_id: str) -> None:
    """The public record of a purchase, which is what `view.py` leaves unredacted."""
    st.log_event(state, "buy_card", player, by=None, card_id=card_id)


def observe(state: State, seat: int = 0,
            tracker: qt.QuickTracker | None = None) -> tuple[qt.Threat, qt.QuickTracker]:
    tracker = tracker or qt.QuickTracker(seat)
    return tracker.observe(game.view(state, seat)), tracker


# --- what it may read ---------------------------------------------------------------------


def test_refuses_the_god_state() -> None:
    """**The load-bearing test.** A tracker handed the full state would read the opponent's hand
    and be right every time, and nothing else here would fail."""
    state = boards.scenario()
    with pytest.raises(ValueError, match="cheating"):
        qt.QuickTracker(0).observe(state)


def test_refuses_the_other_seats_view() -> None:
    state = boards.scenario()
    with pytest.raises(ValueError):
        qt.QuickTracker(0).observe(game.view(state, 1))


def test_the_card_in_their_hand_is_never_read_directly() -> None:
    """A Quick card dealt into the opponent's hand with no purchase and no sighting is invisible.

    This is the tracker under-reading on purpose. It knows what it watched happen; it does not
    know what it was never shown, and that is the difference between counting cards and looking
    at them.
    """
    state = boards.scenario(p1_hand=[QUICK])
    threat, _ = observe(state)
    assert threat.owned == 0
    assert not threat.live


# --- what counts as owned -----------------------------------------------------------------


def test_a_purchase_is_public_even_when_the_card_never_is() -> None:
    """`market.buy` can put a card on top of a deck, where the Drained pile would never show it.
    The `buy_card` event is what makes that case work."""
    state = boards.scenario(p1_hand=[SLOW])
    bought(state, 1, QUICK)
    threat, _ = observe(state)
    assert threat.owned == 1
    assert threat.unaccounted == 1
    assert threat.cards == (QUICK,)


def test_a_slow_card_is_never_feared() -> None:
    state = boards.scenario(p1_hand=[SLOW])
    bought(state, 1, SLOW)
    threat, _ = observe(state)
    assert threat.owned == 0
    assert not threat.live


def test_a_card_seen_in_a_public_zone_counts_without_a_purchase() -> None:
    """The Starter Bag path. No starter carries a Quick effect today, so this is the test that
    fails the day one does and the tracker is still only reading the buy log."""
    state = boards.scenario(p1_hand=[SLOW])
    put(state, QUICK, 1, "drained")
    threat, tracker = observe(state)
    assert threat.owned == 1
    # Visible right now, so nothing is unaccounted for.
    assert threat.visible == 1
    assert not threat.live

    # Shuffled away: the tracker remembers what it saw, and now fears it.
    for iid in list(st.pile(state, 1, "drained")):
        zones.to_zone(state, iid, "deck", owner=1)
    threat, _ = observe(state, tracker=tracker)
    assert threat.owned == 1
    assert threat.unaccounted == 1


def test_the_two_sources_are_not_added_together() -> None:
    """One card bought and then seen is one card. Summing the sources would double it and have
    the agent playing around an answer the opponent does not have."""
    state = boards.scenario(p1_hand=[SLOW])
    bought(state, 1, QUICK)
    put(state, QUICK, 1, "drained")
    threat, _ = observe(state)
    assert threat.owned == 1
    assert threat.unaccounted == 0


def test_copies_are_counted_one_at_a_time() -> None:
    """Two bought, one face up in the Drained pile: exactly one is unaccounted for. A total rather
    than a per-card count would lose this, which is the case the whole thing exists for."""
    state = boards.scenario(p1_hand=[SLOW])
    bought(state, 1, QUICK)
    bought(state, 1, QUICK)
    put(state, QUICK, 1, "drained")
    threat, _ = observe(state)
    assert threat.owned == 2
    assert threat.visible == 1
    assert threat.cards == (QUICK,)


def test_an_unbought_market_card_is_not_theirs() -> None:
    """A card in the opponent's Observation row already carries their seat in `owner`, and nobody
    has paid for it. Counting it would have the agent fearing the market."""
    state = boards.scenario(p1_hand=[SLOW], observation=((), (QUICK, QUICK, QUICK)))
    threat, _ = observe(state)
    assert threat.owned == 0
    assert not threat.live


def test_my_own_quick_cards_are_not_a_threat_to_me() -> None:
    state = boards.scenario(p0_hand=[QUICK], p1_hand=[SLOW])
    bought(state, 0, QUICK)
    put(state, QUICK, 0, "drained")
    threat, _ = observe(state)
    assert threat.owned == 0


# --- when it is live ----------------------------------------------------------------------


def test_an_empty_hand_answers_nothing() -> None:
    """Step 2 of the check, and on the measured evidence it does most of the work: a bot that
    spends its hand every turn cannot respond whatever it owns."""
    state = boards.scenario()
    bought(state, 1, QUICK)
    threat, _ = observe(state)
    assert threat.hand == 0
    assert threat.unaccounted == 1
    assert not threat.live
    assert threat.chance == 0.0


def test_the_chance_is_the_share_of_the_hidden_pool() -> None:
    """One unaccounted card among a hand of 2 and a deck of 8 is in hand 2 times in 10."""
    state = boards.scenario(p1_hand=[SLOW, SLOW])
    bought(state, 1, QUICK)
    for _ in range(8):
        put(state, SLOW, 1, "deck")
    threat, _ = observe(state)
    assert threat.hand == 2 and threat.deck == 8
    assert threat.chance == pytest.approx(0.2)
    assert threat.expected == pytest.approx(0.2)
    assert threat.live


def test_a_hand_that_is_the_whole_pool_is_a_certainty() -> None:
    state = boards.scenario(p1_hand=[SLOW, SLOW])
    bought(state, 1, QUICK)
    threat, _ = observe(state)
    assert threat.deck == 0
    assert threat.chance == pytest.approx(1.0)


@pytest.mark.parametrize("unaccounted,hand,hidden,expected", [
    (0, 5, 15, 0.0),
    (1, 0, 15, 0.0),
    (1, 5, 15, 1 / 3),
    (1, 5, 5, 1.0),
    (2, 5, 10, 7 / 9),
    (3, 5, 4, 1.0),
])
def test_chance_in_hand(unaccounted: int, hand: int, hidden: int, expected: float) -> None:
    assert qt.chance_in_hand(unaccounted, hand, hidden) == pytest.approx(expected)


# --- against the engine rather than a fixture ----------------------------------------------


def test_a_real_purchase_is_seen_by_the_other_seat() -> None:
    """End to end through `market.buy`, so the tracker cannot pass on an event shape the engine
    does not actually write."""
    state = boards.scenario(observation=((), (QUICK, SLOW, SLOW)), active=1)
    assert market.can_buy(state, 1, 1, 0), "the fixture must offer the card to buy"
    market.buy(state, 1, 1, 0)
    threat, _ = observe(state, seat=0)
    assert threat.owned == 1
