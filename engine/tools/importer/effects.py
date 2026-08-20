"""Turn one spreadsheet effect cell into effect records, keywords, or a stub.

The sheet's three effect columns each carry a default trigger (Q30 maps them onto the frame's
glyph column), but a cell can still declare its own: `Strike: ...`, `Lie in Wait: ...`,
`Frenzy: ...` and `Symbiosis: ...` all name a moment of their own, and in every row of the set
such a prefix runs to the end of the cell. So a cell is at most two things: a run of bare
keywords, and then one triggered effect.

Nothing in here approximates. A clause the vocabulary cannot read makes the whole cell a stub,
carrying its printed text verbatim onto the card as `$todo` -- the card is then visibly
unfinished instead of quietly wrong.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .phrases import BARE_KEYWORDS, match_clause
from .selectors import SYMBIOSIS_CONDITION, effect

# A trigger word printed at the head of a clause, and the trigger it names. Symbiosis is the odd
# one: it is not a moment but a CONDITION on an ordinary activated effect (the 1c shape), and it
# is printed with either a colon or a full stop, so both are accepted.
TRIGGER_PREFIXES = {
    "strike": "ON_STRIKE",
    "lie in wait": "ON_ENEMY_ENTERS_RANGE",
    "frenzy": "ON_KILL",
    "enter": "ENTER",
    "hurt": "ON_DAMAGED",
    "symbiosis": "ACTIVATED",
}
PREFIX = re.compile(r"\b(" + "|".join(TRIGGER_PREFIXES) + r")\s*[:.]\s+(?=\S)", re.IGNORECASE)

# `(Quick)` is a rules-defined property of an effect, not a keyword: rules_overview.md calls it
# "activatable in either player's turn, at any time as a response".
QUICK = re.compile(r"\(\s*Quick\s*\)\s*", re.IGNORECASE)

# `(Decay)` / `Decay:` in front of an effect is a PRICE -- decay this card to use it. It is
# printed in the Triggered-when-Exhausted column, but Q39 ruled that decaying REPLACES exhausting
# rather than accompanying it, so these five cards are activated effects with a price and not
# exhaust staples. Read that way since 1d; ratified rather than changed when Q39 closed.
DECAY_COST = re.compile(r"^\(?\s*Decay\s*\)?\s*:?\s*", re.IGNORECASE)

# The Root notation is printed as a standalone clause with no punctuation after it:
# "(2 Root) The Consumer gains ...". Nothing else in the set runs two clauses together, so this
# is a normalisation rather than a parsing rule.
ROOT_CLAUSE = re.compile(r"^(\((?:\d+|X) Root\))\s+(?=[A-Z(])")

MIXED_COLUMN_NOTE = (
    "This cell packed an untriggered clause in front of a triggered one, so the first effect's "
    "trigger is the one the COLUMN implies rather than one the card printed. Worth a look at "
    "the frame: the glyph column (Q30) is the authority on triggers and it has one glyph per "
    "row, so a column holding two effects is a sign the sheet flattened two rows into one."
)

# A parsed clause is either a card keyword (its id) or the atoms it expands to.
Clause = str | list[dict[str, Any]]


@dataclass
class Parsed:
    """What one cell yielded. A non-empty `stubs` means the cell was NOT understood.

    `texts` runs parallel to `effects`: `texts[i]` is the printed English that produced
    `effects[i]`. It is kept alongside rather than inside the effect record because an effect
    record is card JSON and has a schema; the text becomes a `text_key` in `build.py`.
    """

    keywords: list[str] = field(default_factory=list)
    effects: list[dict[str, Any]] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)
    stubs: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _sentences(text: str) -> list[str]:
    """Split on sentence ends and semicolons. No printed clause contains either internally."""
    text = ROOT_CLAUSE.sub(r"\1. ", text)
    parts = (piece.strip().rstrip(".").strip() for piece in re.split(r"(?<=\.)\s+|;\s*", text))
    return [piece for piece in parts if piece]


def _one(clause: str, context: dict[str, Any]) -> Clause | None:
    """A single clause: a keyword id, a list of atoms, or None when unreadable."""
    keyword = BARE_KEYWORDS.get(clause.strip().rstrip(".").strip().lower())
    if keyword:
        return keyword
    return match_clause(clause, context)


def read_clauses(text: str, context: dict[str, Any]) -> list[tuple[str, Clause]] | None:
    """Every clause in a run of printed text, or None if any one of them is unreadable.

    Each sentence is tried whole before being split on commas, so `Push (1) a nearby creature`
    is one clause while `Mobilize, Swift, Jump` and `(1 Root), Draw (1)` are three and two.

    Every clause is returned with **the sentence it came from**, which is what lets a caller say
    which printed words produced which effect. The sentence rather than the comma-part is the
    unit on purpose: `(1 Root), Draw (1)` is two clauses of one printed sentence, and splitting
    the text there would put half a sentence on a card.
    """
    clauses: list[tuple[str, Clause]] = []
    for sentence in _sentences(text):
        whole = _one(sentence, context)
        if whole is not None:
            clauses.append((sentence, whole))
            continue
        parts = [part.strip() for part in sentence.split(",") if part.strip()]
        if len(parts) < 2:
            return None
        for part in parts:
            piece = _one(part, context)
            if piece is None:
                return None
            clauses.append((sentence, piece))
    return clauses


def printed(clauses: list[tuple[str, Clause]]) -> str:
    """The printed English of the clauses that became ATOMS, in order, as whole sentences.

    Clauses that became card keywords are dropped: a declared keyword is rendered from the
    registry's own localised name, so repeating it in an effect's text would print it twice.
    """
    sentences: list[str] = []
    for sentence, clause in clauses:
        if isinstance(clause, str) or sentence in sentences:
            continue
        sentences.append(sentence)
    return " ".join(sentence.rstrip(".") + "." for sentence in sentences)


def parse_cell(text: str, default_trigger: str, context: dict[str, Any]) -> Parsed:
    """Read one effect cell. `default_trigger` is the column's trigger, per Q30's glyph map."""
    result = Parsed()
    if not text:
        return result

    quick = bool(QUICK.search(text))
    body = QUICK.sub("", text).strip()

    # Whatever was stripped off the front is still PRINTED on the card, so it goes back onto the
    # effect's text. Only the parser needed it gone.
    prefixes = ["(Quick)"] if quick else []

    cost: dict[str, Any] | None = None
    if DECAY_COST.match(body):
        body = DECAY_COST.sub("", body).strip()
        cost = {"decay": {"select": "self"}}
        default_trigger = "ACTIVATED"
        prefixes.append("(Decay)")

    head, tail, trigger, is_symbiosis = body, "", None, False
    found = PREFIX.search(body)
    if found:
        candidate = body[found.end():].strip()
        if candidate:
            head = body[: found.start()].strip().rstrip(",").strip()
            tail, trigger = candidate, TRIGGER_PREFIXES[found.group(1).lower()]
            is_symbiosis = found.group(1).lower() == "symbiosis"

    def unreadable() -> Parsed:
        return Parsed(stubs=[text], notes=result.notes)

    def record(one: dict[str, Any], words: str, lead: str = "") -> None:
        result.effects.append(one)
        result.texts.append(" ".join(part for part in (*prefixes, lead, words) if part))

    if head:
        clauses = read_clauses(head, context)
        if clauses is None:
            return unreadable()
        atoms = [a for _, clause in clauses if not isinstance(clause, str) for a in clause]
        result.keywords += [clause for _, clause in clauses if isinstance(clause, str)]
        if atoms and trigger:
            result.notes.append(MIXED_COLUMN_NOTE)
        if atoms:
            record(effect(
                default_trigger, atoms, once_per_turn=default_trigger == "ACTIVATED",
                quick=quick, cost=cost,
            ), printed(clauses))

    if trigger:
        clauses = read_clauses(tail, context)
        if clauses is None:
            return unreadable()
        # A bare keyword after a trigger prefix belongs to the CARD, not to the trigger -- a flag
        # has no moment, so `Enter: Heal (2), Jump` is an Enter effect and a Jump keyword.
        result.keywords += [clause for _, clause in clauses if isinstance(clause, str)]
        atoms = [a for _, clause in clauses if not isinstance(clause, str) for a in clause]
        if not atoms:
            return unreadable()
        # The trigger word is printed too -- `Frenzy:` is on the card, not just in the data.
        record(effect(
            trigger, atoms, once_per_turn=trigger == "ACTIVATED", quick=quick, cost=cost,
            condition=SYMBIOSIS_CONDITION if is_symbiosis else None,
        ), printed(clauses), lead=body[found.start():found.end()].strip())

    return result
