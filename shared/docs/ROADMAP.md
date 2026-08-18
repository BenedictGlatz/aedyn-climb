# Roadmap

Build order for the Aedyn Climb digital prototype. See `CLAUDE.md` for architecture and
rules decisions.

Design and rules questions are **not** tracked here. Open ones live in
[`open-questions.md`](open-questions.md), numbered Q1–Q28 so they can be answered by reference;
answered ones move to [`closed-questions.md`](closed-questions.md) with the reasoning. This file
tracks only *work*.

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

**Handed up by 1b**, in order of how much each constrains the model. The reasoning lives in
[`open-questions.md`](open-questions.md); this is the ordering:

1. **Q2 — `MODIFY_EFFECT`, effects as operands.** Thunderstorm Behemoth doubles Symbiosis
   effects, so effects must be things other effects can take as arguments.
2. **Q3 — `TRIGGER_EFFECT`, triggers as addressable objects.** Coral Koi-Dragon fires another
   card's Lie in Wait on demand, so a trigger cannot be a branch inside the code that owns it.
   This is why the model cannot be "run the effect where the event happens".
3. **Q4 — parameters that are queries.** Inferno Phoenix reads its attack count off the board.
4. **Q5 — activation costs**, and whether a cost gates the atoms after it.

- [ ] `shared/protocol/card_schema.json` — JSON Schema for one card
- [ ] All eight examples validate against it, and every `$todo` in `shared/cards/` is either
      resolved or promoted to a numbered question in `open-questions.md`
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

## Explicitly out of scope for v1

- Deckbuilding outside the fixed Starter Bag
- Multiple simultaneous factions in one deck
- Animation polish beyond readable state changes
- Matchmaking, accounts, persistence beyond match logs
