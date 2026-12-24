"""The greedy bot's price list, and the two scorers that need real geometry.

Split out of `greedy_bot.py` so both stay under the 300-line limit. The seam is the one the score
table's own comment already draws: the numbers are one table so the bot's priorities can be read
off in one place, and a balance question ("what if it valued Root more?") is an edit here rather
than a hunt through an if-ladder.

`swing` and `unlocks` come with them because they are the two that are about the BOARD rather than
about the price list -- they read attack patterns and tiles, and everything else in the bot reads a
constant and a card. Nothing here holds state or knows what a turn is.
"""

from __future__ import annotations

from typing import Any

from .. import board, combat, effective, state as st

State = dict[str, Any]
Action = dict[str, Any]


#: Scores. Written as one table rather than an if-ladder so the bot's priorities can be read off
#: in one place -- and so a balance question ("what if it valued Root more?") is an edit here.
KILL_HARVESTER = 1000.0
KILL_CREATURE = 60.0
DAMAGE_PER_POINT = 6.0
TRADE_PENALTY = 4.0
SUMMON = 30.0
BUY_BASE = 22.0
CROSS_BUY_PENALTY = 3.0
EAT_FRUIT = 12.0
ACTIVATE = 9.0
ADVANCE_PER_TILE = 4.0
REFRESH = 1.0
END = 0.5
CHOOSE = 1.0

#: What one Root in hand is worth. Set against BUY_BASE (22) and the dearest Aedyn card at 8: a
#: Root is roughly a twelfth of a purchase, so this keeps a 3-Root feed below a buy and above
#: advancing a tile, and it makes feeding your own card strictly better than feeding theirs.
ROOT_PER_POINT = 2.0

#: How much a strike you have to WALK to is worth against one already on offer. Below 1 so the bot
#: never postpones a swing it could take this instant; above 0 because at 0 a sidestep that creates
#: a diagonal scored END (0.5) and lost to a forward step that created nothing (4.5), which is the
#: whole of the defect `analysis/reach.py` measures.
UNLOCK_DISCOUNT = 0.5

#: What standing somewhere that kills you is worth, for a bot that has been told to care. Just
#: under the matching kill score in each case, so retreating is never worth more to this bot than
#: the kill it is retreating from -- a bot that would rather run than win the game is not a
#: baseline anybody wants. Losing the Harvester loses the game, hence the gap between the two.
DANGER_CREATURE = 50.0
DANGER_HARVESTER = 900.0


def distance(a: board.Tile, b: board.Tile) -> int:
    """Chebyshev, because a diagonal is one step on this board and costs the same as a straight
    one -- so it is the number of moves between two tiles, not the number of tiles between them."""
    return max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"]))


def swing(state: State, attacker: str, target: str, player: int) -> float:
    """What hitting `target` with `attacker` is worth.

    Split out of `_strike` so `_unlocks` can price a swing that is not on offer yet against
    one that is, on the same scale. Two scales would make the discount there meaningless.
    """
    damage = effective.stats(state, attacker)["attack"]
    remaining = effective.remaining_hp(state, target)
    value = DAMAGE_PER_POINT * min(damage, remaining)
    if damage >= remaining:
        value += (KILL_HARVESTER if target == st.harvester(state, 1 - player)
                  else KILL_CREATURE)
    # Retaliation is simultaneous, so a swing that kills you back is worth less than one that
    # does not -- but never worth nothing, because trading up is still a trade.
    if effective.in_range_of(state, target, attacker):
        back = effective.stats(state, target)["attack"]
        if back >= effective.remaining_hp(state, attacker):
            value -= TRADE_PENALTY * back
    return value


def unlocks(state: State, iid: str, destination: board.Tile, player: int,
            cache: dict[str, Any] | None) -> float:
    """How much better -- or worse -- this card's best swing becomes if it stands on
    `destination` instead of where it is.

    **A delta, written the way `_danger` is**: `best swing from there - best swing from here`, one
    expression with two signs, so walking into a threat and walking out of one are the same rule
    read in opposite directions. It was not, at first: it counted only targets that became newly
    covered, so it priced *creating* a threat and priced *losing* one at zero, and a creature
    already in range had nothing to gain from any move, tied with everything else at `END`, and
    could be walked out of its own attack by the tie-break.

    **The measurement that prompted the rewrite did not confirm it, and that is worth recording.**
    The suspicion was that this explained a jump in `analysis/reach.py`'s in-range miss rate, 42.5%
    to 54.2% over 288 greedy-vs-greedy games. Writing it as a delta moved that to 53.9%, which is
    noise. The real cause was target choice -- the bot now swings far more often, at creatures --
    and the probe is Harvester-scoped, so the number was measuring something else entirely. The
    delta stays because it is the correct shape and costs nothing, not because it fixed that.

    **Pure geometry, no `apply`.** A bot that simulated every destination would spend one `apply`
    per offer per decision, and this one has to generate the 20,000 games `train_critic.py` asks
    for. `effective.covered_tiles_from` is the same pattern read anchored somewhere else, and it
    has to be that rather than a translation of `covered_tiles`: a pattern is card-local and turned
    by `facing`, so what a card covers is not a shape that can be slid across the board.

    **Discounted, because the gain is conditional and the loss is not.** The Strike Step has to
    still be unspent, the opponent gets a response window (Q56), and a Lie in Wait can exhaust the
    mover on the way. `UNLOCK_DISCOUNT` at a half is what keeps the ordering stable: a swing
    already on offer always outranks the identical one that has to be walked to, so the bot never
    defers a kill it could take now, while a move that unlocks a kill still outranks every
    ordinary action by a wide margin.
    """
    if st.steps_used(state, player)["strike"] or not combat.can_strike(state, iid):
        # Either the Step is gone or this card has no swing to gain or lose, so moving changes
        # nothing that can be cashed this turn.
        return 0.0
    if cache is None:
        cache = {}
    reach = cache.get(("reach", iid))
    if reach is None:
        reach = max(effective.attack_pattern(state, iid).values(), default=0)
        cache[("reach", iid)] = reach
    if reach == 0:
        return 0.0

    inst = st.find(state, iid)
    if inst is None or inst.get("tile") is None:
        return 0.0
    origin = inst["tile"]
    # The cheap gate: nothing can change unless something stands within the pattern's longest ray
    # of one end or the other. Skips both pattern reads on almost every move.
    targets = [(other, other_inst) for other, other_inst in st.field(state)
               if other_inst["controller"] != player and other_inst.get("attached_to") is None
               and (distance(destination, other_inst["tile"]) <= reach
                    or distance(origin, other_inst["tile"]) <= reach)]
    if not targets:
        return 0.0

    here = cache.get(("covers", iid))
    if here is None:
        here = {(t["x"], t["y"]) for t in effective.covered_tiles(state, iid)}
        cache[("covers", iid)] = here
    there = {(t["x"], t["y"]) for t in effective.covered_tiles_from(state, iid, destination)}

    best_here = best_there = 0.0
    for other, other_inst in targets:
        spot = (other_inst["tile"]["x"], other_inst["tile"]["y"])
        if spot not in here and spot not in there:
            continue
        value = swing(state, iid, other, player)
        if spot in here:
            best_here = max(best_here, value)
        if spot in there:
            best_there = max(best_there, value)
    return UNLOCK_DISCOUNT * (best_there - best_here)
