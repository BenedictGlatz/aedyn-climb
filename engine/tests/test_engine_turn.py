"""The turn: Preparation, the three Steps, the End Phase -- and what damage does across them.

Two rulings do most of the work here. **Damage is tracked, never subtracted** (Q10), so nothing
in the engine writes a current HP; and **creatures clear all damage at end of turn while
Harvesters never do**, which is what makes the Harvester the win condition and makes damage that
does not kill within the turn simply undone.
"""

from __future__ import annotations

import boards
import aedyn_climb as ac
from aedyn_climb import effective, state as st, turn

TAUNT = "chomper"
LINE_2 = "supersonic_beetle"


def test_preparation_resets_root_drains_the_hand_and_draws_five() -> None:
    """The whole variance model in one function: players drain their hand and draw 5 fresh cards
    every turn from a 10-card bag, so there is no card-DRAW luck, only card-ORDER luck."""
    state = ac.new_game(4242)
    side = state["players"][state["active_player"]]

    assert side["root"] == 0, "Root resets to 0 and never carries over"
    assert len(side["hand"]) == turn.HAND_SIZE
    assert len(side["deck"]) == 10 - turn.HAND_SIZE


def test_the_hand_drains_rather_than_decaying() -> None:
    """A drained card comes back on the next reshuffle; that is the whole difference between
    Drain and Decay, and the reason a 10-card bag is seen roughly every two turns."""
    state = ac.new_game(4242)
    player = state["active_player"]
    held = list(state["players"][player]["hand"])

    after = ac.apply(state, boards.action(state, type="END_TURN"))
    after = ac.apply(after, boards.action(after, type="END_TURN"))

    assert all(st.zone_of(after, iid) in ("drained", "hand", "deck") for iid in held)
    assert not state["players"][player]["decay"]


