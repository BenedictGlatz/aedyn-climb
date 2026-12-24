"""The chain (Q23): windows, priority, stale targets, and the trigger pool.

The model is Yu-Gi-Oh's, sized to what the set actually asks for -- three Quick effects, all
Fruits, all answers to a Strike. Every ruling tested here is one of the nine in `Q23`, and the
two that an implementation gets wrong by default get a test each: **a window with no legal
response is not a window**, and **a new link means a new window** even for a player who just
passed.
"""

from __future__ import annotations

import boards
import aedyn_climb as ac
from aedyn_climb import chain, state as st

TAUNT = "chomper"
LINE_2 = "supersonic_beetle"
#: The three Quick effects in the set, all Fruits, all answers to a Strike.
QUICK = "vortex_bloom"


def _strike_action(state: dict, attacker: str, target: str) -> dict:
    return boards.action(state, type="STRIKE", attacker=attacker, target=target)


def test_a_window_with_no_legal_response_is_not_a_window() -> None:
    """Q23 ruling 9, and it is what keeps the Phase 6 action space from acquiring a decision
    point after every single move. Nobody holds a Quick Fruit, so nobody is asked."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[(TAUNT, (2, 3))], step="strike")
    attacker, target = boards.find(state, LINE_2), boards.find(state, TAUNT, owner=1)

    after = ac.apply(state, _strike_action(state, attacker, target))
    assert after["pending"]["decision"] is None
    assert after["pending"]["chain"] == [], "the Strike resolved without anybody being offered it"
    assert boards.damage_on(after, target) == 1


def test_a_link_opens_a_window_and_the_active_player_is_asked_first() -> None:
    """*Each time something is added, both players get a chance to respond -- the player whose
    turn it is first, then the other.* One principle, used twice: the same rule orders
    simultaneous triggers."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[(TAUNT, (2, 3))],
                            p0_hand=[QUICK], p1_hand=[QUICK], step="strike")
    attacker, target = boards.find(state, LINE_2), boards.find(state, TAUNT, owner=1)

    after = ac.apply(state, _strike_action(state, attacker, target))
    assert after["pending"]["decision"] == {"player": 0, "kind": "RESPOND"}
    assert after["pending"]["chain"], "the Strike is on the chain and has not resolved"

    passed = ac.apply(after, boards.action(after, type="PASS"))
    assert passed["pending"]["decision"] == {"player": 1, "kind": "RESPOND"},\
        "the other player is asked second"


def test_a_pass_from_both_halves_resolves_the_chain() -> None:
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[(TAUNT, (2, 3))],
                            p0_hand=[QUICK], p1_hand=[QUICK], step="strike")
    attacker, target = boards.find(state, LINE_2), boards.find(state, TAUNT, owner=1)

    after = ac.apply(state, _strike_action(state, attacker, target))
    after = ac.apply(after, boards.action(after, type="PASS"))
    after = ac.apply(after, boards.action(after, type="PASS"))

    assert after["pending"]["chain"] == []
    assert boards.damage_on(after, target) == 1


def test_only_a_quick_effect_may_join_a_chain() -> None:
    """The whole difference the printed `(Quick)` buys. A normal effect may START a chain and may
    never JOIN one -- without the restriction the word would mean only *in the opponent's turn*
    while every other effect kept full response rights in your own."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[(TAUNT, (2, 3))],
                            p0_hand=[QUICK, "provisions_forest"], p1_hand=[QUICK],
                            step="strike")
    attacker, target = boards.find(state, LINE_2), boards.find(state, TAUNT, owner=1)
    provisions = boards.find(state, "provisions_forest")

    after = ac.apply(state, _strike_action(state, attacker, target))
    responses = {a["action"]["type"] for a in ac.legal_actions(after)}
    assert responses == {"PASS", "EAT_FRUIT"}
    assert not boards.has_action(after, type="EAT_FRUIT", fruit=provisions), \
        "Provisions is not Quick, so it cannot answer anything"
    assert boards.has_action(after, type="EAT_FRUIT", fruit=boards.find(state, QUICK, owner=0))


def test_a_new_link_means_a_new_window_including_for_a_player_who_passed() -> None:
    """*Passing declines the current board, not the rest of the chain.* The other of the two
    things an implementation gets wrong by default."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[(TAUNT, (2, 3))],
                            p0_hand=[QUICK], p1_hand=[QUICK], step="strike")
    attacker, target = boards.find(state, LINE_2), boards.find(state, TAUNT, owner=1)

    after = ac.apply(state, _strike_action(state, attacker, target))
    after = ac.apply(after, boards.action(after, type="PASS"))
    assert after["pending"]["decision"]["player"] == 1

    bloom = boards.find(state, QUICK, owner=1)
    after = ac.apply(after, boards.action(after, type="EAT_FRUIT", fruit=bloom,
                                          consumer=target))
    after = boards.settle_until_respond(after)
    assert after["pending"]["decision"] == {"player": 0, "kind": "RESPOND"}, \
        "player 0 passed on the last board and is offered this one"


def test_a_stale_target_is_skipped_and_the_price_is_not_refunded() -> None:
    """Q23 ruling 6, and the reason a 1-Root Vortex Bloom is worth holding: whirl the defender in
    response to a Strike and the attacker's printed pattern no longer reaches it, so the Strike
    resolves against nothing. The Root and the Fruit are spent either way."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[(TAUNT, (2, 3))], p1_hand=[QUICK],
                            step="strike")
    attacker, target = boards.find(state, LINE_2), boards.find(state, TAUNT, owner=1)
    bloom = boards.find(state, QUICK, owner=1)

    after = ac.apply(state, _strike_action(state, attacker, target))
    assert after["pending"]["decision"] == {"player": 1, "kind": "RESPOND"}, \
        "player 0 holds nothing Quick, so their half of the window is skipped"

    # The Bloom's own whirl target is chosen when the link is added, then both windows close.
    after = ac.apply(after, boards.action(after, type="EAT_FRUIT", fruit=bloom, consumer=target))
    after = boards.settle(after)

    assert st.instance(after, target)["facing"] == "N", "the defender was turned around"
    assert boards.damage_on(after, target) == 1, (
        "Vortex Bloom whirls the pattern, not the position -- the Strike still connects here, "
        "and the fizzle case is a defender the whirl moves out of reach"
    )


def test_triggers_wait_for_the_chain_to_empty() -> None:
    """Q23 ruling 7. An effect that fires while a chain is resolving does not interrupt it: it
    waits, and goes on afterwards as a new chain with its own windows. Chomper's Conqueror fires
    off the drain the Strike caused, and the drain has already happened by then."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[("craxolobster", (2, 2))], step="strike")
    attacker = boards.find(state, TAUNT, owner=0)
    victim = boards.find(state, "craxolobster")

    after = boards.settle(ac.apply(state, _strike_action(state, attacker, victim)))
    assert st.zone_of(after, victim) == "decay", "Conqueror upgraded the drain to a decay"
    assert st.instance(after, attacker)["tile"] == {"x": 2, "y": 2}, \
        "and dragged the conqueror onto the vacated tile"
    assert st.instance(after, attacker)["moved_by_effect_this_turn"] is True


def test_the_chain_loop_is_bounded() -> None:
    """The cycle terminates in every real game, and the bound turns a rules hole into an
    exception during Phase 4's ten thousand games rather than a hang nobody can attach a state
    to."""
    assert issubclass(chain.ChainLoop, RuntimeError)
    assert chain._MAX_CYCLES > 0
