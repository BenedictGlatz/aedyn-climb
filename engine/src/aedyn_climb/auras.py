"""Deriving the continuous effects, on every read.

**A `PERMANENT` effect is never stored.** Q36 made a static effect *continuously true*: walk a
second Symbiosis creature next door and the grant is live immediately; walk it away and the grant
is gone. Storing one would mean maintaining it, and maintaining it is exactly the bookkeeping the
ruling refused -- so the whole field is re-read whenever anything asks what a card currently is.
That split is why protocol 2.1 needed four new modifier slots rather than fourteen.

The field holds a dozen cards at most, which is what makes re-reading it cheap enough to be the
simple answer rather than the naive one.

**Keywords are read in two layers**, and this module is why. Asking "does this card have
Symbiosis?" while working out which cards an aura grants Symbiosis *to* would not terminate, so an
aura's own selector is evaluated `shallow` -- against printed and stored keywords only. Nothing in
the First Set has one aura granting a keyword another aura reads, so the layering costs nothing
today and the alternative, a fixpoint, would be machinery for a card that does not exist.
"""

from __future__ import annotations

from typing import Any, Iterator

from . import cards, state as st
from .context import Context

State = dict[str, Any]


#: Atoms that describe a lasting state rather than an event. Only these are read as auras when
#: they sit on a PERMANENT effect; everything else on a PERMANENT row happens, and happens once.
_AURA_ATOMS = frozenset({
    "GRANT_KEYWORD", "GRANT_EFFECT", "MODIFY_STATS", "MODIFY_EFFECT",
    "EXTEND_RANGE", "EXTRA_ATTACKS", "ABSORB", "PREVENT_SUMMON",
})


def of_kind(state: State, atom_effect: str, shallow: bool) -> Iterator[tuple[str, dict[str, Any]]]:
    """Every live aura atom of one kind, as `(owning instance, atom)`.

    An aura comes off a card on the field whose PERMANENT effect's condition currently holds. An
    exhausted card keeps its auras: Q32 says an exhausted card projects no *range*, which is a
    statement about geometry and not about everything a card does.
    """
    if shallow:
        return
    from . import queries  # deferred: queries reads effective stats for `stat_of`

    for iid, _inst in list(st.field(state)):
        for effect in cards.effects(st.card_id(state, iid)):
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


def targets(state: State, owner: str, atom: dict[str, Any]) -> list[str]:
    """Which cards this aura currently reaches. Evaluated `shallow`, which is the whole guard --
    see the note on the two layers above."""
    from . import selectors  # deferred: selectors reads keywords, which reads this module

    context = Context(state=state, source=owner,
                      resolver=st.controlled_by(state, owner)).shallowly()
    return selectors.candidates(atom["target"], context)


def hits(state: State, iid: str, atom_effect: str,
         shallow: bool) -> Iterator[tuple[str, dict[str, Any]]]:
    """The auras of one kind that are currently on `iid`."""
    for owner, atom in of_kind(state, atom_effect, shallow):
        if iid in targets(state, owner, atom):
            yield owner, atom
