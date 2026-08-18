# Roadmap

Build order for the Aedyn Climb digital prototype. See `CLAUDE.md` for architecture and
rules decisions.

**Principle: each phase is a decision point.** Do not merge phases. A wrong choice is cheap
to fix at the end of its own phase and expensive to fix three phases later.

**Status legend:** `[ ]` not started · `[~]` in progress · `[x]` done

---

## Phase 0 — Setup `[x]`

- [x] Repo created (private), `.gitignore` per directory
- [x] Godot 4.7 installed (standard build, not .NET), Compatibility renderer
- [x] VS Code + `geequlim.godot-tools`, language server connected
- [x] `CLAUDE.md` written
- [x] Source material in `shared/docs/` (`rules.md`, `Stat Analysis.xlsx`, board image)

---

## Phase 1 — Card schema `[~]`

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

Still to sign off before 1c: the naming of `TODO_LONGSHOT`.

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

### 1c. Settle the effect model

The question to actually answer this phase: **how does an effect atom represent a target?**

Targeting varies far more than the effects themselves: "a creature in range", "all nearby cards
with Symbiosis", "the Consumer", "any card on the field", "your opponent's Harvester". Make
targeting a **first-class schema field**, not prose in a description. Everything downstream
depends on it — legality checks, the RL action space, and UI targeting highlights.

**Handed up by 1b, in order of how much they constrain the model:**

1. **`MODIFY_EFFECT` — effects as operands.** Thunderstorm Behemoth doubles all Symbiosis
   effects. Doubling is well-defined for an effect that *does* something (resolve it twice) and
   **undefined** for one that grants a static condition — and Symbiosis is used both ways across
   the set. Also unresolved: whose effects, and whether two Behemoths stack to 4×.
2. **`TRIGGER_EFFECT` — triggers as addressable objects.** Coral Koi-Dragon fires another card's
   Lie in Wait on demand, so a trigger cannot be a branch inside the code that owns it. This is
   the constraint that shapes everything else, and it is why the model cannot be "run the effect
   where the event happens".
3. **`EXTRA_ATTACKS` — params that are queries.** Inferno Phoenix reads its attack count off the
   board. Decide whether dynamic values are a general param type — if so, every int becomes
   int-or-query and the RL feature encoding has to cope — or a contained special case.
4. **Nested targeting.** If a triggered effect needs its own target, whose range and who chooses?

- [ ] `shared/protocol/card_schema.json` — JSON Schema for one card
- [ ] All eight examples validate against it, and every `$todo` in `shared/cards/` is either
      resolved or promoted to an open question here
- [ ] Symbiosis, Lie in Wait, Conqueror, Breakthrough, Frenzy, Strike, Enter all expressed as
      `{trigger, effect, target, params}` — **no special cases**

**Exit criteria:** all eight cards round-trip cleanly and no keyword needed a bespoke field.

### 1d. Import the rest

Only after 1c passes.

- [ ] `engine/tools/import_cards.py` — xlsx → card JSON
- [ ] Cards whose text doesn't parse emit a `TODO` stub. **Never guess.**
- [ ] Fix stubs by hand (expect ~15)
- [ ] Decide: JSON becomes source of truth, and a script exports JSON → xlsx for balance
      analysis. The spreadsheet stops being the authoring tool.

---

## Phase 2 — Protocol spec `[ ]`

The contract between engine and client. A change here should break a Python test and a GDScript
type check in the same commit.

- [ ] `shared/protocol/state.json` — full game state snapshot
- [ ] `shared/protocol/action.json` — action envelope
- [ ] Per-player **view** of state (hidden hands, face-down cards) — the client must never
      receive information the player shouldn't have
- [ ] Version field, so mismatches fail loudly rather than silently

---

## Phase 3 — Engine core `[ ]`

Python, pure functions over plain data, no hidden mutable globals. A future C# port depends on this.

- [ ] `legal_actions(state) -> mask`
- [ ] `apply(state, action) -> state`
- [ ] Seeded RNG; every game replayable from `(seed, action_log)`
- [ ] Board geometry: 6×5, card-local → world orientation, `Whirl` as `(i+4) % 8`
- [ ] Turn structure: Preparation → Action (Movement / Summon / Strike, any order, once each)
      → End
