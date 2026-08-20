"""What a card on the board actually is, right now.

Nothing here reads a card's printed record on its own. A card's stats, its keywords, its attack
range and how many times its effects resolve are all the printed value plus whatever is currently
riding on it, and the two sources of "riding on it" are deliberately different in kind:

* **Stored modifiers** -- `instance.modifiers`. Written by an activated or triggered effect with
  a duration, and expiring on their own schedule.
* **Continuous auras** -- every `PERMANENT` effect on every card on the field, re-derived on
  every read. Q36 made a static effect *continuously true*: walk a second Symbiosis creature next
  door and the grant is live immediately; walk it away and the grant is gone. Storing them would
  mean maintaining them, and maintaining them is exactly the bookkeeping the ruling refused.

So a PERMANENT `GRANT_KEYWORD` never becomes a modifier, and an `END_OF_TURN` one always does.
That split is why protocol 2.1 needed only four new modifier slots rather than fourteen.
"""

from __future__ import annotations

from typing import Any, Iterator

from . import board, cards, registry, shapes, state as st
from .context import Context

State = dict[str, Any]

#: Atoms that describe a lasting state rather than an event. Only these are read as auras when
#: they sit on a PERMANENT effect; everything else on a PERMANENT row happens, and happens once.
_AURA_ATOMS = frozenset({
    "GRANT_KEYWORD", "GRANT_EFFECT", "MODIFY_STATS", "MODIFY_EFFECT",
    "EXTEND_RANGE", "EXTRA_ATTACKS", "ABSORB", "PREVENT_SUMMON",
})


def _auras(state: State, atom_effect: str, shallow: bool) -> Iterator[tuple[str, dict[str, Any]]]:
    """Every live aura atom of one kind, as `(owning instance, atom)`.

    An aura comes off a card on the field whose PERMANENT effect's condition currently holds. An
    exhausted card keeps its auras: Q32 says an exhausted card projects no *range*, which is a
    statement about geometry and not about everything a card does.
    """
    if shallow:
        return
    from . import queries  # deferred: queries reads effective stats for `stat_of`

    for iid, _inst in list(st.field(state)):
        for index, effect in enumerate(cards.effects(st.card_id(state, iid))):
            if effect["trigger"] != "PERMANENT":
                continue
            atoms = [a for a in effect["atoms"] if a["effect"] == atom_effect]
            if not atoms:
                continue
            context = Context(state=state, source=iid,
                              resolver=st.controlled_by(state, iid)).shallowly()
            if not queries.condition_holds(effect["condition"], context):
                continue
            for atom in atoms:
                yield iid, atom


def _aura_targets(state: State, owner: str, atom: dict[str, Any]) -> list[str]:
    from . import selectors  # deferred: selectors reads keywords, which is defined below

    context = Context(state=state, source=owner,
                      resolver=st.controlled_by(state, owner)).shallowly()
    return selectors.candidates(atom["target"], context)


def _aura_hits(state: State, iid: str, atom_effect: str,
               shallow: bool) -> Iterator[tuple[str, dict[str, Any]]]:
    for owner, atom in _auras(state, atom_effect, shallow):
        if iid in _aura_targets(state, owner, atom):
            yield owner, atom


def _modifiers(state: State, iid: str, slot: str) -> Iterator[dict[str, Any]]:
    inst = st.find(state, iid)
    for modifier in (inst or {}).get("modifiers", []):
        if slot in modifier:
            yield modifier


# --- keywords -------------------------------------------------------------------------------


def keywords(state: State, iid: str, *, shallow: bool = False) -> set[str]:
    """Every keyword this card currently has: printed as a bare word, **implied by a printed
    effect row**, granted by a stored modifier, or granted by a live aura. `shallow` reads all but
    the last -- see `context.Context`.

    The implied ones matter more than they look. A card printing `Lie in Wait: …` does not repeat
    the word in `keywords` -- the row *is* the keyword (effect-model.md) -- so without this
    Craxolobster would not answer `has_keyword: LIE_IN_WAIT`, and Coral Koi-Dragon, whose entire
    text is firing somebody's Lie in Wait, would find nothing to fire.
    """
    found = set(cards.printed_keywords(st.card_id(state, iid)))
    found |= _implied_by_effects(st.card_id(state, iid))
    found |= {m["keyword"] for m in _modifiers(state, iid, "keyword")}
    if not shallow:
        found |= {atom["params"]["keyword"]
                  for _owner, atom in _aura_hits(state, iid, "GRANT_KEYWORD", shallow)}
    return found


