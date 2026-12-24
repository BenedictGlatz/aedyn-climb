"""What the greedy bot is willing to pay for, now that two of its prices changed.

`test_bots.py` covers the bot as a whole -- it takes a lethal swing, it buys the dearest card, it
finishes a game. This file is about `bots/greedy_scores.py`, and specifically about the two
defects `analysis/reach.py` and `analysis/feeding.py` measure:

* a **feed** used to score a flat 12 whoever ate it, so the bot gave the enemy the Root about half
  the time and every policy cloned from it learnt that;
* a **move** used to score by advance alone, so a sideways step that put a Harvester on a diagonal
  scored `END` and lost to a forward step that created nothing -- and because `_begin_step` prices
  a Step by the best thing in it, the Strike Step then won the ordering too.

Neither is arithmetic. Both are about which of two actions the bot prefers, so that is what the
assertions compare -- never an absolute number, which would break on any rebalance of the table.
"""

from __future__ import annotations

from typing import Any

import boards
from aedyn_climb import legal, state as st
from aedyn_climb.bots.greedy_bot import CautiousGreedyBot, GreedyBot
from aedyn_climb.bots import greedy_scores as scores

#: Diagonals only, range 1, Movement 2: it cannot strike the tile in front of it.
DIAGONAL = "crimson_nightstalker"
#: Gain 1 Root and nothing else -- the Fruit that is a pure gift when fed to the enemy.
PLAIN = "provisions_valley"
#: Gain 3 Root, drain everything, and `eaten_by` water only.
WATERY = "abyssal_tempora"
WATER_BODY = "coral_koi_dragon"
#: Grants ABSORB to its Consumer, and pays no Root at all.
SHIELD = "bulwark_shieldfruit"


def _bot() -> GreedyBot:
    """`tie_break="first"` so a test compares scores rather than a die roll."""
    return GreedyBot(1, tie_break="first")


def _sidestep_board(step: str | None = "movement") -> dict[str, Any]:
    """The Crimson Nightstalker behind the enemy Harvester. One step sideways creates a diagonal;
    the step straight ahead is blocked by the Harvester and closes no distance anyway."""
    return boards.scenario(p0=[(DIAGONAL, (2, 4))], harvester_tiles=((0, 0), (2, 5)),
                           active=0, step=step)


def _moves(state: dict[str, Any], iid: str, bot: GreedyBot) -> dict[tuple[int, int], float]:
    return {(a["action"]["path"][-1]["x"], a["action"]["path"][-1]["y"]):
            bot.score(state, a["action"], 0)
            for a in legal.legal_actions(state)
            if a["action"]["type"] == "MOVE" and a["action"]["iid"] == iid}


# --- feeding ------------------------------------------------------------------------------------


def test_a_feed_is_scored_by_the_root_the_actor_actually_gets() -> None:
    """Q67 pays the Consumer's controller, and Root resets at the top of every turn, so feeding
    the enemy is a bonfire. The two used to tie at 12."""
    state = boards.scenario(p0_hand=[PLAIN], harvester_tiles=((2, 2), (2, 4)))
    fruit = boards.find(state, PLAIN, owner=0)
    bot = _bot()

    mine = bot.score(state, {"type": "EAT_FRUIT", "fruit": fruit,
                             "consumer": st.harvester(state, 0)}, 0)
    theirs = bot.score(state, {"type": "EAT_FRUIT", "fruit": fruit,
                               "consumer": st.harvester(state, 1)}, 0)
    assert mine > theirs


def test_a_forced_feed_is_still_worth_making() -> None:
    """The bot must not learn "never feed the enemy". Abyssal Tempora may only be eaten by a water
    card, and with the only one on the board belonging to the opponent the feed is the card working
    as printed -- so it has to stay above ending the turn."""
    state = boards.scenario(p0_hand=[WATERY], p1=[(WATER_BODY, (2, 3))],
                            harvester_tiles=((2, 0), (2, 5)))
    fruit = boards.find(state, WATERY, owner=0)
    body = boards.find(state, WATER_BODY, owner=1)

    feed = _bot().score(state, {"type": "EAT_FRUIT", "fruit": fruit, "consumer": body}, 0)
    assert feed > _bot().score(state, {"type": "END_TURN"}, 0)


def test_a_fruit_that_pays_no_root_is_still_worth_eating() -> None:
    """`EAT_FRUIT`'s base term earns its keep: Bulwark Shieldfruit grants ABSORB and makes no
    Root, so a score that were purely Root-driven would rate it at zero."""
    state = boards.scenario(p0_hand=[SHIELD], harvester_tiles=((2, 2), (2, 4)))
    fruit = boards.find(state, SHIELD, owner=0)

    feed = _bot().score(state, {"type": "EAT_FRUIT", "fruit": fruit,
                                "consumer": st.harvester(state, 0)}, 0)
    assert feed > _bot().score(state, {"type": "END_TURN"}, 0)


# --- moving in order to strike ------------------------------------------------------------------


def test_the_bot_sidesteps_to_create_a_diagonal() -> None:
    """The recorded defect, as a preference between two moves. Both sidesteps put the Harvester on
    a diagonal; nothing else does, and the old scoring rated all of them by distance alone."""
    state = _sidestep_board()
    bot = _bot()
    moves = _moves(state, boards.find(state, DIAGONAL, owner=0), bot)

    assert moves[(1, 4)] == moves[(3, 4)], "the two sidesteps are symmetric"
    assert moves[(1, 4)] > max(value for tile, value in moves.items()
                               if tile not in {(1, 4), (3, 4)})