- [ ] **The chain.** Hardest piece. Every priority window is one decision point, with `pass`
      as an action. Design before writing any effect.
- [ ] Damage tracked as damage, not current HP (transformation depends on this)
- [ ] State-based checks after chain resolution: deaths, Harvester transformation
- [ ] pytest coverage, including golden-file tests: `(seed, action_log)` → expected state

**Rules to implement from `CLAUDE.md`:** shared Aedyn deck, per-player refill-on-demand
Observation (cross-buy, refresh valve), transformation as state-based check.

---

## Phase 4 — Text renderer + random bot `[ ]`

The cheapest bug-finding in the whole project. **Most rules holes surface here, not in the UI.**

- [ ] ASCII board renderer + action log dump
- [ ] Random-legal-action bot
- [ ] 10,000 self-play games; every crash and infinite loop is a rules hole
- [ ] Resolve **deck-out** empirically — refill-on-demand Observations should burn far fewer
      cards than the old conveyor; confirm the 80-card shared deck rarely runs dry
- [ ] Check **first-player advantage**: does the starting player win 55%+? The 3/2 opening
      split is gone (now 3/3), so opening reveal count is one of the few knobs left if so
- [ ] Measure variance from 6 face-up cards / private per-player rows — don't assume the
      refresh valve absorbs it
- [ ] Check the refresh valve (1 Root) and cross-buy (+1 Root) actually compete for the same
      marginal Root rather than one dominating
- [ ] Greedy heuristic bot (attack if profitable, buy highest cost affordable); check it doesn't
      reliably afford 6-cost Aedyn cards by turn four — if it does, the Root economy isn't
      constraining bag construction hard enough
- [ ] First balance pass: win rate by Harvester, game length distribution, first-player advantage

**Exit criteria:** 10k games with zero crashes and no unresolvable states.

---

## Phase 5 — Client `[ ]`

Only now. Building the view earlier leaks rules into the UI layer.

- [ ] WebSocket server wrapping the engine (FastAPI or plain `websockets`)
- [ ] Godot: board grid, card rendering, border attack arrows
- [ ] Targeting highlights driven by `legal_actions`, never computed client-side
- [ ] Chain / priority window UI — the part players will find confusing
- [ ] Hotseat first, then network
- [ ] Web export, verify it actually runs in a browser
- [ ] Ship to playtesters

---

## Phase 6 — RL `[ ]`

Not before Phase 4 is stable. A heuristic bot over 100k games finds most broken cards far cheaper.

- [ ] PettingZoo AEC env wrapping the engine
- [ ] **Action masking** — mandatory. Thousands of actions, ~20 legal per step.
- [ ] Observation: 6×5 feature planes (own/enemy, attack, damage, exhausted, movement, one per
      keyword) + vectors for hand, Observation row, Root, deck counts
- [ ] Reward: sparse ±1 on win. **No HP-differential shaping** — it biases toward aggro and
      corrupts the balance conclusions this whole exercise exists to produce.
- [ ] `MaskablePPO` self-play against a pool of frozen checkpoints
- [ ] Expect degenerate strategies (mill-to-stall, Jump/Swap loops). These are **bug reports,
      not balance results.**

---

## Phase 7 — Balance loop `[ ]`

- [ ] SQLite match telemetry (`engine/data/results.db`) — this is where a database earns its
      place; card definitions stay as JSON in git for diffable history
- [ ] Metrics: win rate by Harvester, card pick rate, win rate when card is in deck, game
      length, first-player advantage
- [ ] Card cost sweeps: vary one card's cost, measure win-rate delta
- [ ] Feed results back into `shared/cards/` — each balance change is a commit with a reason

---

## Open questions

Move to `CLAUDE.md` → Resolved Decisions as they're settled.

- [ ] **Deck-out (largely closed).** Refill-on-demand Observations burn far fewer cards than the
      old conveyor — confirm empirically in Phase 4. If it does still matter: reshuffle Aedyn
      decay once then hard stop, or never reshuffle as a clock?
- [ ] **Cross-buy surcharge scaling.** Flat +1 Root tax, or one that scales with turn/income?
      "Early-game threat, late-game freebie" may be intended — decide deliberately, not by default.
