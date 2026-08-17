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

## Phase 1 — Card schema `[ ]`

The schema is the foundation everything else hangs off. Get it wrong and every later phase
inherits the mistake.

### 1a. Keyword inventory

- [ ] Extract every keyword from `rules.md` and all sheets of `Stat Analysis.xlsx`
- [ ] Deduplicate into one list; flag which have a rules definition and which do not
- [ ] Separate **implemented** from **Ideas sheet only** (Ambush, Charm, Double Strike, Hide,
      Hurt, Immovable, Leap, Sweeping Blow) — the effect model must not harden around a
      partial list
- [ ] Decide which idea keywords are in scope for v1

### 1b. Six hand-written cards

Chosen to break the schema, not to be representative. Write these **by hand**, not via importer.

- [ ] **Coral Koi-Dragon** — two keywords + an effect that triggers *another card's* effect
- [ ] **Nobb, the Forest's Apprentice** — DNA transformation condition
- [ ] **Nobb, Root-Induced** — the transformed state; `ENTER` on a non-summon
- [ ] **Adamant Pear** — a Fruit: no stats, targets a Consumer
- [ ] **Inferno Phoenix** — variable count ("once for each nearby Symbiosis card")
- [ ] **Thunderstorm Behemoth** — an effect that *modifies other effects*. The real test.

### 1c. Settle the effect model

The question to actually answer this phase: **how does an effect atom represent a target?**

Targeting varies far more than the effects themselves: "a creature in range", "all nearby cards
with Symbiosis", "the Consumer", "any card on the field", "your opponent's Harvester". Make
targeting a **first-class schema field**, not prose in a description. Everything downstream
depends on it — legality checks, the RL action space, and UI targeting highlights.

- [ ] `shared/protocol/card_schema.json` — JSON Schema for one card
- [ ] All six examples validate against it
- [ ] Symbiosis, Lie in Wait, Conqueror, Breakthrough, Frenzy, Strike, Enter all expressed as
      `{trigger, effect, target, params}` — **no special cases**

**Exit criteria:** all six cards round-trip cleanly and no keyword needed a bespoke field.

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

**Rules to implement from `CLAUDE.md`:** shared Aedyn deck, conveyor Observation, transformation
as state-based check.

---

## Phase 4 — Text renderer + random bot `[ ]`

The cheapest bug-finding in the whole project. **Most rules holes surface here, not in the UI.**

- [ ] ASCII board renderer + action log dump
- [ ] Random-legal-action bot
- [ ] 10,000 self-play games; every crash and infinite loop is a rules hole
- [ ] Resolve **deck-out** empirically — how often does an 80-card shared deck actually run dry?
- [ ] Greedy heuristic bot (attack if profitable, buy highest cost affordable)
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

- [ ] **Deck-out.** Reshuffle Aedyn decay once then hard stop, or never reshuffle as a clock?
      Resolve empirically in Phase 4.
- [ ] **Longshot naming.** Working name for "cannot attack at range 1". Alternatives: Standoff,
      Siege. **Decide before it enters the schema** — renaming across schema, importer, and 80
      JSON files is painful.
- [ ] **Fruit timing edge cases.** Chaining multiple Fruits on one Consumer; Fruits on the
      opponent's cards.
- [ ] **"Nearby" and diagonals.** Rules say one tile in every direction — confirm this includes
      diagonals, and that it's consistent with the 8-direction pattern encoding.
- [ ] **Jump / Fly / Teleport interactions** with occupied tiles and "Moved by effect".

---

## Explicitly out of scope for v1

- Deckbuilding outside the fixed Starter Bag
- Multiple simultaneous factions in one deck
- Animation polish beyond readable state changes
- Matchmaking, accounts, persistence beyond match logs
