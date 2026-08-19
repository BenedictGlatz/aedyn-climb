"""Phase 1d: turn `project_management/Stat Analysis.xlsx` into card JSON.

The sheet is authoritative (Q16), so this package *imports* rather than reconciles. It is
deliberately split across small modules because the three hard parts -- reading the sheet,
decoding the ASCII attack art, and parsing printed effect text -- fail in completely different
ways and want to be tested separately.

The one rule that outranks the others: **never guess**. Anything the parsers cannot read
becomes a `$todo` stub on the card rather than a plausible-looking effect record, because a
wrong effect that validates is far more expensive than a missing one that is labelled.
"""