- [ ] **Longshot naming.** Working name for "cannot attack at range 1". Alternatives: Standoff,
      Siege. It has now entered the schema as `TODO_LONGSHOT` — deliberately unmistakable, so the
      rename is forced rather than forgotten. Decide before 1d writes 80 JSON files against it.
- [ ] **Fruit timing edge cases.** Chaining multiple Fruits on one Consumer; Fruits on the
      opponent's cards.
- [x] **"Nearby" and diagonals.** **Resolved: Nearby is all 8 adjacent tiles; movement is
      4-directional.** The game therefore has two different adjacency rules, deliberately:
      *targeting* adjacency is 8, *movement* adjacency is 4. Stated outright here because that
      split is exactly the kind of thing that gets implemented inconsistently — the engine must
      not share one `neighbours()` helper between them. Affects Symbiosis, the most-used keyword
      in the set.
- [ ] **Jump / Fly / Teleport interactions** with occupied tiles and "Moved by effect".

### Raised by Phase 1a

None block 1a; all bite in 1c or 1d.

- [ ] **"Mana" vs "Root".** The spreadsheet says *Mana* on all 133 rows; `rules.md` and `CLAUDE.md`
      say *Root*. Confirm Root is canonical so the 1d importer renames rather than preserves.
- [x] **Drain / Decay / Discard — three words, two concepts.** ~~Three verbs, one defined nowhere.~~
      **Resolved: Discard deleted.** Drain = into the owner's Drained Zone (soft; returns on
      reshuffle), and it means the same thing from hand or from the field. Decay = into the Decay
      Zone, out of the game. Discard was an exact synonym for draining from hand. Ricon and Royal
      Sovereign must be rewritten as Drain in 1d.
- [ ] **Tribes / subtypes.** Cards reference "your Beetles", "a non-forest creature", "green
      cards", "blue cards", "mountain-creatures", "can only be eaten by blue cards". Needs a
      `subtypes` field on the card schema in 1c. Is *forest* a synonym for *Jungle*?
- [ ] **Faction naming, two systems.** Overview sheet: Tenagu (Green), Owiya (Blue), Balson Peaks
      (Brown), Lowica (White). First Set sheet: Jungle, Water, Mountain, Steppe. Overview cell J15
      also shows a cycle `Jungle > Water > Mountain > Valley > Jungle` using *Valley*, not
      *Steppe* — possibly a faction advantage wheel that appears in no rule.
- [ ] **Attack pattern glyphs beyond `CLAUDE.md`'s translation table.** The sheet uses `x`
      (Dalora, Crimson Nightstalker, Coralwhipper — appears to mean the four diagonals) and `^x2`
      (Tharo). Confirm, don't guess: a Harvester's summon range depends on it.
- [x] **Movement geometry.** ~~Never stated anywhere.~~ **Resolved and written into `rules.md`
      under the Movement Step.** Default movement is orthogonal only, like a rook; 1 movement
      point per tile; cannot move through an occupied tile. **Move Diagonally** adds diagonal
      steps at **1** point each — not 2 — and they may be taken **even when both adjacent
      orthogonal tiles are occupied**. That last clause is the one the engine will get wrong:
      the diagonal is a step in its own right, not a shortcut through those two tiles, so it
      cannot be implemented as orthogonal pathfinding with a discount.
- [x] **The `Type` column conflates two orthogonal fields.** ~~Token is a fifth card type.~~
      The sheet's five values (Harvester, Starter, Creature, Fruit, Token) mix **where a card
      comes from** with **what a card is**. Provisions is `Type = Starter` yet its frame carries
      the Fruit symbol; Chomper is also `Type = Starter` and is a creature. **Resolved: split
      into `source` × `type`.** `source` is `starter | aedyn` (already in `CLAUDE.md`); `type` is
      `harvester | creature | fruit | token`. Lands in 1b, not 1c — 1b already writes both
      Chomper (`starter` + `creature`) and Adamant Pear (`aedyn` + `fruit`).
- [ ] **Token lifecycle.** Shieldog (summoned by Bronn) is `type: token`. Does a Token decay when
      it leaves the field, or cease to exist? Only the lifecycle question is still open.
