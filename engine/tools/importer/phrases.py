"""The clause vocabulary: printed phrases -> effect atoms.

One entry per phrase the sheet actually prints, anchored end to end. Anchoring is the whole
point -- a loose pattern would quietly half-read a sentence and produce an effect that is
plausible and wrong, which is the one failure mode this import cannot afford. A clause that
matches nothing here is not approximated; it becomes a `$todo` stub on the card.

Ordering matters only where one phrase is a prefix of another, so the more specific form is
tried first: `match_clause` prefers the longest match rather than the first.
"""

from __future__ import annotations

import re
from typing import Any, Callable

from .selectors import CONSUMER, NONE, SELF, atom, count_of, nearby_symbiosis, sel

# Bare words that are card keywords rather than effects: printed alone, read by the legality,
# movement or combat code, never happening at a moment (the 1c "not every keyword is an effect").
BARE_KEYWORDS = {
    "jump": "JUMP",
    "mobilize": "MOBILIZE",
    "swift": "SWIFT",
    "fly": "FLY",
    "conqueror": "CONQUEROR",
    "taunt": "TAUNT",
    "breakthrough": "BREAKTHROUGH",
    "shoot high": "SHOOT_HIGH",
    "symbiosis": "SYMBIOSIS",
    "venomous": "VENOMOUS",
    "blind spot": "BLIND_SPOT",
    "immovable": "IMMOVABLE",
    "can move diagonally": "MOVE_DIAGONALLY",
}

# A word in the text that names a faction. The colours are the frame's coding for the same four
# landscapes (Q17), so they resolve to the same values; `jungle` is the SHEET's word for what the
# cards call Forest, and Dan Root-Induced is the card that settled which of the two is canon.
FACTION_WORDS = {
    "forest": "forest", "green": "forest", "jungle": "forest",
    "water": "water", "blue": "water",
    "mountain": "mountain", "red": "mountain",
    "valley": "valley", "steppe": "valley", "yellow": "valley",
}

# Keyword names as they are printed mid-sentence ("gains Venomous until end of turn").
GRANTABLE = {
    "venomous": "VENOMOUS", "symbiosis": "SYMBIOSIS", "conqueror": "CONQUEROR",
    "breakthrough": "BREAKTHROUGH", "swift": "SWIFT", "taunt": "TAUNT", "fly": "FLY",
}

STATS = r"([+-]?\d+)/([+-]?\d+)/([+-]?\d+)"
Rule = tuple[re.Pattern[str], Callable[[re.Match[str], dict[str, Any]], list[dict[str, Any]]]]


def _stats(match: re.Match[str], target: dict[str, Any], duration: str, at: int = 1) -> list[dict]:
    attack, hp, movement = (int(match.group(at + i)) for i in range(3))
    return [atom("MODIFY_STATS", target, attack=attack, hp=hp, movement=movement,
                 duration=duration)]


