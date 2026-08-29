"""State-based checks: what the board settles into once a chain has finished.

Run when the chain is empty and the trigger pool is empty, and re-run until nothing changes.
Nothing here is responded to and nothing here is optional -- these are the facts the board
asserts about itself, in the order they have to be taken:

1. **Deaths.** A card at 0 remaining HP is **drained**, not decayed -- which is exactly why
   Conqueror is written as an `ON_DRAIN` trigger that upgrades the drain to a decay. **A Harvester
   is the exception (Q63): it stays where it is and the game ends.**
2. **The Q9 cap.** Only *after* the deaths, and this ordering is the rule: a card that lost an
   aura's +HP because the card granting it just died must survive on 1 HP, while a card carrying
   genuinely lethal damage must not be rescued by the same sweep.
3. **Transformation**, which re-runs until stable because one of the four conditions is *the
   enemy Harvester transforms* and is therefore self-referential.
4. **Continuous summons** -- Bronn's Shieldog, which appears and disappears with its condition
   rather than at a moment anybody declares.
5. **The winner.**
"""

from __future__ import annotations

from typing import Any

from . import cards, damage as dmg, effective, markers, queries, state as st, summoning, zones
from .context import Context
from .effects import triggering

State = dict[str, Any]


def run(state: State) -> bool:
    """One pass. Returns True when something changed, so the caller runs it again."""
    changed = _deaths(state)
    dmg.cap_all(state)
    changed |= _transformations(state)
    changed |= _continuous_summons(state)
    _winner(state)
    return changed


def _deaths(state: State) -> bool:
    """Everything at 0 remaining HP leaves the field -- except a Harvester (Q63).

    A Harvester at 0 HP **stays where it is** and the game ends around it. It was previously
    swept up like any creature, which put it in the owner's Drained Zone -- a zone whose own
    docstring calls itself "soft removal: the card is back on the owner's next reshuffle" -- and
    from there Conqueror's `ON_DRAIN` could upgrade it to a decay. A keyword written for killing
    creatures was firing on the end of the game, and the two Harvesters of a mutual kill ended in
    two different piles.

    Nothing in the rules ever said a dead Harvester goes anywhere, because at a table it does
    not: the game simply ends and the board stays as it is. Found by the owner reading the end
    state of a Tharo mirror.
    """
    dying = [iid for iid, _inst in list(st.field(state))
             if dmg.is_dead(state, iid) and not _is_harvester(state, iid)]
    for iid in dying:
        zones.drain(state, iid)
    return bool(dying)


def _is_harvester(state: State, iid: str) -> bool:
    return cards.is_type(st.card_id(state, iid), "harvester")


# --- transformation ---------------------------------------------------------------------------


def _transformations(state: State) -> bool:
    """Mandatory, automatic and one-way, and it cannot be responded to. The Harvester keeps its
    tile and keeps its damage, and is **not** exhausted -- so a Nobb at 3 HP (2 damage on a 5
    maximum) becomes a 6 maximum with the same 2 damage, and then his `Enter: Heal (2)` takes him
    to 6.

    Transformation counts as entering the field (Q18), which is the only way the `ENTER` trigger
    ever fires: the only card in the whole set using it *is* a Root-Induced form.
    """
    changed = False
    for player in (0, 1):
        iid = st.harvester(state, player)
        inst = st.find(state, iid)
        if inst is None or inst["zone"] != "field" or inst.get("transformed"):
            continue
        transformation = cards.transformation(st.card_id(state, iid))
        if not transformation:
            continue
        context = Context(state=state, source=iid, resolver=player)
        if not queries.condition_holds(transformation["condition"], context):
            continue
        inst["card_id"] = transformation["into"]
        inst["transformed"] = True
        inst["effect_uses"] = {}
        triggering.fire_on(state, iid, "ENTER")
        changed = True
    return changed


# --- Bronn's Shieldog, and anything else that is simply true ---------------------------------


