"""What the opponent could answer with, worked out from a view rather than from their hand.

`search.settle` plans a turn as though the opponent PASSES every window they are offered. That is
true far more often than it sounds -- `legal.quick_responses` only ever offers a Quick effect, and
today exactly three cards in the 80-card Aedyn carry one, none of them starters -- but it is not
true always, and an agent that cannot tell the two apart is guessing in both.

**This is card counting, and this game is unusually good at it.** `view.py` redacts three things:
both deck orders, the Aedyn, and the opponent's hand. Everything else is what a physical table
shows -- purchases happen in the open, the Drained and Decay zones are face up, the field is
public, and both hand and deck are countable. So `owned - visible` is an exact unaccounted count
rather than an estimate, and the variance model keeps it small: a 10-card bag that cycles every
two turns resolves its own uncertainty within a couple of turns.

**Ownership comes from the event log, not from the Drained pile.** `market.buy` logs a `buy_card`
event and `view.py` does not redact `event_log`, so what somebody paid for is on the wire exactly
as it is on the table -- including a card bought straight to the top of a deck, which the Drained
pile would never have shown. Reading purchases instead of inferring them is both more accurate and
the more faithful model of a player who was sitting there watching.

**Fed views, never states.** A tracker that reads a hidden zone produces an agent that cheats, and
the balance table then measures the cheat rather than the game. `observe` refuses any document
that is not this seat's view, so that mistake fails loudly instead of quietly winning games.

**A little memory, for the case the log does not cover.** A Quick card that arrives in a Starter
Bag was never bought, so it has no purchase to read; it is counted the first time it is *seen* in
a public zone instead. No starter carries a Quick effect today, which is why the log alone would
pass every test written now and fail the first time one does.

**Reads `quick` off the card data, never a list of card ids.** `design-ladder.md` measures the set
as short of interaction, and this is what more interaction would mean, so the next Quick card must
need no change here.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field as dc_field
from math import comb
from typing import Any

from .. import cards, state as st

State = dict[str, Any]

#: Zones whose contents a player actually OWNS. `observation` and `observation_decay` are
#: deliberately absent: a card sitting unbought in someone's market row already carries their seat
#: in `owner`, and counting it would have the tracker fear a card nobody has paid for. `hand` and
#: `deck` are named for completeness -- neither ever appears in a view.
OWNED_ZONES = ("hand", "deck", "drained", "decay", "field")

_QUICK: dict[str, bool] = {}


def is_quick(card_id: str) -> bool:
    """Whether this card can act in the opponent's turn.

    Cached because it is asked once per instance per decision and the answer is a property of the
    card set rather than of the game.
    """
    if card_id not in _QUICK:
        card = cards.card(card_id)
        _QUICK[card_id] = any(effect["quick"] for effect in (card.get("effects") or []))
    return _QUICK[card_id]


@dataclass(frozen=True)
class Threat:
    """What the opponent might be holding, and how sure we are.

    `chance` asks the honest question -- is *at least one* unaccounted Quick card in hand --
    rather than an expected count, because one Bulwark Shieldfruit answers a strike exactly as
    well as three do. `expected` sits beside it for the trade case, where two answers really are
    worse than one.
    """

    owned: int = 0
    """Quick cards the opponent is known to own -- bought in the open, or seen in a public zone.
    A copy neither source knows about is not counted, so this under-reads rather than over-reads,
    which is the safe direction: an agent that invents threats plays worse than one that misses
    them."""

    visible: int = 0
    """Of those, how many can be pointed at right now: Drained, Decay, or on the field."""

    hand: int = 0
    deck: int = 0

    chance: float = 0.0
    """Probability at least one unaccounted Quick card is in hand, hypergeometrically. The
    unaccounted cards are somewhere in `hand + deck` and nowhere else, which is what makes this a
    calculation rather than a prior."""

    expected: float = 0.0

    cards: tuple[str, ...] = ()
    """Which cards are unaccounted for, with multiplicity, so a caller can go on to ask what each
    of them would DO. That second question is a legality question -- every Fruit needs a Consumer,
    and the Consumer may be the asker's own creature -- and belongs to whoever is doing the
    discounting, not here."""

    @property
    def unaccounted(self) -> int:
        return len(self.cards)

    @property
    def live(self) -> bool:
        """Is an answer possible at all.

        **The cheap gate, and the one worth measuring.** Where this is false the optimistic
        assumption in `search.settle` is not an approximation but a fact, and nothing should be
        discounted for a risk that does not exist.
        """
        return self.unaccounted > 0 and self.hand > 0


def _hidden_count(side: dict[str, Any], zone: str) -> int:
    """A redacted zone is `{"hidden": True, "count": n}`; an unredacted one is still a list."""
    contents = side[zone]
    return contents["count"] if isinstance(contents, dict) else len(contents)


def chance_in_hand(unaccounted: int, hand: int, hidden: int) -> float:
    """P(at least one of `unaccounted` cards is among the `hand` drawn from `hidden`).

    The complement of a hand drawn entirely from the other cards. This is the same shape as the
    variance model: there is no draw luck in this game, only which half of a known pool a known
    card happens to be sitting in.
    """
    if unaccounted <= 0 or hand <= 0 or hidden <= 0:
        return 0.0
    unaccounted = min(unaccounted, hidden)
    safe = hidden - unaccounted
    if hand >= hidden or safe < hand:
        return 1.0
    return 1.0 - comb(safe, hand) / comb(hidden, hand)


@dataclass
class QuickTracker:
    """One seat's running memory of what the opponent can answer with.

    Call `observe` with every view this seat is shown. Doing it on every view rather than once a
    turn is not extra information -- a player at a table watches the whole game -- and it is what
    catches a card that shows up in the Drained pile and is shuffled away again before this seat
    next has a decision.
    """

    seat: int

    _seen: dict[str, str] = dc_field(default_factory=dict)
    """Instance id -> card id, for every Quick card of the opponent's ever shown to this seat.

    Instance ids rather than a bare count because two copies have to be told apart: seeing the
    same Shieldfruit in the Drained pile on three separate turns is one card, not three.
    """

    last: Threat = dc_field(default_factory=Threat)

    def observe(self, view: State) -> Threat:
        """Fold one view into the memory and re-read the threat off it."""
        if view.get("perspective") != self.seat:
            raise ValueError(
                f"QuickTracker(seat={self.seat}) was handed a {view.get('perspective')!r} "
                "document. It may only ever read this seat's own view -- reading the god state "
                "here is how an agent starts cheating.")

        opponent = st.opponent(self.seat)
        here: Counter[str] = Counter()
        for iid, inst in view["instances"].items():
            if inst["owner"] != opponent or inst["zone"] not in OWNED_ZONES:
                continue
            card_id = inst.get("card_id")
            if card_id is None or not is_quick(card_id):
                continue
            self._seen[iid] = card_id
            here[card_id] += 1

        owned = self._owned(view, opponent)
        # Per card id rather than in total: two Shieldfruits with one of them face up in the
        # Drained pile leaves exactly one unaccounted for, and a total would lose that.
        missing: list[str] = []
        for card_id, count in owned.items():
            missing += [card_id] * max(0, count - here[card_id])
        missing.sort()

        side = view["players"][opponent]
        hand = _hidden_count(side, "hand")
        deck = _hidden_count(side, "deck")
        hidden = hand + deck

        self.last = Threat(
            owned=sum(owned.values()),
            visible=sum(here.values()),
            hand=hand,
            deck=deck,
            chance=chance_in_hand(len(missing), hand, hidden),
            expected=(len(missing) * hand / hidden) if hidden else 0.0,
            cards=tuple(missing),
        )
        return self.last

    def _owned(self, view: State, opponent: int) -> Counter[str]:
        """How many copies of each Quick card the opponent has, per card id.

        Two independent sources, and the larger wins rather than the sum, because a bought card is
        also a seen card the moment it hits the Drained pile -- adding them would count it twice.
        Taking the max means each source can only ever make the tracker MORE careful, and a card
        neither source knows about is simply not feared. This under-reads by design: an agent that
        invents threats plays worse than one that misses them.
        """
        bought: Counter[str] = Counter()
        for event in view["event_log"]:
            if event["type"] != "buy_card" or event["player"] != opponent:
                continue
            card_id = event.get("card_id")
            if card_id is not None and is_quick(card_id):
                bought[card_id] += 1

        seen = Counter(self._seen.values())
        return Counter({card_id: max(bought[card_id], seen[card_id])
                        for card_id in set(bought) | set(seen)})