def _rules() -> list[Rule]:
    r: list[Rule] = []

    def rule(pattern: str) -> Callable[[Callable], Callable]:
        def register(fn: Callable) -> Callable:
            r.append((re.compile(rf"^{pattern}\.?$", re.IGNORECASE), fn))
            return fn
        return register

    # -- Root, cards, and the other bookkeeping atoms --------------------------------------
    @rule(r"\((\d+) Root\)")
    def _(m, ctx): return [atom("GAIN_ROOT", NONE, amount=int(m.group(1)))]

    @rule(r"\(X Root\), where X is the amount of nearby cards with Symbiosis")
    def _(m, ctx): return [atom("GAIN_ROOT", NONE, amount=nearby_symbiosis())]

    @rule(r"Draw \((\d+)\)")
    def _(m, ctx): return [atom("DRAW", NONE, count=int(m.group(1)))]

    @rule(r"Draw \(1\) for each drained (\w+)")
    def _(m, ctx):
        tribe = m.group(1).lower().rstrip("s")
        return [atom("DRAW", NONE, count=count_of(side="own", zone="drained", tribe=tribe))]

    @rule(r"Scout \((\d+)\)")
    def _(m, ctx): return [atom("SCOUT", NONE, count=int(m.group(1)))]

    @rule(r"Heal \((\d+)\)")
    def _(m, ctx): return [atom("HEAL", SELF, amount=int(m.group(1)))]

    @rule(r"Heal \((\d+)\) your Harvester")
    def _(m, ctx):
        return [atom("HEAL", sel("one", "harvester", "own"), amount=int(m.group(1)))]

    @rule(r"Dive \((\d+)\)")
    def _(m, ctx):
        # Dive names no target: the damage always goes to your own Harvester and the
        # untargetability always lands on this card, so the registry declares no target param
        # and the atom must say so rather than pointing at itself.
        return [atom("DIVE", NONE, self_damage=int(m.group(1)))]

    # -- Movement --------------------------------------------------------------------------
    @rule(r"Push \((\d+)\) a nearby creature")
    def _(m, ctx):
        return [atom("PUSH", sel("one", "creature", "any", {"nearby": "self"}),
                     distance=int(m.group(1)))]

    @rule(r"Teleport")
    def _(m, ctx): return [atom("TELEPORT", SELF)]

    @rule(r"Teleport the Consumer")
    def _(m, ctx): return [atom("TELEPORT", CONSUMER)]

    @rule(r"Teleport a card on the field")
    def _(m, ctx): return [atom("TELEPORT", sel("one", "card", "any", {"zone": "field"}))]

    @rule(r"Swap tiles with a creature in range")
    def _(m, ctx):
        return [atom("SWAP", sel("one", "creature", "any", {"in_range_of": "self"}))]

    @rule(r"The Consumer moves to any unoccupied tile")
    def _(m, ctx):
        return [atom("MOVE", CONSUMER, destination={"select": "chosen_tile"})]

    @rule(r"Whirl the Consumer")
    def _(m, ctx): return [atom("WHIRL", CONSUMER)]

    @rule(r"Untap the Consumer")
    def _(m, ctx): return [atom("UNTAP", CONSUMER)]

    # -- Removal ---------------------------------------------------------------------------
    @rule(r"Let one of your drained cards decay")
    def _(m, ctx):
        return [atom("DECAY", sel("one", "card", "own", {"zone": "drained"}))]

    @rule(r"Let any drained card decay")
    def _(m, ctx):
        return [atom("DECAY", sel("one", "card", "any", {"zone": "drained"}))]

    @rule(r"Let a creature of your opponent decay")
    def _(m, ctx): return [atom("DECAY", sel("one", "creature", "enemy"))]

    @rule(r"The killed creature decays")
    def _(m, ctx): return [atom("DECAY", sel("event", role="victim"))]

    @rule(r"Exhaust the attacked (?:creature|card)")
    def _(m, ctx): return [atom("EXHAUST", sel("event", role="defender"))]

    @rule(r"Exhaust all enemy creatures")
    def _(m, ctx): return [atom("EXHAUST", sel("all", "creature", "enemy"))]

    @rule(r"Drain all creatures in range")
    def _(m, ctx):
        return [atom("DRAIN", sel("all", "creature", "any", {"in_range_of": "self"}))]

    @rule(r"Drain all creatures on the field")
    def _(m, ctx):
        return [atom("DRAIN", sel("all", "creature", "any", {"zone": "field"}))]

    # Q1a ratified Discard into deletion: it is Drain applied to a card in hand. The importer
    # rewrites it rather than preserving a word the rules no longer have.
    @rule(r"Discard a card")
    def _(m, ctx): return [atom("DRAIN", sel("one", "card", "own", {"zone": "hand"}))]

    @rule(r"Deal (\d+) damage to any card")
    def _(m, ctx):
        return [atom("DAMAGE", sel("one", "card", "any"), amount=int(m.group(1)))]

    @rule(r"Deal (\d+) damage to (\w+)")
    def _(m, ctx):
        # Only the card naming ITSELF, which is how Nobb prints self-damage. Anything else is a
        # named card this importer has no way to resolve, so it is left to a stub.
        if m.group(2).lower() != ctx["first_word"]:
            return []
        return [atom("DAMAGE", SELF, amount=int(m.group(1)))]

    @rule(r"Absorb the next damage taken by the Consumer this turn")
    def _(m, ctx): return [atom("ABSORB", CONSUMER)]

    # -- Stat and keyword grants -----------------------------------------------------------
    @rule(rf"The Consumer gains {STATS} until end of turn")
    def _(m, ctx): return _stats(m, CONSUMER, "END_OF_TURN")

    @rule(rf"A card in range gains {STATS} permanently")
    def _(m, ctx):
        return _stats(m, sel("one", "card", "any", {"in_range_of": "self"}), "PERMANENT")

    @rule(rf"A ([a-z]+)-creature gains {STATS} until end of turn")
    def _(m, ctx):
        faction = FACTION_WORDS.get(m.group(1).lower())
        if faction is None:
            return []
        return _stats(m, sel("one", "creature", "any", {"faction": faction}), "END_OF_TURN", 2)

    @rule(rf"Your ([a-z]+)-creatures gain {STATS}")
    def _(m, ctx):
        faction = FACTION_WORDS.get(m.group(1).lower())
        if faction is None:
            return []
        return _stats(m, sel("all", "creature", "own", {"faction": faction}), "PERMANENT", 2)

    @rule(rf"Your (\w+?)s gain {STATS}")
    def _(m, ctx):
        return _stats(m, sel("all", "card", "own", {"tribe": m.group(1).lower()}), "PERMANENT", 2)

    @rule(rf"Nearby cards with Symbiosis gain {STATS}")
    def _(m, ctx):
        where = {"nearby": "self", "has_keyword": "SYMBIOSIS"}
        return _stats(m, sel("all", "card", "any", where), "PERMANENT")

    @rule(r"Gain 0/0/\+1 for each nearby card(?: with Symbiosis)? until end of turn")
    def _(m, ctx):
        # The one scaling buff in the set, and it scales by exactly one per card, so the count
        # query goes straight into the stat. A coefficient other than 1 has no shape yet.
        query = nearby_symbiosis() if "symbiosis" in m.group(0).lower() else count_of(nearby="self")
        return [atom("MODIFY_STATS", SELF, attack=0, hp=0, movement=query,
                     duration="END_OF_TURN")]

    @rule(r"The Consumer gains (\w+) until end of turn")
    def _(m, ctx):
        keyword = GRANTABLE.get(m.group(1).lower())
        if keyword is None:
            return []
        return [atom("GRANT_KEYWORD", CONSUMER, keyword=keyword, duration="END_OF_TURN")]

    @rule(r"A creature in range gains (\w+) until end of turn")
    def _(m, ctx):
        keyword = GRANTABLE.get(m.group(1).lower())
        if keyword is None:
            return []
        target = sel("one", "creature", "any", {"in_range_of": "self"})
        return [atom("GRANT_KEYWORD", target, keyword=keyword, duration="END_OF_TURN")]

    @rule(r"Your creatures gain (\w+)")
    def _(m, ctx):
        keyword = GRANTABLE.get(m.group(1).lower())
        if keyword is None:
            return []
        return [atom("GRANT_KEYWORD", sel("all", "creature", "own"), keyword=keyword,
                     duration="PERMANENT")]

    @rule(r"Your ([a-z]+)-creatures gain (\w+)")
    def _(m, ctx):
        faction = FACTION_WORDS.get(m.group(1).lower())
        keyword = GRANTABLE.get(m.group(2).lower())
        if not (faction and keyword):
            return []
        target = sel("all", "creature", "own", {"faction": faction})
        return [atom("GRANT_KEYWORD", target, keyword=keyword, duration="PERMANENT")]

    # -- Effects that take effects as operands (the 1c operand rule) ------------------------
    @rule(r"Double all Symbiosis effects")
    def _(m, ctx):
        target = sel("all", "card", "own", {"has_keyword": "SYMBIOSIS"})
        return [atom("MODIFY_EFFECT", target, keyword="SYMBIOSIS", repeat=2)]

    @rule(r"Lie in Wait effects trigger twice")
    def _(m, ctx):
        target = sel("all", "card", "any", {"has_keyword": "LIE_IN_WAIT"})
        return [atom("MODIFY_EFFECT", target, keyword="LIE_IN_WAIT", repeat=2)]

    @rule(r"Trigger a Lie in Wait effect in range")
    def _(m, ctx):
        where = {"in_range_of": "self", "has_keyword": "LIE_IN_WAIT"}
        return [atom("TRIGGER_EFFECT", sel("one", "card", "any", where), keyword="LIE_IN_WAIT")]

    @rule(r"May attack once for each nearby card with Symbiosis")
    def _(m, ctx): return [atom("EXTRA_ATTACKS", SELF, count=nearby_symbiosis())]

    return r


RULES: list[Rule] = _rules()


def match_clause(clause: str, context: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Atoms for one printed clause, or None if nothing in the vocabulary reads it.

    Every rule is anchored end to end, so `Teleport` cannot swallow `Teleport the Consumer` and
    table order does not matter. A rule may still return no atoms -- that is a soft reject, for
    the cases where the sentence shape matches but a word inside it (a faction, a grantable
    keyword) is not one this importer knows; the search simply continues, and the clause ends up
    a stub rather than a half-read effect.
    """
    text = clause.strip()
    for pattern, build in RULES:
        found = pattern.match(text)
        if found:
            atoms = build(found, context)
            if atoms:
                return atoms
    return None
