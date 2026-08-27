# The effect model

Settled in Phase 1c. The contract is [`card_schema.json`](../protocol/card_schema.json); the
canonical keyword expansions are [`effect_shapes.json`](../protocol/effect_shapes.json); the
words every enum uses live in [`keywords.json`](../protocol/keywords.json) under
`vocabularies`. This file is the reasoning — why the shapes are these shapes.

Everything here is modelling: how a card is *encoded*. The rules it models are in
[`rules_overview.md`](rules_overview.md) and [`rules_in_depth.md`](rules_in_depth.md), and the
argument behind each ruling is in [`closed-questions.md`](../../project_management/closed-questions.md); where a shape
exists because of a ruling, the question number is cited.

Phase 1d moved the rest of the card-modelling decisions here out of `CLAUDE.md`, which now
carries only architecture. So this file covers the whole of how a card is written down: the
schema shape, the selector, attack patterns, and what the printed frame can and cannot say.

---

## One sentence

A card is a list of **effects**; an effect is `{trigger, condition, cost, atoms}`; an atom is
`{effect, target, params}`; and **`target` is a selector**, which is the piece 1c existed to
design.

Nothing else was added. The seven keywords the roadmap named as the exit criterion — Symbiosis,
Lie in Wait, Conqueror, Breakthrough, Frenzy, Strike, Enter — are all written in exactly that
shape in `effect_shapes.json`, each transcribed from a printed card, and a test validates them
against the same `$defs/effect` the cards use.

---

## The selector

```json
{ "select": "all", "of": "card", "side": "any",
  "where": { "nearby": "self", "has_keyword": "SYMBIOSIS" } }
```

`select` is the shape of the answer, not a filter:

| `select` | Means |
|---|---|
| `none` | the atom has no target (`Gain 1 Root`, `Draw (2)`) |
| `self` | the card the effect is printed on |
| `consumer` | the card this Fruit is set on. Always exists — Q11 makes it a property of `type: fruit` |
| `event` | one participant of the trigger that fired; needs a `role` — `intruder`, `defender`, `victim`, `attacker`, or `source` for the card whose keyword fired |
| `one` | the resolving player chooses one of the matches |
| `all` | every match |
| `exactly` / `up_to` | N of the matches, with `count` |

The four filtered modes must state `of` and `side`. Leaving either out would make the widest
possible reading the silent default, which is how a card ends up meaning something nobody
authored.

**`where` is a closed vocabulary of predicates, ANDed** — except inside `any_of`, which is the
OR, added by Q48 for the one card that needs one. Two predicates are **geometric**, and geometry is
always read off a card, never off a bare tile:

- `nearby: self` — the eight neighbouring tiles of the anchor, never the anchor itself. This is
  why "another Symbiosis card nearby" needs no not-self predicate.
- `in_range_of: self` — inside the anchor's attack pattern. An exhausted card projects no range
  (Q32), so an exhausted anchor matches nothing.

`in_range_of` also takes a **selector** instead of an anchor (Q47), for the two cards whose
geometry is read off a *set* of other cards — see below.

### The two contexts (Q3)

A selector is evaluated against **two** things, and they can differ:

- the card that **owns** the effect — anchors all geometry, and decides which side is `own`;
- the player **resolving** it — makes every choice.

Coral Koi-Dragon fires an enemy Craxolobster's Lie in Wait: *you* pick which card takes the
`-1/0/0`, but the candidates are the cards in **Craxolobster's** range. A resolver carrying one
implicit "current card, current player" context cannot express this, which is the single most
load-bearing constraint on the engine's effect code.