def test_the_end_phase_untaps_only_the_active_players_creatures() -> None:
    """*The opponent's stay as they are* -- so a card you exhausted during your turn costs
    **them** their next turn with it, which is what makes an enemy-exhaust effect worth its
    price."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(TAUNT, (2, 2))])
    mine, theirs = boards.find(state, TAUNT, owner=0), boards.find(state, TAUNT, owner=1)
    st.instance(state, mine)["exhausted"] = True
    st.instance(state, theirs)["exhausted"] = True

    after = ac.apply(state, boards.action(state, type="END_TURN"))
    assert st.instance(after, mine)["exhausted"] is False
    assert st.instance(after, theirs)["exhausted"] is True


def test_creature_damage_clears_and_harvester_damage_does_not() -> None:
    """Q10, and the reason removal that dodges damage entirely is worth more than its numbers.

    Both Harvesters are Bronn on purpose: Nobb's transformation condition is *HP is 3 or less*,
    so damaging him is also a test of transformation, and his Root-Induced form's `Enter: Heal
    (2)` would clear the very damage this test is about. Bronn transforms on a 7+ purchase, which
    nothing here does.
    """
    state = boards.scenario(p0=[(TAUNT, (2, 1))], p1=[(TAUNT, (2, 2))],
                            harvesters=("bronn", "bronn"))
    creature = boards.find(state, TAUNT, owner=0)
    harvester = st.harvester(state, 0)
    st.instance(state, creature)["damage"] = 1
    st.instance(state, harvester)["damage"] = 2

    after = ac.apply(state, boards.action(state, type="END_TURN"))
    assert boards.damage_on(after, creature) == 0
    assert boards.damage_on(after, harvester) == 2, "the Harvester is what damage accumulates on"


def test_losing_a_temporary_hp_bonus_never_kills_a_creature(state_validator) -> None:
    """Q9. The End Phase resolves simultaneously: a buff expiring and creature damage clearing are
    one instant, not a sequence with a lethal gap in it. A card that survived the turn survives
    the turn ending."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))])
    creature = boards.find(state, LINE_2)
    st.instance(state, creature)["modifiers"] = [
        {"source": creature, "duration": "END_OF_TURN",
         "stats": {"attack": 0, "hp": 3, "movement": 0}}
    ]
    st.instance(state, creature)["damage"] = 4
    assert effective.remaining_hp(state, creature) == 1

    after = ac.apply(state, boards.action(state, type="END_TURN"))
    assert st.zone_of(after, creature) == "field", "it survived the turn, so it survives the end"
    from conftest import assert_valid

    assert_valid(state_validator, after)


def test_a_harvester_keeps_the_reduced_damage_after_losing_a_bonus() -> None:
    """The other direction, and the case the rule actually exists for. On creatures the cap
    barely matters since their damage clears anyway; a Harvester keeps its damage forever, so the
    reduction is permanent and visible."""
    state = boards.scenario(p0=[(TAUNT, (2, 1))], harvesters=("bronn", "bronn"))
    harvester = st.harvester(state, 0)
    st.instance(state, harvester)["modifiers"] = [
        {"source": harvester, "duration": "END_OF_TURN",
         "stats": {"attack": 0, "hp": 3, "movement": 0}}
    ]
    st.instance(state, harvester)["damage"] = 6
    maximum_before = effective.max_hp(state, harvester)

    after = ac.apply(state, boards.action(state, type="END_TURN"))
    reduced_max = effective.max_hp(after, harvester)
    assert reduced_max == maximum_before - 3
    assert boards.damage_on(after, harvester) == reduced_max - 1, "left on exactly 1 HP"
    assert after["winner"] is None, "a Harvester never dies to a bonus wearing off"


# --- the three Steps ------------------------------------------------------------------------


def test_a_card_may_move_once_and_then_no_more() -> None:
    """Movement is calculated all at once, not tile by tile, so a card's Movement Step is one
    MOVE. `steps_used` is per player and could never have said this."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))], step="movement")
    mover = boards.find(state, LINE_2)

    after = ac.apply(state, boards.action(state, type="MOVE", iid=mover))
    assert st.instance(after, mover)["moved_this_turn"] is True
    assert not boards.has_action(after, type="MOVE", iid=mover)


def test_the_movement_step_stays_open_for_other_cards() -> None:
    """*A player may move two cards and then a third.* A Step is spent by being ENTERED, not by
    being finished, so `steps_used` says movement is taken while `open_step` still says the
    player is in it -- and the second card may still move."""
    state = boards.scenario(p0=[(LINE_2, (2, 1)), (LINE_2, (4, 1))], step="movement")
    first, second = boards.find(state, LINE_2, index=0), boards.find(state, LINE_2, index=1)

    after = ac.apply(state, boards.action(state, type="MOVE", iid=first))
    assert boards.has_action(after, type="MOVE", iid=second)
    assert st.open_step(after, 0) == "movement"
    assert st.steps_used(after, 0)["movement"] is True


def test_nothing_on_the_board_is_legal_until_a_step_is_entered() -> None:
    """A Step is entered with `BEGIN_STEP`, and until one is, the board offers nothing at all --
    no move, no summon, no strike. The Preparation Phase is where a player makes Root and buys,
    and neither of those is a Step, so both stay legal on either side of the line."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[(TAUNT, (2, 3))])

    assert not boards.has_action(state, type="MOVE")
    assert not boards.has_action(state, type="STRIKE")
    for step in ("movement", "summon", "strike"):
        assert boards.has_action(state, type="BEGIN_STEP", step=step)

    after = ac.apply(state, boards.action(state, type="BEGIN_STEP", step="movement"))
    assert boards.has_action(after, type="MOVE")
    assert not boards.has_action(after, type="STRIKE"), "one Step at a time"


def test_entering_the_next_step_leaves_the_last_one_behind() -> None:
    """The Steps happen in any order, each once -- but not interleaved. Entering one leaves
    whichever was open, and a Step already entered is never offered again."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[(TAUNT, (2, 3))], step="movement")
    mover = boards.find(state, LINE_2)
    after = ac.apply(state, boards.action(state, type="MOVE", iid=mover))

    after = ac.apply(after, boards.action(after, type="BEGIN_STEP", step="strike"))
    assert st.open_step(after, 0) == "strike"
    assert boards.has_action(after, type="STRIKE")
    assert not boards.has_action(after, type="MOVE"), "the Movement Step is behind them"
    assert not boards.has_action(after, type="BEGIN_STEP", step="movement"), "and is spent"


def test_a_creature_gets_one_strike_a_turn() -> None:
    """That EXTRA_ATTACKS exists as a keyword is what says the base is one rather than
    unlimited."""
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[("granite_magora", (2, 3))],
                            step="strike")
    attacker = boards.find(state, LINE_2)
    target = boards.find(state, "granite_magora")

    after = boards.settle(ac.apply(state, boards.action(state, type="STRIKE",
                                                        attacker=attacker, target=target)))
    assert st.instance(after, attacker)["attacks_used"] == 1
    assert not boards.has_action(after, type="STRIKE", attacker=attacker)


def test_extra_attacks_buys_exactly_one_more() -> None:
    state = boards.scenario(p0=[(LINE_2, (2, 1))], p1=[("granite_magora", (2, 3))],
                            step="strike")
    attacker = boards.find(state, LINE_2)
    target = boards.find(state, "granite_magora")
    st.instance(state, attacker)["modifiers"] = [
        {"source": attacker, "duration": "END_OF_TURN", "extra_attacks": 1}
    ]

    after = boards.settle(ac.apply(state, boards.action(state, type="STRIKE",
                                                        attacker=attacker, target=target)))
    assert boards.has_action(after, type="STRIKE", attacker=attacker)


def _first(state: dict, kind: str) -> dict:
    return next(action for action in ac.legal_actions(state) if action["action"]["type"] == kind)


def test_entering_a_step_ends_the_preparation_phase() -> None:
    """There is no action that ends Preparation, because there is nothing in it to end -- the
    phase turns over the moment a Step is entered, and `BEGIN_STEP` is now the only action that
    can do it. Nothing in the rules reads `phase`, but the client's phase bar prints it, and a
    bar still saying PREPARATION while a creature walks would be telling the player something the
    engine does not believe."""
    state = ac.new_game(4242)
    assert state["phase"] == "PREPARATION"
    assert not boards.has_action(state, type="MOVE"), "the board is shut until a Step is entered"

    begun = ac.apply(state, _first(state, "BEGIN_STEP"))
    assert begun["phase"] == "ACTION"
    assert ac.apply(begun, _first(begun, "MOVE"))["phase"] == "ACTION"


def test_activating_an_exhaust_effect_stays_in_preparation() -> None:
    """The other half of the same rule, and the reason it is a named list rather than "anything
    that is not END_TURN": exhausting for Root and buying are legal on **both** sides of the line,
    so taking one says nothing about which side the player is on."""
    state = ac.new_game(4242)

    assert ac.apply(state, _first(state, "ACTIVATE"))["phase"] == "PREPARATION"
    assert ac.apply(state, _first(state, "EAT_FRUIT"))["phase"] == "PREPARATION"


def test_ending_the_turn_hands_over_in_preparation() -> None:
    """END_TURN is not a Step: it runs the End Phase and leaves the next player in theirs."""
    state = ac.new_game(4242)
    after = ac.apply(state, _first(state, "END_TURN"))

    assert after["active_player"] != state["active_player"]
    assert after["phase"] == "PREPARATION"