def _continuous_summons(state: State) -> bool:
    """Q36 and Q51 together. A `PERMANENT` row that summons is not an offer and not a moment: it
    is on while its condition holds and off when it stops, so the token appears the instant the
    tile in front is free and goes when the condition lapses.

    **Bronn's Shieldog appears mid-turn**, and the bookkeeping falls on the player who is not
    choosing: vacate the tile in front of Bronn during your own turn and you hand him a blocker
    at that moment. That was accepted with the cost visible, because a "checked at the start of
    the turn" rule makes the same effect fire or not depending on an instant nobody can see.
    """
    changed = False
    wanted: set[tuple[str, str]] = set()

    for iid, _inst in list(st.field(state)):
        for index, effect in enumerate(cards.effects(st.card_id(state, iid))):
            if effect["trigger"] != "PERMANENT":
                continue
            for atom in effect["atoms"]:
                if atom["effect"] != "SUMMON":
                    continue
                context = Context(state=state, source=iid,
                                  resolver=st.controlled_by(state, iid), frame={})
                if not queries.condition_holds(effect["condition"], context):
                    continue
                wanted.add((iid, atom["params"]["card"]))
                changed |= _ensure_summoned(state, iid, atom, index, context)

    changed |= _retire_unwanted(state, wanted)
    return changed


def _ensure_summoned(state: State, owner: str, atom: dict[str, Any], index: int,
                     context: Context) -> bool:
    from .effects import cardflow

    tile = summoning.in_front_of(state, owner)
    if tile is None:
        return False
    standing = st.occupant(state, tile)
    if standing is not None:
        # Occupied, by the token itself or by anything else. Either way there is nothing to do:
        # the token is already there, or the tile is not free and the effect cannot place one.
        return False
    made = cardflow.summon(state, atom, [], [], context)
    return bool(made)


def _retire_unwanted(state: State, wanted: set[tuple[str, str]]) -> bool:
    """A temporary summon whose source condition no longer holds leaves the field. For a token
    that means it ceases to exist entirely (Q20) -- not drained, not decayed, and not counted by
    anything afterwards."""
    changed = False
    for iid, inst in list(st.field(state)):
        temporary = [m for m in inst.get("modifiers", [])
                     if m.get("keyword") == markers.TEMPORARY]
        if not temporary:
            continue
        source = temporary[0]["source"]
        card_id = st.card_id(state, iid)
        if (source, card_id) in wanted:
            continue
        zones.leave_field(state, iid, "decay")
        changed = True
    return changed


# --- the win condition -------------------------------------------------------------------------


def _is_down(state: State, player: int) -> bool:
    """A player has lost when their Harvester reaches 0 HP.

    **A plain HP check since Q63.** It used to read "or is no longer on the field", because the
    death sweep drained a dead Harvester a step earlier and the zone move was the evidence. That
    coupled the win condition to a piece of bookkeeping that should never have happened. The
    Harvester now stays put, so the HP is the fact.

    The off-field branch is kept as a second reading rather than deleted: nothing in the set
    removes a Harvester from the field, but a card that did would otherwise leave the game with
    no Harvester and no winner, which is the one outcome the engine must never produce.
    """
    iid = st.harvester(state, player)
    if not st.on_field(state, iid):
        return True
    return effective.remaining_hp(state, iid) <= 0


def _winner(state: State) -> None:
    """The opponent's Harvester at 0 HP. Recorded on the state so a client never has to read it
    off an instance -- and checked for both players, because a mutual kill is expressible and the
    active player taking their own Harvester down does not win them the game."""
    down = [player for player in (0, 1) if _is_down(state, player)]
    if len(down) == 1:
        state["winner"] = st.opponent(down[0])
    elif len(down) == 2:
        # Both at once: the player whose turn it is LOSES (Q64). This is a real outcome, not a
        # formality -- retaliation makes it 4.2% of greedy self-play games and 97% of the Tharo
        # mirror, so it decides matchups. Chosen on the merits: there is no honour in killing the
        # other Harvester while dying with it, and the active player is the only one who chose
        # anything, since retaliation cannot be declined. Read off the active player rather than
        # the attacker so a defender's PERMANENT row landing the last point resolves the same way.
        state["winner"] = st.opponent(state["active_player"])