- [ ] **Duplicate cards with divergent data.** Thunderhoove's two copies have different attack
      patterns (`\ ^(2) /, / \` vs `\(2) ^ /(2), / \`); Feastweaver's three copies likewise
      (`<\ />` vs `<^>` twice). One of each is a typo — the importer must **not** silently pick one.
- [x] **Stat mismatches against `CLAUDE.md`.** ~~The sheet has Nobb at 3/5/2 (CLAUDE.md says 2/5/1)
      and Chomper at 2/2/0 (CLAUDE.md says 2/2/1).~~ **Resolved: the spreadsheet is authoritative
      for printed stats.** CLAUDE.md corrected to Nobb 3/5/2 and Chomper 2/2/0. The transformation
      worked example is unaffected — it turns only on max HP 5 → 6.
- [ ] **"Nobb, Root-Induced" is not in the spreadsheet**, and no card carries a DNA symbol at all —
      the whole transformation mechanic is currently `CLAUDE.md`-only. 1b must author it. Its
      **4/6/2** is an inference from the +1/+1/+0 delta CLAUDE.md implied, not a printed stat line.
      Confirm the delta (and Nobb's transform condition, HP ≤ 3) when 1b writes the card.
- [ ] **`ENTER` has no card.** Defined in `rules.md`, used by zero First Set cards. Either the
      effect columns are incomplete or the keyword was written speculatively.
- [x] **`Exploration` was a cut mechanic.** **Resolved: deleted.** Removed from the registry and
      from the chain-starters list in `rules.md`. The Ideas sheet still mentions "evolutions in an
      exploration" under Hide; that is dead text too.
- [ ] **Starter bag composition is no longer a hard rule.** The 7 Provisions + 3 creatures split
      is now a *default*, not a law -- the economy is meant to enforce it. Originally both
      Provisions and starter creatures produced 1 Root, which made Provisions strictly dominant
      (from hand, unconditional) and pushed the optimum toward **more** than 7, not fewer.
      **Rebalanced: starter creatures now produce 2 Root on exhaust.** A creature is now an
      investment with a payback period -- it costs a summon tile and forfeits its attack and
      movement on the turn it pays, but out-earns a Provisions once established. Phase 4 must
      measure whether the payback period is short enough: run 7/3 against 9/1 and against 5/5,
      over full games rather than opening hands, since summon capacity grows during the game.
- [x] **How many summons per Summon Step?** **Resolved: as many as you have free summon tiles.**
      A creature may be placed on any unoccupied tile marked by a summon arrow on any of your
      cards -- and summon arrows are **not exclusive to Harvesters**, a creature can carry one
      too. So the summon rate is a board property that both players build up, not a flat one per
      turn. Consequence for Phase 4: creature-heavy bags get better as the board grows, so the
      bag-composition check must be run at several game lengths, not just from the opening hand.
      Correction to the sheet: Nobb's Summon column is `v`, but **normal Nobb has no summon range
      at all** -- he gains one front and one back (`N=1, S=1`) only on transforming. Being unable
      to summon is a large part of why you transform.
- [x] **`(N Mana)` on cards: gain or cost?** **Resolved: a positive `(N Mana)` is always a
      gain.** Every Fruit is therefore free to eat and Root-positive; the buy cost is the only
      price. Costs, when they are eventually needed, will be written either as `-N Mana` or as a
      dedicated Pay keyword, and must gate the rest of the effect -- nothing after the cost
      resolves until it is paid. Not needed for v1; decide the notation before the first card
      wants it.
- [ ] **There is no bag construction space yet.** The starter pool is 5 cards: Provisions plus one
      creature per faction (Supersonic Beetle, Chomper, Emberfox, Craxolobster), each faction's bag
      being exactly 7 + 3. Removing the composition rule is a rule removal today and a feature
      later; per `CLAUDE.md`, expanding the starter pool comes **after** the Aedyn is tuned.
- [ ] **300-line file limit vs. data files.** `CLAUDE.md` sets a 300-line max per file.
      `keywords.json` is already ~700 lines and the 1d card JSON will be far larger however it is
      split. Amend the rule to apply to code, not data.

---

## Explicitly out of scope for v1

- Deckbuilding outside the fixed Starter Bag
- Multiple simultaneous factions in one deck
- Animation polish beyond readable state changes
- Matchmaking, accounts, persistence beyond match logs
