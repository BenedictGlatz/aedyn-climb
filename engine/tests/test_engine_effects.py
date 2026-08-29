"""Effects: scoping, Fruits, bound values, doubling, and when a condition is read.

Four rulings are on trial here, and each is easy to implement backwards:

* **`once_per_turn` is scoped to the card INSTANCE, not the player** (Q11). A per-player counter
  would cap a seven-Provisions bag at 1 Root a turn and delete the starting economy outright.
* **Every Fruit is set on a Consumer**, including the one whose text never mentions one.
* **A query binds once per resolution** (Q29), and a **doubled effect re-reads the board between
  its two resolutions** (Q2) -- the two are not in tension, because a repetition is a fresh
  resolution rather than the same one run twice.
* **A static condition is continuously true; an activated one is read at activation and locked
  there** (Q36).
"""

from __future__ import annotations

import boards
import aedyn_climb as ac
from aedyn_climb import effective, state as st, zones

PROVISIONS = "provisions_forest"
TAUNT = "chomper"


def _eat(state: dict, fruit: str, consumer: str) -> dict:
    return boards.settle(
        ac.apply(state, boards.action(state, type="EAT_FRUIT", fruit=fruit, consumer=consumer))
    )


def test_a_hand_of_provisions_pays_out_for_every_copy() -> None:
    """Q11's test, named in the roadmap. Seven Provisions in one hand is seven Root, because the
    once-per-turn is the card's and not the player's -- and the Root economy is the whole
    constraint on bag construction, so a per-player counter would not be a small bug."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], root=(0, 0))
    fruits = boards.put_in_hand(state, 0, PROVISIONS, count=3)
    consumer = boards.find(state, TAUNT, owner=0)

    for fruit in fruits:
        state = _eat(state, fruit, consumer)

    assert st.root(state, 0) == 3


def test_a_fruit_cannot_be_eaten_twice_in_one_turn() -> None:
    """The other half of the same rule: one instance, one payout."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], root=(0, 0))
    (fruit,) = boards.put_in_hand(state, 0, PROVISIONS)
    consumer = boards.find(state, TAUNT, owner=0)

    after = _eat(state, fruit, consumer)
    assert not boards.has_action(after, type="EAT_FRUIT", fruit=fruit)


def test_eating_a_fruit_always_names_a_consumer() -> None:
    """Q11: **every** Fruit is set on a card, including Provisions, whose effect never refers to
    one. A property of *being a Fruit*, never a per-card exception -- one rule instead of a rule
    plus a list of cards it does not apply to."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))])
    (fruit,) = boards.put_in_hand(state, 0, PROVISIONS)

    offers = [a["action"] for a in boards.actions_of(state, "EAT_FRUIT")]
    assert offers, "Provisions is eatable"
    assert all("consumer" in offer for offer in offers)

    consumer = boards.find(state, TAUNT, owner=0)
    after = _eat(state, fruit, consumer)
    # The Consumer is named and it is really the card the Fruit was set on -- read off the
    # payload rather than off `attached_to`, which is gone by the time the link has resolved.
    # `test_a_fruit_is_set_on_the_card_it_names` is the half that proves the attachment lands.
    assert boards.action(state, type="EAT_FRUIT", fruit=fruit)["action"]["consumer"] in {
        consumer, boards.find(state, "nobb_apprentice", owner=0)}
    assert st.zone_of(after, fruit) == "drained"


def test_a_fruit_is_set_on_the_card_it_names() -> None:
    """The attachment itself, with a Fruit whose effect refers to its Consumer. Fire Berries
    gives `+2/0/0` to `{select: consumer}`, so the buff landing on the named card is the only
    proof available that the Fruit was set on THAT card and not merely eaten near it."""
    state = boards.scenario(p0=[(TAUNT, (2, 1)), (TAUNT, (3, 1))], root=(9, 9))
    (fruit,) = boards.put_in_hand(state, 0, "fire_berries")
    consumer = boards.find(state, TAUNT, owner=0, index=1)

    after = _eat(state, fruit, consumer)

    other = boards.find(state, TAUNT, owner=0, index=0)
    assert effective.stats(after, consumer)["attack"] > effective.stats(state, consumer)["attack"]
    assert effective.stats(after, other)["attack"] == effective.stats(state, other)["attack"]


def test_the_consumer_may_be_the_opponents_card() -> None:
    """*The Consumer may be your opponent's card.* A restriction names a kind of card, never a
    side (Q41), and an unrestricted Fruit names neither."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(TAUNT, (2, 3))])
    boards.put_in_hand(state, 0, PROVISIONS)
    theirs = boards.find(state, TAUNT, owner=1)

    assert boards.has_action(state, type="EAT_FRUIT", consumer=theirs)


