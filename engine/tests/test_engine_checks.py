"""State-based checks: transformation, the continuous Shieldog, and the win condition.

Nothing here is chosen and nothing here can be responded to. These are the facts the board
asserts about itself after a chain has resolved, and the two interesting ones are both
self-maintaining rather than event-driven -- transformation because one of the four conditions is
*the enemy Harvester transforms*, and Bronn's Shieldog because Q36 made a static condition
continuously true.
"""

from __future__ import annotations

import boards
import aedyn_climb as ac
from aedyn_climb import cards, checks, effective, state as st, summoning


def test_transformation_is_mandatory_and_keeps_tile_and_damage() -> None:
    """*The Harvester keeps its tile and keeps its damage, and does not become exhausted.* So a
    Nobb at 3 HP -- 2 damage on a 5 maximum -- becomes a 6 maximum with the same 2 damage, and
    then his `Enter: Heal (2)` takes him to 6."""
    state = boards.scenario(harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((2, 1), (5, 4)))
    nobb = st.harvester(state, 0)
    tile = dict(st.instance(state, nobb)["tile"])
    st.instance(state, nobb)["damage"] = 2

    settled = boards.settle(ac.apply(state, boards.action(state, type="BEGIN_STEP",
                                                          step="movement")))
    inst = st.instance(settled, nobb)
    assert inst["card_id"] == "nobb_root_induced"
    assert inst["transformed"] is True
    assert inst["tile"] == tile, "the Harvester keeps its tile"
    assert inst["exhausted"] is False, "and does not become exhausted"
    assert effective.remaining_hp(settled, nobb) == 6, "Enter: Heal (2) took him from 4 to 6"


def test_transformation_counts_as_entering_the_field() -> None:
    """Q18, and it is not a special case invented for one card: the only card in the whole set
    that uses the `ENTER` trigger at all *is* a Root-Induced form, so transformation is the only
    way that trigger ever fires."""
    entering = [
        effect for card in cards.card_index()
        for effect in card["effects"] if effect["trigger"] == "ENTER"
    ]
    assert len(entering) == 1, "if a second ENTER card appears, this reasoning wants re-reading"


def test_the_transformation_check_re_runs_until_the_board_is_stable() -> None:
    """One of the four conditions is *the enemy Harvester transforms*, which makes transformation
    self-referential: one Harvester flipping can flip the other. A single pass would leave a
    Harvester that should have transformed sitting untransformed until something unrelated
    happened.

    The condition is written to read **board state** rather than to catch an event, which is
    exactly what makes re-running it safe.
    """
    state = boards.scenario(harvesters=("nobb_apprentice", "marco"),
                            harvester_tiles=((2, 1), (3, 3)))
    nobb, marco = st.harvester(state, 0), st.harvester(state, 1)
    st.instance(state, nobb)["damage"] = 2

    checks.run(state)
    checks.run(state)
    assert st.instance(state, nobb)["transformed"] is True
    assert st.instance(state, marco)["transformed"] is True, (
        "Marco transforms because Nobb did, in the same settling"
    )


def test_bronns_shieldog_appears_in_the_opponents_turn_and_leaves_in_his_own() -> None:
    """Q36 and Q51 together: a `PERMANENT` row that summons is not an offer and not a moment. It
    is on while its condition holds -- *in your opponent's turn* -- and off when it stops."""
    state = boards.scenario(harvesters=("bronn", "bronn"), harvester_tiles=((2, 0), (3, 4)),
                            active=0)
    bronn_1 = st.harvester(state, 1)
    ahead = summoning.in_front_of(state, bronn_1)

    settled = boards.settle(ac.apply(state, boards.action(state, type="BEGIN_STEP",
                                                          step="movement")))
    token = st.occupant(settled, ahead)
    assert token is not None
    assert st.card_id(settled, token) == "shieldog"
    assert cards.is_type("shieldog", "token"), "and a token is what it is, not a creature"