def has_keyword(state: State, iid: str, keyword: str, *, shallow: bool = False) -> bool:
    return keyword in keywords(state, iid, shallow=shallow)


def _implied_by_effects(card_id: str) -> set[str]:
    return {
        keyword
        for effect in cards.effects(card_id)
        for keyword in [_keyword_for_trigger(effect["trigger"])]
        if keyword is not None
    }


def _keyword_for_trigger(trigger: str) -> str | None:
    for entry in registry.registry()["keywords"]:
        if entry["trigger"] == trigger:
            return entry["id"]
    return None


def all_effects(state: State, iid: str) -> list[tuple[int, dict[str, Any]]]:
    """Every effect this card currently runs, indexed the way a chain frame names them.

    Three sources, in a fixed order so an index means one thing:

    1. the card's **printed** effects, which never move;
    2. the canonical shape of every keyword the card has as a **bare word** -- Chomper's printed
       `Conqueror` is an effect the engine has to run, and it is not in `effects`;
    3. effects **granted** to it by another card (Q45).

    Keyword shapes are ordered by keyword id rather than by the card's list, so the index of a
    printed keyword's effect cannot move when a granted keyword arrives beside it.
    """
    printed = list(enumerate(cards.effects(st.card_id(state, iid))))
    index = len(printed)

    bare = sorted(keywords(state, iid) & shapes.keywords_with_shapes())
    implied = _implied_by_effects(st.card_id(state, iid))
    expanded: list[tuple[int, dict[str, Any]]] = []
    for keyword in bare:
        if keyword in implied:
            # The card prints the keyword's row itself, so the canonical shape would be a second
            # copy of an effect the card already carries.
            continue
        expanded.append((index, shapes.shape_of(keyword)))
        index += 1

    granted = [(index + offset, effect)
               for offset, effect in enumerate(granted_effects(state, iid))]
    return printed + expanded + granted


def granted_effects(state: State, iid: str) -> list[dict[str, Any]]:
    """Q45: whole triggered effects handed out by another card -- Dan Root-Induced's `your Forest
    creatures gain: Strike: +1/0/0`, which is his entire payload after transforming."""
    granted = [m["effect"] for m in _modifiers(state, iid, "effect")]
    granted += [atom["params"]["effect"]
                for _owner, atom in _aura_hits(state, iid, "GRANT_EFFECT", False)]
    return granted


# --- stats ----------------------------------------------------------------------------------


def stats(state: State, iid: str) -> dict[str, int]:
    """Attack, HP and Movement as they stand. HP here is the card's *maximum*; damage is marked
    separately and never subtracted (Q10), which is what makes a changing maximum harmless."""
    card_id = st.card_id(state, iid)
    current = {stat: cards.base_stat(card_id, stat) for stat in ("attack", "hp", "movement")}
    for modifier in _modifiers(state, iid, "stats"):
        for stat, delta in modifier["stats"].items():
            current[stat] += delta
    for _owner, atom in _aura_hits(state, iid, "MODIFY_STATS", False):
        for stat in current:
            current[stat] += atom["params"].get(stat, 0)
    # A stat can be pushed below zero by a debuff -- Craxolobster's -1/0/0 on a 0-attack card --
    # and a negative attack is not a thing the board can express. HP is left alone: a maximum at
    # or below the marked damage is what the Q9 cap exists to handle, not something to clamp here.
    current["attack"] = max(0, current["attack"])
    current["movement"] = max(0, current["movement"])
    return current


def max_hp(state: State, iid: str) -> int:
    return stats(state, iid)["hp"]


def remaining_hp(state: State, iid: str) -> int:
    """Current maximum less marked damage. Q37 measures Breakthrough's excess against this rather
    than against the maximum, which is what makes softening a wall a worse wall."""
    inst = st.instance(state, iid)
    return max_hp(state, iid) - inst.get("damage", 0)


# --- geometry -------------------------------------------------------------------------------


