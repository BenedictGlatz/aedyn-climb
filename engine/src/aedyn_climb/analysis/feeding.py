"""Did the player feed their own Fruit to the opponent when it bought them nothing?

**A diagnostic, not a rule and not a reward.** Nothing here is fed back into training, nothing here
decides what is legal, and feeding an enemy card stays legal for every Fruit -- Q67's ruling is
consistent across Fruits on purpose and this does not carve an exception into it. All this does is
count the cases where the choice could not possibly have been right.

**Why it exists.** Q67 (`effects/cardflow._root_gains`) pays a Fruit's `GAIN_ROOT` to the
**Consumer's controller**, and its docstring justifies that with "feeding the enemy is a gift, so
the choice prices itself". The premise does not hold: `turn.begin_turn` sets `root = 0` at the top
of every turn and no card in the set reads a player's Root, so Root handed over during your turn is
never spent by anybody. Feeding the enemy is not a gift, it is a bonfire.

In seven recorded self-play games (`client/replays/`, both seats the searching agent) 162 of 808
`EAT_FRUIT` actions fed the actor's own Fruit to an opponent's card, in every case with one of the
actor's own cards also on offer. **86 of those were real plays** -- Vortex Bloom Whirls its
Consumer, Warperry Teleports it, and aiming that at the enemy is the point of the card. **76 could
not have been**: they were Provisions, whose whole text is "gain Root".

**The counts are kept apart because the narrow rule has known false negatives.** `strictly_dominated`
is the conservative reading -- the eaten row is `GAIN_ROOT` and nothing else -- and it is the number
that must reach zero. `root_wasted` is the true one: no atom in the eaten row references the
Consumer at all, so nothing about the feed depended on whose card ate it. That wider rule also
catches Crowngourd (`GAIN_ROOT` + `DRAW`, and the draw pays the resolver either way) and Valorheart
Berries, and it handles Abyssal Tempora exactly -- that card must sometimes be fed to an enemy water
card because `eaten_by` allows no other Consumer, which is a runtime condition rather than a card
shape, and the `with_an_own_option` gate is what tells the two apart.

**Named limitations.** (a) It judges the ROOT and nothing else: a Fruit whose other atoms happen to
favour the enemy is not counted, because "was this play good" is not a question a counter can
answer. (b) It reads `params["amount"]` and treats a non-literal amount as fully paid, which is the
conservative direction -- it can never manufacture a false waste, only miss a real one. (c) The
premise in the second paragraph is a fact about today's rules; if a card is ever printed that reads
an opponent's Root, or if Root is ever carried across turns, every number here becomes meaningless
and this docstring is where that should be caught.

**Costs nothing.** Two dictionary lookups on a decision that is not an `EAT_FRUIT`, and a card-data
read on one that is. No `apply`, no geometry. It can stay switched on when the expensive probes are
switched off.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .. import cards, state as st

State = dict[str, Any]
Action = dict[str, Any]


# --- what a Fruit's eaten row actually says ---------------------------------------------------


def eaten_row(card_id: str) -> dict[str, Any] | None:
    """The effect that EATING this Fruit runs, or `None` when it has none.

    The first activated row, matching `activation.fruit_effect_index` -- which is the definition
    the engine itself uses, so this cannot drift from what actually resolves. Asking that function
    directly would need a live instance, and this has to answer for a card id.

    **Not every printed row, and that matters.** Enigma Berries prints a second activated row
    (`GAIN_ROOT: 6`, paid for with a decay) that eating never runs. A derivation that scanned the
    whole card would read that row's atoms as part of the feed and judge the card wrongly.

    **Fruits only, and the type check is not decoration.** Five creatures -- Chomper, Craxolobster,
    Feastweaver, Inferno Phoenix, Razorback Boar -- print an `ON_EXHAUST` row whose only atom is
    `GAIN_ROOT`, so without this they would answer `is_root_only` with a confident yes and a
    caller would be told that exhausting one is a dominated feed. Nothing is eaten but a Fruit, so
    there is no honest row to return for anything else.
    """
    if not cards.is_type(card_id, "fruit"):
        return None
    for effect in cards.effects(card_id):
        if effect["trigger"] in ("ACTIVATED", "ON_EXHAUST"):
            return effect
    return None


def references_consumer(row: dict[str, Any] | None) -> bool:
    """Does anything in this row name the Consumer -- so that WHO eats it changes what happens.

    A recursive scan rather than a check for `target["select"] == "consumer"`. All eleven cards
    that mention the Consumer today write it that shallow way, but `effect-model.md`'s selector
    grammar also allows it inside a `where` (`{in_range_of: "consumer"}`) and inside `params`
    (a destination, a source). A shallow check would read the first such card as pure economy and
    silently start calling a real decision a blunder.
    """
    if row is None:
        return False
    return _mentions(row.get("atoms", []), "consumer")


def _mentions(node: Any, needle: str) -> bool:
    if isinstance(node, str):
        return node == needle
    if isinstance(node, dict):
        return any(_mentions(value, needle) for value in node.values())
    if isinstance(node, list):
        return any(_mentions(item, needle) for item in node)
    return False


def is_root_only(card_id: str) -> bool:
    """The conservative reading: eating this does nothing but make Root.

    Over the current set this is exactly the four `provisions_*`. That is a **derivation**, not a
    list -- a fifth such card would join it with no edit here, which is the rule
    `analysis/quick_threat.py` states for reading card data rather than card ids.
    """
    row = eaten_row(card_id)
    if row is None or references_consumer(row):
        return False
    atoms = row["atoms"]
    return bool(atoms) and all(atom["effect"] == "GAIN_ROOT" for atom in atoms)


def root_to_actor(state: State, fruit: str, consumer: str, player: int) -> int:
    """How much Root the player eating this Fruit actually receives.

    Re-derives `effects/cardflow._root_gains` rather than calling it: that function needs a live
    `Context` and a chain frame, and a scorer looking at an offer has neither. The rule it
    re-derives is one line -- the resolver when the atom says `to: resolver`, otherwise the
    Consumer's controller (Q67) -- and `test_feeding.py` pins the two together.

    A non-literal `amount` (a future `queries` expression) is counted as fully paid to the actor.
    Conservative on purpose: it can only ever hide a waste, never invent one.
    """
    row = eaten_row(st.card_id(state, fruit))
    if row is None:
        return 0
    eater = st.instance(state, consumer)["controller"]
    total = 0
    for atom in row["atoms"]:
        if atom["effect"] != "GAIN_ROOT":
            continue
        params = atom.get("params") or {}
        payee = player if params.get("to") == "resolver" else eater
        amount = params.get("amount")
        if not isinstance(amount, int):
            total += 1 if payee == player else 0
            continue
        total += amount if payee == player else 0
    return total


def own_consumer_offered(legal: list[Action], state: State, fruit: str, player: int) -> bool:
    """Was one of the player's OWN cards also on offer to eat this Fruit?

    Read off the offer table the caller already holds rather than re-derived, so this asks exactly
    what the policy was choosing among. It is what makes Abyssal Tempora exact: that card's
    `eaten_by` can leave an enemy water creature as the only eligible Consumer in the game, and
    feeding it there is then forced rather than wasteful.
    """
    for entry in legal:
        action = entry["action"]
        if action["type"] != "EAT_FRUIT" or action["fruit"] != fruit:
            continue
        if st.instance(state, action["consumer"])["controller"] == player:
            return True
    return False


# --- the probe --------------------------------------------------------------------------------


@dataclass
class FeedProbe:
    """Counts across one match, or across many when they are added together."""

    feeds: int = 0
    """`EAT_FRUIT` actions seen."""

    to_the_enemy: int = 0
    """...where the Consumer was one of the opponent's cards."""

    with_an_own_option: int = 0
    """...and one of the actor's own cards was on offer for the same Fruit."""

    strictly_dominated: int = 0
    """...and the Fruit's eaten row is `GAIN_ROOT` and nothing else. **This must reach zero.**"""

    root_wasted: int = 0
    """...and nothing in the eaten row referenced the Consumer. The wider, truer rule."""

    root_forfeited: int = 0
    """Root the actor could have had and did not, summed over `root_wasted` feeds."""

    first_feed: dict[str, Any] | None = None
    """The first dominated feed, so a replay can be opened at it."""

    def watch(self, state: State, legal: list[Action], chosen: Action) -> None:
        """Look at one decision, before it is applied. Same contract as its two siblings.

        No deferral: unlike a lethal, a feed is settled the instant it is chosen -- the Fruit is
        gone and the Root has landed on somebody. There is no later action in the turn that could
        make it right.
        """
        action = chosen["action"]
        if action["type"] != "EAT_FRUIT":
            return
        self.feeds += 1

        player = chosen["player"]
        fruit, consumer = action["fruit"], action["consumer"]
        if st.instance(state, consumer)["controller"] == player:
            return
        self.to_the_enemy += 1

        if not own_consumer_offered(legal, state, fruit, player):
            return
        self.with_an_own_option += 1

        card_id = st.card_id(state, fruit)
        if not references_consumer(eaten_row(card_id)):
            self.root_wasted += 1
            self.root_forfeited += _forfeited(state, fruit, consumer, player)
        if is_root_only(card_id):
            self.strictly_dominated += 1
            if self.first_feed is None:
                self.first_feed = {
                    "turn": state["turn"],
                    "player": player,
                    "fruit": card_id,
                    "fed_to": st.card_id(state, consumer),
                    "root_forfeited": _forfeited(state, fruit, consumer, player),
                }

    def add(self, other: "FeedProbe") -> None:
        self.feeds += other.feeds
        self.to_the_enemy += other.to_the_enemy
        self.with_an_own_option += other.with_an_own_option
        self.strictly_dominated += other.strictly_dominated
        self.root_wasted += other.root_wasted
        self.root_forfeited += other.root_forfeited
        if self.first_feed is None:
            self.first_feed = other.first_feed

    def summary(self) -> dict[str, Any]:
        """A plain dict, so it crosses a process boundary with the rest of a match record."""
        return {
            "feeds": self.feeds,
            "to_the_enemy": self.to_the_enemy,
            "with_an_own_option": self.with_an_own_option,
            "strictly_dominated": self.strictly_dominated,
            "root_wasted": self.root_wasted,
            "root_forfeited": self.root_forfeited,
            "first_feed": self.first_feed,
        }


