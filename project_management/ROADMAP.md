# Roadmap

Build order for the Aedyn Climb digital prototype. See `CLAUDE.md` for architecture and
rules decisions.

Design and rules questions are **not** tracked here. Open ones live in
[`open-questions.md`](open-questions.md), numbered Q1–Q58 so they can be answered by reference;
answered ones move to [`closed-questions.md`](closed-questions.md) with the reasoning. This file
tracks only *work*.

**Principle: each phase is a decision point.** Do not merge phases. A wrong choice is cheap
to fix at the end of its own phase and expensive to fix three phases later.

**Status legend:** `[ ]` not started · `[~]` in progress · `[x]` done

---

## Next steps (as of 2026-12-27)

Start here when picking the work up again, and keep this list current.

Branch: `phase-7-filtered-training`, pushed but not yet merged into `dev`. Best agent:
`engine/data/runs/league6/final.zip` (on the owner's PC only), always evaluated with
`--block-wasted-feeds`.

1. [x] **Test the starting-player rule (Q78).** Settled: the starting player draws **3 cards** in the
       very first turn, nothing for the second player. `league4` gives the first player 53.5% there.
2. [x] **Make it the default** (`turn.FIRST_TURN_HAND`).
3. [x] **Fine-tune the agent on the new rule and measure again.** `league5`, 9M steps from
       `league4`, beats it 55.1% directly. The first player wins 55.0% against itself. Results are
       in Phase 7, "Balance numbers from three agents".
4. [x] **Make room for more than four simultaneous triggers.** Done without changing the action
       space, so old checkpoints still load.
5. [x] **Cross-check the balance numbers with `league3`.** All three agents name the same outliers.
6. [x] **Razorback Boar now has 3 attack instead of 4**, the owner's call. `league6` trained 3M steps
       on it: 67.3% against its cost, down from 73.9%, and no longer clearly outside the band.
7. [ ] **Inferno Phoenix: limit its last effect** (3 nearby Symbiosis creatures drain all enemy
       creatures). That effect is the whole strength of the card; the owner decides how to limit
       it. Its Root gain went from 3 to 2, which changed nothing measurable. Card costs stay as they
       are, because the cost curve is even across the biomes on purpose.
8. [ ] **Then the Harvesters, one at a time.** Weak for every agent: Dalora, Marco, Ricon, Frost.
       Strong: Bronn, Nobb, Doralu, Eery.

---

## Phase 0 — Setup `[x]`

- [x] Repo created (private), `.gitignore` per directory
- [x] Godot 4.7 installed (standard build, not .NET), Compatibility renderer
- [x] VS Code + `geequlim.godot-tools`, language server connected
- [x] `CLAUDE.md` written
- [x] Source material in `shared/docs/` (`rules.md`, `Stat Analysis.xlsx`, board image)

---

## Phase 1 — Card schema `[x]`

The schema is the foundation everything else hangs off. Get it wrong and every later phase
inherits the mistake.

### 1a. Keyword inventory `[x]`

- [x] Extract every keyword from `rules.md` and all sheets of `Stat Analysis.xlsx`
- [x] Deduplicate into one list; flag which have a rules definition and which do not
- [x] Separate **implemented** from **Ideas sheet only** (Ambush, Charm, Double Strike, Hide,
      Hurt, Immovable, Leap, Sweeping Blow) — the effect model must not harden around a
      partial list
- [x] Decide which idea keywords are in scope for v1

**Result: 46 entries** in `shared/protocol/keywords.json` — 36 `v1`, 7 `reserved`, 3 `deferred`.
(All 14 proposed definitions were ratified; three of them — Discard, Sacrifice, Exploration —
were ratified *into deletion*, which is why 49 became 46.)
English strings in `shared/locales/en.json`; glossary generated to
`shared/docs/keywords.md` by `engine/tools/gen_keyword_doc.py`; contract enforced by
`engine/tests/test_keywords.py`. The glossary was removed from `rules.md`, which now holds
procedure only.

Decisions taken:

- **v1 scope** = the 133-row First Set playable end to end.
- **Idea keywords:** the 7 cheap ones (Immovable, Hurt, Double Strike, Ambush, Charm, Leap,
  Sweeping Blow) are `reserved` — a trigger or flag slot exists, no engine handler until a card
  needs one. **Hide is `deferred`**: face-down creatures mean hidden information *on the field*,
  which Phase 2's per-player view (hands and decks only) does not cover. Revisit at Phase 2.
- **14 undefined terms** got definitions, all **ratified**. Three were ratified into deletion:
  **Discard** is Drain applied to a card in hand, **Sacrifice** is Decay applied to your own card,
  and **Exploration** was a cut mechanic whose mention survived in the chain rules. The importer
  must rewrite Ricon, Royal Sovereign and Bronn Houndmaster accordingly in 1d.
- **Keywords are separate from rules.** The registry is the source of truth; `keywords.md` is a
  build product and is never hand-edited.
- **i18n from day one.** The registry holds `name_key`/`text_key` only.

Naming signed off in Q13: `TODO_LONGSHOT` is now `BLIND_SPOT`.

### 1b. Hand-written cards `[x]`

Chosen to break the schema, not to be representative. Written **by hand**, not via importer.
Eight cards in `shared/cards/`, each carrying a `$todo` list of what it could not settle.

- [x] **Coral Koi-Dragon** — two keywords + an effect that triggers *another card's* effect
- [x] **Nobb, the Forest's Apprentice** — DNA transformation condition
- [x] **Nobb, Root-Induced** — the transformed state; `ENTER` on a non-summon
- [x] **Adamant Pear** — a Fruit: no stats, targets a Consumer
- [x] **Inferno Phoenix** — variable count ("once for each nearby Symbiosis card")
- [x] **Thunderstorm Behemoth** — an effect that *modifies other effects*. The real test.
- [x] **Chomper** — starter card, exercises the null-cost path (`source: "starter"`,
      CONQUEROR + TAUNT, exhaust effect producing 2 Root)
- [x] **Provisions** — the minimal Fruit and the only `source: "starter"` + `type: "fruit"` card;
      no attack, HP or movement at all
- [x] `engine/tests/test_cards.py` — 17 contract tests, including the card → keyword **foreign
      key** that 1a deferred. It landed here rather than in 1c because it only needed cards to
      exist, and it is the check that stops a card inventing a keyword the engine cannot run.

**Card shape proposed by these eight** (1c formalises it as JSON Schema):

```json
{ "id", "name_key", "text_key",
  "source": "starter|aedyn", "type": "harvester|creature|fruit|token",
  "faction", "cost", "copies", "stats", "attack_pattern", "summon_pattern",
  "keywords": ["FLY"],
  "effects": [ { "trigger", "once_per_turn", "atoms": [ { "effect", "target", "params" } ] } ],
  "transformation": { "into", "condition" } }
```

**Decided here:**

- **A starter's cost is `null`, not `0`.** The sheet writes `0`, but it writes `0` for Harvesters
  too, and those are certainly not purchasable — so the `0` is filler for *not applicable*. `null`
  keeps starters out of any effect reading "cards costing 2 or less". Closes the `CLAUDE.md`
  question.
- **`atoms` is an ordered list.** Adamant Pear resolves a Root gain *and* a buff from one
  activation, so `{trigger, effect}` was never going to be enough.
- **The sheet's three effect columns are one field, not three.** Permanent / Once-per-turn /
  Triggered-when-Exhausted become `trigger: PERMANENT | ACTIVATED | ON_EXHAUST` plus an
  `once_per_turn` flag. Two fields would let a card claim to be both.
- **Exhausting is a trigger source**, not only a cost — every starter creature hangs an effect
  off it. Modelled as `ON_EXHAUST` so all effects keep one shape.

**Four keywords the cards proved were missing**, added to the registry (now 50 entries):

- `GAIN_ROOT` — `v1`. The most common effect in the game had no entry, because `rules.md` never
  names it and the sheet writes a bare `(N Mana)`.
- `TRIGGER_EFFECT`, `MODIFY_EFFECT`, `EXTRA_ATTACKS` — `proposed`. These are precisely what 1c
  exists to settle; see below.

### 1c. Settle the effect model `[x]`

The question to actually answer this phase: **how does an effect atom represent a target?**

Targeting varies far more than the effects themselves: "a creature in range", "all nearby cards
with Symbiosis", "the Consumer", "any card on the field", "your opponent's Harvester". Make
targeting a **first-class schema field**, not prose in a description. Everything downstream
depends on it — legality checks, the RL action space, and UI targeting highlights.

**Handed up by 1b**, in order of how much each constrains the model. Every one of these was
*answered* during 1b — the reasoning is in [`closed-questions.md`](closed-questions.md), and
group A of the open list is empty. What remains below is modelling work, not decisions:

1. **`MODIFY_EFFECT`, effects as operands.** Thunderstorm Behemoth doubles Symbiosis effects,
   so effects must be things other effects can take as arguments. Q2 settled what *doubling*
   means — resolve the whole effect twice, never multiply the numbers inside it — but the
   modelling job of making effects addressable operands is still 1c's.
2. **`TRIGGER_EFFECT`, triggers as addressable objects.** Coral Koi-Dragon fires another card's
   Lie in Wait on demand, so a trigger cannot be a branch inside the code that owns it. This is
   why the model cannot be "run the effect where the event happens". Q3 settled the ruling —
   either side's effect, triggering player chooses, targets measured from the owning card — and
   in doing so added a requirement: a target selector needs an owning card *and* a choosing
   player, which can differ.
3. **Parameters that are queries.** Inferno Phoenix reads its attack count off the board. Q4
   settled the shape — any `int` param takes a literal or one query from a closed vocabulary —
   and Q29 the scope: evaluated once per resolution and bound. 1c models it; the rules are made.
4. **Activation costs.** Q5 settled the rule — the cost is part of the activation, so an effect
   with no legal target is not activatable and refunds never arise — and also established that
   no card actually has one, Nobb's included. The field stays; the notation waits for a card
   that needs it.

- [x] `shared/protocol/card_schema.json` — JSON Schema for one card
- [x] All eight examples validate against it, and every `$todo` in `shared/cards/` is either
      resolved or promoted to a numbered question in `open-questions.md`
- [x] Symbiosis, Lie in Wait, Conqueror, Breakthrough, Frenzy, Strike, Enter all expressed as
      `{trigger, effect, target, params}` — **no special cases**

**Exit criteria met.** The reasoning is in [`effect-model.md`](../shared/docs/effect-model.md); the artefacts:

- `shared/protocol/card_schema.json` — the contract. `$defs/selector` is the answer to the
  question 1c asked, and the two-context rule (owner anchors the geometry, resolver makes the
  choice) is written into it.
- `shared/protocol/effect_shapes.json` — the canonical expansion of the seven keywords, each
  **transcribed from a printed card** rather than invented, plus all four transformation
  conditions in one shared `compare` grammar.
- `engine/tests/test_card_schema.py` — 33 tests: cards validate, shapes validate as ordinary
  effects, and the schema's enums are checked against the registry's `vocabularies`, since the
  words are duplicated across the two files on purpose.

**Decided here, beyond the checklist:**

- **A number may be a query, and so may a condition.** `stat_of` and `value_of` joined the closed
  query vocabulary, which let one `compare` shape express every transformation condition and
  Symbiosis's "while another Symbiosis card is nearby". No bespoke `stat_at_most` survived.
- **`target` is hoisted out of `params`** into a fixed field on the atom, and a keyword either
  declares a `target` param or writes `{select: "none"}` — checked by the arity test that 1a and
  1b both deferred for want of a target grammar.
- **Not every keyword is an effect.** Taunt, Fly, Swift, Blind Spot and Venomous are flags the
  legality, movement or combat code reads; they never happen at a moment, so they carry no shape.
  Conqueror and Breakthrough do happen at a moment and became triggers (`ON_DRAIN`,
  `ON_DAMAGE_DEALT`), the second of which needed the new `MOVE` atom.
- `TRIGGER_EFFECT`, `MODIFY_EFFECT` and `EXTRA_ATTACKS` are ratified from `proposed` to `v1`.

**Raised here:** Q35 (does a board wipe take tokens and Fruits), Q36 (when a Symbiosis condition
is re-evaluated), Q37 (Breakthrough's excess against max HP), Q38 (two opposing Taunts). None
blocks 1d — the grammar expresses either answer to each.

### 1d. Import the rest `[x]`

- [x] `engine/tools/import_cards.py` — xlsx → card JSON. The sheet is authoritative (Q16), so this
      imports rather than reconciles; it **hard-fails on duplicate names whose rows disagree**,
      which is the one case the owner wants raised. Provisions is four faction variants of 7 (not
      one card of 28) and `Mana` becomes `Root` everywhere, including inside effect text (Q12)
- [x] Cards whose text doesn't parse emit a `TODO` stub. **Never guess.**
- [x] Fix stubs by hand — four of them; the rest became questions, see below
- [x] JSON is the source of truth. `engine/tools/export_cards.py` writes the spreadsheet back out
      for balance analysis, using the JSON range encoding rather than the ASCII art. The
      spreadsheet is no longer the authoring tool. Two sheets, because a card and an effect are
      different units: `Cards` counts effects per frame row, `Effects` gives one row per printed
      effect with its glyph, its timing flags and its price.

**Result: 71 distinct cards from 145 rows**, in `shared/cards/`, one folder per kind
(`harvesters/`, `starter/creature/`, `starter/fruit/`, `aedyn/creature/`, `aedyn/fruit/`,
`tokens/`). 145 English strings in `en.json`. The importer is a package —
`engine/tools/importer/` — split by how each part fails: `sheet.py` merges rows and stops on a
conflict, `patterns.py` decodes the attack art, `phrases.py` + `effects.py` read printed text,
`build.py` assembles a card. 28 tests in `engine/tests/test_import.py`; 107 across the phase.

**The hard stop fired exactly once**, on Feastweaver, which is the case Q15 had already
adjudicated. The ruling lives in a named table in `sheet.py` rather than in a heuristic, because
Q15 explicitly refused "the more specific copy wins" as a rule invented from one data point.

**Decided here:**

- **The comma in the attack art is a row break, and it carries meaning.** `CLAUDE.md` said it did
  not. It does: `\` is NW on the top row and SE on the bottom, `/` is NE on top and SW below, so
  the comma is the only thing that tells a lone diagonal which row it is in. All 34 distinct
  patterns in the sheet decode under one rule — `^` means the top row, `v` the bottom, and
  failing both, the segment's position.
- **`quick` is a property of an effect, not a keyword.** Three Fruits print `(Quick)` and
  `rules.md` already defines it. It sits beside `once_per_turn`, because both answer *when may
  this be used*; a keyword would have implied it is something a card can grant, which nothing
  does.
- **`decay` is a fourth kind of cost.** Five cards print `(Decay):` in front of an effect. Same
  shape as `exhaust` and `drain` — a selector whose cards are spent. Raised as Q39, because
  reading it as a cost also means reading the effect as activated rather than exhaust-triggered.
  **Q39 has since closed the other way round from a worry into a rule:** decaying *replaces*
  exhausting, no card has both, and the 1d reading stood unchanged.
- **`GRANT_KEYWORD` is the twin of `MODIFY_STATS`.** Five cards hand out a keyword where nine
  hand out stats, and only the second had an atom. Deliberately not extended to granting an
  *effect*, which is a different shape and is Q45.
- **`in_front_of` joined the location vocabulary**, which is the extension 1c said 1d would make
  when a card needed one. It takes a selector, because Chronowraith's teleport lands in front of
  the *enemy* creature you pick, in that creature's orientation.
- **`UNTIL_YOUR_NEXT_TURN` joined the duration enum.** `MODIFY_STATS` had listed it as one of the
  four printed durations since 1a; the enum only ever carried two.
- **Four ids for Provisions**, one per faction, rather than keeping the Jungle one bare.

**Documentation restructured (Q53).** `CLAUDE.md` went from 677 lines to 268 and now carries
architecture only, with a stated rule about what may be added to it. `rules.md` split into
[`rules_overview.md`](../shared/docs/rules_overview.md) — enough to play a full game, including the shared Aedyn
deck and the four decay piles, which had been stranded in `CLAUDE.md` where no playtester would
find them — and [`rules_in_depth.md`](../shared/docs/rules_in_depth.md) for edge cases. The card-modelling half
of `CLAUDE.md`'s *Resolved decisions* moved to [`effect-model.md`](../shared/docs/effect-model.md). Q28 closed in
the same pass: the 300-line limit is about code, and data files are exempt.

Project management also moved out of `shared/`: the roadmap, both question logs and the
spreadsheet now live in `project_management/`, so `shared/` holds only what the engine and
client consume.

**Nothing handed to Phase 3 from the import.** Q39 – Q52 and Q55 were all answered in one pass
and **every stub is modelled** — no card in the set carries a `$todo` any more.

Answering them by *shape* rather than by card is what paid. Two questions turned out to be three
unrelated mechanisms wearing one heading (Q41, Q43); two turned out to need the same missing
primitive as each other, which one change then served (Q47); and three needed nothing new at all
once the right existing piece was found (Q39, Q42, Q51).

- **Q40 added `ON_KEYWORD_TRIGGERED`** — the one trigger that names another effect firing rather
  than a board event, and so the one that takes a parameter. It finished both Doralu forms and
  Turtle Lion, which matters for Phase 4: a Harvester pair that does nothing cannot be balanced.
- **Q41 refused a general RESTRICT atom**, and each of its three prohibitions turned out to be
  something else — `ABSORB` with a duration for Granite Magora, an eligibility field for Abyssal
  Tempora (`eaten_by`, a `where` on the Consumer), and one new atom, `PREVENT_SUMMON`, for Dan.
  It also exposed **Q55**: `ABSORB` cannot tell "the next damage" from "all damage".
- **Q42 added nothing but a selector.** "Put the next card you acquire on top of your deck" is
  Mobilize written longhand, so the recommended `PUT_ON_TOP_OF_DECK` atom was not added; the
  three cards grant the existing keyword onto `{select: next_acquired}`, the one selector that
  names a card which does not exist yet.
- **Q43 put a `condition` on an atom** and relaxed `where` onto the unfiltered selectors, which
  is the change with the widest reach: `of` and `side` are how candidates are found, `where`
  narrows what was already picked. Its three cards turned out to be three mechanisms again — only
  Thunderhoove needed the new `previous_target`.
- **Q44 added `chooser`.** Whose cards and who picks are different questions, and Timid Megalodon
  is the one card where they disagree.
- **Q45 added `GRANT_EFFECT`**, and with it a split between an *effect* and a *printed row*: the
  granted record is an `effect_shape`, the effect without a `text_key`, because it is not a row
  of its own. The canonical keyword expansions are the same kind of thing and stopped needing a
  placeholder key to validate.
- **Q46 added `ON_SUMMON`**, a bare word like every trigger but Q40's. It finishes Ricon, whose
  drawback is the thing his transformation deletes.
- **Q55 gave `ABSORB` a `times`**, so Bulwark Shieldfruit stops one hit rather than reading as
  the turn-long immunity Granite Magora has.
- **Q49 added a fifth dynamic value, `choose`.** Apex Ibex's X is the player's decision rather
  than a reading, which is why nothing on the card defines it — and it turns Q29's binding rule
  from a convenience into the thing that makes the card work.
- **Q50** gave Verdant Scalehunter's buff the missing duration.
- **Q51 dissolved rather than being answered in three parts.** Bronn's Shieldog is a *permanent*
  effect and therefore mandatory, so `quick` was never what it needed; the expiry is the summon's
  lifetime rather than a delayed effect, so no end-of-turn trigger was needed either; and the
  printed summon arrow never conflicted with "in front", because **an effect that names a
  destination brings its own legality** and the arrow governs only the ordinary Summon Step.
- **Q52 split two look-alike cards.** Ricon's attack drops 1 → 0, since a blank Range cell made
  the value unusable; Rayguard Beetle's blank cell is correct as printed, because its range is
  borrowed from your Beetles. The borrowing moved to Q47, which turns out to want the same
  missing primitive Temporal Shifter does.
- **Q47 widened `in_range_of` to take a selector**, after confirming that being in range means
  the same thing about a tile as about a card standing on it — so there is no second geometry.
  One change served both cards; `chosen_tile` gained a two-predicate `tile_where` for Temporal
  Shifter's destination, and `EXTEND_RANGE` gave Rayguard Beetle a range borrowed from your
  Beetles that *adds* to its own empty pattern.
- **Q48 added the OR**, as `any_of` inside `where`, spelled like the condition grammar's — plus
  `is_self`, the owning card as a predicate rather than a selection mode, which is what lets a
  self-target be optional. The two Butch forms now differ by shape (`exactly: 1` over a union vs
  two `up_to: 1` atoms) rather than by wording, which is what makes the transformation worth
  taking.

**The green faction is Forest.** Not Jungle: Dan Root-Induced prints "your Forest-creatures" and
the frame outranks the sheet (Q16). `faction: "jungle"` became `"forest"` across the vocabulary,
the schema, all 71 cards and `provisions_forest`; the colour words are retired from rules text
along with it. Both old words survive only in the importer's rename maps, beside *Steppe*.

**Card text split per effect row, after the phase closed.** The frame prints one row per effect
and the text was a single string per card, so nothing said which sentence belonged to which
glyph. Every effect now carries its own `text_key`; the card-level one survives only as a
transitional holder for text no modelled effect carries yet, gated by the schema on `$todo`, so
it liquidates itself as cards are finished. 45 cards split exactly from the importer's own record
of which printed words produced which effect (`engine/tools/split_text.py`, one-shot), 11 by hand
where the modelling had moved on from the sheet, 15 had no modelled effect to split onto.

Two things fell out of it. Q7's drift test is now **per row** — a Strike row that silently
acquired a Draw is caught, where a blob only had to mention Draw somewhere — and declared
keywords left card text entirely, rendering from the registry's own names instead. And the frame
rows got written down properly: three of them, derived rather than stored, with a decay price
sitting in the third row beside exhaust rather than in the once-per-turn row its `ACTIVATED`
trigger would imply. This unblocks Q54, which is now only the question of *where the renderer
lives*.

---

## Phase 2 — Protocol spec `[x]`

The contract between engine and client. A change here breaks a Python test and a GDScript type
check in the same commit — demonstrated rather than asserted: adding a word to a vocabulary fails
both the schema-agreement test and the generated-GDScript test.

- [x] `shared/protocol/state.json` — full game state snapshot
- [x] `shared/protocol/action.json` — action envelope, eleven types, closed
- [x] Per-player **view** of state — structural, not conventional: a leaking view fails validation
- [x] Version field, `protocol_version`, in both schemas and the generated GDScript

**Artefacts:** the two schemas, five worked examples in `shared/protocol/examples/`,
`engine/tools/gen_protocol_gd.py` → `client/protocol/protocol.gd`, and 59 tests across
`test_protocol_state.py`, `test_protocol_action.py` and `test_protocol_vocabulary.py` — one of
them skips unless Godot is on PATH. 199 across the project.

**The question this phase existed to answer.** 1c settled how a card names a **target**; 2 had to
be the document that can answer it. So the exit criterion is not "the schema validates" but a
by-hand map from every predicate, every query and every selector context in the card grammar to
the field in the state that answers it — `test_protocol_vocabulary.py` holds it, and a predicate
nobody mapped fails the suite. Three fields exist *only* because that map demanded them, and none
of them would have been guessed from the rules alone:

- **`event_log`.** `count_of_events` filters by event, by scope, by *who did it* and by *what it
  was about*. Counters cannot answer that. It is not the replay log — that is the action log,
  Phase 3's — it exists to answer four cards.
- **`pending_grants`.** Q42's `next_acquired` names a card that does not exist yet, so the grant
  has to survive between the action that made it and the acquisition that consumes it.
- **`frame.bindings`.** Q29 said a query binds once per resolution. That needs somewhere to put
  the bound value, and the frame is it.

**Decided here:**

- **One document is the state and the view**, told apart by `perspective`. Two schemas would let
  the view drift from the thing it redacts.
- **What a view hides is what a physical table hides.** Both deck orders, the Aedyn, the
  opponent's hand — and nothing else. Both Observations, both Drained and Decay Zones, the field
  and both root totals are public because they are face up on the table. That a player can deduce
  something from a public pile is their business, exactly as it is across the table.
- **A hidden zone names no instances**, only a count. Listing the ids would let a card be followed
  from a hand through a reshuffle back into a deck by watching one id move, which is information
  no table gives away. This is why the redaction drops instances from the map rather than blanking
  their `card_id`.
- **Redaction is per entry, which reopens Hide.** A face-down card *on the field* is expressible —
  an instance with `card_id: null` — so the per-player view is no longer the reason Hide cannot
  exist. 1a deferred Hide because "Phase 2's per-player view covers hands and decks only"; it no
  longer does. The keyword stays `deferred` on its own merits, not on the protocol's.
- **The board is derived, not stored.** An instance carries its tile; there is no second 5×6 grid
  that could disagree with it.
- **`MOVE` carries the path, not the destination.** Two routes to the same tile can cost different
  amounts and one of them can be illegal, since a card cannot move through an occupied tile and a
  diagonal is a step of its own. A destination alone would have the engine choosing a route on the
  player's behalf.
- **`BUY` is one action for both buys.** The cross-buy is the same action with the other row; the
  flat +1 is arithmetic, not a second action type.
- **`END_STEP` had to exist.** Nothing else says the Movement Step is over — a player may move two
  cards, then a third.
- **The chain shape is reserved, not settled.** `pending.chain`, `pending.decision`, `PASS` and
  `CHOOSE` fix where the answer lives so that Q23 can be answered in Phase 3 without a protocol
  change. The *rules* remain entirely open.
- **The registry owns the words wherever they are spelled.** Six vocabularies were added to
  `keywords.json` — `state_zone`, `phase`, `turn_step`, `facing`, `action_type`, `decision_kind` —
  rather than letting the two new schemas declare their own. The card `zone` vocabulary is a
  strict subset of `state_zone`: a card predicate never names the shared Aedyn, and a test pins
  that the difference is exactly `aedyn`.
- **The GDScript half is generated.** Hand-written classes would duplicate the schema in a second
  language with nothing keeping the two honest. `protocol.gd` is a build product like
  `keywords.md`, and a Python test regenerates and diffs — which is what actually enforces hard
  rule 5, since a real Godot parse needs the binary and skips cleanly without it.

**Four rulings closed here**, each because the schema had to hold the answer: **Q19** a spent
Fruit drains, **Q20** a token enters no zone (and `type: token` is field-only, checked against the
card set), **Q21** Jump, Swap and Teleport are Moved by Effect and Fly is not, and **Q22 in part**
— a Fruit may be eaten in response to its Consumer dying, which the chain's resolve-from-the-back
rule already gives without a rule of its own. **Q35** closed alongside them: Inferno Phoenix
drains creatures, not cards.

**The chain was designed here, not deferred to Phase 3.** Q22 and Q23 closed at the end of the
phase: Yu-Gi-Oh's structure — LIFO links, costs and targets locked at activation, triggers forming
a new chain after resolution — with only Quick effects able to join a chain, one window per link,
the active player asked first, either player able to chain to any link including their own, and
stale targets skipped rather than refunded. The model is in
[`rules_in_depth.md`](../shared/docs/rules_in_depth.md).

It is worth recording what that cost the protocol, because it is the measurement of whether
reserving the shape was the right call: **the window rule needed nothing new.** `priority` beside
`active_player` already says which half of a window is open, and a link arriving opens the next
one. The one thing not foreseen was that *ordering* simultaneous triggers is a player decision, so
the pool must exist in the state while they decide — hence `pending.triggers`, the
`ORDER_TRIGGERS` decision kind, and `CHOOSE.order`. Two fixtures cover the two windows that
matter: `state_strike_response.json`, because all three Quick effects in the set answer a Strike,
and `state_order_triggers.json`.

**One thing the schema could not enforce** and a test does instead: Q20's field-only rule for
tokens. An instance carries a `card_id`, not a card type, and copying the type onto the instance
would be a second record that could disagree with the card — so the check reads `shared/cards/`,
the same division of labour the keyword arity tests use.

---

## Phase 3 — Engine core `[x]`

Python, pure functions over plain data, no hidden mutable globals. A future C# port depends on this.

**Every rule this phase needed was already decided**, and that held: Group C of the open questions
stayed empty. Q19–Q23 and Q35–Q38 were all closed before a line of `legal_actions` was written,
and no ruling had to be invented while writing it. What the engine *did* raise was one **protocol**
question and one **keyword** question, and both are recorded rather than settled in code —
[**Q56**](closed-questions.md) and [**Q57**](open-questions.md).

- [x] `legal_actions(state) -> list[action]` — the roadmap called it a mask; it is the list, and
      the mask is Phase 6 indexing it, which is what `action.json` already said.
- [x] `apply(state, action) -> state` — pure at the boundary, mutating a deep copy inside
- [x] Seeded RNG; every game replayable from `(seed, action_log)`, with `rng.draws` counted so a
      mid-game snapshot resumes rather than only replaying from turn one
- [x] Board geometry: 5 wide × 6 deep, card-local → world orientation, `Whirl` as
      `(i+4) % 8`. **Recorded wrong as 6×5 and corrected in Phase 4** — see below.
- [x] Turn structure: Preparation → Action (Movement / Summon / Strike, any order, once each)
      → End. Which Step is *under way* is read off the board rather than stored — a card that has
      moved says the Movement Step is open — so `END_STEP` still means what it means.
- [x] **The chain.** One window per link, active player asked first, stale targets skipped,
      triggers pooled until the chain empties, and **no window whose only legal action is
      `PASS`**. `pending.priority` carries the whole rule: null with a non-empty chain means the
      chain is resolving, and only a player's own action ever sets it, so a link the engine adds
      mid-resolution opens no window.
- [x] Damage tracked as damage, not current HP
- [x] End Phase clears all creature damage and no Harvester damage (Q10)
- [x] `once_per_turn` scoped to the card INSTANCE (Q11) — tested against a hand of Provisions
- [x] Eating a Fruit requires choosing a Consumer even when the Fruit ignores it (Q11)
- [x] A query binds once per resolution (Q29), and a doubled effect re-reads between its two
      resolutions (Q2) — the second is a fresh *frame*, which is what makes the re-read fall out
      rather than be arranged
- [x] Losing a temporary +HP never kills (Q9), tested in both directions
- [x] **Taunt over legal targets** (Q38), tested in all three directions the phase named
- [x] **Breakthrough against remaining HP** (Q37): softening a wall makes it leak more, and the
      combo dies at the End Phase
- [x] **Conditions** (Q36): static ones continuous, activated ones locked at activation. A
      Symbiosis condition lapsing mid-chain does not undo the activation, and Bronn's Shieldog
      appears the moment the tile in front is vacated.
- [x] State-based checks after chain resolution: deaths, Harvester transformation re-run until
      stable, the continuous Shieldog, and the winner
- [x] pytest coverage, including golden-file tests: `(seed, action_log)` → expected state.
      Regenerate with `engine/tools/record_golden.py`, deliberately and never to make a test pass.

**Rules implemented from `CLAUDE.md`:** shared Aedyn deck, per-player refill-on-demand Observation
(cross-buy, refresh valve), transformation as a state-based check, and the **four decay piles**
(Q24). The long golden replay is chosen to trigger two Aedyn reshuffles, because that is the only
mid-game seeded random event in the game and therefore the one place a replay could diverge in
silence.

### What the engine found that the rules had not

Four things, and it is worth separating them: two were **schema** gaps, one was a **card-model**
gap, and one is a **rules** question left open.

- **The protocol could not write three things down** (Q56, closed). A chain link could only be an
  effect, so the one link the set's three Quick Fruits exist to answer could not go on the chain;
  four atoms with a duration had no modifier slot; and nothing said whether a card had already
  moved or struck. Protocol **2.1**.
- **A keyword printed as a bare word never ran.** `effect_shapes.json` holds the canonical
  expansion and nothing read it, so Chomper's printed `Conqueror` was a word with no effect
  behind it. Found by the Breakthrough test. `effective.all_effects` now owns one numbering:
  printed rows, then bare-keyword shapes, then granted effects.
- **A card printing a keyword's row *has* that keyword.** Craxolobster prints `Lie in Wait: …`
  and does not repeat the word in `keywords`, so `has_keyword: LIE_IN_WAIT` found nothing and
  Coral Koi-Dragon — whose entire text is firing somebody's Lie in Wait — had nothing to fire.
- **Jump's exact movement rule was unsettled** (Q57, closed by the owner). Read as a walk plus a
  paid hop it is unusable on the only Harvester that prints it, so: moving onto the friendly card
  is the whole permission, the landing is free, and it is **one** move rather than two — because
  a rule that needs an undo is not a rule a table follows.
- **A token turned out to be a creature** (Q58, closed by the owner). The engine had read the
  flat `creature | token` vocabulary as siblings, which left a Shieldog standing through a board
  wipe. It is a sub-category: everything that asks about creatures means tokens too.

### One thing Phase 4 should watch, and it is not a bug

- **`count_of_events` counts the asking side's events only.** The query can say *what* and *by
  which card* and cannot say *whose*, so Tharo's *when you get a 7+ card from the Observation*
  would otherwise transform him on the opponent's purchase. Every user of the query prints a
  "you", so own-side is the reading rather than a default chosen for want of one — but it is a
  reading, and a card that wants the other one would need the query to grow a `side`.

## Phase 4 — Text renderer + bots `[x]`

The cheapest bug-finding in the whole project. **Most rules holes surface here, not in the UI.**

### Method, settled at phase entry

Group C is empty, so this phase asked the owner nothing about the rules. What it did need was
method, because a measurement taken with the wrong thing held constant is worse than none:

- **The Starter Bag is 7/3 and is now an input** (Q26). Every Phase 4 number is measured against
  one bag; 9/1 and 5/5 are deliberate sweeps. The composition moved out of each card's `copies`
  and into an argument, because a bag a bot or a player *chooses* cannot be expressed by editing
  the card set.
- **200 turns is a hard cap, and a capped game is `unfinished`, not a draw.** Random players may
  simply never walk at the enemy Harvester, so an unfinished game is not automatically a rules
  hole — it is only a signal, and it is excluded from win rate rather than counted as half.
- **Round-robin over ordered Harvester pairs**, not uniform random pairing. 12 Harvesters is 144
  ordered cells, and random pairing spreads 10k games too thin to call any Harvester over- or
  under-powered. It also means first-player advantage falls out of the same run.
- **Q33 is a flag with four variants**, run in the owner's order — variant 1 (own faction is
  exempt from the cross-buy surcharge) first, on its own.
- **Renderer and bot are separate functions, deliberately.** Rendering a state, and choosing an
  action, never intertwine. The interactive `play()` loop is *not* built now; the split is what
  keeps it a thin addition later rather than a rewrite.
- Telemetry lands as **JSONL**. SQLite stays in Phase 7 where the roadmap put it.
- **The bots read the per-player view, not full state**, so 10k games double as a redaction test.

### Work

- [x] ASCII board renderer + action log dump
- [x] Random-legal-action bot
- [x] Greedy heuristic bot (attack if profitable, buy highest cost affordable)
- [x] 10,000 self-play games; every crash and infinite loop is a rules hole

### The board was transposed, and the renderer is what showed it

Found by the owner, on the first rendered board anyone had ever looked at — which is the whole
argument for building the renderer before the client, arriving three commits early.

`rules.md`, the *Rules V.5* PDF and `CLAUDE.md` all said "6×5" and none of them said which number
was which. The engine read it as 6 wide by 5 deep. It is **5 wide by 6 deep**, and the rules
already said so in a word nobody weighed: Harvesters are placed *in the centre of their first
row*, and a row of six has no centre. The tell was in the engine's own source — `setup.py` had a
comment explaining that "there is no exact centre, so the two are mirrors of each other rather
than the same column", which is an invented rule papering over a contradiction rather than a
ruling anybody made.

What it cost: protocol **2.2** (the tile bounds swap), regenerated `protocol.gd`, six moved
Harvesters in the protocol fixtures, and both golden replays. The `reshuffle` golden also needed
a **new seed** — on the corrected board the old game ended before the Aedyn ever cycled, and a
fixture that no longer covers what it exists for is worse than none.

What it did *not* cost: any card. Attack and summon patterns are stored card-local (`N` means
forward), so no pattern was wrong — only which tiles a pattern falls off. Placement code was
already right too: `tile(2, 0)` became the true centre on its own, and the 180° rotation lands
player 1 on `(2, 5)` without a special case, because the two players sit at opposite ends and
one side of the board is the other turned around.

The Harvesters now start **five rows apart rather than four**, on a narrower board. That changes
opening tempo, how long a ranged card stays safe, and very likely first-player advantage — so
every number measured before this point is void, including the shakeout run.
- [x] Measure the Aedyn burn rate. Deck-out is closed by rule (Q24), so the question is how
      often the reshuffle fires. **Whether an agent can *farm* it moves to Phase 6** — farming
      is a strategy, and neither of these bots has one
- [x] Check the Root economy bites: the greedy bot must not reliably afford 6-cost Aedyn cards
      by turn four. This is the one economic question a one-ply bot **can** answer, because it
      is about what is *affordable* rather than about what is worth buying
- [x] Baseline numbers, recorded as a baseline and not as a balance conclusion: game length,
      Harvester win rate, first-player advantage, buys per game and where they came from
- [x] **Then, and only then, the input loop** — a thin addition on top of the renderer, and the
      human plays **against the greedy bot**, not hotseat. It exists to answer "do these rules
      feel right" while the answer is still cheap to act on, so it is worth nothing until the
      greedy bot is good enough to be worth losing to.

### What Phase 4 is not allowed to conclude

Settled after the first run, and it is the most useful thing the phase produced. **A bot can only
answer questions about the kind of player it is.**

The random bot presses every button, which is exactly right for finding rules holes and worth
nothing for anything else — it spent the refresh valve on four turns in five because the action
was legal, not because it was worth 1 Root. The greedy bot wants Root and walks at the enemy, so
it can say whether something is *affordable*; it buys the dearest card it can reach **by
definition**, so it can never say whether something is *worth buying*.

Three checks therefore moved to Phase 7 (**Q26**, **Q27**, **Q33** with them), and one to Phase 6:

- **Variance from the six face-up cards** — measuring it needs a player whose plans the row can
  disrupt. Random play has no plans and greedy play has one plan.
- **The refresh valve against the cross-buy** — two costs only compete for a player deciding
  between them. The greedy bot's answer would be a reading of its own scoring table.
- **Q26's bag ratios and Q33's faction discount** — both are questions about what a player
  *chooses* to buy. A greedy bot handed a discount just buys the discounted card, because the
  discount made it the dearest one it could reach. That measures the heuristic, not the rule.
- **Q34 (Ricon) and mill-farming** — both are about exploiting an option, which is Phase 6's
  business: an agent that finds a degenerate loop is a bug report, and one that does not find it
  is not evidence that it is absent.

**Exit criteria:** 10k games with zero crashes and no unresolvable states, **on the engine as it
stands** — a run that predates a rules fix does not carry over, which is why the Scout fix cost a
re-run.

### The numbers, as a baseline and not as a conclusion

Both runs are 10,000 games, round-robin over all 144 ordered Harvester pairs, ~1,500 games per
Harvester. **Zero crashes in either, no unresolvable states, no crash reports written.**

| | random | greedy |
|---|---|---|
| decided | 8,874 (11.3% hit the 200-turn cap) | **10,000 (none capped)** |
| turns | median 92, p10 45, p90 158 | median **16**, p10 8, p90 37 |
| first player | 50.1% | 52.0% |
| Aedyn reshuffles / game | 5.14 | **0.70** |
| buys / game | 52.1 | 31.7 |
| cross-buys | 32.8% | **16.2%** |
| refreshes / game | ~80 | **11.5** |

**The Root economy bites, and this is the one economic result Phase 4 is entitled to.** A 6-cost
Aedyn card is bought by turn four in **0.9%** of greedy games (88 of 10,000); the median first
6-plus purchase is **turn 12**, and 55% of games never make one at all. The buy curve peaks at
cost 3. The roadmap's worry — a greedy bot reliably affording 6-cost cards by turn four — does
not happen.

**The two bots disagree about the economy by roughly an order of magnitude**, which is the
clearest possible argument for having built both. A player who *wants* Root spends the refresh
valve seven times less often and reaches across the table half as often. Every economic figure
the random run produced was an artefact of flailing, and would have been believed if the greedy
bot had never been written.

**First-player advantage is not visible in the aggregate.** 50.1% random, 52.0% greedy — under
the 55% the roadmap set as the threshold for touching the opening reveal. Held at ~1,500 games per
Harvester and with mirrors included, so the number is not thin. It is still only true of one-ply
play.

> **Corrected while closing Q64.** This is an **average of very large effects in both directions**,
> not an absence of one: the mirror diagonal runs from 4.3% to 71.0%. What the aggregate says is
> "the effects cancel". The mechanism is the mutual-kill tiebreak — in a symmetric position where
> striking an equal defender loses the exchange, the whole matchup turns on who moves first.

**One result pointing the opposite way from the question that raised it: Ricon.** Q34 kept him as
printed on the worry that his Root-Induced form summons twice a turn with no drawback. Random
play puts him mid-table at 48.6%; greedy play puts him **last of twelve at 28.8%**. Not a
conclusion — a one-ply bot is bad at using a second summon, and the measurement is as much of the
scoring table as of the card — but the first evidence has the opposite sign from the concern, and
Q34 now waits for Phase 6 rather than for an argument.

**The Harvester spread is 32%–68% under random play and 29%–84% under greedy**, with Marco,
Doralu and Nobb on top of both. That is a real signal about *something*, and Phase 4 is not
allowed to say what: it is the baseline Phase 7 measures its changes against.

### What Phase 4 found that the rules had not

Two bugs, and neither was found by the thing built to find bugs.

- **The board was transposed** — 5 wide by 6 deep, not 6 by 5. Found by the owner, reading the
  first rendered board that had ever existed. Ten thousand random games could not have found it:
  every one of them was played correctly on the wrong board.
- **Scout put one card in two zones.** Found by the greedy bot on its first game, because it
  reads the **view**, where hidden-zone instances are dropped — in the god state nothing is wrong
  and everything resolves. Ten thousand random games had not noticed. The rule that made it
  visible ("bots read the view, so the run doubles as a redaction test") was written down for a
  different reason and paid off here.

The lesson worth carrying to Phase 5: **the bugs were found by looking at the game, not by
running it.** A renderer built before the client, and a bot that sees only what a player sees.

---

## Phase 5 — Client `[~]`

Only now. Building the view earlier leaks rules into the UI layer.

### The order to build it in

Each step says who does it and what *done* looks like, so a step is either finished or it is
obvious what is missing. **Owner** steps need this machine, this person's art, or this person's
judgement; nothing else can do them.

**Prerequisites — owner, and worth clearing before any client code**

1. - [x] **Godot 4.7 on PATH.** Already true when the step was written: `godot --version` reports
        4.7.1 and the suite runs 419 passed with **no skips**, so the protocol test really does
        invoke Godot rather than skipping past it.
2. - [x] **`websockets`, and the engine importable.** The blocker was not the dependency:
        `websockets` is imported inside `serve()`, so `--help` never reached it. It was that
        `aedyn_climb` is a source tree and only `conftest.py` ever put it on the path.
        **`uv` is not installed and there is no lockfile**, so the roadmap's `uv sync --group
        server` is not usable as written; `python -m pip install -e ./engine` is the honest fix,
        since `engine/pyproject.toml` already declares `packages = ["src/aedyn_climb"]` and that
        is what the declaration was for. With it, `python -m engine.server.app --help` works from
        the repo root with no `sys.path` bootstrap at all.
3. - [x] **Web export templates for 4.7.** All seven web templates are installed. It did block
        step 12, exactly as predicted, and in a way worth writing down: **4.7's template manager
        downloads templates individually, and the release publishes no individual templates.**
        There is one asset, the 1.28 GB `.tpz`, and the manager pulls members out of it over HTTP
        range requests -- which is why six arrived and `web_nothreads_release.zip` failed on its
        own, and why retrying and changing mirrors did nothing (there is one mirror, and the asset
        behind it was fine). The fix was to do the same thing by hand: read the zip's central
        directory over ranges and take the one member, ~10 MB instead of 1.28 GB. If another
        template ever fails the same way, that is the cheap route rather than *Install from File*.

**The client**

4. - [x] Server smoke test: `engine/tools/smoke_client.py`, which imports nothing from
        `aedyn_climb` — it proves the *wire*, not the engine. `--validate` checks the received
        frame against `message.json`, so a green run says the transport obeys the contract rather
        than merely carrying bytes. Seat 0 prints 13 instances and 16 legal actions; seat 1 prints
        8 and **0**, which is correct and is documented in the file, because the seat that may not
        act is sent an empty list on purpose.
5. - [x] **Godot: a socket that speaks the protocol.** `client/net/socket.gd` as the autoload
        `Net`, with `client/net/envelope.gd` holding the frame shape and the version check. A
        signal per message type; no rules, no board, and **no send queue** — a queue would be the
        first piece of client-side game state.
6. - [x] **The board**, in 3D. See below.
7. - [x] **The card scene** (Q54), built from the card JSON. See below.
8. - [x] **Card art** — owner. The art is in and the owner's own frame, `assets/art/frame/frame.png`,
        is now **pasted rather than redrawn**: the border, its zigzag arrow slots and its corner
        chamfers are the artwork, and the client draws only the colour that fills a slot. Step 7's
        procedural frame is gone; its layout did not move, which is what step 7 said would happen.

        **The frame's geometry is absolute pixels, not fractions of the card** — the slot pitch is
        94.5 px on the short edge AND on the long one, so no pair of fractions can say it. That is
        why `card_layout.gd` measures in the artwork's own 744x1039 space. Two files describing one
        thing is the drift this repo keeps paying for, so `test_frame_art.py` re-derives every one of
        those constants **from the PNG** and fails if the two disagree — the same shape of guard as
        the generated card bundle in step 7, and it caught the chamfer leg being 7 px short on the
        first run. Re-export the frame with its slots anywhere else and the test says so, instead of
        the arrows quietly sliding off them.

        **A Root amount is one markup token**, `[root]N[/root]`, and it is the only markup a locale
        string may carry — the green symbol *is* the word, so "Gain 2 Root" printed it twice. A token
        rather than a search for the word "Root", which would also find `Root-Induced State` and
        `Root Bat` and would stop working the moment a translator reworded the sentence. See
        `effect-model.md`.
9. - [x] **Targeting highlights driven by `legal`**, never computed client-side. The list arrives
        with the state for exactly this reason. *Done when:* selecting a card lights only tiles
        the engine offered, and nothing lights when `legal` is empty. See below.
9a. - [x] **The steps, shown and switched.** A bar across the top: Preparation, the three Steps,
        End Phase. See below.

9b. - [x] **Drag to act, not click-then-click.** And the client sends its first board action.
        The path question it inherited turned out to be mostly a non-question -- see below.

9c. - [x] **The second playtest's two answers: what a Step is, and where the money is.** Both
        turned out to be rules rather than rendering, and both are written up in
        `closed-questions.md` (Q59, Q60) rather than here. See below.

10. - [x] **Chain / priority window UI** — the part players will find confusing, and the part the
        protocol reserved shape for since Phase 2. Both done-conditions met, and the second one
        needed a tool: see below.
11. - [x] **Hotseat, end to end** — owner plays a full game. Not a mode: two JOINs down one
        socket. *Done when:* a game reaches a winner without touching the terminal. **Two client
        windows against one server play a whole game to a winner**, which is the done-condition
        met. Protocol **2.5** landed here, and so did the three things playing found: **activation
        chips**, the **outcome banner** and the **refresh valve** -- see below.

        Step 6's question -- whether this should have been the greedy bot rather than a second
        seat -- is answered by not needing an answer. Hotseat proved the client end to end, and
        the bot-as-opponent is still worth having for the reason step 6 gave (it serves *does this
        feel right* better than passing a device does). It is not a client change: `Session`
        already applies actions and `GreedyBot` already exists, so it is the server acting for
        seat 1 on its turn, and it belongs where the opponent question actually lives.
12. - [x] **Web export, verified in a browser.** Compatibility renderer only. Two tabs against one
        server play from both sides -- which is also the first half of step 13, since a tab is a
        connection. The preset is a build product written by `engine/tools/make_export_preset.py`,
        and the export exposed one real gap: **a browser has no command line.** See below.
13. - [x] **Network**: one seat per connection, two machines. The server already cannot tell the
        difference. *Done when:* two browsers finish a game against each other. **No code changed**,
        which is what step 12 predicted: a seat is a connection either way, so the whole of it was
        `--host 0.0.0.0`, a firewall rule and `?server=ws://<lan-ip>:8765`. The recipe is in
        `README.md` under *Play across two machines*, along with the two things that bite -- a
        `ws://` socket is blocked from an `https://` page, and 8765 has no authentication and must
        not be port-forwarded.
14. - [x] **Ship to playtesters** — owner. Tag it `playtest-v0.1`. **The download was 124.3 MB and
        about 80 MB of that was card art imported losslessly** — see step 12's write-up.

        **The texture decision is made and measured: 124.3 MB -> 47.9 MB.** `client/project.godot`
        carries an `[importer_defaults]` block importing textures lossy at quality 0.85 and capping
        them at 1536 px, so the 87 MB of `.ctex` became 9.6 MB and the pck 86 -> 9.9 MB. What is
        left is the 37.7 MB wasm runtime, which is Godot's and not ours. It lives in project.godot
        rather than in the `.import` files because `client/assets/` is a gitignored build product
        and a per-file setting there does not survive a re-sync.

        Reading a card at 4K went with it: the inspector was upscaling the board's 512 px bake to
        the ~1000 physical pixels it draws at, and now asks for `DETAIL_TEXTURE_HEIGHT` instead.
        A second resolution, not a second renderer — the board keeps 512, because a card at 49
        degrees across a table cannot show the difference and a face costs 4x the VRAM at twice the
        height.

        **Shipping is answered rather than deferred.** The owner is the playtester for now, so
        "ship" means the pipeline exists and is provable solo: two browser windows, one with
        `&seat=1`. The hosting question that blocked it is closed — a Cloudflare quick tunnel needs
        no account, and a player's client reaches the engine because the HOST dials out rather than
        the player dialling in, which is what makes it work from behind a domestic router. The five
        commands are in `README.md` under *Playing with someone on another network*.

15. - [x] **Pack your own bag, and save it.** The engine has taken `bags` since Q26, so this is
        plumbing and UI rather than a rule: `Session` and `engine.server.app` need to accept two
        bags, the protocol needs a way to send one before the game starts, and the client needs a
        screen to build one on. *Done when:* a bag built in the client survives a restart as a
        named preset and is the bag the engine deals.

        **Know what the choice actually is first.** The buildable starter pool is **eight cards**
        -- four factions x (one creature, one Provisions) -- and a bag is normally the two of your
        Harvester's own faction. So today a "deck builder" is a single slider from 0 to 10, and
        7/3 against 9/1 against 5/5 is the whole space. That is Q26's sweep with a UI on it, which
        is worth having and is not what a player will think a deck builder is.

        Whether a bag may hold ANOTHER faction's starters is the question that turns the slider
        into a builder, and it is a rules question rather than a UI one -- it is Q27, and
        `CLAUDE.md`'s balance order says the pool widens after the Aedyn is tuned. So: build the
        plumbing and the preset store now, keep the pool as it is, and let Q27 fill it later
        without the client needing to change.

        **Done, and it is protocol 2.7.** `SET_BAG` is the fifth message type -- a different act
        from JOIN, since a seat may join without packing and may repack before the first action.
        The write-up is in `shared/protocol/README.md`; three things are worth repeating here.

        **The game is rebuilt rather than edited.** A bag is shuffled during setup, so changing
        one afterwards would mean reaching into a shuffled pile, and the seed would stop
        describing the game. `new_game` from the same seed is exact, and free only because
        nothing has happened yet -- which is what `error.game_begun` enforces. Both seats are
        told, because the bags shuffle off one generator in player order and one seat repacking
        moves the other's deal.

        **The rule stayed in the engine.** `setup.check_bag` decides size, faction and shape; the
        server relays the key. `setup.starter_pool` decides what may be packed, and it reaches the
        client **in the generated card bundle** rather than being re-derived in GDScript from
        `source` and `faction` -- which is the version of this that would keep answering the old
        way when Q27 lands. `test_bag_client.py` runs the real client and compares its pool
        against the engine's, so that cannot drift quietly.

        **Two files hit the 300-line limit on the way**, and both splits were the right shape
        rather than a shave: `WireLog` took the transcript out of `main.gd` (the thinning step 10
        asked for), and `BagPresets`/`BagPresetRow` took storing-and-picking-a-kept-bag out of the
        builder. One thing to remember: **a node parented in a `--script` SceneTree is never sent
        `_ready`**, and the autoloads do not exist there either, which is why `card_db.gd` now has
        a public `reload()`.

16. - [x] **Decide what the RL agent emits, before there is one.** Q61, and **Q62** raised
        alongside it. Three different questions wear the word "output" -- the action the policy
        picks, the numbers a balance pass reads, and the artefact a training run leaves behind --
        and only the first is fixed by the protocol. Settling it now is what stops Phase 6
        producing a strong agent that answers no balance question, which is the failure mode
        `CLAUDE.md` already warns about for reward shaping.

        **All three are answered and built**, which took the step past a decision and into the
        first half of Phase 6: `shared/protocol/action_index.json` (the space),
        `engine/data/results.db` (the log), and a checkpoint plus a manifest pinning the card set
        it was trained on. Q62 is the owner's correction to the plan -- the Aedyn is measured like
        everything else, against a band rather than against 50%. See below.

17. - [x] **Watch a bot game back.** A replay viewer: step forward, step back, play/pause at a
        chosen rate. *Done when:* a finished game can be read a position at a time. **Done** --
        `engine/tools/make_replay.py` writes the frames and `--replay=` steps through them.

        **It needed no engine work and no protocol change**, which is the interesting part.
        `replay(seed, actions)` has existed since Phase 3, `play_match(keep_log=True)` since
        Phase 4, and nothing about a game is stored anywhere because the bots are seeded off the
        match seed -- so `--from-run` pulls a game out of a ten-thousand-game sweep from the one
        line that sweep wrote. The tool walks the log and writes a `{state, legal, blocked,
        caption}` per position: the same document `--fixture=` already took, many times over.

        **A replay is a list of positions, not a game being played**, and that is what keeps hard
        rule 1 true of it. Stepping forward chooses a different index in a list the ENGINE
        computed; the client evaluates no rule to do it, and stepping BACKWARDS costs nothing
        even though the engine has no undo, because frame 11 was worked out once and kept. Every
        frame carries an empty `legal`, so the board is dark and unclickable while you watch --
        the picture a seat that may not act already gets, rather than a "watching" mode somebody
        had to invent.

        Two things fell out of building it. The captions are the ENGINE's sentences
        (`text.actions.describe`, the renderer the terminal log uses), rendered at record time
        because describing an action needs the state from before it -- the i18n rule is intact,
        the `ui.action.*` keys are merely resolved early, which for a dev artefact of one run is
        the honest thing anyway. And `main.gd` was at 283 of its 300 lines, so the wiring went
        into `ReplayView` rather than into it; the file still wants the thinning step 10 asked
        for.

18. - [x] **One screen to start from.** Every use of the client was a different command line -- a
        game was a server in one terminal and `godot --path client` in another, a bag was the `B`
        key inside a running game, a replay was `--replay=`, and playing the greedy bot was not
        one of them at all. A main menu instead: **Play**, **Pack a bag**, **Replays**. Play
        chooses the opponent -- greedy, random, another person (shared screen, host a game, join a
        game) and, once Phase 6 has one, the RL agent -- plus both Harvesters and a bag per seat.

        **Done: `godot --path client` reaches a live game against the greedy bot with no second
        terminal and no flag**, and the client starts and stops the engine itself. Protocol **2.8**
        landed here; the write-up is in `shared/protocol/README.md`. What is worth repeating:

        **The bot is server work, which step 11 said before it was built.** `BotSeat` holds a seat
        the way a connection does -- it picks from the list `Session` already produced and hands it
        back through the same `handle` -- so a bot and a person reach the engine by exactly one
        route and the client cannot tell them apart. One broadcast per bot turn: the intermediate
        states would arrive in the same burst and flash past unread, so **pacing the bot's moves so
        they can be watched is deliberately not in this step**. It needs the client to hold a
        queue, which is the first piece of client-side game state and not something to add by
        accident.

        **The client is told which opponents exist rather than listing them.** `SERVER_INFO` is the
        only unprompted message in the protocol and carries `bots.POLICIES`, so the Phase 6 agent
        appears on the menu by being registered and nothing in GDScript changing. The same move as
        the starter pool riding in the card bundle -- and it needed a second one: `NEW_GAME` checks
        Harvesters against **`setup.playable_harvesters`**, a new engine function, because "every
        card whose type is harvester" includes the four `*_root_induced` forms and dealing one
        would start a game from the middle of a transformation.

        **The flags all still work, and that was the constraint.** Every existing recipe is what
        the headless checks and every screenshot run on, so the menu is what happens when
        `--server=`, `--seat=` or `--shot=` did NOT say which game this run wanted. `main.gd` is
        finally the thin router steps 10 and 17 both asked for: `_build_table()` moved out to
        `table_view.gd`, and each screen is its own file.

        **Three things only running it could have found**, all in the launcher:

        - **`OS.create_process` inherits Godot's working directory, which is the PROJECT folder.**
          `python -m engine.server.app` only resolves from the repo root, so the server started and
          could never be reached -- and the only evidence was a socket that never opened. The fix
          is `engine/tools/serve.py`, which puts both paths on `sys.path` itself and takes the same
          arguments; the client runs it by absolute path and knows nothing about namespace packages.
        - **Two things polling one `WebSocketPeer` deadlock.** `Net.open()` throws away whatever
          the peer was doing, so a launcher retrying a connection while the client retried the same
          connection destroyed each other's handshake forever. One opener, awaited by everyone else.
        - **Reopening a peer that is still CONNECTING is the same bug at a smaller scale**, because
          a handshake takes longer than a sensible poll interval. `Net.is_connecting()` exists for
          exactly that check.

        **A shared screen needed one piece of configuration, and it is worth naming.** A client
        holding both seats is sent both views of every position, and `broadcast()` returns them in
        seat order -- so without `Net.showing` a shared screen would draw seat 1 all game, which is
        nobody's decision. It chooses between two documents the engine already wrote and evaluates
        nothing, which is the same category as `--seat`. The camera swing came free: the grid is
        seat-independent and the board re-seats itself off `state["perspective"]`, exactly as step
        6 predicted.

### Step 6: the board is 3D, and the camera carries the seat

Prompted by a Master Duel screenshot, and the decision is worth recording because it removed a bug
class rather than adding polish.

**The grid never moves.** Tile `(x, y)` has one fixed world position for the whole game, and the
seat decides only where the **camera** stands — seat 0 at `+z`, seat 1 at `-z`, both looking at the
middle of the board. The 2D alternative needed a seat→grid mapping where seat 1 is a 180° rotation,
and writing that as a mirror is **invisible on a near-symmetric opening position**: exactly the
shape of the transposed-board bug Phase 4 found by eye. There is now no second coordinate system to
disagree with the first. If a seat looks wrong the camera is wrong and the board is still right,
and the two are checked separately.

That also made the ASCII comparison stronger rather than weaker: because occupancy is
seat-independent, `Board.debug_grid_lines()` is a **direct** comparison against `render_state` for
either seat, with no rotation to undo.

**The camera angle is a legibility rule, not a taste.** ~49° above the table, which is higher than
Master Duel's. Master Duel can afford a shallow cinematic tilt because it has ten zones in two rows
and position barely matters; this board is thirty tiles and Phase 7 wants positioning to be the
skill, so the camera stays high enough to count tiles between two cards.

**Two things the renderer had to decide, both forced by hard rule 1:**

- **No attack and no remaining HP on a piece.** *(Reversed in step 11 -- protocol 2.5 puts the sum
  on the wire. The reasoning below is why it had to be the ENGINE that did it.)* The state carries
  `damage` and `modifiers`;
  turning those into effective stats is `effective.stats()` and `effective.remaining_hp()` — base
  stats from the card JSON, plus every modifier, minus damage. Summing modifiers in GDScript would
  be rules in the client. The piece shows what the wire actually says, and **step 7 inherits the
  question** rather than rediscovering it. The third option — putting derived display stats in the
  state — is a Phase 2 contract change and was not taken.
- **A card face is unshaded.** The key light is fixed in world space, so a lit face reads bright
  from seat 0 and dark from seat 1 — the same card telling the two players different things. The
  card still *casts* a shadow, which is what grounds it on its tile.

**The set, added after the first board rendered.** Prompted by a Master Duel screenshot and the
owner's board painting. The diagnosis worth keeping is that the gap was never the quality of the
painting: **a flat image cannot occlude anything**, so it reads as a decal at any resolution. Depth
comes from objects at different distances. So the tiles became solid slabs with a top edge for the
light to catch, the playfield got a plinth and a frame, a rim light was added behind, and the
painting was moved to a curved wall in the distance with the arena floating in front of it.
`arena.gd` owns all of it, split from `board.gd` so set dressing cannot end up depending on a card.

**Framing is one setting in three parts, and the parts fight.** Where the eye *is* decides how the
board reads -- depth compresses by sin(angle), so the ~40 degrees here keeps 64% of true depth and
a row stays countable. Where the eye *looks* is then free, and aiming above the board is what makes
room for a background at no cost to the foreshortening; but tilting up raises the bottom of the
frame, so distance and FOV have to pay for it or the near tile row crops. Moving any one of the
three alone breaks the other two.

**One thing that cannot be tuned away**, written down so it is not rediscovered: looking down at a
board, the window past its far edge is inherently **wide and short**, and that aspect comes from
the FOV and the tilt -- moving a backdrop nearer or further does not change it. A 3:2 painting can
never fill the background here. Only a band of it is ever visible, and the backdrop's placement is
the choice of which band.

**Three renderer traps, each of which looked like something else:**

- **Fog paints over the sky.** The sky sits at infinite depth, so fog applies to it at full
  strength by default and it stops being a sky at all. Past the open bottom of the backdrop it
  showed as a large pale dome that no amount of retuning the sky's own colours touched.
  `fog_sky_affect = 0` -- fog belongs on the geometry.
- **Texture `v` runs down from the top of the image.** A fade meant to sink the painting's waterline
  into atmosphere darkened the sky instead, and looked exactly like a fade that had not been
  applied.
- **Seam count has to be chosen against the seat count.** Two seats 180 degrees apart and a
  backdrop wrapped three times puts seams 120 degrees apart, and one seat stares straight down a
  join. Two wraps turned a quarter turn puts both seams on the flanks and centres a whole copy of
  the picture behind each end of the board.

**Art lives outside the Godot project and is copied in** by `engine/tools/sync_assets.py`, since
Godot cannot import across its own project boundary. `client/assets/` is a gitignored build
product. The backdrop is capped at 2048px on import: the source is 5376x3584, which is ~77 MB of
VRAM uncompressed and would not survive web export.

**The flanks mirror for the viewer; the board never does.** Each player gets the market on their
left and their own piles on their right, whichever end they sit at -- which a fixed table cannot
give both of them at once.

It is safe here for a reason that would not hold one metre to the right: **the zones carry no
geometry in the rules.** Observation is a list index, and every spatial predicate -- `in_range_of`,
`in_front_of`, attack and summon patterns -- reads board tiles. Nothing about a card's legality
knows which side its market was drawn on. Mirroring the *grid* is the bug this project already
found once, and the grid stays seat-independent.

The trade was reasoned out by scenario, which is what made it decidable:

| | seats per client | needs to turn round? |
|---|---|---|
| AI vs AI | one view | no |
| Player vs AI | one | no |
| Player vs Player, online | one each | no |
| Player vs Player, one screen | two | **yes** |

Only the last needs it, and mirroring **forecloses it**: a camera orbiting 180 degrees around a
fixed table *produces* the fixed-table result by construction, and that is what makes the move
legible -- nothing changes but the viewpoint. With a mirrored layout there is no honest motion to
show, because the world itself changes, so it would have to be a cut with the cards teleporting
across the table. Mirroring and animating are alternatives, not a pair.

**This puts a question on step 11, which is currently hotseat.** Its stated purpose is that "a game
reaches a winner without touching the terminal" -- proving the client works end to end. Player
versus the greedy bot proves the same thing, serves the owner's actual need (does this feel right)
better, and needs no device-passing screen and no hidden-hand handover: `GreedyBot` exists and
`Session` already applies actions, so the server need only act for seat 1 on its turn. Nothing is
burned either way -- the server's two-JOINs-down-one-socket support stays and stays tested,
whether or not a client ever uses it.

**Glow is faked, deliberately.** Tile frames are drawn with an additive shader rather than by the
Environment's glow, because glow support in the Compatibility renderer cannot be relied on and
Compatibility is what web export requires. It looks like glow on any renderer and costs nothing.

**Art lives outside the Godot project, and is copied in.** Godot cannot import a file outside its
own project folder, and `assets/art/` is deliberately not under `client/`. `engine/tools/sync_assets.py`
copies changed files into `client/assets/`, which is gitignored as a build product — `assets/` stays
the single source of truth. This recurs at step 8 and at step 12.

**Rendering is checked from a terminal.** `godot --path client -- --shot=board.png` renders one
frame and quits, because a rendering step cannot be checked by a test that never draws anything and
every remaining Phase 5 step is a rendering step.

### Step 9: the hand was the missing half, and colour was not enough

**`targets.gd` is a transcription, and saying so is the whole design.** It holds a table of what
each action type names -- `MOVE` its path, `STRIKE` its target's square -- and reads tiles out of
actions the engine already decided were legal. It computes no range, no reachability and no cost.
The distinction matters because the two look identical on screen and only one of them stays right
when an aura, a Taunt or an exhausted card changes what is really possible.

**The hand had to be built to finish the step.** Half the cards a player selects are in hand -- a
Fruit to eat, a creature to summon -- and until now the hand was in the state and nowhere on
screen. It is a 2D strip rather than cards laid on the table for a reason about the camera: at 52
degrees, anything flat in the near foreground is foreshortened worst exactly where it has to be
read. The empty band `CAMERA_AIM_HEIGHT` leaves under the arena is where it goes.

**Two things only a render could have found**, which is what `--shot` is for:

- **Colour alone did not read.** Idle blue and offered green are far apart on paper and the same
  tile at that size and angle -- the first render had to be difference-checked against an
  unselected one to prove the highlight was there at all. The states now differ in how MUCH of the
  tile is lit as well: idle is a rim, offered floods the square. That survives the distance, the
  angle and a colourblind player, and colour never has to carry it alone.
- **A card covers its own tile.** A strike target or a Fruit's Consumer is a CARD, so lighting the
  square underneath it lit nothing anybody could see. The piece grows a halo outside the rim that
  says whose it is -- two rings, because whose card it is stays true while it is being aimed at.

**Offered splits green and red, and that is about intent rather than legibility.** The Consumer of
a Fruit may be the opponent's card (`rules_overview.md`) and a strike target always is: both legal,
both offered, and opposite intentions. One colour for the pair made feeding the enemy Harvester
look like feeding your own. Read off `controller` against the viewing seat, so it is still the
state talking. An empty offered square is green -- no card is standing on it, so it takes no side.

That the rule is safe rests on two engine facts, and only one of them was under test. Root goes to
the player *resolving*, never to the Consumer's controller, so a Fruit on an enemy card never funds
them; and Root resets to 0 in Preparation, so nothing carries. The first now has a test of its own
in `test_engine_effects.py` -- either half alone would let a Fruit pay the wrong player.

**Two steps came out of the first playtest of this**, both about how an action is expressed
rather than about what is legal, and both are 9a and 9b above: nothing on screen says which Step
is open, and clicking twice is the wrong verb for putting a Fruit on a card.

**Clicking a lit tile does not send anything yet, and that is deliberate.** Two routes to one
square cost different amounts of movement, which is why `action.json` makes MOVE carry the whole
PATH; a click that picked one of them would be the client choosing on the player's behalf, and
that is a rule. Step 11 has to ask the question properly.

**Picking a tile is arithmetic, not physics.** A ray against the plane the cards lie in, through
`BoardSpace.tile_of` -- the inverse of the mapping that placed the tiles. The thirty Area3Ds
step 6 had left ready were deleted: they were a second, physics-shaped copy of a mapping this
project keeps in one place on purpose.

`test_targeting.py` runs `targets.gd` headlessly over a real `Session` opening and compares it
against tiles derived independently from the same wire format -- including the empty-`legal` case,
because two empty sets are equal and a client that lights nothing would otherwise pass. It also
round-trips all sixty tile centres, both seats, through the pick ray: clicking is the half of
step 9 no screenshot can check, and a mirrored seat would show up there as a tile picking back as
a different tile.

### Step 9a: the bar reads the shape of `legal`, and sends the first action

The playtest complaint was that a card would simply stop offering moves and nothing said why. The
reason was a rule the engine has always had -- three Steps, any order, each once, and once one is
under way the engine offers nothing from the other two. All of it was in the state and in `legal`
already; none of it was drawn.

**The client cannot work out which Step is open, and must not.** `legal.open_step()` reads it off
the board -- a card that has moved says the Movement Step is under way -- and the protocol never
writes it down. So the bar reads it out of the one thing a client is entitled to: **the SHAPE of
the list the engine sent.** The engine offers an `END_STEP` for every Step a player may take, which
is every unspent one when none is open and *only the open one* when one is. A Step whose sibling
was excluded is therefore open, and the exclusion is the evidence.

**The one case that cannot be told apart is the one where the difference means nothing.** With a
single unspent Step left, "under way" and "not begun" offer exactly the same actions. The
distinction is only ever legible when it EXCLUDES another Step, and exactly then it is derivable --
which is why the ambiguity is written down in `steps.gd` rather than fixed by reading
`moved_this_turn`, which would be the engine's rule restated in GDScript.

**Master Duel's bar, inverted.** There, pressing a phase MOVES you into it. Here nothing begins a
Step -- you begin one by acting -- so pressing a chip **ends** it, which is the only thing
`action.json` offers. A chip is pressable exactly when the engine put an `END_STEP` for it in
`legal`, and what is sent is that entry itself.

**The third done-condition was already met before the step started**, and saying so is the point:
"a card offers only what the current Step allows" is the engine narrowing `legal`, and the client
was already obeying it by transcription. What was missing was not the behaviour but the
explanation. The bar adds no filter of its own -- a client-side one would need a table mapping
action types to Steps, which is precisely the thing the condition forbids.

**Colour never carries a state alone**, carried over from step 9's tiles. The four states differ in
how much of the chip is lit as well as in hue: a rim for merely available, a flood and a solid pip
for the one under way, and a spent Step is **struck through**, which survives any palette and any
eye. The pip is a place-marker, so the two Phase chips do not wear one -- End Phase is a button,
not somewhere a turn can be. Everything is drawn rather than typed, the same decision
`card_glyphs.gd` made: the default font has nothing dependable for a tick or a caret.

### Step 9b: the path question mostly dissolved, and the engine is where it went

Step 9 stopped short of sending anything because two routes to one tile can cost different
movement, so a click that picked one would be the client choosing on the player's behalf. 9b was
supposed to answer that with the route the pointer traced. It did not need to.

**Applying every competing route and diffing the resulting states settles it outright.** The only
thing two same-destination routes can disagree about is `moved_by_effect_this_turn` -- the Jump
verdict, which `resolve_move` reads off the last two tiles. Movement is calculated all at once so a
cheaper route buys nothing (Q56); no trigger in the vocabulary fires on a tile being *passed
through*; and the route the state remembers sits in the pending chain frame and is gone once it
resolves. Over eight random games that is 4,905 MOVE entries for 4,661 distinct outcomes -- of the
315 destinations reachable more than one way, **113 are a real walk-or-jump choice and 202 are one
move written out several times.**

So the question was never the client's. It belonged to `legal_actions`, which was offering
redundant actions: **enumeration and offer are two jobs.** `legal_paths` still finds every route
because legality needs them; `offered_paths` hands over the shortest per (destination, jumped).
That matters twice over -- a client could not tell the meaningful pair from the meaningless ones,
and Phase 6 masks this list, where duplicates split one move's probability mass and bias a uniform
policy toward whatever destination happens to have the most routes.

**What survives is a real decision, and the client refuses to make it.** Walking to a tile and
jumping there off your own card differ by Moved by Effect, which is what a waiting Lie in Wait is
looking for. Six cards print Jump and two are Harvesters, so it is not exotic. `route_view.gd`
draws both routes -- one hopping over a friendly card, one going round -- and puts a numbered chip
above the square. **It names neither of them**: saying "jump" would be a rule the client worked
out, and the chip's label is the route's own length, which is arithmetic on the action.

**Clicking and dragging are one gesture, not two code paths.** A press picks a card up, a release
over a lit tile acts on it. Press and release on the same card is a click that selects; press on a
card and release on a tile is a drag; clicking a lit tile with something already selected is the
old click-then-click. All three fall out of three handlers, which is what stops one working while
the other is broken -- the roadmap asked for both and this is the cheapest way to have both.

**A press on an offered tile acts rather than selects**, even when a card is standing there. A lit
enemy card is one you are about to strike, not one you are about to inspect.

### Step 9c: the playtest asked for a UI and the answer was two rules

Two complaints, and neither was fixable in the client without lying about the state.

**"A mis-drag takes a Step I did not mean to take."** There was no action that BEGAN a Step -- you
began one by acting -- so the first thing a player did with a card was also what committed them,
with no moment in between. `BEGIN_STEP` replaces `END_STEP`, nothing on the board is legal until a
Step is entered, and entering the next leaves the current one. **A Step is spent by being
entered**, which keeps *any order, each once* exactly as it was. Master Duel's bar, now in the
obvious direction: pressing a chip enters that Step, and step 9a's inversion is retired.

That also retired step 9a's cleverest piece, and it should be read as the point rather than as a
loss. The bar used to work out which Step was open from the SHAPE of `legal`, because the engine
derived it off the board and the protocol never wrote it down. `player.open_step` (protocol 2.3)
says it outright. The inference was correct and it was never something a client should have had
to do; the fix was in the engine, which is where every one of these has been.

**"Nothing says what I can afford."** The Root total was in the state and nowhere on screen, and
the market was three face-up cards with no price and no sign of which were reachable.
`root_meter.gd` prints the seat's Root; each Observation slot prints what **this seat** would pay
for it; and a card is lit exactly when the engine put a `BUY` for its slot in `legal`. Both halves
come from the engine, which is the whole design -- the client neither adds the surcharge nor
decides whether the faction exemption applies. A lit card is clickable and buys, which is what
makes the grey mean anything.

**The inspector, which the owner asked for and Master Duel is the reference for.** There, hover
pops an enlarged copy beside the card and a deliberate right-click opens a full detail window --
two tiers, because its hover zoom is only an image. Here the panel is the whole printed face at a
readable size, so the second tier has nothing to add. What is kept is why its hover does not
become annoying: a **fixed place** so the eye learns where to look, a **200 ms delay** so a
pointer crossing the market does not strobe, and **frozen mid-drag**, because aiming a move is not
reading a card. The delay runs in **both directions** -- pointing at nothing empties the panel, so
the right-hand card is always the one under the pointer, and emptying on the same delay is what
stops the gap between two cards flashing it blank on the way past.

**A third complaint needed no ruling at all: you could not look into your own Drained Zone.** The
pile is face up at a physical table and always has been, and both players' are -- the client was
simply drawing every pile as one face-down card and a number. `pile_view.gd` opens it.

**Two placement notes, both from the first look at it.** The panel is **centred on the screen**,
with the inspector's column taken off BOTH sides when deciding how wide it may be -- centring it
in the room left over put it visibly off to one side, which reads as a mistake rather than as a
panel deferring to something. And the **inspector draws above the browser's backdrop**: a pile you
opened in order to read a card should not dim the card. That is now what the HUD's add order
means, and it is written down where the nodes are built -- the hand goes under the browser because
it is behind a modal, and Root, the inspector and the phase bar go over it because all three stay
true while a pile is open.

What is worth keeping is how *which* piles open is decided, because a pile browser is the first
thing in this client that could show a card a seat may not see. It is not a list of zone names:
a public pile arrives on the wire as a list of ids and a hidden one arrives as `{hidden, count}`
with the instances behind it dropped from the map entirely, so the question is whether the engine
sent the contents. The Sproutbag and the Aedyn therefore refuse without being named, and
`test_piles.py` holds that from the other side -- it checks a public pile opens to exactly the ids
the engine sent, and that neither deck nor the opponent's hand opens at all.

**Two rulings came out of the same session.** Q60: a spent Provisions was standing on the board
beside the creature that ate it, so a Fruit now drains the moment its effect resolves. And **Q33
variant 1**, which is the one that reached furthest -- the cross-buy surcharge no longer applies
to a card of your own faction, which is the half of Q17 that had never been paid. It took the
*price* onto the wire with it (protocol 2.4): once the number on the card and the number you pay
come apart, which one applies is a rule, and a client adding 1 to the opponent's row would be
holding it. The market slot now prints `state.prices[row][slot]` and works out nothing.

### Step 10: the responses were already built, and the questions were not

The step that was expected to be the hardest in the client split cleanly in two, and only one half
was new.

**A RESPOND window needed almost nothing.** The Quick effects a player may add to a chain arrive as
ordinary `EAT_FRUIT` and `ACTIVATE` entries with an actor, so the hand lights them and a drag
plays them exactly as on an ordinary turn -- which is what the engine enumerating responses into
the same `legal` list was always for. What was missing was the `PASS` and the fact that a window
was open at all. Dragging a Quick Fruit onto the card being struck was working before a line of
step 10 was written; nothing on screen said it could be.

**The questions were the real work, and there are six of them.** A client that could only ever be
asked things it answers with a card and a tile stops dead on a `CHOOSE_NUMBER`, and a seat that
cannot answer is a game that cannot continue -- so the bar is the general case rather than the two
kinds the fixtures cover. `decision_bar.gd` prints what is being asked and offers whatever
`legal_answers.py` enumerated, sorted **by the shape of the payload rather than by the kind of
question**: one CHOOSE answers all six, so a table mapping kind → payload would be the engine's
rule about what answers what, written a second time in GDScript.

**A question outranks a selection.** While one is open, the lit squares belong to the question and
not to a card the player picked up -- which is the engine's own doing, since nothing else is legal
until it is answered. That is one branch in `targeting.gd` and it is why answering a
`CHOOSE_TARGETS` is a click on the card, where the player is already looking, rather than a list
of names in a panel. A candidate that is *not* on the field -- in a Drained Zone, in a hand -- has
no tile to light and gets a chip in the bar instead. Both send the same document.

**One rule was needed that no card in the set exercises.** `up_to 2` offers one-card and two-card
answers, so the first click cannot be the whole reply; every question actually in the First Set is
`exactly 1`, where waiting for a confirmation would cost two clicks for nothing. So a click sends
when the pick matches an answer **that no larger answer extends**, and otherwise waits for a
*That is all* chip -- read off the offered list by `Chain.extendable`, which knows nothing about
cards. It is probed in the test rather than played into, because a rule that only runs on a card
nobody has written yet is a rule nobody has tested.

**The triggers are answered where they are drawn.** Ordering simultaneous triggers is the one
question whose answer is "these, in this order", so the list IS the question and clicking down it
is the answer; `chain_view.gd` sends as soon as what has been clicked is one of the permutations
the engine offered. The chain itself is drawn **newest at the top**, because Q23 resolves from the
back and a list that put the oldest first would read as a queue -- exactly the wrong mental model.

**The second done-condition needed a tool, and it is worth recording why.** "Both windows in the
Phase 2 fixtures are reachable by hand" could not be done: those fixtures are god-perspective
states with no `legal` list, and a client is only ever handed the two together.
`engine/tools/make_fixture.py` is the missing half -- it redacts a state to **the seat being
asked** (a RESPOND window belongs to whoever was offered it, not to seat 0) and asks the engine
what that seat may say. Its output is gitignored: a build product of an example and the engine,
where a checked-in copy would be one more thing to keep in step.

`--answer=Pass` and `--order=1,0` are the terminal handles for the two, in the family of `--press`
and `--select`, and for the same reason: answering is the half of this step no screenshot can
reach. `test_chain_ui.py` is the data-side check -- the two fixtures plus **the first position of
each decision kind a greedy self-play game walks into**, since a question nobody has ever played
into is a question nobody has tested.

**Step 10's own prerequisite, done first:** `main.gd`'s growth was all command-line handling, so
the arguments, their documentation and `--shot` moved to `cli.gd`. The split is by kind rather
than by size -- `cli.gd` knows what an argument is called, `gestures.gd` knows what a gesture
does, and `main.gd` keeps the wiring and the WHEN.

### Step 11: the one sum a client may not do, and the decision it reversed

Found by playing, which is what step 11 is for: **nothing on the board said how much HP anything
had left.** The piece printed the card's printed stats with `2 damage` written under it, and a
player had to do the subtraction -- when they could, since a creature under an aura has a maximum
that is not the printed one either.

**Step 6 decided this deliberately and step 11 reverses it.** The reasoning has not changed and is
exactly why the engine had to be the one to answer: remaining HP is base HP plus every modifier
plus every aura less damage, and a client computing it would be holding a rule (hard rule 1). What
step 6 could not see from a board with nothing on it is that this makes it the ONE number a player
most wants and the one nobody could show. Protocol **2.5** puts `instance.effective` on the wire --
attack, movement, the current maximum and how much is left.

**View-only, like `prices`.** A view is rebuilt from the god document every time one is sent, so a
derived field there cannot drift; the same field in the state the engine mutates is a second copy
of the truth for every `apply` to remember. That is the mistake the board itself avoids by being
derived from instances rather than stored beside them -- and it cost the golden replays nothing but
the version string, because the god document did not change at all.

**The face is baked with the live numbers rather than having them drawn over it.** One card
renderer (Q54) still, and a live badge therefore sits exactly where the printed one did instead of
beside it. The cache key grew from the card id to the card id AND those numbers, which is what
keeps a damaged copy and a healthy one from being each other.

**A changed stat is ringed as well as recoloured** -- red below what the card prints, green above.
The third time this board has had to learn that colour alone does not survive the size and the
angle a card is read at, after the tiles in step 9 and the chips in 9a.

**The inspector keeps the printed card and grows a line under it**: `HP 3/4 · Attack 2 (prints 0) ·
exhausted`. Not a preference -- a face is baked once per card and worn by every copy, so a panel
showing one copy's damage would be lying about the other three. It is also the right split: the
printed card is what you check a rule against, and what THIS copy is at belongs beside it. That
line is where there is room to say both numbers, which is what answers *why did that hit for five*.

### Step 11: the two things a played game found

Both reported from an actual game, and both were things the client had never been asked to draw.

- **A card's own effects could not be reached.** Every other action names a place -- a MOVE its
  path, a STRIKE its target's square, a BUY its market slot -- so a tile could be lit and a
  release on it could send. **An ACTIVATE names no square at all**, so there was nothing to aim
  at and nothing to press, and the whole Root economy runs through it: exhausting a starter
  creature for 2 Root is how a turn is paid for. The chips ARE the place, drawn over the card
  through `Board.project`, one per ACTIVATE the engine offered.
- **A game ended by stopping.** The losing Harvester left the field, `legal` came back empty, and
  a board with nothing lit is what an ordinary opponent's turn looks like. `winner` has been in
  the state since Phase 3 and `state.json` says in as many words that the field exists *so a
  client never has to work it out* -- nothing drew it. `outcome.gd` is deliberately thin: a real
  end screen is worth having and is not this.

**The chip's label is the card's printed row, and that is an assumption worth pinning.**
`effect_index` numbers the card's effects and the bundle's rows are written in that order, so a
chip quoting the wrong row is a player exhausting a creature for something it does not do.
`test_activations.py` checks the labels against `shared/cards/` rather than against the bundle,
which is the same second-opinion arrangement `test_targeting.py` uses.

**A script that names an autoload cannot be loaded by a headless `--script` run**, and that is
what split `offered_effects.gd` out of `activations.gd`. It is the `steps.gd` / `steps_bar.gd`
split again -- what a chip SAYS is data, where it GOES needs a board -- and here the pattern was
forced rather than chosen: the half worth checking had to be the half with no autoload in it.
Worth knowing before the next check is written, because the failure is a compile error in a file
the check never mentions, and Godot leaves the process running rather than exiting.

**`CardText.plain` came out of the same chip.** Step 8's `[root]N[/root]` is the one markup a
locale string may carry, and a Button cannot draw the green symbol it stands for -- so the raw
token went out to the player on the first render. The token exists so the frame does not print the
word AND the symbol; anywhere the symbol cannot be drawn is exactly where the word is needed back.

**One pre-existing bug fixed on the way**: `Board.card_id_under` indexed `players` on a state that
had not arrived yet. The pointer can move before the first STATE does -- it is wherever the window
opened -- and the win-banner fixture is what happened to make that ordinary.

**One thing found on the way and not fixed**, because it is neither new nor mine: the single-card
gallery render (`--gallery --card=`) is **timing-sensitive**. With identical layout inputs -- same
size, same `text_width`, same computed font size, same two lines -- two runs produce two different
pictures, one with the name's second line inside the bar and one with it dropped below. It happens
on unmodified `card_face.gd` too; adding a `print` to the layout is enough to flip it. Worth
knowing before anybody trusts a one-card screenshot as a regression check.

### Step 11: the refresh valve, and the one number the client refuses to print

The last action in the vocabulary the client could not send. The valve is what stops a row of
three unaffordable cards freezing a player out of the market for the rest of the game, and until
now the only way out of a stuck row was to stop buying.

**It named a place that was already spoken for.** Unlike an ACTIVATE, a REFRESH does name
somewhere -- a slot in your own Observation -- but a press on a market card already BUYS it, and
one square cannot mean two actions. So it is a chip again, `refresh_valve.gd`, beside the card it
would decay rather than on it: the Observation is a column of three, so *below* a slot is on top of
the next one, and the first render put every chip half over the card beneath it. The direction is
**measured, not typed** -- the board's middle tile is projected and the chip pushed that way --
because the flanks mirror for the viewer and a hard-coded "to the right" would be agreeing with
that by luck.

**The chip does not print the price, and that is the interesting decision.** A market slot prints
one because `state.prices` puts it on the wire; the valve's 1 Root is a flat constant in
`market.py` and is not on the wire at all, so a `1` typed into GDScript would be a second copy of
an engine constant with nothing keeping the two in step -- and it is a constant the balance work is
explicitly watching (the flat tax against the flat valve). What the chip says instead is the thing
a client is entitled to say: it exists exactly when the engine offered the action. If the price
ever stops being flat it goes beside `prices` in the view, which is a protocol change and was not
worth one for an integer that has never moved.

**The second chip is what split `chip.gd` out.** `activations.gd` had grown a `_chip` and a
`_style` that were about how a chip LOOKS rather than what it offers, and the amber only keeps
meaning *you may do this now* while everything wearing it agrees -- so copying thirty lines into
the second file was the way to lose that quietly.

`market_check.gd` reads the valve out beside the buyable slots, and `test_market.py` runs the
**spent** position next to the fresh one. A client that drew a chip on every market card looks
right for the first refresh of a turn and offers an illegal action for the rest of it, so the case
that proves the rule is the one where the answer is nothing.

### Step 12: the browser has no command line, and the pck is mostly art

Two tabs against one server play from both sides. The export itself was uneventful -- the project
has been Compatibility-only since step 6, so there was nothing to convert -- and everything
interesting was around it.

**A browser has no argv, and `--seat=1` is how the second player joins.** That is not a cosmetic
gap: without it a web build can only ever be seat 0, so two tabs both ask for the same seat and
the second is refused. `Cli.arguments()` therefore reads the query string on web -- `?seat=1`
becomes `--seat=1`, and `?server=` with it, which step 13 needs anyway. It is worth being clear
that this is **configuration and not a rule**: which seat to ASK for and which server to ask are
facts about a connection, and the engine still refuses a seat it will not give. `gestures.gd`
reads through the same function, so `?drag=2,0:2,1` works too -- the one handle that matters when
something goes wrong only in a browser.

**The preset is a build product, and the tool is the record.** `export_presets.cfg` is gitignored
because it can hold signing credentials for other platforms, and that blanket rule is the right
one -- so `engine/tools/make_export_preset.py` holds the settings instead, with `--check` to say
whether the file on disk has drifted. It drifts by the editor rewriting it, which happens the
moment anybody opens the export dialog.

**Thread support is off deliberately.** Godot's threaded web build needs `SharedArrayBuffer`,
which the HOST enables by sending cross-origin isolation headers. itch.io has a checkbox; GitHub
Pages cannot send them at all and neither can `python -m http.server`. Off means the build runs
anywhere, which is what made this step checkable before picking a host -- and it is why the
single-threaded template was worth chasing when its download failed.

**Screenshots were being packed into the build.** `--shot=` resolves relative to the PROJECT
rather than to the terminal, so every render ever taken landed in `client/`, was imported as a
texture, and was packed by `export_filter="all_resources"`. Ninety of them, plus eighty-seven
orphaned `.import` stubs for renders long since deleted. They now go in `client/shots/`, which
carries a **`.gdignore`** so Godot does not import them at all -- the folder is tracked and its
contents are not. The client's own `tests/*.gd` were shipping too, and are now excluded.

**What that left is the number step 14 has to deal with: the pck is 86 MB, and about 80 MB of it
is card art.** Forty-five faces at ~2 MB each, from source webp totalling 14 MB -- the inflation
is the import setting, not the artwork, because Godot's default 2D import is lossless. With the
37.7 MB wasm that is a ~124 MB download for a playtester. The lever is those textures' compression
mode, which trades card legibility against download size and is the owner's call rather than a
cleanup; it is not a structural problem and nothing about it blocks step 13.

### The browser playtest, and the one thing the client could not explain

Two reports out of the first game played in a browser, and they are opposite kinds of problem.

**A hidden tab stopped the game.** Godot's main loop runs on `requestAnimationFrame`, which a
browser gives a hidden tab none of -- so `_process` stops, `poll()` stops with it, and an
opponent's whole turn queues in the peer's inbound buffer. That buffer is a **64 KB ring shared by
every queued packet** rather than a per-packet cap, and STATE frames reach 13 KB, so about five
fit. Past the end a packet is dropped, and the dropped one is usually the last: the frame that says
it is your turn. Both seats then wait for each other, which is a deadlock rather than a delay, and
only a reload cleared it.

The buffer went to 2 MB, which narrows the window. What closes it is **asking again**: the client
re-sends JOIN when its window is given focus back, and `Session._join` already replied with the
current state, so this needed no protocol change -- it needed a test, since it had been an accident
of the implementation and is now something a client depends on. Focus rather than a timer, because
a poll would heal this bug and hide the next one of its kind, and a client that re-asks on a
schedule stops being a client that is *told*.

**"Razorback Boar can't attack to the back."** It could: its pattern is all eight directions at
range 1. A Chomper standing beside it prints Taunt, and Taunt takes every other target away (Q38).
Not a bug -- but the report is the finding, because **the client had no way to say so.** Which
squares an attacker could otherwise reach is geometry and why one of them is not offered is
`combat.py`'s two-stage narrowing, so a client explaining it would be holding two rules at once
(hard rule 1). The engine knew and the wire had no field for it.

Protocol **2.6** is that field: `blocked`, beside `legal` on the STATE message, carrying the
actions a rule is withholding and the rule that withholds each. Deliberately not "every illegal
action" -- that list is enormous and says nothing. This is the narrow case where geometry offered
something and a rule took it back, which is the only kind a player is surprised by, and a future
rule of the same shape joins the list rather than getting a field of its own.

Three notes on how it is drawn, each a rule this board has already learned:

- **Form, not colour.** A withheld square is the size of an offered one -- that is the whole point,
  it WOULD be a target -- but hatched and unfilled where offered floods. The fourth time this
  client has had to make two states differ in shape as well as hue, after the tiles in step 9, the
  chips in 9a and the stats in step 11.
- **The card is greyed as well as ringed**, because a card covers its own tile. Step 9 learned that
  about strike targets and it bites twice as hard for a state meaning *not this one*.
- **Said before the mistake, not after.** The report asked for a message on click, and there is one
  -- but the hatching and the hover line are there from the moment the attacker is picked up, so
  the usual case is a player who never makes the mis-aimed drag at all.

The sentence is a lookup rather than prose from the server: `reason.keyword` is an id, resolved
through `keyword.*.name`, which is what makes it German the day there is a German locale.
`blocked.gd` builds the words and touches no autoload, `withheld.gd` looks the cards up, and
`targeting.gd` decides when to ask -- the same three-way split as `offered_effects`/`activations`,
and it is what lets `blocked_check.gd` read every sentence the client prints with no project loaded.

**Two files went over the 300-line rule doing this, and were split rather than allowed to grow.**
`Occupancy` takes the pure state-reading out of `board.gd` (who stands where, and the ASCII
comparison), leaving `board.gd` the drawing; `Withheld` takes the withheld lookup out of
`targeting.gd`. `board.gd` had in fact been over since step 11, which is worth noticing: the limit
only works if something checks it.

### Three ways the same gesture failed, none of them the gesture

`--drag`, `--tap` and `--drag-hand` push real events in through `Input.parse_input_event`, so what
runs is the path a player's mouse takes rather than a helper calling the handler. That is the only
reason these were found here rather than by the owner:

- **`unproject_position` answers in viewport coordinates; `parse_input_event` takes window ones.**
  Under `canvas_items` stretch those differ by the scale factor, so a gesture aimed at a tile
  landed on a different one. It looks exactly like a handler that does not work.
- **The GUI hit-tests with `global_position`, unhandled input reads `position`.** Setting only the
  second gave a client where dragging across the board worked perfectly and every press on a card
  in hand silently missed, because the GUI tested at (0, 0).
- **The press that a card in hand had already handled arrived at the board handler too**, where an
  off-board press means "clear the selection" -- so the hand cleared what it had just selected. A
  press cannot start a gesture while one is under way, and saying so fixes it wherever the
  delivery order lands.

One more that was not the gesture at all: a card in hand has no position until the container sorts
its children at the end of the frame, so a gesture driven on the same frame as the state that
built the hand aims at the top-left corner of the screen.

**`--fixture=` came out of needing to see the chooser.** A walk-or-jump position takes a contrived
board, and the client could only ever be handed a state by a socket. It loads `{state, legal}` --
the two halves of a STATE message -- and feeds it through `Net.feed`, so everything downstream is
reached by exactly the path a real STATE takes. Step 10 wants it: its done-condition is that both
windows in the Phase 2 fixtures are reachable, and those are files.

**`--server=` came out of losing a port fight**, and step 13 is two machines anyway.

**One thing for step 10 to do first:** `main.gd` is at 239 lines and the growth is all
command-line handling. It is under the limit and it is the file that is meant to be thin, so the
terminal handles want lifting out before the chain UI adds more.

### What the first action the client ever sent found

Two bugs, neither of them in the bar. Sending anything at all is new -- until now the client only
ever received -- and it went wrong immediately.

- **Every number Godot parses out of JSON is a float, and JSON cannot say otherwise.** A `legal`
  entry that arrived as `"player": 0` went back out as `0.0`, and the server indexed a list with
  it. Fixed in `envelope.gd`, on the way out and for every action type at once, because the
  protocol has no fractional numbers at all -- a per-action fix is one step 11 gets to forget about
  a tile coordinate.
- **The server died on it.** `legal_actions` answers *legality*, not *shape*, and Python thinks
  `0.0 == 0`, so the action passed the legality comparison and blew up inside the engine -- taking
  the connection, and the other player's game, with it. `Session._act` now catches it, tells the
  seat, and **logs the traceback**: the cause was a malformed client, but it is also where an
  engine bug would surface and the two must not look the same from the console. The state is
  untouched either way, since `apply` works on a copy.

**One engine change, and it is a display field.** `phase` said PREPARATION while a creature was
walking, because only `END_STEP` ever called `enter_action_phase` -- `turn.py`'s own docstring said
otherwise and nothing had ever looked. No rule reads `phase`, which is why it survived three
phases; a bar that prints it is what made it wrong. Taking any Step action now ends Preparation,
and buying or exhausting for Root deliberately does not, because both are legal on either side of
that line. Both golden replays moved by exactly one line each.

### The server, and the line through the middle of it

`engine/server/` is two files with a hard line between them, and the line is the design.
`session.py` is a whole match as a **pure message-in / messages-out function** with no socket in
it; `app.py` is a WebSocket adapter with no rule in it. So the entire protocol is tested by
playing games through it without opening a port, and swapping the transport touches one file.

The server **restates no rule**. It checks who is talking, offers the action to `apply`, and
reports the refusal — an illegal move is a caught `IllegalAction`, not a condition written twice.

**Protocol 2.2 gained a third schema**, [`message.json`](../shared/protocol/message.json), and it
is deliberately the thinnest: four message types, no free text, and error reasons that are
**locale keys** rather than sentences, so the server owns no prose. One version number names all
three contracts, checked by a test — a client that can read a state and not an action is broken
in a way a second version would only hide. `message_type` went into the registry rather than
being declared by the schema, per the Phase 2 rule, so `protocol.gd` gained it by regeneration.

Two decisions worth writing down:

- **A STATE carries the view *and* the legal actions together.** Asking for them separately would
  let a client render one board and offer actions computed against another. The seat that may not
  act gets an empty list, and that emptiness is information — it is how a client knows to wait
  without deducing it from `active_player` and the chain.
- **The speaking seat comes from the connection, never from the frame.** A client that could name
  its own seat in the message body could act for its opponent. The one exception is a hotseat
  connection holding both seats, where the body decides only because both seats are the same
  person — which is also why **hotseat is not a mode**: two JOINs down one socket and one down
  each of two are the same thing to a `Session`.


### Step 7: the card renderer generates the derived half rather than pinning it

Q54 offered two ways to keep the frame-row rule from being written twice: **generate it, or
pin the two against each other with a test.** The generated arm was taken, so the done
condition it was written against -- "a test fails if the two row derivations disagree" --
describes a design that was not built. There is no second derivation. `aedyn_climb.frame` is
the one implementation, `gen_card_data.py` runs it, and `test_client_data.py` fails if the
bundle in `client/` is not what running it produces. That is strictly stronger than two
implementations agreeing, and it is cheaper: nothing has to be kept in step.

**Done when, as built:** every card in the set renders (`godot --path client -- --gallery
--shot=cards.png`, three pages), and the row an effect prints in is derived exactly once.

**Three things the printed card needed that the data did not have.** All three came off the
owner's own frame rather than out of the schema, which is worth recording because none of them
would have been found by reading the JSON:

- the name bar prints **two lines**, so a name and its epithet are two locale keys. Splitting
  one string at render time fails on a quarter of the Harvesters -- `Dalora the Tactician` has
  no punctuation to split on -- and a formatting rule hidden inside a translated string is
  invisible to the translator who has to honour it;
- declared keywords print **inline in the infinity row**, with the permanent effect, rather
  than in a strip of their own;
- a Harvester has a **fourth row**, the DNA row, holding its transformation condition. It is a
  printed row that is not an effect, so `frame_row()` can never produce it. The English was
  transcribed from the sheet's `Effect 4` column; the four sentences are the four conditions in
  `effect_shapes.json`, three Harvesters each.

**The rows are sorted into frame order, not effect order.** Nobb lists only his activated
Teleport, and his Jump prints above it under the infinity glyph. Coralwhipper's effects happen
to be listed in frame order already, which is what made this easy to miss.

**The frame is drawn, not composited** -- the owner's call, and the reason is balance rather
than art: while costs and stats are still moving, a procedural frame shows a JSON change
immediately with no art pass in between. `--plain-cards` and F2 strip the decoration for
reading twenty faces in a row. Step 8 swaps the drawing for the real layers; the layout does
not move when it does.

**The glyphs are drawn for a harder reason.** Godot's default font has nothing dependable for
the turn arrow or the crossed circle and nothing at all for a DNA helix, so the bundle carries
the glyph's NAME and `card_glyphs.gd` draws the symbol. Same family of decision as the faked
tile glow: the thing that would have been easy is the thing that renders differently per
machine.

**`project.godot` is Godot's file, and it strips comments.** Anything explained in it is lost
the next time the editor or an `--import` run saves settings, so the two decisions that were
commented there live here instead:

- **`canvas_items` stretch, `expand` aspect.** The design resolution is 1920x1080 and that is
  NOT a cap: with `canvas_items` the 3D scene renders at the window's true pixel size, and the
  number only says what the 2D HUD is laid out against before being scaled. `viewport` stretch
  would cap 3D at that size and upscale it, which is the mode to avoid here. `expand` means a
  wider window shows MORE board rather than letterboxing.
- **`locale/translations` points at a compiled `.translation`**, which is gitignored: Godot
  builds it on import from `res://locale/strings.csv`, and that CSV is the tracked build
  product `gen_translations.py` writes. One source, two consumers.

**One renderer feeds the board.** The 2D face is baked into a texture once per card id and
worn by the board pieces and the market, which is what Q54 meant by one implementation rather
than two -- a later hand or inspector UI is the same scene again. Step 6's ruling survives it
intact: the face shows the card's PRINTED stats, and `damage` and `exhausted` are drawn over
the top, because summing modifiers in GDScript would be rules in the client.
---

### Step 16: three things wear the word "output", and the bounds were set from too small a sample

The step existed to stop Phase 6 producing a strong agent that answers no balance question. The
rulings are **Q61** and **Q62** in [`closed-questions.md`](closed-questions.md); what belongs here
is the work and the two things it found.

**The action space is a canonical flat index**, `shared/protocol/action_index.json`, and it is a
separate file from `action.json` for the reason `action.json` itself gives: that one is the
contract between the engine and the CLIENT, and nothing on the wire ever carries an index. **7,133
indices, ~13 legal per step**, which is the shape `CLAUDE.md` predicted. Positional, because an
`iid` is a per-game string; agent-relative, because one policy has to play both seats.

**It was verified by playing, not by reading.** 545,465 offers across fifty random and greedy
games: every envelope encodes, decodes back to itself, and no two collide. The sweep found the two
places the design is imperfect, and both are now written down rather than hidden — `ACTIVATE`
drops `cost_choices` (safe today, tested so it fails loudly when it stops being), and Apex Ibex's
multi-target answer is the one non-positional index in the space, reached exactly once in 545,465
offers.

**The observation is 2,499 floats over 29 planes**, built from `view(state, player)` and nothing
else — the same rule that made Phase 4's run double as a redaction test, and there is now a test
that says two seats of one position must encode differently. The keyword planes are **derived from
the card set** rather than listed: printed keywords, keywords implied by printing a keyword's row
(the bug Phase 3 found), and keywords another card can grant. Miss any of the three and a plane is
permanently zero.

**What the training run found, and it is the most useful thing in this step.** The bounds were set
from that 50-game probe, where a hand reached 15 cards, so `hand_slots` was 16. A four-million-step
run then met a hand of **17** and died. The codec did the right thing — it raised rather than
clamping, because a silently truncated action is an agent trained on a lie — but **a bound set from
a probe is not a bound**, and the guard cost four hours to learn that. Two changes:

- every bound now carries deck-scale headroom rather than probe-scale, and a test asserts the
  headroom rather than merely asserting the maximum seen fits;
- an unencodable action now ends the **episode**, with the seed, the log and the hand sizes written
  to `engine/data/incidents/`, rather than ending the **process**. The information the raise was
  protecting is preserved; a run is not.

**Throughput is engine-bound, not GPU-bound**, which is worth recording because it decides where
effort goes. Profiling puts the cost in `apply`'s deep copy and `auras.of_kind` — hard rule 4 being
paid for — so the knob is `--envs`, not the network. ~260 env-steps/s across twelve workers on the
4080 SUPER, where a single worker manages 99.

**Evaluation runs on the CPU and across processes**, the opposite of the intuition. Inference here
is one small MLP forward pass per action, so a GPU round trip costs more than the arithmetic it
saves, and sixteen CPU workers beat one GPU doing batches of one.

### Step 16: the balance log, and the correction that makes it readable

`engine/data/results.db` is SQLite, pulled forward from Phase 7 deliberately — balancing always
asks *what changed since the last run*, which is a join rather than a re-scan. The Phase 4 greedy
sweep is imported so there is a baseline to measure against, and imported as
**`legacy-unrecoverable`**: those 10,000 games predate Q33 variant 1, so they were played at
different prices, and `balance_report.py` **refuses** to diff across card sets rather than
averaging two different games. The import reproduces the published Phase 4 numbers exactly — Marco
83.9%, Ricon last at 28.8% — which is what says the ingest and the metrics are right.

**The N×N matrix is the output Q62 exists to name.** 12×12 ordered cells with the diagonal reading
as first-player advantage, and an overall across both seats underneath it, because a Harvester
measured only as player 0 has first-player advantage baked into its number.

**The one thing that would have been read wrong.** The first honest look at the Aedyn table showed
`win rate given bought` tracking **cost** almost perfectly: 8-cost cards near 63%, 1-cost near 49%,
monotonic all the way up. That is reverse causation — a player who can afford an 8-cost card on
turn 40 was already winning — and read naively it argues for nerfing every expensive card in the
set. So a card is judged against its own **cost peers**, by their **median**, with a fallback to
the pool median for buckets under three cards. Both refinements were found by a test written to
check something else: with a mean, an outlier drags its own baseline far enough to hide itself.

Under the Phase 4 baseline, **no Aedyn card breaches the band**. That is a result, and the pool is
left alone until an agent that actually chooses says otherwise.

### Step 16: the ladder says the set is short of interaction, not of synergy

`shared/docs/design-ladder.md` and `engine/tools/card_complexity.py`. Five rungs — vanilla,
activated, triggered, reactive, engine — with each card at the highest it reaches. The measurement
is sharper than the impression that prompted it, and it points somewhere different:

```
  0    1    1.4%  vanilla
  1   22   31.4%  activated
  2   11   15.7%  triggered
  3    7   10.0%  reactive
  4   29   41.4%  engine
```

**41% of the set is on the engine rung, so the set is not short of synergy.** What it is short of
is interaction: **7 of 70 cards can do anything at all on the opponent's turn** — three Quick
Fruits and four Lie in Wait creatures. Everything else resolves unopposed. The trigger histogram
agrees from the other side: 52 `ACTIVATED` and 24 `ON_EXHAUST` against 12 board-event triggers in
the whole set, only 4 of which fire on something the opponent did.

That is the real content of "normal monsters with some basic traps and spells", and it says which
half of the Yu-Gi-Oh comparison to copy: **the trap half, not the combo half.** The chain, priority
windows and the client's decision bar were all built in Phase 2 and Phase 5 step 10 and are tested
— the rails exist and three Fruits are riding them. `ON_DAMAGED` and `ON_DRAIN` have handlers and
no card at all, and `quick: true` is a one-word edit that moves a card from rung 1 to rung 3.

One measurement fix worth recording: counting `type` as a synergy predicate put thirty cards on the
engine rung and made the number useless. "Damage a creature" restricts what may be targeted; it
does not make a card's value depend on which other cards exist.

---

## Phase 6 -- RL `[~]`

The contracts and the harness landed in Phase 5 step 16, because deciding what the agent emits
turned out to require building the thing that emits it. What is left is the training itself and
what the numbers say.

- [x] **The env wraps the engine.** `rl/env.py` is the two-seat game as a stepping object with no
      learning library in sight; `rl/gym_env.py` is the single-agent Gymnasium wrapper PPO trains
      against. The split is the Phase 4 renderer/bot split again, and it is what lets a match
      between two policies be played without importing torch. **The PettingZoo AEC env was not
      built**: nothing would consume it -- `MaskablePPO` needs a Gymnasium env, and `rl/env.Match`
      already defines a two-agent match for everything else. A deliberate omission rather than an
      oversight, and cheap to add if something ever wants it.
- [x] **Action masking**, over a canonical flat space of 7,133 with ~13 legal per step.
      `action_masks()` is the hook `MaskablePPO` looks for, and an index the mask did not offer
      raises rather than being applied.
- [x] **Observation**: 2,499 floats -- 29 planes of 5x6 (own/enemy, harvester, effective attack,
      remaining and max HP, damage, movement, exhausted, moved, struck, summoned, moved-by-effect,
      carries-fruit, plus one per keyword a card can hold or be granted) and vectors for the hand
      per slot, both Observation rows with the price THIS seat pays, Root, deck counts, the open
      Step and the pending chain. **From the view only**, with a test that says so.
- [x] **Reward: sparse win/loss**, no HP-differential shaping -- `CLAUDE.md` is explicit that it
      biases toward aggro and corrupts the balance conclusions this whole exercise exists to
      produce -- and a test asserting every non-terminal step is exactly zero. An unfinished game
      is zero for both, never half a win.
- [~] `MaskablePPO` self-play against a **pool of frozen checkpoints**, seeded with random and
      greedy: an agent that cannot beat the published Phase 4 baseline has not learned anything.
      **The pool half of this never actually ran, and was found in Phase 7.** `train.py` builds
      one `Pool`, hands it to `make_env`, and wraps the factories in a `SubprocVecEnv` -- so every
      worker holds its own pickled copy, and `pool.add_checkpoint` mutated the parent's object,
      which no environment reads. Confirmed by sampling opponents out of two live workers after an
      add: 80 of 80 episodes were still `greedy`. Every run in Phase 6 therefore trained against
      the founding bots ALONE while its manifest recorded an eleven-member pool, and with the
      default share that is **half its episodes against `random`** -- an opponent it beats 95.4%
      of the time. `AedynEnv.add_pool_checkpoint` is now the way in, called through
      `envs.env_method`, and it is opt-in behind `--pool-checkpoints` because each worker loads
      its own copy of every frozen model.
- [x] **The baseline run**, 7/3 held fixed across all 144 ordered Harvester pairs. Five attempts,
      11.3M steps and a behaviour clone got **92-95% against random and 37-46% against greedy**,
      and the paragraphs below are the reasoning from that period. **The `overnight` runs cleared
      it**: 64.0% at 10M and 64.1% at 20M against greedy, past both the 60% gate and the 59.8%
      ceiling a flawless clone of greedy tops out at. Gains flattened between the two.

      **The geometric diagnosis was right after all, and was dismissed too early.** It was set
      aside on the grounds that the match data pointed at an economic gap -- 10.1 buys a game
      against greedy's 19.2 -- and the economic gap was real and was closed by cloning. But the
      observation carried no reach, no `facing` and no attack pattern, so *am I standing somewhere
      that kills me* was not answerable from it, and the recorded games show the agent walking a
      2 HP Harvester onto a covered tile and dying to a 0-Movement Chomper. Phase 7 added the
      three threat planes and an exposure probe to watch them; see below.
- [x] **The missed-lethal probe** (`analysis/lethal.py`, on by default in `eval_agent.py`), because
      "the agent plays badly" is not a number you can watch across a run. It counts the positions
      where a single legal strike ends the game, and whether the policy took it. **Declining a win
      is not always wrong** -- the opponent may hold a quick `ABSORB` they bought and have not
      played -- so a line is classified by whether the ENGINE ever offered them anything but PASS
      while it resolved, and the contested ones are reported beside the unanswerable ones rather
      than mixed in. Found in `eery_vs_frost_seed88`: seat 0 was offered **two unanswerable
      one-strike wins on turn 33 and took neither**, feeding a Warperry that teleported its own
      4-attack creature out of range instead; the greedy bot takes that kill with a score of 1012
      against 12. The same checkpoint in seat 1 took its win the moment it appeared, so this is
      undertraining rather than blindness. Costs ~3.5% of evaluation wall time.
- [x] Expect degenerate strategies (mill-to-stall, Jump/Swap loops). These are **bug reports,
      not balance results.** **None appeared, and the honest reading is that none could have.**
      Across 11.3M training steps and ~19k evaluation games nothing degenerate surfaced: the only
      recurring pathology was the *opposite* of exploitation -- the agent under-buying, missing
      unanswerable lethals, and feeding Fruit to the enemy for no reason (Q67). A policy that
      never cleared 46% against a one-ply bot was never strong enough to find a loop worth
      abusing, so this box is closed as **not observed**, not as *does not exist*. The 12
      `engine/data/incidents/` files are action-space encoding gaps, which are a different bug
      class and were handled where they happened. Mill farming stays open under Phase 7, where
      it is listed against an agent that can actually play.
- [x] **A third probe: the strikes the agent could have WALKED to** (`analysis/reach.py`, plus
      `analysis/approach.py`, which asks the engine, and `analysis/feeding.py` beside them).
      `lethal` counts the wins a policy walked past and `exposure` the losses it walked into;
      neither could see a policy that never repositions in order to attack, which turned out to be
      the larger hole. Over seven recorded games of the searching agent the enemy Harvester was
      already a legal target on 19 turns and went unstruck on 10 (53%), and was reachable **only
      after moving** on 85 turns and went unstruck on 76 (89%) -- the Crimson Nightstalker in
      `ricon_vs_doralu` sat directly behind it for consecutive turns without ever sidestepping onto
      a diagonal. 113 of 308 turns opened with the Strike Step, after which move-then-strike is
      impossible. `feeding` counts the other half: 162 of 808 Fruits fed to an opponent's card,
      76 of them Provisions, which is a pure bonfire (Q72). Both wired into `eval_agent` behind
      `--reach` / `--feeding`; the pair costs **1.2%** of wall time, below `lethal`.

---

### Phase 6: the gate failed first, and it was NOT the pool's arithmetic

**Corrected in Phase 7, and the correction matters more than the original diagnosis.** The section
below concluded that a uniformly-sampled pool had diluted greedy to 1/13 of episodes and that the
agent had learned to beat weak copies of itself. That cannot have happened: no frozen checkpoint
ever reached a training environment, so there were no copies of itself to beat. The run faced
`random` and `greedy` and nothing else. `baseline_share` was still worth having, but it fixed a
problem the run did not have -- and the real waste, half of every run spent against `random`, went
unnoticed for another two phases. Read what follows as the reasoning at the time.

### Phase 6: what the pool arithmetic was thought to be

The first real run was 6,000,000 steps of masked self-play, 7/3 held fixed across all 144 ordered
Harvester pairs, 24 parallel environments, ~420 steps/s on a 4080 SUPER. It finished cleanly. Then
it scored **42% against the greedy bot**, and everything downstream stopped there.

That is the gate doing exactly what step 16 built it for. `greedy_bot.py` has described itself as
"the baseline the Phase 6 policy has to beat to have learned anything" since Phase 4, and the
number was measured **before** a single Harvester matrix was drawn from the agent. A 42% agent
would have produced a beautiful twelve-by-twelve table of numbers about nothing.

**The cause was in the pool, and the two numbers name it between them.** Late in training the
agent was winning **0.56 - 0.77 against its own pool** and 0.42 against greedy. Both are true at
once because the pool freezes a checkpoint every 500k steps: a 6M-step run ends holding thirteen
members, so greedy was **1 in 13 of episodes** and the agent spent 92% of its games against its
own past selves. It had learned to beat weak copies of itself.

This is worth writing down carefully, because it is strategy collapse arriving **through the
mechanism meant to prevent it**. The roadmap has said since Phase 6 was sketched that self-play
needs "a pool of frozen checkpoints to avoid strategy collapse", and that is right -- but a pool
sampled uniformly dilutes its own anchor. Every checkpoint added makes the opponent that actually
matters rarer. The fix is one line of policy and is not a tuning knob: `baseline_share` keeps
random and greedy at a fixed fraction of episodes however many checkpoints accumulate.

**What it cost to find: nothing that was not already budgeted.** The run had to happen anyway, the
gate is a twenty-minute evaluation, and the diagnosis came out of two numbers that were already
being logged.

### Phase 6: the pool was not the problem, and the numbers say what is

The fix worked and the result did not move. With `baseline_share` holding greedy at ~26% of
episodes, a 2M-step fine-tune off the 6M baseline scored **40.9% against greedy** over 2,880
games -- against 42.0% before it. **The pool dilution was real and was not the cause**, and that
correction belongs here rather than being quietly dropped, because the first diagnosis was
confident and wrong.

What the third measurement changed is the shape of the question:

| opponent | games | agent win rate |
|---|---|---|
| random | 432 | **95.4%** |
| greedy | 2,880 | **40.9%** |
| its own frozen pool | -- | 0.56 - 0.77 |

**The agent has learned a great deal.** 95% against random is not a policy that failed to train;
it is a competent general player. It also finishes its games -- 0 unfinished in 3,312 evaluated
matches, where random play hit the 200-turn cap 11% of the time. What it cannot do is beat a
one-ply heuristic that walks at the enemy Harvester and attacks when profitable.

**The first explanation reached for was the observation's geometry, and the match data does not
support it.** The board planes carry occupancy, effective stats, damage, status and one plane per
keyword, and they carry neither card identity nor threatened tiles -- `covered_tiles` and
`attack_pattern` exist, are exactly what `combat.legal_targets` reads, and none of it reaches the
policy. That is a real gap and it should still be closed. It is just not what these games lost to,
and the check that says so is cheap: **the agent is not being rushed.** Games it loses are the
same length as games it wins -- median 16 against 17 -- where a player dying to threats it could
not see would lose the short ones.

**What the match data actually shows is an economic gap, and it is close to a factor of two.**

| | buys per game |
|---|---|
| greedy | **19.2** |
| the agent | **10.1** |

Greedy's entire economic policy is *buy the dearest card you can afford, every turn*. The agent
buys half as much, and its games run longer for it -- median 17 turns against greedy self-play's
12. It is not losing a race; it is losing an investment.

That is the sparse-reward problem in its most ordinary form. Buying is an action whose payoff is
several turns away and never directly rewarded, in a game whose only reward is +-1 at the end, and
the Root economy is deliberately the tightest constraint in the design -- Root resets to 0 every
turn, so a purchase is always paid for out of a turn's whole income. A policy that has not learned
to value a delayed, indirect benefit will under-invest, which is exactly what 10.1 against 19.2
looks like.

**What it does not license is reward shaping.** `CLAUDE.md` forbids HP-differential shaping
because it biases toward aggro and corrupts the balance conclusions the exercise exists to
produce, and a "reward for buying" term would corrupt them in the same way and more directly --
it would be the balance question (is the economy correctly priced?) written into the agent as an
assumption. The honest routes are longer horizons, a curriculum, or behaviour cloning from greedy
as a starting point, and choosing between them is the owner's call rather than a third confident
guess.

**Two diagnoses were offered here and the first was wrong**, which is the reason the second is
stated with its evidence attached and acted on by nobody yet.

**What is trustworthy from these runs, and what is not.**

- **Trustworthy:** the harness. 8.3M training steps and 3,312 evaluated games with no crash, no
  unresolvable state, and seven encoding incidents that each cost one episode. The action space,
  the mask, the observation, the store and the report all did their jobs.
- **Trustworthy:** the **greedy** baseline, 10,000 games on the current card set, which is a
  measurement of the same kind Phase 4 published and is directly comparable to it.
- **NOT a balance result:** anything drawn from the agent. A 40.9% player's Harvester matrix
  describes the agent, not the Harvesters. The rows are in `results.db` under
  `agent-v2-vs-greedy` and should stay unread as balance until the gate clears.

The gate is what kept the second category out of the first, twice, and that is the whole reason
step 16 insisted on it before there was an agent to be tempted by.

### Phase 6: what the whole night actually established, and what it did not

Every evaluated agent, deterministic, against the published baselines:

| checkpoint | opponent | win rate | 95% interval | n |
|---|---|---|---|---|
| clone (actor only) | greedy | 45.6% | 41-50% | 432 |
| clone (actor + critic) | greedy | 43.1% | 38-48% | 432 |
| PPO, 8.3M steps | greedy | 42.8% | 40-46% | 864 |
| PPO on clone, 3M | greedy | 40.2% | 37-43% | 864 |
| PPO on clone, 500k | greedy | 38.4% | 34-43% | 432 |
| PPO on clone+critic, 500k | greedy | 37.7% | 33-42% | 432 |
| PPO, 8.3M steps | random | 95.4% | 93-97% | 432 |
| PPO on clone+critic | random | 92.1% | 88-95% | 216 |

> **Superseded by the `overnight` runs, and the table above is kept as the record of the period
> it describes.** Read from `results.db`: `overnight-5M` 57.9%, `overnight-10M` **64.0%** (864
> games), `overnight2-20M` **64.1%** (864 games), all against greedy. The gate HAS cleared, and
> the second of those clears the 59.8% ceiling a flawless clone of greedy was measured at -- so
> the PPO half is doing work the imitation half could not. Gains flattened between 10M and 20M.
> Finding 1 below was true when it was written and is not true now.

**The robust findings, and there are only three.**

1. **No agent beats greedy.** Everything sits between 37% and 46% where greedy against itself is
   50% by construction. The gate has not cleared and nothing has been drawn from an agent.
   *(No longer true -- see the note above.)*
2. **Every agent crushes random**, 92-95%. These are competent policies, not failed training runs.
3. **The agent under-invests**: 10.1 buys a game against greedy's 19.2, and it loses games of the
   same length it wins. It is not being out-tempoed; it is being out-spent.

**What was NOT established, and this is the correction that matters.** Four separate causes were
proposed during the night -- pool dilution, missing threat geometry, a random critic, and PPO drift
-- and each was argued from a difference between two 432-game evaluations. **At that sample size
the interval is about five points either way**, and most of these numbers overlap. The
"catastrophic collapse from cloning to PPO" is 45.6% [41-50] against 37.7% [33-42]: the intervals
very nearly touch, which is a much weaker claim than the story built on it.

Two of the four were falsified outright by later measurement -- fixing the pool moved nothing,
and cloning the critic prevented nothing. The honest reading of the other two is that they are
**unconfirmed**, not established.

That is a methodological failure worth writing down properly, because it is the same failure the
project has legislated against everywhere else. Phase 4 refused to call a 29-84% Harvester spread
a conclusion because a one-ply bot measures its own scoring table. `metrics.Rate` was given a
Wilson interval specifically so a thin sample could not be mistaken for a result. And then four
causal stories were built on differences the sample could not carry. **The evaluation harness was
telling the truth in its own output the whole time; the intervals were printed and not read.**

**Where that leaves Phase 6.** The infrastructure is sound and measured: 11.3M training steps and
roughly 7,000 evaluated games with no crashes and no unresolvable states. What is not established
is that masked PPO self-play, as configured, can beat a one-ply heuristic at this game. It may
need far more compute, a different algorithm, or a shorter credit path -- and it is also possible
that greedy's aggression is simply strong here, which would itself be a finding about the game
rather than about the agent.

The next measurement should be **bigger before it is cleverer**. A 2,880-game evaluation has an
interval of about two points; at that width the differences argued over here would either be real
or would visibly vanish, and either answer is worth more than a fifth hypothesis.

### Phase 6: what the action space met that fifty games had not

Six `Unencodable` incidents in 6,000,000 steps -- about one per million -- each abandoning one
episode and writing the seed, the log and the pile sizes to `engine/data/incidents/`. The run
survived all six, which is the recovery behaving as designed after the first 4M-step run died on
one.

Both causes are the **two exceptions the schema already admits to**, rather than new surprises:

- **Four are Apex Ibex**, whose multi-target answer is the one non-positional index in the space.
  With a 22-to-25 card hand the answer set is C(25, 4) = 12,650 combinations, and the ordinal was
  bounded at 64. No cap fixes this: the segment is combinatorial by construction. The real fix is
  sequential target selection -- the engine offering an answer one pick at a time, the way the
  client's `Chain.extendable` already reasons about `up_to` -- and that is an engine change rather
  than a bound.
- **Two are five simultaneous triggers**, against an `order_max` of 4. A cheap raise, but n! is
  the cost: order_max 6 is 874 slots against the current 34.

Neither was changed while a run was in flight, and that is the point worth keeping: **raising a
bound resizes the action space and invalidates every checkpoint trained against it.** A one-in-a-
million recovery is not worth throwing away a finished agent for, so it is recorded here and paid
for at the next retrain rather than the moment it was noticed.

### Phase 6: throughput is engine-bound, and where that leaves the GPU

Recorded because it decides where effort goes and the intuition points the wrong way.

The GPU sits at 20-30%. That is correct rather than wasteful: the policy is a 2,499 -> 512 -> 512
-> 10,509 MLP, which is trivial for a 4080 SUPER, and it only runs during the update phase --
roughly a second or two out of a twenty-six second collect-then-learn cycle. Rollout collection is
CPU-bound in the Python engine, where `apply`'s deep copy is hard rule 4 being paid for on every
step.

Doubling the workers from 12 to 24 moved throughput from 230 to 420 steps/s, which is real but
sub-linear. The remaining ceiling is the single main process, which pickles an observation and a
10,509-element mask per environment per step -- and does it **twice**, because `sb3-contrib`
fetches the mask through a separate `env_method` round trip rather than alongside the step.

One inefficiency was ours and is fixed: `lookup()` re-encoded every offered action and ran at least
twice per step. It is now computed once per position and dropped with the legal list.

The rest is **not** being chased. Making `apply` faster means touching rules code, which trades a
correct engine for a quick one, and the engine is the source of truth for a physical game whose
data has to keep transferring back. Evaluation, by contrast, runs on the **CPU** deliberately:
batch-of-one inference in sixteen worker processes beats one GPU doing a round trip per action.

---

## Phase 7 — Balance and enhance loop `[ ]`

- [x] SQLite match telemetry (`engine/data/results.db`) -- **pulled forward into step 16**,
      because Q61's second question is exactly this one. This is where a database earns its
      place; card definitions stay as JSON in git for diffable history, and every row in the
      database is regenerable from `(seed, action_log)`, so nothing in it is a source of truth.
- [x] Metrics: win rate by Harvester (the N x N matrix), card pick rate, win rate given bought,
      game length, first-player advantage -- `engine/tools/balance_report.py`. **The tier column is
      not built and should not be**: the honest version is `vs peers`, a card against the median of
      its own cost bucket, and a letter grade would throw away the confidence interval that decides
      whether a flag is real.
- [x] **Q68 — a run records a fingerprint of the RULES, not just of the cards.** Q67 changed no
      card file and changed the game, so `card_set_hash` could not see it and the report would
      have pooled two different games. `manifest.rules_hash()` plays a fixed battery of seeded
      games and digests the states, so it moves when play moves and stays quiet on a refactor.
      An unrecorded hash warns; two recorded-and-different hashes refuse. Reasoning in
      [closed-questions.md](closed-questions.md).
- [ ] Card cost sweeps: vary one card's cost, measure win-rate delta. Note that a cost change
      moves the card's PEER GROUP as well as its win rate, which is the comparison to make.
- [x] **The defensive probe** (`analysis/exposure.py`), on by default in `eval_agent.py` behind
      `--no-exposure`. `lethal.py`'s twin: the kills walked into, the retreats declined, and the
      Movement Step skip rate. There was no number to watch for any of it.
- [x] **Threat geometry in the observation**, and `greedy-cautious` as a teacher that retreats.
      Both land together because a teacher the student cannot see the reason for teaches nothing.
      **Invalidates every checkpoint** -- retrain from the clone stage.
- [ ] **Retrain on the new observation**, clone from `greedy-cautious`, then PPO. Re-run
      `eval_agent.py --gate` and the exposure probe, and re-measure the Harvester table before
      any Harvester stat is touched.
### Marco, and what the pass actually cost

Done, and it was a redesign rather than a stat tweak. The sweep is in the `balance(cards)` commit;
the short version is that the effect was 36 of his 89.4 points, max HP was worth one, attack was
worth twenty, and two thirds of the effect was tapping the enemy HARVESTER. So: **1/5/2, the
Strike exhaust narrowed to creatures, and the Root-Induced form loses it entirely** while keeping
2 attack -- it trades control for damage, and the OPPONENT chooses when by transforming their own.

| | before | after |
|---|---|---|
| marco, `greedy` | 87.6% | **31.5%** |
| marco, `greedy-cautious` | 88.2% | **35.8%** |
| spread, `greedy` | 68.8 | 58.8 |
| spread, `greedy-cautious` | 59.7 | **40.9** |

An overcorrection under both of today's bots, accepted as printed. The three cuts compound rather
than add (-19.7, -24 and -4 individually would land near 41%), and greedy has no concept of
retreat, so tapping a creature -- which mostly denies an escape or a block -- is worth less to it
than to a player. The root-form counterplay is worth 2.9 points today and is structurally
invisible: Marco transforms in 27% of games and neither bot ever forces it on purpose.

**The Aedyn needs nothing before the retrain, and this was checked rather than assumed.** Read
down `vs peers` -- `win|bought` tracks cost almost exactly, cost 1 at 53% rising to cost 8 at 72%,
because affording an 8-drop on turn 21 is a symptom of the lead rather than its cause. On
`vs peers` the whole pool runs from turtle_lion at 43.5% to razorback_boar at 60.0%, and **no card
breaches the 35-65% band**. Nothing to change.

**The rest of the Harvester table waits for the retrain, and so does every further card edit.**
Doralu, Tharo, Ricon and Dan each move about fifteen points on their own when the opponent merely
learns to retreat, so tuning them now is tuning against a number that is about to shift. Nobb is
the new top of the table at 72.4% and is left alone for exactly that reason.

### Before the next training run

A **rules** change invalidates a run the same way a card change does -- `rules_hash` and
`card_set_hash` are separate fingerprints and `manifest.compatible` refuses across either. So
anything rules-level has to land BEFORE the run, not after it. Currently open on that list: whether
a **summon** into range should trigger Lie in Wait (it does today; see Q70's entry).

The state to train against:

    card_set_hash  6c29d5f91c3db94f
    rules_hash     51fd06550fbe6750
    observation    8349 floats, 32 planes

Clone from **`greedy-cautious`**, not `greedy`: it beats plain greedy 62.3%, which lifts the
cloning ceiling that previously capped the student at 59.8%.

- [ ] **The Harvester convergence pass**, diagnosed before changed and reordered by the
      instrument test above. **Marco first and alone**: ~90% under both policies, the only
      Harvester whose number does not move with the quality of play. Two candidates, separable by
      A/B -- the unlimited `ON_STRIKE` exhaust (try `once_per_turn: true`) and the 2/6/2 stat line
      (try 5 HP). Doralu and Tharo drop into band on their own once the opponent can retreat, so
      they wait for the retrain rather than taking a change now. Ricon likewise gains 16 points
      from a better opponent and needs re-reading afterwards; his remaining gap points at the
      summon economy rather than at 4 HP. One variable at a time, Starter Bag fixed, over the full
      144-pair matrix.
- [x] **Q67 — a Fruit's effect now pays the CONSUMER'S CONTROLLER.** Taken first in Phase 7,
      between runs rather than during one, because it moves the world under every trained agent.
      Variant B, scoped to the Fruit and deliberately not to `GAIN_ROOT`, so Coral Koi-Dragon is
      untouched. It prices a choice the game used to ask for and then ignore. Reasoning in
      [closed-questions.md](closed-questions.md); it also turned up a server bug, because a float
      seat was only ever caught by accidentally indexing `state["players"]` — see **Q68**.
      **Every measurement before this commit is now on a different game**, and the goldens were
      re-recorded with it.
- [ ] Feed results back into `shared/cards/` -- each balance change is a commit with a reason.
      **A card change invalidates every agent trained before it**; `manifest.card_set_hash` refuses
      the comparison rather than letting it be made quietly, so expect to retrain
- [ ] The cards are allowed to change massively to enhance the experience. I want to make it
      a high skilled game, where positioning is very relevant and you get to do combos like in
      Yu-Gi-Oh. **[`design-ladder.md`](../shared/docs/design-ladder.md) is the guidance for this**,
      and its measurement says the set is short of *interaction* rather than of synergy: 41% of
      cards are on the engine rung and only 10% can act on the opponent's turn.
- [ ] **Put the trained agent on the Play menu.** A playtester can face `greedy`,
      `greedy-cautious` and `random` and nothing that has learned anything, because nothing wires a
      checkpoint into a bot seat. **The client is already right** and needs no change: it draws
      `sorted(bots.POLICIES)` out of `SERVER_INFO`, so an opponent appears by being registered.
      This is engine and server work alone. Deliberately AFTER the retrain, because whatever gets
      wired now is a checkpoint the next run invalidates -- `manifest.compatible` refuses across
      `card_set_hash` and `rules_hash` both, and the Harvester pass above will move the first.
      `bot_seat.py` promises that "an RL policy added to `POLICIES` in Phase 6 needs no change
      here". That assumed the agent speaks envelopes, and it does not, so three things have to be
      settled first. **A policy is a name and a checkpoint is a path**: `POLICIES[name](seed)`
      takes a seed, not a run, and `engine/data/runs/` holds fifteen runs of a dozen checkpoints
      each -- something has to pin which one is *the* agent, either a `--agent <path>` flag on the
      server or the manifest. **An index is not an envelope**: `BotSeat` calls
      `policy(view, offered, seat) -> envelope` while the agent emits an index, and
      `action_index.lookup` is handed the god state in `env.Match` rather than the view -- so the
      adapter belongs in the server beside `session.state`, or `lookup` has to be shown to work
      off a view. **And it is heavy**: registering it in `bots.POLICIES` pulls torch and
      sb3-contrib into the server's import path, which `policy_named` imports lazily on purpose to
      keep `session.py` and the protocol tests clear of the bots.

### Phase 7: the defensive half, which nothing had been measuring

Four replays of the 20M self-play run were read by eye, and the complaints they produced split
three ways: one real engine bug, two symptoms of a blind policy, and one settled rule being
misread. All four were checked against the recordings rather than argued.

**The engine bug is Q69**, and it is closed: effect-driven relocation never fired Lie in Wait.
Teleport, Swap, Push, Conqueror's advance and effect-summons all moved cards past a watcher in
silence, against what `keywords.json` says about all three of SWAP, CONQUEROR and MOVE. Nine
tests where the trigger previously had **none**. `rules_hash` did not move, so nothing was
re-recorded and no checkpoint was invalidated by it.

**The blind policy is the finding that matters.** `analysis/lethal.py` counted the wins the agent
walked past; nothing counted the losses it walked into, and those turn out to be the visible half.
`analysis/exposure.py` is its defensive twin -- walked into range, ended the turn under threat,
and never opened the Movement Step. Over the six recorded games: **5 of 83 moves that had a safe
destination walked into one anyway**, and **12 of 75 turns never opened the Movement Step at all**.

*Not* an action-space problem, and this was checked before anything was concluded: on all 12 of
those turns `BEGIN_STEP movement` was on the legal list AND opening it would have offered at least
one MOVE. The agent chose to end its turn. So the fix is training and observation, not the mask.

**Two things were changed for the next run, and they go together.**

- `rl/observation.py` gains `covered_by_own`, `covered_by_enemy` and `incoming_attack`, computed
  by asking `effective.covered_tiles` -- the engine's own geometry, the same call the terminal
  renderer has made since Phase 4. The observation goes 8,259 -> 8,349 floats and **every
  checkpoint in `engine/data/runs/` is invalidated**; an old one now refuses on shape rather than
  degrading quietly, and `manifest.compatible` refuses to put two differently-sized runs in one
  table, which no hash caught.
- `bots/greedy-cautious` is `GreedyBot` with a danger term in `_move`, as a SEPARATE policy --
  `greedy` is the cloning teacher, the evaluation opponent and the Phase 4 baseline at once, and
  editing it in place would move all three silently.

Measured over 528 games each, seats swapped, all ordered pairs:

| subject | opponent | win rate | walked into range |
|---|---|---|---|
| `greedy` | `greedy` | 53.8% | 50/1698 (2.9%) |
| `greedy-cautious` | `greedy` | **62.3%** | 0/2377 (0.0%) |

**Why both and not either.** Greedy supplies the labels a clone learns from; the observation
supplies the features. A teacher that retreats, taught to a network that cannot see what it is
retreating from, is a target the student is unable to fit -- which is the distribution-shift shelf
the section below already describes. And 62.3% moves the cloning ceiling, which was 59.8%.

**The rule that was not broken.** Marco's `Strike: Exhaust the attacked card` persisting through
the opponent's turn is Q30 working exactly as ruled: the End Phase untaps only the ACTIVE player's
cards, which is the entire point of an effect that taps an enemy. `rules_in_depth.md` had never
restated it, which is where the misreading came from, and now does.

### How much of the Harvester table was the instrument, and how much was the cards

The recorded win rates are Marco 67.6% / Doralu 65.5% at the top and Ricon 29.9% at the bottom
under the trained agent, and 87.0% / 73.6% / 20.1% under greedy, ~1,150 games each. A 37-point
spread under the agent and a 67-point one under greedy, where `CLAUDE.md` requires convergence.

**The obvious worry was that the instrument was blind.** Marco's unlimited strike-exhaust plus
Movement 2 is exactly the card that punishes an opponent who cannot retreat, so his number might
have been measuring the bot rather than the card. `greedy-cautious` makes that testable: same
round robin, same seeds, same 330 games per Harvester, and the ONLY difference is whether the
players understand retreat. A matched-seed `greedy` control was run alongside rather than
comparing against the recorded table, so a delta cannot be a seed artefact -- and that control
reproduces the recorded numbers closely (Marco 90.3 against 87.0, Ricon 18.8 against 20.1,
Doralu 73.3 against 73.6, Tharo 66.4 against 66.4).

At 330 games a cell the interval is about +-5.4 points, so a **difference** needs about 7.6 to
mean anything. Marked accordingly:

| Harvester | `greedy` | `greedy-cautious` | delta | real? |
|---|---|---|---|---|
| marco | 90.3% | **91.5%** | +1.2 | no |
| nobb_apprentice | 75.2% | 66.1% | -9.1 | yes |
| doralu | 73.3% | 57.9% | **-15.4** | yes |
| bronn | 47.0% | 55.5% | +8.5 | yes |
| dan | 37.6% | 52.7% | **+15.1** | yes |
| tharo | 66.4% | 52.1% | **-14.3** | yes |
| dalora | 41.5% | 47.6% | +6.1 | no |
| frost | 47.6% | 40.9% | -6.7 | no |
| ricon | 18.8% | **35.2%** | **+16.4** | yes |
| ember | 44.5% | 34.8% | -9.7 | yes |
| eery | 32.7% | 34.8% | +2.1 | no |
| butch | 25.2% | 30.6% | +5.4 | no |

Spread 71.5 -> 60.9 points.

**Seven of twelve move by more than noise, and the answer is: mostly the instrument, except for
Marco.** Doralu and Tharo lose about fifteen points each; Ricon and Dan gain about fifteen. Those
four were substantially measuring the bot's inability to retreat, not the card. Marco moves 1.2
points, which is nothing, and stays at roughly **90% under both**.

So the worry was right about the table and wrong about Marco. He is the one Harvester whose number
does not depend on how well the opponent plays, which makes him the only instrument-independent
balance result in the set and the first thing the pass should touch. The exhaust hypothesis is not
weakened by this -- an effect that denies an opponent a card for a whole turn should, if anything,
be worth MORE against a player with plans to disrupt, and it is not visibly worth less.

**Do not read this table as the truth either.** `greedy-cautious` is a better player at exactly one
thing and is still one ply with no plan. What it establishes is that the Harvester table is highly
sensitive to how well the measuring policy plays, which is the argument for re-measuring after the
retrain rather than for believing either column. The bottom of the table has already changed shape
once: under greedy it is Ricon alone, under `greedy-cautious` it is Butch, Ember, Eery and Ricon
together.

Ricon's number also needs no stat change to explain: there is **no summon cap in the engine at
all**. Capacity is free summon arrows, he has two, and he rarely uses both because the default bag
is 3 creatures to 7 fruit (~1.5 creatures in a 5-card hand), his own `ON_SUMMON` drains a card per
summon, and creatures enter exhausted so the two flank tiles clog. Q34's condition -- *an agent
that will actually use a second summon* -- is what the retrain is for.

---

### Phase 7: four clones, one win rate, and the measurement that explained it

The gate has still not cleared, and the reason turned out to be a measurement error rather than a
training one. Four behaviour clones were built on the way:

| clone | held-out agreement | missed lethals | vs greedy |
|---|---|---|---|
| `cloned3` plain | 49.9% exact | -- | 44.7% |
| `cloned4` deterministic teacher | 84.4% exact, 94.4% type | 47.5% | 44.6% |
| `cloned5` margin-weighted loss | 83.5% exact | 44.0% | 43.9% |
| `dagger1` five DAgger rounds | ~90% exact | 38.8% | 44.4% |

Imitation roughly doubled, missed lethals fell by a fifth, and buying went from **10.1 cards a
game to 11.8 against greedy's 11.4** -- the economic gap that motivated cloning at all is closed.
The win rate did not move once.

**The flat line is the finding.** Every gate scored agreement on GREEDY's positions, and a clone is
not played there. Measured under both drivers, the same checkpoint reads 79.4% exact on the
teacher's positions and 70.2% on its own, decisive falling 69.0% to 51.5% -- and it reaches 2.4x
as many high-stakes positions per game as greedy does. It plays itself into trouble greedy avoids
and was never taught what to do there. That is distribution shift, and it is why three successive
fixes each improved the number being watched and none improved the play.

**Calibrated, so the reading is quantitative.** Corrupting greedy with a known error rate, against
ordinary greedy, over 432 games a point: 0% error wins 59.8%, 2% 52.9%, 5% 55.3%, 10% 55.3%, 20%
**44.4%**. Level to 10%, then a cliff. `dagger1` plays a non-greedy move 19% of the time on its own
trajectories and scores 44.4% -- exactly on the curve. All four clones were sitting on the same
shelf and no aggregate agreement score could tell them apart.

So the target is no longer "higher agreement". It is **student-driven error below 10%**, worth
about eleven points, and `engine/tools/measure_clone.py` reports it in minutes rather than the hour
an evaluation costs.

**And the ceiling is now known.** greedy with a deterministic tie-break beats ordinary greedy
55.3%, and a flawless copy of it scores 59.8%. Cloning tops out there by construction, so the 60%
gate is exactly the point at which PPO has to start doing real work rather than catching up.

**A quarter of the target was never a question.** 27.4% of decisions are TIES -- greedy scores
several actions exactly equal -- and `CHOOSE_TARGET` is tied 100% of the time, `END_TURN` 84%,
`BEGIN_STEP` 53%. Which one greedy names is decided by `legal_actions`' ordering, which is
deliberately not in the observation. Cross-entropy against that name asked the network to predict
the ordering on a quarter of its target; the loss now maximises the probability of the whole
acceptable set instead. It also means the measurements were pessimistic: `dagger2`'s error on its
own trajectories was 21.7%, not the 29.9% first reported.

**There is no encoding gap, and that was checked three times before it was believed.** Collisions
-- one observation carrying two different greedy answers -- looked like 5.02% of decisions. Split
by margin, 358 of those 810 were ties, leaving 2.80% in `ACTIVATE`, which is never tied. Every one
of those 226 groups differs in `effect_uses`, which the view carries and `observation.encode` does
not read, so an encoding fix looked obvious. It is not needed: **keyed on (observation + legal
mask) the ambiguity is 0.00%**, because the policy is handed the mask and a spent ability is
removed from the choice whether or not the observation mentions it. Nothing about the
representation needs changing, and no checkpoint needs invalidating.

So what remains between the clone and its teacher is capacity, optimisation and data -- not
information. One nuance worth keeping: logits are computed from the observation alone and masked
afterwards, so the network must hold ONE preference ordering that answers correctly under every
mask it meets. That is learnable, and it is a harder ask than predicting a label.

---

### Phase 7: the finish was never a training problem

The 10M agent reached winning positions and then failed to close them: 15.8% of unanswerable
one-strike wins were still on the table when its turn ended, against 0% for both greedy bots. The
bar set for a bot worth playtesting against was **under 10%**. Three explanations were checked and
two were ruled out by measurement before anything was built.

**Not the discount.** `gamma` is 0.999 and a seat makes about 230 decisions a game, so the terminal
reward is still worth 0.79 at move one. There is no horizon to fix.

**Not the copy.** `apply` deep-copies the state, but that is **18%** of its cost; a pickle
round-trip is 2.7x faster than `deepcopy` and would buy about 11% overall. Not a lever.

**It is lookahead.** PPO learns a reactive mapping from position to action. A win that takes three
coordinated actions is a *conjunction*, and at 0.13% of decisions being decisive, exploration
essentially never samples all three in the right order. More steps does not fix that, which is what
the plateau had been saying.

#### Why searching inside a turn is legitimate when AlphaZero is not

`CLAUDE.md` rules out AlphaZero because hands are hidden and decks are shuffled. **That is right
across turns and wrong inside one.** While `active_player` is yours, every decision is yours, the
engine is deterministic (hard rule 3) and `apply` is a pure function over plain data (hard rule 4).
Your own turn is a perfect-information planning problem and the objection does not reach it. The
one approximation is that the opponent PASSES every response window -- the same assumption
`analysis/lethal.py` already makes to decide whether a line is *unanswerable*.

Measured turn shape, which is the whole cost model: **12.8 decisions per turn**, branching **11.9**,
and per child node `apply` 0.79ms + `legal_actions` 0.26 + `view` 0.40 + `encode` 0.20 = **1.65ms**,
of which the observation side is 36%.

#### What it produced, and the two bugs found on the way

The first measured run said the search made things **worse** -- 14.3% missed became 46.9%. Isolating
the search from the seat that drives it showed `plan_turn` finding **25 of 25** forced wins when it
is actually asked, so the fault was in the wiring, not the idea. Two distinct causes:

* **The plan went stale.** `SearchOpponent` plans once per turn and follows the line, which is what
  makes it affordable. But a 12-wide beam cannot keep a winning line alive through eighteen levels
  of pruning, and the critic has no way to know a win is fifteen actions away. On `seed 900000` the
  agent held an 18-action plan and played `ACTIVATE` past **fourteen consecutive offers** of an
  unanswerable win, because nothing reconsidered the position once the plan was committed.
* **The prior pruned the root.** `PolicyPrior` ranks a node's offers so the beam expands only the
  top few, which is a 4.8x speedup (4.47s to 0.93s per turn). Applied at the root it also threw away
  a win the policy happened to rank sixth. Pruning the root buys no depth -- the root is one node --
  while discarding everything available right now.

Both are fixed, and neither fix is a hand-written finisher. **The root is never pruned**, and when a
forced win appears that the plan is not going for, the plan is discarded and the search runs again:
a staleness detector that never chooses the strike, leaving the decision to the search.

Same 40 matches, same seeds, 10M checkpoint against greedy:

| | win rate | forced wins missed | s/game |
|---|---|---|---|
| plain | 75.0% | 4/28 (**14.3%**) | 1.8 |
| search | 77.5% | 3/32 (**9.4%**) | 42.9 |

**Under the 10% bar**, with the win rate not paid for. 0 fallbacks and 0 replans across the 40.

#### The result that decides what happens next

    critic calibration  V +0.417 in wins vs +0.098 in losses (gap +0.318)

**The value head ranks positions correctly.** That was the load-bearing assumption: a flat or
inverted gap would have meant the beam was sorting noise and the approach was dead. It is not, which
is what makes expert iteration worth the compute.

Shipped as `rl/search.py` (the beam), `rl/search_policy.py` (the seat), `tools/search_probe.py` (the
measurement) and `tests/test_search.py` -- 11 cases, including a win that **requires two actions**,
which is the case a reactive policy structurally cannot reach.

---

### Phase 7 CORRECTION: the search numbers above are not reproducible

**The two figures the section above is built on -- 77.5% win rate and 9.4% missed finishes --
were never produced by the code that was committed.** The logs they were read from are timestamped
`13:40` and `14:42` on 4 September; commit `37fdc82`, which added the search, is `22:15`. Eight
hours of working-tree changes sit between the measurement and the artefact, and were not recorded.
Their fingerprint is visible in the logs: they print two counters where the committed
`SearchOpponent` has three.

Re-measured on the same checkpoint (`final.zip`, MD5 identical), the same forty seeds and matched
settings, sixteen workers. **The plain half reproduces to the digit** -- 75.0%, 4/28 missed, 25.4
turns -- so the harness, the seeds and the setups are not the difference. Six search
configurations:

| config | win rate | forced wins offered | missed | game length |
|---|---|---|---|---|
| plain, no search | 75.0% | 28 | 4 (14.3%) | 25.4 |
| **recorded in the section above** | **77.5%** | 32 | **3 (9.4%)** | 25.7 |
| prune root, rethink | 77.5% | 47 | 18 (38.3%) | 23.6 |
| prune root, no rethink | 77.5% | 41 | 14 (34.1%) | 23.6 |
| no prune, no rethink | 67.5% | 29 | 5 (17.2%) | 31.4 |
| no prune, rethink (**the committed default**) | 65.0% | 27 | 4 (14.8%) | 31.4 |
| no prune, no expand, rethink | 40.0% | 13 | **0 (0.0%)** | 35.4 |

**The win rate half reproduces exactly and only with root pruning** -- 77.5% in all three pruning
configurations, which is not a coincidence at three for three. **The finishing half reproduces in
none of the six.** So the recorded pair was never a pair: something else differed as well, and it
is gone.

#### What the six runs say that the two did not

**Winning and finishing move in OPPOSITE directions, robustly.** Pruning the root buys the win
rate and wrecks the finish; expanding it fully fixes the finish and wrecks the win rate; the
widest search finishes perfectly (0.0%) and wins 40% of its games. No setting tested gets both.

**So "the root is never pruned" is not a free bug fix.** It is real -- a win the policy ranked
sixth did fall out of the beam -- but its cost was never measured, and it is **ten points of win
rate**. The committed default is the weakest win rate of the pruning-free configurations and is
no better at finishing than not searching at all (14.8% against plain's 14.3%).

**On the committed code, searching is worse than not searching.** That is the headline the section
above should have carried, and every downstream plan resting on "the search is the better teacher"
has to be re-read against it.

#### Why, measured rather than guessed -- `tools/critic_probe.py`

The search ranks positions with the value head, so the value head was measured at the job the
search actually gives it. 60 games, 12,099 labelled positions, AUC against the eventual result
(0.5 is a coin flip):

| turns | critic | HP differential |
|---|---|---|
| 0-4 | 0.560 | 0.599 |
| 5-9 | 0.576 | 0.686 |
| 10-14 | 0.593 | 0.730 |
| 15-19 | 0.691 | 0.718 |
| 20-24 | **0.971** | 0.686 |
| 25-29 | 0.956 | 0.846 |
| 30+ | 0.942 | 0.844 |
| **all** | **0.681** | **0.713** |

**The critic is an excellent late-game judge and a poor early-game one**, and a one-line
subtraction beats it overall and everywhere before turn 20. The 10M-step value head is worth less
than Harvester HP differential for exactly the stretch of the game where the position is still
being decided.

**The mechanism is sibling spread: 0.089.** A beam never compares positions across games -- it
ranks the CHILDREN of one position against each other, and those differ by nine per cent of the
critic's overall range. Ranking near-identical options with a near-noise signal is what the beam
is being asked to do for the first fifteen turns, and it explains every symptom at once: longer
games, fewer winning positions reached, and the widest search performing worst.

It also explains the pruning trade-off, which is the same fact from the other side. **The policy
prior's ordering is informative and the critic's is not**, so pruning to the prior's top few keeps
the good ordering, and expanding the root fully replaces it with a near-random one.

**One hypothesis is dead and can be stopped being worried about.** `CriticEvaluator` documents a
concern that a beam leaf is an off-turn position while PPO fitted the value head on on-turn ones,
and calls it "worth watching rather than assuming away". Watched: on-turn 0.651, off-turn 0.709.
Off-turn is BETTER. The distribution shift is not the problem.

**Ablation switches, not tuning knobs.** `--prune-root` and `--no-rethink` on `search_probe.py`
exist so this question can be re-asked rather than re-argued. Neither changes the default and
`test_search`'s eleven cases pass in every combination.

#### And then the evaluator was replaced, and the search stopped losing games

Everything above diagnosed a weak value head. `rl/value_net.py` and `tools/train_critic.py` fit
one to the question a beam actually asks -- given a position, who won -- by regression on outcomes
rather than as a by-product of a policy gradient. On the shared benchmark it scores **0.821 AUC
against the old 0.681**, past the 0.713 that a subtraction scores, with sibling spread up from
**0.089 to 0.122**; its best bucket, 0.832, is the off-turn case a beam leaf lands in and the case
PPO was weakest on.

Wired in as leaf scoring only -- the prior and the fallback policy still come from the checkpoint,
so nothing else can explain a move. **200 games**, which is what the numbers above should have
been measured on all along:

| | win rate | forced wins missed | game length | s/game |
|---|---|---|---|---|
| plain, no search | 66.0% | 7/127 (5.5%) | 24.0 | 0.2 |
| search + value net | **70.0%** | **0/130 (0.0%)** | 29.7 | 5.5 |

**The finishing result is decisive and the win rate is not.** Zero misses in 130 chances against a
5.5% base rate is p = 0.0006; four points of win rate on 200 paired games is about one standard
error and is reported as *no longer worse* rather than as better. It was positive in both samples
and negative in neither, which is worth exactly that much and no more.

**Note how far the 40-game baseline moved.** Plain play measured 75.0% over 40 games and 66.0%
over 200. Every search number recorded before this section rests on 40 games, which is why the
originals could not be reproduced and why nothing here should be quoted at that size again.

**The trade-off dissolved rather than being balanced.** Winning and finishing pulled against each
other in all six earlier configurations because both halves were one weak signal seen twice. With
a signal worth ranking, the beam takes every forced win AND stops throwing games away -- and does
it for **703 applies per turn against 833**, because it is no longer thrashing between options it
could not tell apart.

**`value_features` was worth 0.015 of the 0.140.** The data volume did the rest: 400 games scored
0.668 and 4,000 scored 0.806. The scalars are kept because a subtraction beating a 10M-step network
is a statement about the input -- `observation.py` carries HP spatially, so comparing two
Harvesters means learning to find a plane, locate two cells and subtract out of 8,349 mostly-zero
inputs -- but they are a rounding error next to having enough games.

**One shift to expect, not a surprise.** The net was fitted on greedy-vs-greedy positions and is
being used by an agent playing greedy. A searching agent generates a different distribution, so
the first round of expert iteration should retrain it on its own games rather than assume these
numbers carry.

---

### Phase 7: the search assumes the opponent does nothing, and that is not true

`search.settle` PASSES every window the opponent is offered. `legal.quick_responses` builds those
offers from the opponent's **hand**, so what the search is assuming away is a card it cannot see.
Every line the beam scores is therefore scored as though it will be answered by nothing.

**`analysis/lethal.py` does NOT share this and the distinction is the whole design.** It plays the
line and reads the engine's own offers, so `answerable` is the engine's answer to "could they have
done anything about it" rather than a guess -- which it can do because it is a god-state diagnostic
that already knows the hand. The 9.4% figure is honest. The blind spot is in the AGENT, which has
to reach the same judgement from a redacted view, and cannot do it by reading their hand.

**How wrong it is today, exactly.** Three cards in the 80-card Aedyn carry `quick: true` --
Bulwark Shieldfruit (3 copies, absorb 1), Fire Berries (2, +2 attack) and Vortex Bloom (3, +1 Root
and Whirl). None is a starter, so an opponent who has bought none cannot interfere at all and the
optimistic assumption is not an approximation but a fact. That is the reason to measure before
building: the fix is only worth its cost on the fraction of turns where a live threat exists.

**Why the deduction is exact here rather than a guess.** `view.py` redacts three things -- both
deck orders, the Aedyn, and the opponent's hand. Buying is public, the Drained and Decay zones are
public, the field is public, and both hand and deck are countable. So `owned - visible` is the
unaccounted set, its split between hand and deck is a known pair of counts, and the hypergeometric
answer is available rather than approximated. The variance model is what keeps it sharp: a 10-card
bag cycling every two turns means the unaccounted set stays small and resolves quickly.

**Build it off the data, not off the three cards.** The card set is going to grow more Quick
effects -- `design-ladder.md` measures the set as short of *interaction*, and this is what
interaction means -- so the tracker reads `effect["quick"]` and derives the rest. A Quick card
added later must need no code change here.

#### What the tracker measured, and why the next two items are now on hold

`tools/quick_threat_probe.py`, 200 games of greedy against greedy, 3,446 turns sampled at the
start of each one. Then the same question asked of the engine directly rather than of the tracker
-- `legal.quick_responses` for the inactive player, over 1,470 turns:

    opponent could have responded at turn start   0 / 1470   (0.0%)
    quick card in their hand                      0 / 1470   (0.0%)
    quick card of theirs on the field             0 / 1470   (0.0%)

**Zero. Not rare -- absent.** Against the current bot pool the assumption in `search.settle` is
not an approximation, it is a fact, and a discount built on top of it would cost compute to
change nothing. The measurement was built to be able to say this, and it says it.

**Why zero rather than low.** The opponent owns 1.37 Quick cards on average, so they do buy them;
their hand holds 1.27 cards when the turn passes to you, so they do keep cards. They just never
keep THOSE cards: greedy scores immediate value and a Fruit in hand is always worth eating now.
**A bot that never holds anything back cannot hold a response back either** -- which is a fact
about the teacher, not about the game, and it is exactly the reflex a search-taught agent or a
human playtester would not share.

**So the tracker ships and the two items that depend on it wait.** Rerun the probe when either of
the two things that would move this changes:

* **the opponent changes.** An agent taught by search, or any human, holds a Bulwark Shieldfruit
  for the strike it answers. The number above is a property of greedy.
* **the card set changes.** Three Quick cards out of 80 is what `design-ladder.md` means by the
  set being short of *interaction*; a card pass that fixes that moves this number by design.

For the record, the tracker's own behaviour on that run: it flagged `live` on 22.3% of turns --
every one a false alarm in this population, since it can only ever say "they own one and I cannot
see it" -- with a mean `chance` of 5.7% against an observed 0%. Over-cautious rather than wrong,
and the caution is the safe direction. `held but never known about` was **0**, which is the check
that nothing is being missed on the other side.

---

### Phase 7: what is left, in the order it should be done

- [x] **A Quick-response tracker, and measure before building on it.** `analysis/quick_threat.py`
      and `tools/quick_threat_probe.py`. Ownership is read from the `buy_card` events the view does
      not redact, with a memory of public sightings for the Starter Bag case the log cannot cover;
      the unaccounted count is per card id, and the odds it is in hand rather than deck are
      hypergeometric. Built from the VIEW and it refuses any other document -- reading hidden zones
      here is how an agent starts cheating, and then the balance table measures the cheat.
      **Result below: 0 of 1,470 turns.**
- [ ] **Teach the search to expect an answer.** ON HOLD, and the measurement is the reason.
      `settle` passes for the opponent and against greedy that is simply true. Build it when the
      probe says otherwise -- an agent that declines to act whenever the opponent *might* hold
      something is worse than one that ignores the risk, and this project has already measured what
      a merely more cautious opponent does to a balance table (Harvester numbers moved fifteen
      points). A line the tracker rates as answerable should score lower, never be refused.
- [ ] **Risk-discount the trades, not just the finish.** ON HOLD behind the same number, and the
      bigger win when it moves. Missing a lethal costs a turn; attacking into an unseen Fire
      Berries loses the creature and the tempo, and happens far more often. Whether a held card
      could actually be USED is a legality question, not a card question -- every Fruit needs a
      Consumer (Q11) and the Consumer may be the opponent's own card, so "they have no creatures"
      does not make them safe. Put the hypothetical card in their hand and ask `legal_actions`,
      which answers it for cards that do not exist yet.
- [x] **Fix the evaluator, not the search.** `rl/value_net.py`, `rl/value_features.py`,
      `tools/train_critic.py`, `tools/critic_probe.py`. 0.821 AUC against 0.681, and the search now
      takes 130 of 130 forced wins instead of losing games. Measured above.
- [ ] **Re-test the search defaults now that the trade-off is gone.** The six-way table above was
      measured against the old value head, so `--prune-root` and `--expand` were both being asked
      to compensate for a signal that could not rank. Whatever is chosen becomes the Play-menu
      opponent, so settle it on 200 games, not 40.
- [ ] **Retrain the value net on the searcher's own games.** It was fitted on greedy-vs-greedy and
      is being used by an agent playing greedy; a searching agent generates a different
      distribution. This is the expert-iteration loop applied to the CRITIC, and it is the cheap
      half -- no rollouts, and `critic_probe` falsifies a round in minutes.
      **Measured, and the distribution is NOT the problem -- so this item as written would not
      have fixed anything.** `critic_probe.py` on `value3` over 120 games: AUC 0.739 with the
      encoding seat to act and **0.732 with the opponent to act**. Those are the same number. The
      approximation `CriticEvaluator` flags in its own docstring, and which this item was written
      to close, is real in principle and worth nothing in practice.

      **What the same probe found instead is measurement 3, and it is much worse.** Sibling spread
      0.0696 within a position against 0.5559 across the run -- a **ratio of 0.125**. The critic
      separates a won GAME from a lost one perfectly well and cannot separate a good MOVE from a
      mediocre one in the same position, which is the only thing a beam ever asks it. `value4` is
      no better: 0.131, with a higher overall AUC and a worse search, which is exactly what that
      ratio predicts and overall AUC cannot.

      That reframes the work. **A wider distribution does not buy resolution**, so more games of a
      different flavour is the wrong lever.

      **Half of it turned out to be an input problem, and that half is done** (Q76). The eighteen
      scalars were blind to MOVEMENT: two children of one position differing only by where a
      creature stands were identical in every column, so the difference had to be read out of
      8,349 mostly-zero planes -- the same failure that made the HP scalars necessary. Six columns
      for what a move changes (threat on each Harvester, bodies standing where one strike kills
      them, distance to the enemy Harvester) took the sibling ratio from 0.125 to **0.155** and
      the searching agent from 56.2% to **59.0%**.

      What is left is the structural half: an objective that rewards ranking SIBLINGS rather than
      predicting an outcome. Note why more features can only go so far -- two children of the same
      position in the same game carry the *same* outcome label, so outcome regression can only
      separate them through features that happen to correlate with winning across the whole set.
      Targets that differ between siblings mean bootstrapping from a deeper search, which is
      expert iteration applied to the critic. Q73 is the corroboration: a cut that provably drops the one move creating a strike was
      fixed, and the reach miss rate sat at 91.8% either way, because getting a move looked at
      cannot help when the thing scoring it has no resolution at that scale.

      **The critic is nonetheless doing most of the work, which the control finally establishes.**
      `search_probe --value-net none` scores every non-terminal leaf at zero, so the beam can still
      find a forced win and has no opinion about anything else. It scores **5.6%** (8 of 144)
      against `value3`'s 41.7% and the plain policy's 51.4%. So the ranking is not noise and not
      worse than nothing -- it carries most of what makes the search playable at all, and still
      loses to the policy's own judgement. "Worse than the prior it overrides" was the wrong
      reading; "much better than nothing and not yet good enough" is the right one.

      **Read that control with its limitation.** Under a flat evaluator every unfinished line ties
      at zero, so the beam keeps whichever the prior happened to rank first and the only lines that
      can win the final comparison are ones that ENDED the turn -- it hands back the shortest turn
      it found. 5.6% is therefore a floor for "the beam with no evaluator", not a clean estimate of
      "the beam with an uninformative one". It bounds the question rather than settling it.
- [ ] **Then re-open expert iteration.** It rests on the search being the better teacher, and
      until Q75 the search was WORSE than the policy it wraps -- cloning from it would have taught
      a network to stall. **Q75 repaired that premise without touching the critic**: reserving a
      beam slot for the policy's own line took the searching seat from 41.0% to 51.4%, and the
      trust region on top to 56.2%, with 0% of forced wins missed. Q76's reach features then took
      it to **60.3% over 1440 games**, against the plain policy's 51.4% and `value3`'s confirmed
      56.7%, still at 0% missed. So the search is now a better teacher than the policy by nine
      points, confirmed rather than suggested, and this item has no blocker left.

      **Q77 is the thing that would have silently wasted the first run.** The trust region was
      wired into the seat that PLAYS and not the one that LABELS, so `clone_greedy` would have
      cloned a 41% teacher while the same code played at 60.3%. Fixed before the run, not after
      it -- which is the only reason it is a footnote here rather than a wasted night.

      **Run on 2026-09-09, twice, and it did not work.** A network cloned from scratch on search
      labels wins **28.1%** against greedy (`search-clone-0909`) and **28.4%** with `--oversample 1`
      (`clone-oversample1-0909`), 1440 games each. The plain `phase7` checkpoint scores 44.4% against
      the same greedy and 60.3% when it searches. So the eightfold repetition of decisive rows was
      not the cause: removing it moved the result by 0.3 points. Both clones match the teacher on
      only 35-38% of the decisions its margin calls decisive.
- [ ] **Decide what the search default should be, once the critic can carry it.** Today the choice
      is between winning and finishing and the committed default picks neither well. Do not settle
      this by taste while the evaluator is the binding constraint.
- [ ] **Expert iteration -- clone from the search, not from greedy.** This is the payoff and the
      actual best practice for the problem. The cloning ceiling is **59.8%** because it is the
      ceiling of a hand-written heuristic; search plus critic has no such ceiling and improves each
      round as the critic does. `tools/clone_greedy.py --teacher` already selects a teacher by name,
      so the work is a `SearchOpponent`-shaped teacher in `rl/teacher.py` and the parallelism to
      afford it. Budget: at ~11s of agent time per game, 5,000 games of search-quality labels is
      roughly **1.3 hours on 12 cores** -- far cheaper than the 10-hour PPO runs that moved nothing.
- [ ] **Make the search affordable enough to measure with.** 42.9s/game is fine for playtesting and
      too slow for the 1,440-game matrix. Two known wins, neither taken: `search_probe.py` never
      calls `checkpoint.single_threaded()`, so torch spawned about nine threads and thrashed
      (10,832s of CPU against 660s of wall clock); and nothing runs the games in parallel the way
      `eval_agent.py` does.
- [ ] **The beam is still too narrow for long turns.** The staleness detector covers the symptom
      that was measured -- a win appearing mid-plan -- but the cause is that an 18-action turn
      outruns a 12-wide beam. Worth trying: commit only the first few actions of a plan and
      re-search, rather than committing the whole turn. Costs more searches per turn; bounds the
      staleness instead of detecting one case of it.
- [ ] **Decide what the playtest opponent is.** `FinisherOpponent` was built for this and measured
      not to move the balance table (largest Harvester delta 6.8 against +-7.5 of noise at 44 games
      each). `SearchOpponent` is strictly better and strictly slower. One of them goes on the Play
      menu; they should not both stay.
- [ ] **Never quote a searching agent at a card.** A searching agent is a different measuring
      instrument, and this project already measured what that costs: Harvester numbers moved fifteen
      points when the opponent merely learned to retreat. Freeze one agent for balance work and say
      which one on the table.
- [ ] **The Harvester convergence pass** (Doralu, Tharo, Ricon, Nobb) was deferred until a
      trustworthy agent existed. That condition is closer but not met -- it wants the retrain above,
      not the 10M checkpoint.
- [ ] **One `UNENCODABLE ACTION` incident** in the phase7 run, written to
      `engine/data/incidents/unencodable_45028199_984.json`. An abandoned episode is a masking or
      codec gap and should be read before the next long run.

#### The network could not see which card is where (2026-12-24)

- [x] **Two gaps in the observation, both measured.** The board planes carry stats, keywords and
      reach but never card identity: Doralu, Eery, Ember and Frost encode exactly like their own
      Root-Induced forms, and Butch like Bronn's. And every hidden pile reads as the same size,
      because `_scalars` takes `len()` of the `{"hidden", "count"}` record. The old encoder keeps
      both, since old checkpoints were trained on them; `rl/card_observation.py` fixes both.
- [x] **Moves rated from their parts** (`rl/card_net.py`). The old head has 10,509 unrelated
      outputs, so nothing learned about a strike from one tile carries over to the next. The new
      one rates a strike from the two cards involved. 4.0M weights instead of 14.5M, and training
      runs at 268 steps/s against 278.
- [x] **Find out whether either one wins games.** `cards` does, `cards-flat` does not. 1440 games
      against greedy each (about +-2.6 points), same training steps:

      | network | clone | after PPO |
      |---|---|---|
      | `planes` | 38.9% | 45.8% |
      | `cards-flat` | 38.9% | 42.7% |
      | `cards` | 37.0% | **55.4%** |

      So seeing card identity alone gained nothing, and rating moves from their parts is where the
      gain is. Each network was trained once, so part of the gap may be luck of the run.

#### Longer training against past selves (2026-12-25)

`run_league.ps1` trains a checkpoint further against the bots and frozen past versions of itself.
All rows are plain play, without search, 1440 games each:

| run | started from | vs greedy |
|---|---|---|
| `league1-small` (2M steps, rollout 128, batch 1024) | `net1-cards-ppo` | 63.6% |
| `league1-big` (2M steps, rollout 256, batch 4096) | `net1-cards-ppo` | 61.2% |
| `league2` (9M steps) | `league1-small` | 74.2% |
| `league3` (1.5M steps, rate 5e-5) | `league2` | 75.8% (79.0% with the feeding filter) |
| `league4` (9M steps, feeding filter on) | `league3` | **84.4%** with the filter |

- **Greedy is running out as a yardstick.** `league2` scored 73.3% at 5.25M steps and 74.2% at 9M,
  which looks like a standstill. Played directly, the 9M version beats the 5.25M one **61.0%** of
  the time, and `league1-small` 70.3%. Judge further runs by direct matches as well.
- **`league3` is close to a standstill.** It beats `league2` directly only 52.3% of the time, which
  is within chance. More steps of the same kind are not the next lever.
- **The search no longer helps.** `league2` with search and a value net trained on this agent's
  games (`value6`) wins 75.0%, against 76.6% without search on the same 432 setups. An earlier
  version at 3M steps had seemed to gain from it (69.6% to 74.3%, on different numbers of games).
- Both `league1` runs mostly met only their newest past self, because of a pool bug fixed before
  `league2` (`a73373b`).

Open:

- [x] **Train with the feeding filter on** (`rl/move_filter.py`). Evaluation alone had shown the gain:
      `league3` went from 75.8% to 80.2% and 79.0% on two sets of 1440 setups, and bought 5.4 cards a
      game instead of 4.3. `league4` was then trained with it, as were its past selves, and beats
      `league3` **58.7%** of the time with the filter on for both. The run cannot say how much of
      that is the filter and how much the 9M extra steps. Evaluate it with
      `--block-wasted-feeds`; replays, the search and the Play menu do not use the filter.
- [x] **Check the first balance numbers of a strong agent.** `league4` against itself, 2,880 games,
      run `league4-mirror`, on the rule before Q78. Confirmed below by two more agents:
      - First player wins **58.9%**.
      - Harvesters spread over 23.3 points: Eery 61.8% down to Dalora 40.2% and Frost 38.5%.
      - Two Aedyn cards clear the 35-65% band after adjusting for cost: Razorback Boar (70.6%) and
        Inferno Phoenix (68.7%).
- [ ] **It rarely moves and then strikes.** On 66.2% of the turns where a move would have put the
      enemy Harvester in range, `league4` did not take the strike. Not every one of those is a mistake.
- [x] **Five or more triggers at once did not fit the action space**, which has room to order four.
      Such games were abandoned in training and counted as crashes in evaluation. Up to nine
      occurred, and nine have 362,880 orders, so a bigger bound was no answer. The engine now asks
      for the next trigger one at a time until four are left (`chain.ORDER_AT_ONCE`).
- [x] **Both sides' triggers now share one chain**, as Q23 ruling 8 says. The active player's used
      to resolve before the other side's were added. Rare (1 pool in 301), and **`rules_hash` does
      not notice it**: its three fixed games never reach that position.
- [x] **An evaluation is filed under the rules and cards it played.** It used to copy both hashes
      from the agent's training run, so an old agent on a new rule or a changed card looked like
      the old game.

#### Balance numbers from three agents (2026-12-26)

`league5` is `league4` trained 9M steps further on the Q78 rule. All on that rule, with the filter:

| match | games | win rate |
|---|---|---|
| `league4` against greedy (`league4-newrule`) | 1,440 | 82.7% |
| `league5` against greedy (`league5`) | 1,440 | 85.6% |
| `league5` against `league4` (`league5-vs-league4`) | 1,440 | **55.1%** (+-2.6) |

Each agent against itself, 2,880 games, about +-1.8 points on the first player and +-4.5 on a
Harvester. `league4` played the old rule, the other two the new one. The agents were trained from
one another, so they agree more easily than three independent ones would.

| | `league4-mirror` | `league5-mirror` | `league3-mirror-q78` |
|---|---|---|---|
| First player wins | 58.9% | 55.0% | 53.1% |
| **Razorback Boar**, against cards of its cost | 70.6% | 73.9% | 70.0% |
| Inferno Phoenix, against cards of its cost | 68.7% | 67.2% | 65.1% |
| Nobb | 56.5% | 59.0% | 62.7% |
| Bronn | 56.6% | 59.9% | 58.3% |
| Doralu | 55.0% | 55.8% | 60.2% |
| Eery | 61.8% | 55.4% | 57.7% |
| Frost | 38.5% | 43.8% | 45.6% |
| Ricon | 44.8% | 43.2% | 43.5% |
| Marco | 42.9% | 39.4% | 42.1% |
| Dalora | 40.2% | 39.6% | 37.5% |

- **Razorback Boar is too good for 3 Root**, clearly and for all three.
- **No single change brought it clearly inside the band.** Each was measured in a throwaway copy,
  on the same 2,880 setups. The owner then chose 3 attack.

  | Razorback Boar | agent | against its cost | wins when bought | run |
  |---|---|---|---|---|
  | as printed | `league5` | 73.9% | 65.0% | `league5-mirror` |
  | cost 4 | `league5` | 68.8% | 62.4% | `boar4-league5` |
  | cost 4 | `league3` | 70.1% | 67.0% | `boar4-league3` |
  | cost 4 | `league5` + 2M steps on that price | 72.2% | 65.5% | `league5-boar4-mirror` |
  | gains 1 Root, not 2 | `league5` | 73.1% | 64.6% | `boar-root1-league5` |
  | 3 attack, not 4 | `league5` | 68.9% | 60.5% | `boar-attack3-league5` |

  Only the third cost-4 row comes from an agent that had practised the change. Still untested: its
  Frenzy, which removes a drained card from the bag and draws one on every kill.
- **The number overstates the card.** Winning after buying it is not proof that it won the game. The
  direct test forbids one side to buy a card (`--agent-never-buys`) and counts what that costs it,
  2,880 games each, on the same setups as the mirror, with the Boar at 3 attack:

  | forbidden card | agent | win rate without it | loss | run |
  |---|---|---|---|---|
  | Temporal Shifter, for comparison | `league5` | 49.0% | 0.4 (+-1.5) | `ban-temporal_shifter` |
  | Razorback Boar | `league5` | 46.5% | 2.9 (+-1.5) | `ban-razorback_boar` |
  | **Inferno Phoenix** | `league5` | 44.0% | **5.4** (+-1.2) | `ban-inferno_phoenix` |
  | Razorback Boar | `league6` | 47.7% | 3.1 (+-1.5) | `league6-ban-razorback_boar` |

  The Boar at 4 attack was not measured this way.
- **`league6` is `league5` trained 3M steps on the 3-attack Boar.** 86.6% against greedy; the first
  player wins 54.3%. Boar 67.3% and Inferno Phoenix 67.6% against cards of their cost, and only the
  Phoenix is still clearly above the band. Not played directly against `league5`.
- **Inferno Phoenix is strong because of one effect:** drain 3 nearby Symbiosis creatures to drain all
  enemy creatures. `league6` against itself, one side never buys the card, 2,880 games each. With
  both sides buying, the same seats win 50.8%. The agent had not trained on any variant.

  | Phoenix | win rate without it | loss | run |
  |---|---|---|---|
  | 3 Root (before) | 43.6% | 7.2 (+-1.2) | `phoenix-root3-ban` |
  | **2 Root (printed since 2026-12-27)** | 43.5% | 7.3 (+-1.2) | `phoenix2-ban-inferno_phoenix` |
  | 2 Root, 3 movement | 43.6% | 7.2 (+-1.3) | `phoenix-move3-ban` |
  | 2 Root, 1 attack | 43.8% | 7.1 (+-1.3) | `phoenix-attack1-ban` |
  | 2 Root, without the drain effect | 52.0% | **none** (-1.1 +-1.5) | `phoenix-nodrain-ban` |
- **Inferno Phoenix sits at the upper edge** of the 35-65% band.
- **Dalora is the weakest Harvester** on average; Marco, Ricon and Frost are weak for all three too.
- Nobb, Bronn, Doralu and Eery are strong for all three. Their order changes from agent to agent.

#### Margin-weight and oversample sweep, unspent

Four clones at 400 games, `DECISIVE` agreement on the same 146 held-out decisions in round 1:

| config | matched round 1 | student-driven round 2 |
|---|---|---|
| baseline (mw 1, os 1) | 40.4% | 51.0% |
| margin-weight 3 | 50.0% | 59.0% |
| oversample 8 | **68.5%** | 57.4% |
| both | **68.5%** | **64.7%** |

Oversampling is the lever and the +28 is far outside the ~4% standard error at n=146; margin weight
adds a little on top. The cost is about 5 points of aggregate agreement (86.6% to 81.4%), which is
the right trade given that aggregate agreement was already measured to predict nothing. **Recommended
if a greedy-taught clone is run again: `--margin-weight 3 --oversample 8`.** It may be moot if the
teacher becomes the search.

---

### Handed up from Phase 4, because they need a player rather than a bot

Phase 4 could not answer these and said so rather than answering them badly. Each needs an agent
that *chooses* -- which is what Phase 6 produces and this phase spends. The Phase 4 numbers are
kept as the **baseline** to measure the change against, which is the only thing they are good for.

- [ ] **Q26 — the bag ratios.** 7/3 against 9/1 and 5/5, over full games. A greedy bot cannot
      answer it: it has no view about what belongs in a bag.
- [ ] **Q27 — widening the starter pool.** After the Aedyn is tuned, one variable at a time.
- [ ] **Q33 — the faction discount.** **Variant 1 is in** since Phase 5 (the cross-buy surcharge
      does not apply to a card of your own faction), behind
      `market.CROSS_BUY_EXEMPTS_OWN_FACTION` so variant 0 stays runnable. What is left for this
      phase is Harvester win rate before and after, which needs an agent that *chooses* -- the
      greedy bot has no view about colour, which is the only thing the rule is for -- and then
      whether variants 2 and 3 are worth their second balance variable.
- [ ] **Q34 — Ricon.** Win rate and board size after transforming, against an agent that will
      actually use a second summon per turn.
- [ ] **Variance from the six face-up cards**, and **the refresh valve against the cross-buy** —
      both need a player with plans for the row to disrupt and a budget to spend.
- [ ] **Mill farming.** Phase 6 finds the loop if there is one; a degenerate strategy there is a
      bug report, not a balance result.

---

## Explicitly out of scope for v1

- Deckbuilding outside the fixed Starter Bag
- Multiple simultaneous factions in one deck
- Animation polish beyond readable state changes
- Matchmaking, accounts, persistence beyond match logs
