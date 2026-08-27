"""Where the card set sits on the design ladder, measured rather than felt.

`shared/docs/design-ladder.md` argues what depth IS. This measures how much of it the set has, so
"did that card pass make the game deeper" has an answer instead of an opinion.

**Nothing here is a quality judgement.** A rung is not better than the one below it -- a set that
is all rung 4 is unreadable, and `rules_in_depth.md`'s physical-playability constraint is a hard
limit on how far up the whole set can go. What the ladder measures is the SHAPE of the
distribution, and the interesting question is always the same one: how much of the set can the
opponent's turn ever interact with.
"""

from __future__ import annotations

from typing import Any

from .. import cards

Card = dict[str, Any]

#: Triggers that can fire while the OPPONENT is acting. This is the line that separates a game of
#: solitaire turns from one with interaction, and it is the single most useful number here.
REACTIVE_TRIGGERS = frozenset({
    "ON_ENEMY_ENTERS_RANGE",  # Lie in Wait: they walk into you
    "ON_DAMAGED",             # they hit you
    "ON_DRAIN",               # Conqueror, when yours dies
})

#: Triggers that fire on a board event, but one you caused on your own turn.
PROACTIVE_TRIGGERS = frozenset({
    "ENTER", "ON_STRIKE", "ON_KILL", "ON_DAMAGE_DEALT", "ON_SUMMON", "ON_KEYWORD_TRIGGERED",
})

#: Atoms that make one card's value depend on ANOTHER card -- the engine/combo rung.
ENGINE_ATOMS = frozenset({
    "GRANT_KEYWORD", "GRANT_EFFECT", "MODIFY_EFFECT", "TRIGGER_EFFECT", "EXTEND_RANGE",
})

#: Predicates that name a CLASS of card rather than a position. A card that reads `tribe: beetle`
#: is one whose value moves when another Beetle is printed, which is what an engine is.
#:
#: `type` is deliberately NOT here. "Damage a creature" restricts what may be targeted; it does
#: not make the card's value depend on which other cards exist. Including it put thirty cards on
#: the engine rung and made the measurement useless, which is how the distinction was found.
CLASS_PREDICATES = frozenset({"has_keyword", "lacks_keyword", "tribe", "faction"})

RUNGS = {
    0: "vanilla -- stats only, no effect at all",
    1: "activated -- your turn, your choice, self-contained",
    2: "triggered -- fires on a board event you caused",
    3: "reactive -- can matter during the OPPONENT's turn",
    4: "engine -- its value depends on other cards",
}


def _walk(node: Any):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def effects_of(card: Card) -> list[dict[str, Any]]:
    return card.get("effects") or []


def atoms_of(card: Card) -> list[dict[str, Any]]:
    return [atom for effect in effects_of(card) for atom in effect.get("atoms", [])]


def is_quick(card: Card) -> bool:
    """A Quick effect can be added to a chain, which is the only way a card acts on a turn that is
    not its controller's. Three Fruits in the set have one."""
    return any(effect.get("quick") for effect in effects_of(card))


def rung(card: Card) -> int:
    """The highest rung this card reaches."""
    effects = effects_of(card)
    if not effects and not (card.get("keywords") or []):
        return 0

    atoms = atoms_of(card)
    if any(atom.get("effect") in ENGINE_ATOMS for atom in atoms):
        return 4
    for node in _walk(card):
        where = node.get("where")
        if isinstance(where, dict) and _names_a_class(where):
            return 4

    triggers = {effect.get("trigger") for effect in effects}
    if is_quick(card) or (triggers & REACTIVE_TRIGGERS):
        return 3
    if triggers & PROACTIVE_TRIGGERS:
        return 2
    if effects:
        return 1
    return 0


def _names_a_class(where: dict[str, Any]) -> bool:
    """Whether a `where` names a class of card. Recurses through `any_of`, which Q48 added as the
    OR and which would otherwise hide a tribe reference one level down."""
    if set(where) & CLASS_PREDICATES:
        return True
    return any(isinstance(branch, dict) and _names_a_class(branch)
               for branch in where.get("any_of", []))


def survey() -> dict[str, Any]:
    """The whole set, counted. Every number the ladder document quotes comes from here."""
    index = [card for card in cards.card_index()]
    playable = [card for card in index if card["type"] != "token"]

    by_rung: dict[int, list[str]] = {number: [] for number in RUNGS}
    triggers: dict[str, int] = {}
    atoms: dict[str, int] = {}
    effect_counts: dict[int, int] = {}
    quick = []
    reactive = []

    for card in playable:
        by_rung[rung(card)].append(card["id"])
        count = len(effects_of(card))
        effect_counts[count] = effect_counts.get(count, 0) + 1
        for effect in effects_of(card):
            trigger = effect.get("trigger")
            triggers[trigger] = triggers.get(trigger, 0) + 1
            if trigger in REACTIVE_TRIGGERS:
                reactive.append(card["id"])
        for atom in atoms_of(card):
            name = atom.get("effect")
            atoms[name] = atoms.get(name, 0) + 1
        if is_quick(card):
            quick.append(card["id"])

    return {
        "cards": len(playable),
        "by_rung": by_rung,
        "effect_counts": effect_counts,
        "triggers": triggers,
        "atoms": atoms,
        "quick": sorted(set(quick)),
        "reactive": sorted(set(reactive)),
        "thin": sorted(card["id"] for card in playable if len(effects_of(card)) <= 1),
    }


def headroom() -> dict[str, list[str]]:
    """What the model can already express that the set barely uses -- the cheapest depth there is.

    The distinction that matters for planning: a card written out of these costs a **data edit**,
    where a card needing a new atom costs an engine change plus a test. Anything listed here has a
    handler already.
    """
    from .. import registry

    counted = survey()
    used_triggers = set(counted["triggers"])
    used_atoms = set(counted["atoms"])
    all_keywords = registry.registry()["keywords"]
    effect_words = {entry["id"] for entry in all_keywords
                    if entry.get("status") == "v1" and entry.get("kind") == "effect"}

    return {
        "unused_triggers": sorted(set(registry.vocabulary("trigger")) - used_triggers),
        "rare_triggers": sorted(name for name, count in counted["triggers"].items()
                                if count <= 2 and name),
        "unused_atoms": sorted(effect_words - used_atoms),
        "rare_atoms": sorted(name for name, count in counted["atoms"].items() if count <= 2),
        "reserved_keywords": sorted(entry["id"] for entry in all_keywords
                                    if entry.get("status") == "reserved"),
    }