def attack_pattern(state: State, iid: str, *, borrowing: bool = True) -> board.Pattern:
    """The card's printed pattern plus anything lent to it, in **card-local** directions.

    An exhausted card projects no range at all (Q32): it cannot strike, cannot retaliate, and
    cannot be the reference point for another card's effect. Returning an empty pattern rather
    than special-casing every caller is what makes `in range of your Beetles` ignore an exhausted
    Beetle without the borrowing code knowing anything about exhaustion.

    `borrowing` is off while working out what a card is lending. **A borrowed range is not lent
    on**: two Rayguard Beetles side by side each borrow from your Beetles, and a range that
    borrowed borrowed range would be reading itself. What a card lends is the range it projects
    on its own -- printed, plus anything stored on it.
    """
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field" or inst.get("exhausted"):
        return board.empty_pattern()

    printed = cards.card(st.card_id(state, iid))["attack_pattern"] or board.empty_pattern()
    lent = [m["extend_range"] for m in _modifiers(state, iid, "extend_range")]
    if borrowing:
        for owner, atom in _aura_hits(state, iid, "EXTEND_RANGE", False):
            lent.append(_borrowed_pattern(state, owner, atom))
    return board.union_patterns([printed, *lent])


def _borrowed_pattern(state: State, owner: str, atom: dict[str, Any]) -> board.Pattern:
    """Q47: EXTEND_RANGE unions the ranges of the cards its `range_of` selector picks out, and
    *adds* them rather than replacing -- so Rayguard Beetle, whose own Range cell is blank on
    purpose, ends up with exactly the lent union."""
    from . import selectors

    context = Context(state=state, source=owner,
                      resolver=st.controlled_by(state, owner)).shallowly()
    lenders = selectors.candidates(atom["params"]["range_of"], context)
    return board.union_patterns(
        [attack_pattern(state, lender, borrowing=False) for lender in lenders]
    )


def covered_tiles(state: State, iid: str) -> list[board.Tile]:
    """Every tile this card's range reaches, in world coordinates."""
    inst = st.find(state, iid)
    if inst is None or inst["zone"] != "field":
        return []
    pattern = attack_pattern(state, iid)
    return [tile for _d, _n, tile in board.pattern_rays(inst["tile"], pattern, inst["facing"])]


def in_range_of(state: State, anchor: str, other: str) -> bool:
    """Is `other` standing on a tile the anchor's pattern covers. Pure geometry: the nearest-card
    rule belongs to striking, not to the predicate a card writes in a `where`."""
    target = st.find(state, other)
    if target is None or target["zone"] != "field":
        return False
    return any(board.same_tile(tile, target["tile"]) for tile in covered_tiles(state, anchor))


# --- the rest of what rides on a card -------------------------------------------------------


def extra_attacks(state: State, iid: str) -> int:
    """Strikes beyond the first. That EXTRA_ATTACKS exists as a keyword is what says the base is
    one rather than unlimited."""
    total = sum(m["extra_attacks"] for m in _modifiers(state, iid, "extra_attacks"))
    from . import queries

    for owner, atom in _aura_hits(state, iid, "EXTRA_ATTACKS", False):
        context = Context(state=state, source=owner,
                          resolver=st.controlled_by(state, owner)).shallowly()
        total += queries.number(atom["params"]["count"], context)
    return total


def absorbers(state: State, iid: str) -> list[dict[str, Any]]:
    """Live damage shields, stored ones first so a one-shot is spent before an unlimited aura is
    consulted -- which never matters today, since no card has both, and costs nothing to get
    right now rather than later."""
    shields = [m for m in _modifiers(state, iid, "absorb")]
    shields += [{"source": owner, "duration": "PERMANENT",
                 "absorb": {**atom.get("params", {}), "used": 0}}
                for owner, atom in _aura_hits(state, iid, "ABSORB", False)]
    return shields


def summon_prevented(state: State, iid: str) -> bool:
    """Q41: Dan's `can't summon until end of turn after using this effect`. Targets the card and
    not the player, because the summon step belongs to the Harvester."""
    if any(_modifiers(state, iid, "prevent_summon")):
        return True
    return any(True for _o, _a in _aura_hits(state, iid, "PREVENT_SUMMON", False))


def repeat_count(state: State, iid: str, keyword: str) -> int:
    """Q2: how many times a keyword's effect on this card resolves. `repeat` is a state the
    modifying card *asserts*, never a multiplier that composes -- two Behemoths still make
    Symbiosis effects trigger twice -- so the answer is the furthest any assertion moves it from
    one, with suppression winning outright."""
    asserted = [m["modify_effect"]["repeat"] for m in _modifiers(state, iid, "modify_effect")
                if m["modify_effect"]["keyword"] == keyword]
    asserted += [atom["params"]["repeat"]
                 for _o, atom in _aura_hits(state, iid, "MODIFY_EFFECT", False)
                 if atom["params"]["keyword"] == keyword]
    if not asserted:
        return 1
    if 0 in asserted:
        return 0
    return max(asserted)
