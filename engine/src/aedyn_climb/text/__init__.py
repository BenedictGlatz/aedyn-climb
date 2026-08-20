"""The text renderer: state in, characters out.

Two rules shape this package, and both are about what comes *after* it.

**Rendering and choosing never mix.** Nothing here reads a decision from anywhere or advances a
game; `board_lines`, `describe` and `render_state` are functions of a state and return strings.
The interactive `play()` loop of the later Phase 4 addendum is then a caller that prints what
these return and asks a person which of `legal_actions` they want -- a thin addition rather than
a rewrite, which is the whole reason the split is written down.

**No hardcoded words** (`CLAUDE.md`'s i18n rule). Every label resolves through `locale.text`.
Glyphs are the exception and deliberately so: a facing arrow, a grid corner and the marker for
an exhausted card are symbols rather than language, and putting `+` in a locale file would
invite somebody to translate it.
"""

from __future__ import annotations

from .actions import describe, describe_all
from .board import board_lines
from .dump import render_action_log, render_state

__all__ = ["board_lines", "describe", "describe_all", "render_state", "render_action_log"]
