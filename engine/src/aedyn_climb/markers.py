"""Engine markers written as keyword modifiers.

Three things a card can be that no keyword names: whirled, temporarily summoned, and diving.
Each lasts until the end of a turn, which is precisely what a modifier's `duration` already
expresses -- so rather than adding three fields to `$defs/modifier` for three cards, each is a
modifier carrying one of the words below in its `keyword` slot, and the End Phase undoes them by
reading it.

They are **engine markers, not card keywords.** No card prints one, none is in
`shared/protocol/keywords.json`, and nothing a card can write may ever ask about one -- a
`has_keyword` predicate naming one would fail schema validation against the registry, which is
the check that keeps this honest.
"""

from __future__ import annotations

#: The card is turned around. Whirl lasts until end of turn, and expiry turns it back.
WHIRLED = "WHIRLED"

#: The card was summoned for one turn only (Q51). Expiry removes it from the field, which for a
#: token means it ceases to exist entirely (Q20).
TEMPORARY = "TEMPORARY"

#: The card is diving: untargetable by attacks and effects, and cannot attack, this turn.
DIVING = "DIVING"

ALL = (WHIRLED, TEMPORARY, DIVING)