def test_the_movement_step_outranks_the_strike_step_when_moving_creates_the_strike() -> None:
    """`_begin_step` prices a Step by the best thing in it, so this follows from the move scoring
    -- but it is the assertion that matters, because a Step is spent the moment it is entered and
    entering Strike first closes off move-then-strike for the rest of the turn."""
    state = _sidestep_board(step=None)
    bot = _bot()

    assert bot.score(state, {"type": "BEGIN_STEP", "step": "movement"}, 0) > \
        bot.score(state, {"type": "BEGIN_STEP", "step": "strike"}, 0)


def test_a_swing_already_on_offer_still_outranks_walking_to_one() -> None:
    """What `UNLOCK_DISCOUNT` below 1 buys. The bot must never defer a kill it could take now for
    an identical one it would have to walk to."""
    state = _sidestep_board()
    attacker = boards.find(state, DIAGONAL, owner=0)
    harvester = st.harvester(state, 1)

    here = scores.swing(state, attacker, harvester, 0)
    walked = scores.unlocks(state, attacker, {"x": 1, "y": 4}, 0, {})
    assert 0 < walked < here


def test_the_unlock_term_is_zero_once_the_strike_step_is_spent() -> None:
    """The 47% precondition, honoured rather than ignored: whatever the move sets up cannot be
    cashed this turn, so it is worth nothing this turn."""
    state = _sidestep_board()
    attacker = boards.find(state, DIAGONAL, owner=0)
    assert scores.unlocks(state, attacker, {"x": 1, "y": 4}, 0, {}) > 0

    st.steps_used(state, 0)["strike"] = True
    assert scores.unlocks(state, attacker, {"x": 1, "y": 4}, 0, {}) == 0.0


def test_a_target_already_in_range_is_not_paid_for_twice() -> None:
    """The delta. Moving from one tile that covers the Harvester to another that also covers it
    has changed nothing, so it is worth nothing -- not worth the swing twice."""
    state = boards.scenario(p0=[(DIAGONAL, (1, 4))], harvester_tiles=((0, 0), (2, 5)),
                            active=0, step="movement")
    attacker = boards.find(state, DIAGONAL, owner=0)

    assert scores.unlocks(state, attacker, {"x": 3, "y": 4}, 0, {}) == 0.0


def test_walking_out_of_your_own_attack_costs_what_it_gives_up() -> None:
    """**The regression this term was rewritten for.** Priced as "targets that became newly
    covered", a creature standing in range had nothing to gain from any move, tied with everything
    else at `END`, and the bot's die walked it out of its own attack -- turns that opened with the
    Harvester in range and never struck it went from 42.5% to 54.2% over 288 greedy games. Written
    as a delta, leaving is the negative of arriving."""
    state = boards.scenario(p0=[(DIAGONAL, (1, 4))], harvester_tiles=((0, 0), (2, 5)),
                            active=0, step="movement")
    attacker = boards.find(state, DIAGONAL, owner=0)

    away = scores.unlocks(state, attacker, {"x": 1, "y": 2}, 0, {})
    assert away < 0.0, "abandoning a swing is worse than a move that changes nothing"

    bot = _bot()
    moves = _moves(state, attacker, bot)
    assert moves[(1, 2)] < moves[(3, 4)], "and it loses to the move that keeps the shot"


def test_the_pattern_is_read_from_the_destination_and_not_translated() -> None:
    """**The trap `covered_tiles_from` exists to avoid.** Player 1's cards face S, so the same
    printed pattern covers world tiles in the other direction. A scorer that slid player 0's
    covered set across the board would rate this move as unlocking nothing."""
    state = boards.scenario(p1=[(DIAGONAL, (2, 1))], harvester_tiles=((2, 0), (4, 5)),
                            active=1, step="movement")
    attacker = boards.find(state, DIAGONAL, owner=1)

    assert scores.unlocks(state, attacker, {"x": 1, "y": 1}, 1, {}) > 0.0


def test_the_cautious_bot_still_prefers_the_safe_tile() -> None:
    """`_danger` was never covered by a test, and the unlock term is added to the same expression
    -- so this pins that walking into a kill still costs more than the strike it would set up."""
    state = boards.scenario(p0=[("emberfox", (1, 2))], p1=[("chomper", (2, 2))],
                            harvester_tiles=((0, 5), (4, 5)), active=0, step="movement")
    prey = boards.find(state, "emberfox", owner=0)
    careful, reckless = CautiousGreedyBot(1, tie_break="first"), _bot()

    safe, deadly = _moves(state, prey, careful), _moves(state, prey, reckless)
    assert min(safe.values()) < min(deadly.values()), "only the cautious bot prices the danger"


def test_retreating_never_outranks_winning_the_game() -> None:
    """`DANGER_HARVESTER` sits just under `KILL_HARVESTER` on purpose: a bot that would rather run
    than win is not a baseline anybody wants. Asserted rather than left as a comment."""
    assert scores.DANGER_HARVESTER < scores.KILL_HARVESTER
    assert scores.DANGER_CREATURE < scores.KILL_CREATURE
    assert scores.UNLOCK_DISCOUNT < 1.0, "a walked-to swing must be worth less than a real one"