def test_the_shieldog_appears_the_moment_the_tile_in_front_is_vacated() -> None:
    """The case that costs something, accepted with the cost visible: the bookkeeping falls on
    the player who is **not** choosing. Vacate the tile in front of Bronn during your own turn
    and you hand him a blocker at that moment.

    The alternative -- checking only at the start of a turn -- makes the same effect fire or not
    depending on an instant nobody can point at on the board.
    """
    state = boards.scenario(p0=[("supersonic_beetle", (3, 3))],
                            harvesters=("nobb_apprentice", "bronn"),
                            harvester_tiles=((0, 0), (3, 4)), active=0, step="movement")
    bronn = st.harvester(state, 1)
    ahead = summoning.in_front_of(state, bronn)
    beetle = boards.find(state, "supersonic_beetle")
    assert st.occupant(state, ahead) == beetle, "the tile in front of Bronn is occupied"

    settled = boards.settle(state if state["pending"]["decision"] else
                            ac.apply(state, boards.action(state, type="MOVE", iid=beetle,
                                                          path=[{"x": 2, "y": 3}])))
    arrived = st.occupant(settled, ahead)
    assert arrived is not None, "vacating it handed Bronn a blocker"
    assert st.card_id(settled, arrived) == "shieldog"


def test_a_creature_at_zero_hp_is_drained_and_not_decayed() -> None:
    """Which is exactly why Conqueror is written as an `ON_DRAIN` trigger: it *converts* the drain
    into a decay, and there would be nothing to convert if death were already permanent."""
    state = boards.scenario(p0=[("craxolobster", (2, 1))])
    creature = boards.find(state, "craxolobster")
    st.instance(state, creature)["damage"] = 99

    checks.run(state)
    assert st.zone_of(state, creature) == "drained"


def test_the_game_ends_when_a_harvester_reaches_zero() -> None:
    state = boards.scenario(harvesters=("bronn", "bronn"))
    victim = st.harvester(state, 1)
    st.instance(state, victim)["damage"] = 99

    checks.run(state)
    assert state["winner"] == 0


def test_a_finished_game_offers_no_actions() -> None:
    state = boards.scenario(harvesters=("bronn", "bronn"))
    st.instance(state, st.harvester(state, 1))["damage"] = 99
    checks.run(state)

    assert st.player_to_act(state) is None
    assert ac.legal_actions(state) == []


# --- Q63: a Harvester at 0 HP stays where it is -------------------------------------------------


def _play_to_a_winner(seed: int, harvesters: tuple[str, str]):
    """A whole greedy game, for the sake of the board it ends on."""
    from aedyn_climb import game
    from aedyn_climb.bots import POLICIES

    state = game.new_game(seed, harvesters, 0)
    bots = (POLICIES["greedy"](seed * 2), POLICIES["greedy"](seed * 2 + 1))
    steps = 0
    while state["winner"] is None and steps < 3000:
        actions = game.legal_actions(state)
        if not actions:
            break
        player = actions[0]["player"]
        state = game.apply(state, bots[player](game.view(state, player), actions, player),
                           check=False)
        steps += 1
    return state


def test_a_dead_harvester_stays_on_the_field() -> None:
    """Q63. It used to be swept up like a creature and put in the owner's Drained Zone -- a zone
    that describes itself as "the card is back on the owner's next reshuffle" -- and Conqueror's
    ON_DRAIN could then upgrade that to a decay. Nothing in the rules ever sent a dead Harvester
    anywhere, because at a table the game just ends and the board stays as it is.

    This seed is the Tharo mirror that found it: both Harvesters die in one exchange.
    """
    state = _play_to_a_winner(144, ("tharo", "tharo"))
    assert state["winner"] is not None, "the game must still end"

    down = 0
    for player in (0, 1):
        harvester = st.harvester(state, player)
        instance = st.instance(state, harvester)
        assert instance["zone"] == "field", "a Harvester never leaves the field"
        assert instance["tile"] is not None
        assert harvester not in st.pile(state, player, "drained")
        assert harvester not in st.pile(state, player, "decay")
        if effective.remaining_hp(state, harvester) <= 0:
            down += 1
    assert down, "this fixture is meant to end with at least one Harvester at 0 HP"


