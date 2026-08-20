"""The two contexts a selector is evaluated against (Q3).

A selector is answered by **two** things and they can differ:

* the card that **owns** the effect -- it anchors all geometry, and its controller is what `own`
  means;
* the player **resolving** it -- who makes every choice.

Coral Koi-Dragon fires an enemy Craxolobster's Lie in Wait: *you* pick which card takes the
`-1/0/0`, but the candidates are the cards in **Craxolobster's** range. A resolver carrying one
implicit "current card, current player" would collapse those two into one, which is the single
most load-bearing constraint on the effect code.

`shallow` is the other thing carried here, and it is an implementation guard rather than a rule.
A continuously-true PERMANENT effect (Q36) is derived on every read, so asking "does this card
have SYMBIOSIS?" while working out which cards an aura grants SYMBIOSIS to would not terminate.
Keywords are therefore read in two layers: printed and stored first, aura grants on top of that,
with the aura's own selector evaluated against the first layer only. Nothing in the First Set has
one aura granting a keyword another aura reads, so the layering costs nothing today and the
alternative -- a fixpoint -- would be machinery for a card that does not exist.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

State = dict[str, Any]


@dataclass(frozen=True)
class Context:
    #: The game. Read-only for everything in `selectors`, `predicates` and `queries`.
    state: State
    #: The instance that owns the effect being evaluated. `None` only for a board-wide reading
    #: with no card behind it, which is a transformation condition checked before setup finishes.
    source: str | None
    #: The player resolving. Makes the choices, and is who `chooser: resolver` means.
    resolver: int
    #: The triggering event, as `{role: instance_id}` plus whatever the event carries --
    #: `excess_damage` for Breakthrough, and nothing else so far.
    event: dict[str, Any] | None = None
    #: The chain frame, for `bindings` (Q29) and `previous_target` (Q43).
    frame: dict[str, Any] | None = None
    #: True while deriving an aura, to stop the two-layer keyword read from recursing.
    shallow: bool = False

    def own_side(self) -> int:
        """Whose cards `side: own` means. Ownership of the effect, not control of the board:
        `own` is the owning card's controller (effect-model.md)."""
        if self.source is None:
            return self.resolver
        return self.state["instances"][self.source]["controller"]

    def shallowly(self) -> "Context":
        return replace(self, shallow=True)

    def for_source(self, source: str) -> "Context":
        return replace(self, source=source)