def _forfeited(state: State, fruit: str, consumer: str, player: int) -> int:
    """What feeding an own card would have paid, minus what this feed paid."""
    row = eaten_row(st.card_id(state, fruit))
    if row is None:
        return 0
    whole = sum((atom.get("params") or {}).get("amount", 0)
                for atom in row["atoms"] if atom["effect"] == "GAIN_ROOT"
                and isinstance((atom.get("params") or {}).get("amount"), int))
    return max(0, whole - root_to_actor(state, fruit, consumer, player))


def merge(summaries: Any) -> FeedProbe:
    """Add up the per-match dicts `summary()` produced."""
    total = FeedProbe()
    for summary in summaries:
        if not summary:
            continue
        total.add(FeedProbe(
            feeds=int(summary.get("feeds", 0)),
            to_the_enemy=int(summary.get("to_the_enemy", 0)),
            with_an_own_option=int(summary.get("with_an_own_option", 0)),
            strictly_dominated=int(summary.get("strictly_dominated", 0)),
            root_wasted=int(summary.get("root_wasted", 0)),
            root_forfeited=int(summary.get("root_forfeited", 0)),
            first_feed=summary.get("first_feed")))
    return total


def report(total: FeedProbe) -> str:
    """The paragraph the evaluation prints. Says what the number means, because "fed the enemy"
    sounds like a blunder and for most Fruits it is a plan."""
    if not total.feeds:
        return "feeding: no Fruit was ever eaten"
    lines = [f"feeding: {total.to_the_enemy}/{total.feeds} Fruits were fed to an enemy card, "
             f"{total.with_an_own_option} of them with one of the actor's own cards also on offer "
             f"(most are real plays -- a Fruit that acts on its Consumer is aimed at the enemy on "
             f"purpose)"]
    lines.append(f"  dominated: {total.strictly_dominated} fed a Fruit whose only payoff is Root "
                 f"the actor then did not receive; {total.root_wasted} more broadly had nothing in "
                 f"the eaten row that referenced the Consumer at all, forfeiting "
                 f"{total.root_forfeited} Root to an opponent who cannot spend it")
    if total.first_feed:
        first = total.first_feed
        lines.append(f"  first: turn {first['turn']}, p{first['player']} fed {first['fruit']} to "
                     f"{first['fed_to']} for -{first['root_forfeited']} Root")
    return "\n".join(lines)