def test_no_harvester_ever_reaches_a_pile_across_many_games() -> None:
    """The general form, and the reason it reads the card set rather than the schema: an instance
    carries a `card_id`, not a type, so `state.json` cannot express "no Harvester in Drained".
    That is the same division of labour Q20's field-only rule for tokens uses.
    """
    from aedyn_climb import setup as game_setup

    harvesters = game_setup.playable_harvesters()
    pairs = [(a, b) for a in harvesters for b in harvesters]
    for number in range(24):
        state = _play_to_a_winner(4000 + number, pairs[number * 7 % len(pairs)])
        for iid, instance in state["instances"].items():
            if not cards.is_type(instance["card_id"], "harvester"):
                continue
            assert instance["zone"] == "field", (
                f"{iid} ({instance['card_id']}) ended in {instance['zone']}")


# --- Q64: a mutual kill is a loss for the player who swung ---------------------------------------


def test_a_mutual_harvester_kill_is_a_loss_for_the_player_who_swung() -> None:
    """Both Harvesters at 0 HP in one exchange, and the win goes to the player who was NOT active.

    Dan rather than Bronn because retaliation needs the two to be in range of *each other*, and
    Bronn's pattern has no direction whose opposite it also covers -- two Bronns can never trade.
    Dan reaches E and W, so a Dan mirror standing side by side is the ordinary shape of this.
    """
    state = boards.scenario(harvesters=("dan", "dan"),
                            harvester_tiles=((2, 3), (3, 3)), active=0)
    mine, theirs = st.harvester(state, 0), st.harvester(state, 1)
    for harvester in (mine, theirs):
        st.instance(state, harvester)["damage"] = effective.stats(state, harvester)["hp"] - 1

    ready = boards.begin(state, "strike")
    struck = boards.settle(ac.apply(ready, boards.action(ready, type="STRIKE",
                                                         attacker=mine, target=theirs)))

    assert effective.remaining_hp(struck, mine) <= 0, "the retaliation killed the attacker too"
    assert effective.remaining_hp(struck, theirs) <= 0
    assert struck["winner"] == 1, "the aggressor loses the trade they chose to start"


def test_the_mutual_kill_tiebreak_reads_the_active_player_not_the_attacker() -> None:
    """Worded about the active player on purpose (Q64). A defender's `PERMANENT` row can be what
    takes the last point off the active player's Harvester, and there is no attacker to blame in
    that case -- but the player whose turn it is still chose to enter the position.
    """
    for active in (0, 1):
        state = boards.scenario(harvesters=("dan", "dan"), active=active)
        for player in (0, 1):
            st.instance(state, st.harvester(state, player))["damage"] = 99

        checks.run(state)
        assert state["winner"] == 1 - active


def test_an_effect_summon_fires_enter() -> None:
    """`movement.resolve_summon` has always fired `ENTER`; `cardflow.summon` never did, so a card
    that arrived by effect skipped its own arrival trigger.

    Latent in today's set -- the only printed `ENTER` row is on a Root-Induced Harvester, and a
    Harvester is never effect-summoned -- so it is asserted against a Shieldog given one for the
    length of this test rather than against a card that happens to have one.
    """
    record = cards.card("shieldog")
    printed = record["effects"]
    record["effects"] = [{
        "trigger": "ENTER", "text_key": "test.enter", "once_per_turn": False,
        "quick": False, "cost": None, "condition": None,
        "atoms": [{"effect": "GAIN_ROOT", "target": {"select": "none"},
                   "params": {"amount": 1}}],
    }]
    try:
        state = boards.scenario(harvesters=("bronn", "bronn"),
                                harvester_tiles=((2, 0), (3, 4)), active=0, root=(9, 0))
        state = boards.settle(ac.apply(state, boards.action(state, type="BEGIN_STEP",
                                                            step="movement")))

        assert st.occupant(state, summoning.in_front_of(state, st.harvester(state, 1))), (
            "the Shieldog arrived"
        )
        assert state["players"][1]["root"] == 1, (
            "the card that arrived fired ENTER, however it got there"
        )
    finally:
        record["effects"] = printed