`side` follows ownership, not control — `own` means the owning card's controller. No card in the
set currently depends on that (Craxolobster's selector is `side: any`), so it is a consistency
call rather than an observed rule: geometry comes from the owner, and splitting side away from
geometry would mean two rules where one does.

**The printed text decides `side`.** One rule, no exceptions in the set, and a test pins it:

| The row says | `side` |
|---|---|
| "**your** mountain-creatures", "one of **your** drained cards" | `own` |
| "**all** nearby cards", "**a** card in range", "Lie in Wait effects" — unqualified | `any` |
| "a creature of **your opponent**" | `enemy` |

Eery doubles *everyone's* Lie in Wait and Thunderstorm Behemoth doubles only yours, and the two
are the same shape — a board-wide permanent keyword-doubler — so the only thing that can tell
them apart is what they print. Behemoth used to say "all" while its data said `own`, which was
the single exception; fixing the **text** rather than the data is what left one rule standing.

A self-target is the one thing exempt: `where: {is_self: true}` is your own card by
construction, and Butch does not say "your Butch".

### `event` roles

| Trigger | Role available |
|---|---|
| `ON_STRIKE`, `ON_DAMAGE_DEALT` | `defender` |
| `ON_KILL`, `ON_DRAIN` | `victim` |
| `ON_ENEMY_ENTERS_RANGE` | `intruder` |
| `ON_DAMAGED` | `attacker` |

Coralwhipper's *"Strike: Exhaust the attacked creature"* is `{select: "event", role: "defender"}`.
Without roles it would have needed a bespoke "the attacked card" keyword, and so would Frenzy's
victim, and the model would grow one field per trigger.

---

## Numbers may be queries (Q4, Q29)

Any `int` is either a literal or exactly one query object, evaluated once per resolution and
bound for that resolution. The vocabulary is **closed** so the Phase 6 feature vector stays
fixed-width; 1c added two shapes to 1b's two:

| Query | Reads |
|---|---|
| `count_of` | the size of a selector's result — Inferno Phoenix's attack count |
| `count_of_events` | how many times something happened, `scope: turn` or `game` |
| `stat_of` | one stat of one card — added for the HP transformation condition |
| `value_of` | a number the triggering event carries — added for Breakthrough's excess damage |

`count_of_events` gained a `scope`, because a transformation condition asks about the whole game
("when you get a 7+ card from the Observation") while everything else asks about this turn.

---

## Conditions are one shape (`compare`)

The same grammar serves an effect's `condition` and a Harvester's `transformation.condition`.
There is deliberately **no** `stat_at_most` — with `stat_of` in the query vocabulary it would be
a second way to say a thing `compare` already says.

All four printed transformation conditions come out of it, which is the evidence that it is the
right shape:

| Harvester | Printed | Shape |
|---|---|---|
| Nobb | HP is 3 or less | `stat_of(hp, self) at_most 3` |
| Tharo | get a 7+ card from the Observation | `count_of_events(buy_card, game, cost_at_least 7) at_least 1` |
| Ember | 3+ Symbiosis cards nearby | `count_of(nearby Symbiosis) at_least 3` |
| Marco | the enemy Harvester does so too | `count_of(enemy harvesters where transformed) at_least 1` |

Marco's reads **board state**, not an event. That is what lets the state-based check re-run until
the board is stable, as `CLAUDE.md` requires, instead of chasing a transformation event that has
already passed.

Two non-comparison forms exist: `is_active_player` (Conqueror's *"during your turn"*) and
`all_of` / `any_of` for nesting.

---

## Where a keyword lives on a card

Two places, decided by whether the keyword takes a payload:

- **`keywords: ["CONQUEROR", "TAUNT"]`** — the bare word. The card gains the keyword's canonical
  effect from `effect_shapes.json`, or, for a flag like Taunt, a rule the legality code reads.
- **`effects: [...]`** — a keyword printed *with* an effect after it (`Strike: …`, `Frenzy: …`,
  `Symbiosis: …`, `Lie in Wait: …`) is written out as an effect record with that keyword's
  trigger. The payload is the atoms.

So `Strike: Exhaust the attacked creature` and the bare word `Conqueror` are the same kind of
object; only the printing differs.

### Not everything is an effect, and that is not a special case

Taunt, Fly, Swift, Blind Spot and Venomous have no shape in `effect_shapes.json` and need none.
They are flags the legality, movement or combat code reads — Taunt *removes attack targets from
`legal_actions`*; it never happens at a moment. Forcing them into a trigger would be a lie about
when they occur. The registry already distinguishes them by `kind`.

Conqueror and Breakthrough went the other way, and are worth the contrast: both print as bare
words on a frame, but both do describe a moment, so both became triggers (`ON_DRAIN`,
`ON_DAMAGE_DEALT`). Conqueror needed a `MOVE` atom that no movement keyword covered — Jump, Fly,
Teleport, Push and Swap are all *how* something moves, and "onto the tile it just vacated" is a
destination.

### One thing OR another, and the card that is its own target (Q48)

Both Butch forms whirl *"Butch or a card in range"*, and the two forms differ by exactly the word
in the middle — which is the whole reason the transformation is worth taking, so it has to live in
the data and not only in the printed sentence.

Two additions carried it, and each answers a different half:

**`any_of` inside `where`** — the OR 1c deferred with "there is no OR yet because no card needs
one". Spelled like the condition grammar's existing `any_of` on purpose: one idea in two places
rather than a new one. Predicates outside it still AND with the result.

**`is_self` as a predicate** — the owning card, as something a filter can *narrow to* rather than
a mode that *selects* it. `select: "self"` names the same card, and the two do not replace each
other:

| | `select: "self"` | `where: {is_self: true}` |
|---|---|---|
| How many | always exactly this card | however many the `select` says — including `up_to`, so zero |
| Combinable | no | yes, with `any_of` and with the other predicates |
| Use it for | a mandatory self-target | an optional or alternative one |

Which gives:

```json
// base — EITHER, so exactly one out of the union
{"select": "exactly", "count": 1, "of": "card", "side": "any",
 "where": {"any_of": [{"is_self": true}, {"in_range_of": "self"}]}}

// Root-Induced — AND/OR, so two independent optional targets
{"select": "up_to", "count": 1, "of": "card", "side": "own", "where": {"is_self": true}}
{"select": "up_to", "count": 1, "of": "card", "side": "any", "where": {"in_range_of": "self"}}
```

**The two-atom split is load-bearing.** `up_to: 2` over the same union would let the Root-Induced
form whirl *two cards in range*, which the card does not say. One slot per candidate set is what
makes it "one of each, either or both".

The underlying reason none of this was expressible before: `in_range_of: self` **excludes** the
anchor, because a card is not inside its own attack pattern. "Butch or a card in range" is two
disjoint candidate sets, and no amount of ANDing joins them.

### Geometry read off other cards (Q47)

`in_range_of` took an anchor: `self`, `consumer`, `event`. Two cards have no anchor, because
their geometry is a **function of the board** rather than something printed on them:

| Card | Prints | Wants |
|---|---|---|
| Temporal Shifter | "move to a tile in range of your Forest cards" | a **destination** inside that union |
| Rayguard Beetle | "may attack in range of your Beetles" | its **whole attack range**, borrowed |

One change served both: `in_range_of` accepts a selector, and the ranges its cards project are
**unioned**. Q32 applies per lender — an exhausted Beetle projects no range and so lends none.

Two smaller pieces followed:

- **`chosen_tile` may carry a `where`**, over a tiny `tile_where` vocabulary of the two geometric
  predicates. Not the card `where`: a tile has no faction, keyword or cost, and reusing that one
  would let a card ask a tile whether it is exhausted. The predicates they *do* share mean the
  same thing about a tile as about a card standing on it, which is the check the question asked
  for. Only `chosen_tile` takes it — the other two locations each name one tile, so there is
  nothing to narrow.
- **`EXTEND_RANGE`** for Rayguard, whose Range cell is blank on purpose (Q52). It **adds** the
  lent union to the card's own pattern rather than replacing it, so a card with no pattern ends
  up with exactly the lent one, and a card that had one would keep it.

### A number the player picks (Q49)

Four of the five dynamic values read the board. `choose` asks the **player**:

```json
{"choose": {"min": 0}}
```

Apex Ibex is the only user. *"Draw (X), then X cards in your hand decay"* — you draw as many as
you like and decay the same number, so X is a decision rather than a reading, which is why
nothing on the card says what it counts. `min: 0` is written out because declining is a real
option; no `max` is printed, so what can actually be drawn is a legality question, the same
division of labour that puts `eaten_by` on the card and the eating rule in the legality code.

**This makes Q29 load-bearing.** "A value binds once per resolution" was a convenience while
every X was a board read — the second read would usually give the same answer anyway. With a
choice it is the rule that makes the card work: two bindings would be two different numbers, and
"draw 5, decay 2" is not what the card says. The two mentions are written as the same expression
and bound once.

### Granting a whole effect (Q45)

`GRANT_KEYWORD` hands out a flag. `GRANT_EFFECT` hands out a **triggered effect**, with a trigger,
a target and params of its own — Dan Root-Induced's *"your Forest creatures gain: Strike:
+1/0/0"*, which is his entire payload after transforming.

The granted record is an **`effect_shape`**: the effect record *without* `text_key`. That split is
the interesting part. A `text_key` is a claim on a printed row, and a granted effect has no row —
the granting card's row is what prints it. The same distinction covers the canonical keyword
expansions in `effect_shapes.json`, which are templates rather than rows, so one split serves
both.

1c had already made effects addressable operands so `MODIFY_EFFECT` and `TRIGGER_EFFECT` could
name them. This is the third thing that takes an effect as an argument, and the first that
*creates* one somewhere else.

### A trigger on the summon step (Q46)

`ON_SUMMON` fires when its controller plays a creature, repeatedly within a turn. Ricon's *"each
time you play a creature, drain a card from your hand"* is its only user, and it is a **cost
attached to summoning** rather than a bonus — which is why Ricon Root-Induced, having lost it, is
effectless on purpose (Q34).

Like every trigger but `ON_KEYWORD_TRIGGERED` it is a bare word and takes no parameter: a trigger
fires for the events of the card that carries it, so "each time **you** play a creature" needs
nothing said out loud.

### A condition that has to wait for an earlier atom (Q43)

An effect's `condition` is checked **before any of it resolves**, so it cannot see what an atom
chose. Thunderhoove's *"let any drained card decay. If it was a Mountain card: Draw (1)"* needs
the test taken afterwards, so an atom may carry a `condition` of its own — same grammar, no new
condition kind.

The three cards Q43 named turned out to be three different mechanisms, which is why the atom
condition alone would not have finished any of them:

| Card | Reads | Needed |
|---|---|---|
| Thunderhoove | the card the previous atom decayed | atom `condition` + `{select: "previous_target"}` |
| Crowngourd | whether the Consumer triggered Conqueror this turn | atom `condition` + `count_of_events` gaining `keyword` and `by` |
| Granite Magora | the card it just damaged | **no atom condition at all** — `ON_DAMAGE_DEALT` with an ordinary effect condition |

**`where` was relaxed onto the unfiltered selectors.** `of` and `side` are how candidates are
*found*; `where` narrows whatever was already picked out. So
`{select: "previous_target", where: {faction: "mountain"}}` asks *was it a Mountain card*, and
`{select: "event", role: "victim", where: {type: "harvester"}}` asks *was the thing I damaged a
Harvester* — both counted with `count_of` and compared, rather than by inventing a `matches`
condition that would be a second way to say one thing.

**`count_of_events` gained `keyword` and `by`.** `where` filters the card an event was *about* —
Doralu's transformation counts cards bought at cost 7+ — while `by` names the card that *did* it.
Crowngourd needs Conqueror triggered **by the Consumer**, and `where: {has_keyword: "CONQUEROR"}`
says something else entirely: a card that merely *has* Conqueror may have triggered anything.

**Granite Magora moved rows.** The spreadsheet had it in the once-per-turn column, but nothing
about *"if this card damages Harvesters"* is activated, so it is a trigger and prints under the ∞.
Q30 already established the frame's glyph outranks the column the text landed in.

### An effect the opponent resolves (Q44)

*"Your opponent has to drain one of his creatures on the field."* The 1c two-context rule already
separates the card that owns an effect from the player resolving it, but it was written for the
opposite direction — Coral Koi-Dragon, where *you* fire someone else's effect. Timid Megalodon is
your effect, their creatures, **their choice**.

A selector may therefore carry `chooser`:

```json
{"select": "one", "of": "creature", "side": "enemy",
 "chooser": "opponent", "where": {"zone": "field"}}
```

`side` says whose cards are eligible; `chooser` says who points at one. They agree on every card
in the set but this one, which is why omitting `chooser` means the resolving player and why no
card ever writes `"resolver"` out. It is allowed only on `one`, `exactly` and `up_to` — `all`
takes every match and nobody chooses anything.

### An effect that changes what a later action does (Q42)

*"Put the next card you acquire on top of your deck."* The effect resolves now and alters an
action that has not happened yet — the only thing in the set that has to.

It needed **no new atom and no pending-effect machinery**. Mobilize already means precisely "when
you take this from the Observation, it goes on top of your deck instead of into the Drained
Zone", so all three cards are the same thing:

```json
{"effect": "GRANT_KEYWORD", "target": {"select": "next_acquired"},
 "params": {"keyword": "MOBILIZE", "duration": "END_OF_TURN"}}
```

`next_acquired` is the one selector naming a card that **does not exist yet**: the next card the
resolving player takes from the Observation, bought or free. It is deliberately *acquired* and
not *bought* — Rayguard Beetle's Observe is free and still counts.

Two things fall out of it:

- **Rayguard Beetle needs no back-reference.** Its "Observe one card for free and put it on top
  of your deck" puts the grant **before** the Observe in the atom list, so the grant is
  forward-looking and lands on the card the Observe acquires. Ordering it the other way would
  have needed an atom that reads what the atom before it did, which is Q43's problem and not one
  worth borrowing.
- **The grant is bounded to the turn**, including on Trunkswinging Prowler, which prints no
  bound. Valorheart Berries prints "this turn", and an unbounded pending effect is exactly the
  bookkeeping no table would actually do — the physical-playability constraint deciding a
  modelling question rather than a rules one.

### Saying what cannot happen (Q41)

Three cards print a prohibition, and they turned out to be three different things rather than one
missing atom. No general `RESTRICT` was invented, and the evidence for not inventing one is that
each dissolved into something the model already had:

| Card | Prints | Modelled as |
|---|---|---|
| Crimson Nightstalker | "Lie in Wait doesn't trigger this turn" | `MODIFY_EFFECT` with `repeat: 0` — Q2 made that param a repeat count, and zero repetitions *is* a suppression |
| Granite Magora | "your creatures don't take damage this turn" | `ABSORB` over all your creatures, with a duration. An omitted `amount` already meant "all of it" |
| Abyssal Tempora | "can only be eaten by blue cards" | **not an effect at all** — `eaten_by`, an eligibility rule the legality code reads |
| Dan | "can't summon until end of turn after using this effect" | `PREVENT_SUMMON`, the one genuinely new thing |

**`eaten_by` is a `where`, not a bespoke field.** `where` is already the language for *what kind
of card is this*, so one field answers faction, type, tribe, keyword and cost at once — a Fruit
only a Harvester may eat is `{"type": "harvester"}`, one only a Beetle may eat is
`{"tribe": "beetle"}`, with no new vocabulary. It is `null` on the sixteen Fruits anyone may eat
and stated either way, so a restriction cannot be lost by omission. It says nothing about *side*,
because a Consumer may be the opponent's card and a restriction names a kind, not an owner.

**`PREVENT_SUMMON` targets a card, not a player**, because the summon step belongs to the
Harvester: `{select: "self"}` says *this Harvester cannot summon*, which is what Dan means. It is
deliberately narrow — one prohibition, one atom — and generalises when a second card prohibits a
second thing, not before.

### Watching another effect fire (Q40)

Every trigger but one names a **board event**. `ON_KEYWORD_TRIGGERED` names *another effect
firing*: Doralu's "after a creature triggers Conqueror, it may attack again", Turtle Lion's "if a
Lie in Wait effect triggers, deal 1 damage to any card."

It is the only trigger that takes a parameter, so an effect may carry `trigger_params`:

```json
{"trigger": "ON_KEYWORD_TRIGGERED",
 "trigger_params": {"keyword": "CONQUEROR", "side": "own"}}
```

Three things this settles, each of which would otherwise be a special case per card:

- **`side` is required**, for the same reason a filtered selector must state one. Whose Conqueror
  is not a detail a card may leave to the widest reading — Doralu watches `own`, because handing
  the opponent's conquering creature a second attack would be a card that harms its owner, while
  Turtle Lion watches `any`, which is what the registry note on Lie in Wait already said it did.
- **`role: "source"`** joined the event roles: the card whose keyword fired. Doralu gives the
  extra attack to *that* creature, not to itself, and none of `intruder`, `defender`, `victim` or
  `attacker` names it — Conqueror fires on a drain, which need not have come from an attack.
- **The schema ties the parameter to the trigger**, both ways: an `ON_KEYWORD_TRIGGERED` effect
  without `trigger_params` says nothing about what it watches, and any other trigger carrying one
  is claiming a watch it cannot perform.

The engine already had to treat a keyword firing as an observable event — the query vocabulary
has carried `count_of_events {event: "keyword_triggered"}` since 1c. This is the trigger half of
the same idea, and it prints in the **permanent** row: nothing is activated, the card simply
watches.

---

## Costs (Q5)

`cost` is explicit on every effect, `null` where free. Four kinds: `root` (no card has one —
Nobb's Teleport was transcribed with one in 1b and that was a misreading of the frame's white
`(1)` glyph), plus `exhaust`, `drain` and `decay`, each a selector whose cards are spent.

`decay` was added in 1d for the five cards printing `(Decay):` in front of an effect. Reading it
as a cost also forces the effect to be `ACTIVATED` rather than `ON_EXHAUST`, since decaying
**replaces** exhausting rather than accompanying it (Q39). It still prints in the frame's third
row, with its own glyph — see the frame rows below, where the price and not the trigger is what
decides. The cost is part of the
activation — an effect with no
legal target is not activatable, so a cost is never paid into a fizzle and refunds never arise.
Costs resolve before the atoms, so what a cost consumed is already gone when they run. A cost may
name **either side's** cards.

A cost only sits on `ACTIVATED` or `ON_EXHAUST`, because a price needs a window in which someone
decides to pay it. The schema enforces that.

---

## What 1c deliberately left small

- `location` had two values, `vacated_tile` and `chosen_tile`. **1d added `in_front_of`**,
  which takes a selector — Chronowraith's teleport lands in front of the *enemy* creature you
  pick, in that creature's orientation, and a location without a selector could not say which.
- The `event` vocabulary has three entries, all evidenced by a printed card. 1d extends it when a
  card demands it — an open vocabulary would defeat the fixed-width point.
- `where` has no `or`, and no numeric comparison beyond `cost_at_most` / `cost_at_least`.

Each of these is additive. None of them changes the shape of an effect, which is the thing that
had to be right before 145 rows got imported on top of it — and none of them did change when they
were extended in 1d, which is the evidence the shape was right.

1d added three more small things for the same reason, each forced by a real card: `quick` on an
effect (three Fruits print it, and `rules_overview.md` already defined a Quick effect),
`GRANT_KEYWORD` as the twin of `MODIFY_STATS` (five cards hand out a keyword where nine hand out
stats), and `UNTIL_YOUR_NEXT_TURN` in the duration enum, which `MODIFY_STATS` had listed in its
own registry note since 1a while the enum only ever carried two values.

---

## The card record

One schema for every card, in [`card_schema.json`](../protocol/card_schema.json), with a
`source` field (`"starter" | "aedyn"`) rather than two types.

The evidence is Chomper: a starter creature with 2 attack, 2 HP, 0 movement, Conqueror, Taunt and
an exhaust effect producing Root — structurally identical to an Aedyn creature apart from having
no cost. Starters use the same factions and the same keyword vocabulary, so two types would
duplicate everything for one absent field.

**A starter's cost is `null`, not `0`** (decided 1b). The spreadsheet writes `0`, but it writes
`0` for Harvesters too, and those are certainly not purchasable — so the `0` means *not
applicable*. `null` keeps starters out of any effect reading "cards costing 2 or less."

Where the cards live and how they are organised is [`../cards/README.md`](../cards/README.md).

---

## Attack patterns

An 8-direction radial map. Each value is **max reach** in that direction; `0` means the card
cannot reach there.

```json
{"N": 2, "NE": 1, "E": 2, "SE": 0, "S": 0, "SW": 0, "W": 2, "NW": 1}
```

- **Ranges are always contiguous.** `N=2` means the card hits at distance 1 *and* 2. There is no
  way to express "reach 2 but not 1" — see the frame-legibility principle below, which is why
  that gets pushed into a keyword instead.
- **Card-local coordinates.** `N` means forward, toward the opponent. The engine applies player
  orientation at resolution and render time, so there are no mirrored duplicate cards.
- **Whirl** (rotate 180°) is `rotated[i] = pattern[(i+4) % 8]` over the array form. This is the
  main reason for the encoding.
- **Summon range uses the identical encoding.**
- Named keys in JSON for readable diffs; array form internally, where it doubles as an RL feature
  vector.

### Reading the spreadsheet's ASCII

Only of interest when checking the 1d import against the sheet — nothing reads the ASCII any more.

**The comma is a row break, and it carries meaning.** `\` is NW on the top row and SE on the
bottom; `/` is NE on top and SW below. Without the comma there is nothing to tell a lone diagonal
which row it is in, which is why Granite Magora's `/> ,  \` is NE/E/SE rather than SW/E/SE. The
decoder in `engine/tools/importer/patterns.py` takes the row from `^` if the segment has one, from
`v` if it has one instead, and otherwise from the segment's position. All 34 distinct patterns in
the sheet decode under that one rule.

| ASCII | Pattern |
|---|---|
| `\ ^ /` | N=1, NE=1, NW=1 |
| `O` | all eight = 1 |
| `^(1,2)` | N=2 |
| `\ ^(2)v /` | NW=1, N=2, NE=1, S=1 |
| `<(2) \ ^(2) / >(2)` | W=2, NW=1, N=2, NE=1, E=2 |
| `x` | NE=1, SE=1, SW=1, NW=1 — the four diagonals |

The sheet's `(2)` notation for contiguous reach was rewritten to `(1,2)` in the 2026-08 stat pass;
both mean `N=2`. The glyph `x` is the diagonal counterpart of `O`: `O` is all eight neighbours,
`x` is the four corners only.

---

## What the frame can say

### The glyph column is structured data (Q30)

The left edge of a card's text box carries one glyph per effect row, mapping 1:1 onto the
`trigger` vocabulary:

| Glyph | Trigger | Spreadsheet column |
|---|---|---|
| ∞ | `PERMANENT` | Effect 1 (Permanent) |
| white (1) | `ACTIVATED`, once per turn | Effect 2 (Once per turn) |
| turn arrow | `ON_EXHAUST` | Effect 3 (Triggered when Exhausted) |

### There are exactly three rows, and every effect lands in one

The glyph map above is what the *spreadsheet* had. The frame draws **three rows, always**, and
the trigger vocabulary is longer than three — so the row is derived, never stored:

| Row | Glyph | What lands there |
|---|---|---|
| permanent | ∞ | `PERMANENT`, and every trigger printed inline as a word in front of the clause: `Strike:`, `Lie in Wait:`, `Frenzy:`, `Enter:`, `Hurt:`. None of them needs an activation, which is what the ∞ says. |
| once per turn | (1) | `ACTIVATED` with no decay price. |
| spend the card | turn arrow, or the decay glyph | `ON_EXHAUST`, and `ACTIVATED` with a `decay` price. |

Two consequences worth stating, because both are easy to get wrong from the data alone:

- **The price decides the third row, not the trigger.** A `(Decay)` effect is `ACTIVATED`, so
  reading the row off the trigger alone files those five cards in the once-per-turn row. Q39 made
  decaying the alternative to exhausting; the frame puts them in one row and separates them by
  glyph.
- **An inline-triggered effect gets no fourth glyph.** Coralwhipper carries `ON_STRIKE`,
  `ACTIVATED` and `ON_EXHAUST` and its frame shows exactly three rows, one each — the Strike sits
  under the ∞ and prints its own trigger word.

`frame_row()` in `engine/src/aedyn_climb/frame.py` is the one implementation. Both consumers
import it: `export_cards.py` for the balance sheet, and `gen_card_data.py` for the bundle the
Godot client reads. The client is **handed** the row and never derives one -- Q54 allowed
either generating it or pinning two derivations against each other, and generating leaves
nothing to disagree.

Root is always the **green** symbol — buy cost in the top-right corner, gains in effect text. The
white `(1)` is **not** a price; misreading it as one is what put a phantom 1 Root cost on Nobb's
Teleport in 1b. So the frame is not merely authoritative over the spreadsheet, it is *parseable*:
a trigger can be read off the glyph rather than inferred from which column the text sat in.

### A Harvester has a fourth row, and it is not an effect (Phase 5 step 7)

Below the three effect rows, a Harvester prints its **transformation condition** beside a DNA
glyph. It is a printed row, so it is laid out like one -- but `frame_row()` maps *effects* onto
rows and there is no effect record behind this one. The text hangs off `transformation` itself,
as `transformation.text_key`, and the schema requires it wherever a transformation exists.

It is **authored, not generated from `condition`**, for the reason all card text is (Q7): word
order is exactly what differs between the two target locales. The four printed sentences are
the four `transformation_conditions` in `effect_shapes.json`, three Harvesters each.

Two more things the printed frame says that the data did not:

- **Declared keywords print inline in the ∞ row**, after the permanent effect's own clause --
  Root-Induced Nobb reads `Enter: Heal 2. Jump`, one line. A card with keywords and no
  permanent effect still gets the row: Chomper prints `Conqueror, Taunt` under the ∞ glyph and
  nothing else.
- **The rows print in frame order, not in the order the card lists its effects.** Nobb lists
  only his activated Teleport and his Jump prints above it. Coralwhipper's effects happen to be
  listed in frame order already, which is what makes this easy to miss.

The name bar prints **two lines** for the same reason this section exists: the frame says
something the schema did not. `name_key` is the name and `subtitle_key` is the epithet, because
the twelve epithets are punctuated three different ways and there is no separator that finds
the break on every card.

### The frame-legibility principle

> If the card frame cannot display it unambiguously, it is not a pattern property — it becomes a
> keyword.

The frame draws attack arrows on the card border, readable across a crowded board. A border
chevron encodes direction and reach but cannot encode a **gap**: two parallel arrows on one edge
could mean two directions or two distances, with no convention to disambiguate. So range gaps are
keywords, not patterns.

First instance: **Blind Spot** — cannot attack at range 1. Stated explicitly rather than left to
be derived, because retaliation requires the creatures to be in range of *each other*, so a Blind
Spot creature struck from an adjacent tile **cannot retaliate**. That downside is intended.

Named in Q13, after *Longshot*, *Standoff* and *Siege* were all rejected for the same reason: they
advertise reach, and reach is not what the keyword says. The entire content of the keyword is the
hole up close, so the name is the hole.

---

## Effect text is authored, one string per row, and a test guards the drift (Q7)

Card text is hand-written per locale, not generated from the effect atoms. Generation would make
drift impossible, but the effect model is not settled enough to template against; revisit later,
nothing here forecloses it.

**Every effect carries its own `text_key`** — `card.venomplum.effect.2.text` — because the frame
prints one row per effect and a single string per card cannot say which sentence belongs to which
glyph. `<n>` is the effect's 1-based position in `effects`, pinned by a test so reordering effects
cannot silently repoint a row's text.

Two things follow from the split:

- **Declared keywords are not repeated in effect text.** Chomper's `Conqueror, Taunt.` is rendered
  from the registry's own `keyword.*.name`, so it is translated once and cannot drift from the
  glossary. An effect's text says only what that effect does.
- **The card-level `text_key` is transitional and optional.** It holds printed text no modelled
  effect carries yet — a column the importer refused — and the schema allows it only on a card
  that also carries `$todo`, so it liquidates itself as cards are finished. A card that still has
  one is not print-ready, which is the signal a renderer needs.

The drift test asserts **every keyword an effect uses appears in that effect's own text**, matched
word by word since cards inflect what they print ("Gain Root" → "Gain 1 Root"). Per row rather
than per card since the split: a card whose Strike row silently acquired a Draw is caught, where
a single blob only had to mention Draw *somewhere*. It still catches the drift that misleads a
*player*, not the drift that merely offends a schema — a card whose text says "gain 2 Root" while
its atom gains 3 still passes.

### One markup token: `[root]N[/root]` (Phase 5 step 7)

A Root amount prints as the **green Root symbol with the number inside it** — `Gain (2).`, not
`Gain 2 Root.` The symbol is the word, so printing both says it twice. The locale marks where the
amount goes and the frame draws it:

```json
"card.chomper.effect.1.text": "Gain [root]2[/root]."
"card.root_bat.effect.2.text": "Gain [root]X[/root], where X is the amount of nearby cards with Symbiosis."
```

**A token, not a pattern the renderer looks for.** Searching the sentence for "Root" would also find
`Root-Induced State`, `Root Bat` and the glossary's own explanation of what Root is — and would stop
finding anything the moment a locale worded it differently. A translator keeps the token where the
amount belongs in their own word order, and everything outside it is ordinary prose.

This is the *only* markup a locale string may carry. The drift test above expands it before matching,
so a card printing the symbol still has to be one whose data actually gains Root.

This needed a distinction between the vocabulary players read and the vocabulary the engine uses,
so `keywords.json` carries a **`printed`** flag per entry. It is false for atoms whose card-facing
form is notation or a phrase — `MODIFY_STATS` prints as `0/+3/0`, `MODIFY_EFFECT` as "double",
`EXTRA_ATTACKS` as "may attack once for each…", `GRANT_KEYWORD` as the granted keyword's own name
— and for `MOVED_BY_EFFECT`, a rules term that appears on no card.

---

## Modifying an effect means repeating it (Q2)

When one effect modifies another — Thunderstorm Behemoth's "double all Symbiosis effects", Eery's
"Lie in Wait effects trigger twice" — the modification is a **repeat count, never arithmetic on
the numbers inside the effect**.

A doubled `Symbiosis: Scout (2)` is two separate Scout (2) resolutions, not `Scout (4)`: two
choices from two reveals, each decaying a card. A doubled buff is the buff applied twice, which
stacks. A doubled static grant resolves twice and is still just the grant — which is why the rule
needs no carve-out for effects that grant conditions rather than doing something.

Anything an effect reads off the board is read again on each resolution, so the second resolution
sees what the first did. `MODIFY_EFFECT`'s parameter is `repeat`, **not** `multiplier`, so that an
implementation which multiplies looks wrong on sight.

`repeat: 0` falls out of the same parameter and means suppression: Crimson Nightstalker's "Lie in
Wait doesn't trigger this turn" needed nothing new. Duplication and suppression being one atom at
two values is good evidence the naming was right.

**`repeat` is a state the effect asserts, not a multiplier that composes.** Thunderstorm Behemoth
says Symbiosis effects trigger twice; two Behemoths on the field still make them trigger twice.
Doubling is **idempotent**. This overturns an earlier registry note claiming two doublers make
four resolutions — the card's own sentence is the argument, and only one copy exists in the Aedyn
in any case.

What happens when a *suppressor* and a doubler name the same keyword is deliberately undecided:
nothing in the set does it, so no rule was invented for it.

**Every `MODIFY_EFFECT` states a `duration`**, like `MODIFY_STATS` and `GRANT_KEYWORD`. It was
missing until a card needed it and, until then, Crimson Nightstalker did not work: `repeat: 0`
said Lie in Wait resolves zero times and said nothing about when that stops, so one exhaust
turned the keyword off for the rest of the game, for both players. The three permanent auras hid
it — an aura's duration is carried by the effect's own permanence, so the gap only shows on a
one-shot that changes a lasting state.