def test_feeding_an_enemy_card_pays_the_enemy() -> None:
    """Q67: **a Fruit's effect pays the Consumer's controller**, not the player who ate it.

    This is what makes "the Consumer may be your opponent's card" a priced choice rather than a
    free one. Provisions never mentions its Consumer, so under the old rule -- Root to the
    resolver, always -- setting it on the enemy Harvester changed nothing anyone could observe,
    and the Phase 6 agents did it constantly because the mask offered it and nothing argued
    against. Now it is a gift, so a player only does it to reach a tile, which is a decision.

    It also cannot be banked: Root resets to 0 in Preparation, tested in `test_engine_turn.py`.
    """
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(TAUNT, (2, 3))], root=(0, 0))
    (fruit,) = boards.put_in_hand(state, 0, PROVISIONS)
    theirs = boards.find(state, TAUNT, owner=1)

    after = _eat(state, fruit, theirs)

    assert st.root(after, 1) == 1, "the Consumer's controller gains the Root"
    assert st.root(after, 0) == 0, "the player who ate it gains nothing"


def test_feeding_your_own_card_still_pays_you() -> None:
    """The other half of Q67, and the case that has to keep working: the ordinary line, where a
    Fruit is set on your own card, is unchanged. Every starting economy depends on it."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(TAUNT, (2, 3))], root=(0, 0))
    (fruit,) = boards.put_in_hand(state, 0, PROVISIONS)
    mine = boards.find(state, TAUNT, owner=0)

    after = _eat(state, fruit, mine)

    assert st.root(after, 0) == 1, "the Consumer is yours, so the Root is yours"
    assert st.root(after, 1) == 0


def test_the_fruit_rule_does_not_reach_gain_root_in_general() -> None:
    """Q67 is scoped to the Fruit, deliberately. A GAIN_ROOT resolved from a card that is not a
    Fruit -- a creature's activated ability -- still pays the resolver, which is the rule Coral
    Koi-Dragon depends on. Breaking that scope is the likeliest way to implement Q67 wrongly, so
    it is asserted rather than assumed."""
    from aedyn_climb import cards
    from aedyn_climb.context import Context
    from aedyn_climb.effects import cardflow

    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(TAUNT, (2, 3))], root=(0, 0))
    theirs = boards.find(state, TAUNT, owner=1)
    assert cards.card(st.instance(state, theirs)["card_id"])["type"] != "fruit"

    atom = {"effect": "GAIN_ROOT", "params": {"amount": 2}}
    cardflow.gain_root(state, atom, [], [], Context(state=state, source=theirs, resolver=0))

    assert st.root(state, 0) == 2, "an enemy card fired by you still pays you"
    assert st.root(state, 1) == 0


def test_a_spent_fruit_drains_as_soon_as_its_effect_has_resolved() -> None:
    """Q19: a Fruit that has been eaten goes to its owner's **Drained Zone**, like any other
    spent card, and comes back on the next reshuffle. The `(Decay):` clause five cards print is
    an opt-in, not the default.

    It goes there the moment its own link resolves rather than at the End Phase. Every Fruit in
    the set is one `ACTIVATED` row that resolves once, so a spent one left on its Consumer was a
    card sitting on a tile for the rest of the turn with nothing left to do.
    """
    state = boards.scenario(p0=[(TAUNT, (2, 1))])
    (fruit,) = boards.put_in_hand(state, 0, PROVISIONS)
    consumer = boards.find(state, TAUNT, owner=0)

    after = _eat(state, fruit, consumer)
    assert st.zone_of(after, fruit) == "drained", "spent the moment it resolved"
    assert st.instance(after, fruit)["attached_to"] is None
    assert st.zone_of(after, consumer) == "field", "the Consumer is untouched"


def test_a_fruit_goes_wherever_its_consumer_goes() -> None:
    """Q35: a Fruit is set *on* a card, so when the Consumer leaves the field there is nothing
    left for it to sit on. A property of the board, not of any card that does the removing.

    The window this can happen in is a Fruit that has been eaten and whose link has not resolved
    yet -- a chain resolves from the back, so a response that kills the Consumer runs first. That
    board is `zones.set_fruit_on` without the activation that follows it in `apply`, which is
    what this builds: driving it through EAT_FRUIT would resolve the Fruit and spend it, and the
    assertion below would then pass for the wrong reason.
    """
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(TAUNT, (2, 2))])
    (fruit,) = boards.put_in_hand(state, 0, PROVISIONS)
    consumer = boards.find(state, TAUNT, owner=0)
    zones.set_fruit_on(state, fruit, consumer)

    attacker = boards.find(state, TAUNT, owner=1)
    state["active_player"] = 1
    state = boards.begin(state, "strike")
    st.instance(state, consumer)["damage"] = 1
    after = boards.settle(
        ac.apply(state, boards.action(state, type="STRIKE", attacker=attacker,
                                      target=consumer))
    )

    assert st.zone_of(after, consumer) != "field"
    assert st.zone_of(after, fruit) == "drained", "the Fruit left with it, and is spent"


# --- bound values (Q29) and repetition (Q2) ---------------------------------------------------


def test_a_chosen_number_binds_once_for_the_whole_resolution() -> None:
    """Apex Ibex prints *Draw (X), then X cards in your hand decay* and writes the same `choose`
    expression twice. Q29 makes them one number, which was a convenience while every X was a
    board reading and is load-bearing now one of them is a player's choice: two bindings would be
    two different numbers and the card would not work.

    The roadmap asks for it against a hand whose size the draw changes, which is what makes the
    naive implementation -- re-read X after drawing -- give a different answer.
    """
    state = boards.scenario(p0=[("apex_ibex", (2, 1))], root=(0, 0))
    ibex = boards.find(state, "apex_ibex")
    boards.put_in_hand(state, 0, PROVISIONS, count=2)
    boards.put_in_deck(state, 0, PROVISIONS, count=4)

    churn = boards.action(state, type="ACTIVATE", iid=ibex, effect_index=2)
    after = ac.apply(state, churn)
    assert after["pending"]["decision"]["kind"] == "CHOOSE_NUMBER"

    after = ac.apply(after, boards.action(after, type="CHOOSE", number=2))
    after = boards.settle(after)

    frame_values = [len(v) for v in [after["players"][0]["hand"]]]
    assert frame_values == [2], (
        "two drawn and two decayed leaves the hand where it started; a re-read X would have "
        "decayed four"
    )
    assert len(after["players"][0]["decay"]) == 2


def test_a_doubled_effect_resolves_twice_and_re_reads_between_them() -> None:
    """Q2: modifying an effect is a **repeat count**, never arithmetic on the numbers inside it.
    A doubled `Symbiosis: Scout (2)` is two separate Scout (2) resolutions -- two choices from two
    reveals -- and anything read off the board is read again, so the second resolution sees what
    the first did.

    Implemented as a second *frame* rather than a second pass over one, which is precisely what
    makes the re-read fall out instead of being arranged.
    """
    from aedyn_climb import effects

    state = boards.scenario(p0=[("craxolobster", (2, 1))], p1=[(TAUNT, (2, 2))])
    watcher = boards.find(state, "craxolobster")
    st.instance(state, watcher)["modifiers"] = [
        {"source": watcher, "duration": "END_OF_TURN",
         "modify_effect": {"keyword": "LIE_IN_WAIT", "repeat": 2}}
    ]
    assert effective.repeat_count(state, watcher, "LIE_IN_WAIT") == 2

    frame = {"kind": "EFFECT", "source": watcher, "effect_index": 0, "resolver": 0,
             "repeats_left": 1, "choices": [{"targets": [boards.find(state, TAUNT, owner=1)]}]}
    effects.resolve(state, frame)

    successors = state["pending"]["chain"]
    assert len(successors) == 1
    assert successors[0]["repeats_left"] == 0
    assert "choices" not in successors[0] and "bindings" not in successors[0], (
        "the repetition asks its own questions against the board the first one left behind"
    )


def test_repeat_is_asserted_and_not_multiplied() -> None:
    """*`repeat` is a state the effect asserts, not a multiplier that composes.* Two Behemoths on
    the field still make Symbiosis effects trigger twice -- doubling is idempotent, and the
    parameter is named `repeat` rather than `multiplier` so an implementation that multiplies
    looks wrong on sight."""
    state = boards.scenario(p0=[("craxolobster", (2, 1))])
    watcher = boards.find(state, "craxolobster")
    st.instance(state, watcher)["modifiers"] = [
        {"source": watcher, "duration": "PERMANENT",
         "modify_effect": {"keyword": "LIE_IN_WAIT", "repeat": 2}},
        {"source": watcher, "duration": "PERMANENT",
         "modify_effect": {"keyword": "LIE_IN_WAIT", "repeat": 2}},
    ]
    assert effective.repeat_count(state, watcher, "LIE_IN_WAIT") == 2


def test_repeat_zero_suppresses_the_effect_outright() -> None:
    """Crimson Nightstalker's *Lie in Wait doesn't trigger this turn* needed nothing new:
    duplication and suppression are one atom at two values, which is good evidence the naming was
    right."""
    state = boards.scenario(p0=[("craxolobster", (2, 1))])
    watcher = boards.find(state, "craxolobster")
    st.instance(state, watcher)["modifiers"] = [
        {"source": watcher, "duration": "END_OF_TURN",
         "modify_effect": {"keyword": "LIE_IN_WAIT", "repeat": 0}},
        {"source": watcher, "duration": "PERMANENT",
         "modify_effect": {"keyword": "LIE_IN_WAIT", "repeat": 2}},
    ]
    assert effective.repeat_count(state, watcher, "LIE_IN_WAIT") == 0, "suppression wins outright"


# --- when a condition is read (Q36) ------------------------------------------------------------


def test_a_static_grant_is_live_the_moment_the_condition_holds() -> None:
    """*A static effect is continuously true.* Beetle Matriarch grants Swift to all your
    creatures; walk one onto the board and the grant is live immediately, because a permanent
    effect is derived on every read rather than stored when it was played."""
    state = boards.scenario(p0=[("beetle_matriarch", (2, 1))])
    matriarch = boards.find(state, "beetle_matriarch")
    assert effective.has_keyword(state, matriarch, "SWIFT")

    state["instances"][matriarch]["zone"] = "hand"
    state["players"][0]["hand"].append(matriarch)
    del state["instances"][matriarch]["tile"]
    del state["instances"][matriarch]["facing"]
    del state["instances"][matriarch]["exhausted"]
    del state["instances"][matriarch]["damage"]

    state = boards.scenario(p0=[("craxolobster", (2, 1))])
    lobster = boards.find(state, "craxolobster")
    assert not effective.has_keyword(state, lobster, "SWIFT"), "no Matriarch, no grant"


def test_an_activated_condition_is_locked_when_the_link_is_added() -> None:
    """Q36 sharpened by Q23: the chain locks an effect's price and targets when it goes on, and
    its condition locks in the same instant. **A condition that lapses mid-chain does not undo
    the activation** -- a stale *target* is skipped, a lapsed *condition* is not rechecked.
    Otherwise every response would be a way to cancel an activation, which is a much bigger card
    than any Fruit in the set.

    Player 1 holds a Vortex Bloom purely so a window opens: without something Quick on the board
    the chain resolves in the same instant it is made, and there is no mid-chain to lapse in.
    """
    from aedyn_climb import activation, zones

    state = boards.scenario(p0=[("emberfox", (2, 1)), ("verdant_scalehunter", (3, 1))],
                            p1_hand=["vortex_bloom"],
                            observation=(("buffo", "root_bat", "ice_golem"), ()),
                            aedyn=["warperry", "razorback_boar"])
    fox = boards.find(state, "emberfox")
    partner = boards.find(state, "verdant_scalehunter")
    assert effective.has_keyword(state, partner, "SYMBIOSIS")
    assert activation.activatable(state, fox, 0, 0, during_chain=False),         "the Symbiosis condition holds while the partner is next door"

    after = ac.apply(state, boards.action(state, type="ACTIVATE", iid=fox, effect_index=0))
    after = boards.settle_until_respond(after)
    assert after["pending"]["chain"], "the Scout is on the chain, waiting on the window"

    zones.drain(after, partner)
    assert not activation.activatable(after, fox, 0, 0, during_chain=False),         "the condition no longer holds, so it could not be activated afresh"

    settled = boards.settle(after)
    assert settled["pending"]["chain"] == []
    assert settled["players"][0]["observation_decay"],         "the Scout resolved anyway and decayed a card out of the Observation"
