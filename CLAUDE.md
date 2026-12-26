# Aedyn Climb

Digital prototype of **Aedyn Climb**, a tactical deckbuilding board game played on a grid 5 columns wide and 6 rows deep.
Two players each control a **Harvester** and summon **Creatures** to reduce the opponent's
Harvester to 0 HP. Cards are bought from a shared market (**the Observation**) fed by a shared
80-card deck (**the Aedyn**).

The digital version exists to **refine and balance the physical game**, not to ship as a product.
Two consumers of the same engine: a playable client for human playtesting, and a self-play RL
setup for automated balance testing.

---

## What goes in this file

**Settled in Q53. Read this before adding anything here.**

This file is loaded into every session, so every line in it is paid for on every task — including
the ones that never touch a rule. It holds **only** the following, and nothing else:

- the stack decisions and the hard architectural rules;
- the design frame and the variance model, because they shape judgement on work of any kind;
- the build order, conventions, branching, commit format and the i18n constraint;
- the index below.

Two rules keep it that way:

1. **A decision belongs here only if an agent would get the *next unrelated task* wrong without
   it.** Everything else goes in the document that owns the subject, and gets one line in the
   index.
2. **The reasoning for a ruling lives in `project_management/closed-questions.md`, exactly once.** This file may
   state a ruling; it must never re-argue one.

### Where everything lives

| Document | Holds |
|---|---|
| [`README.md`](README.md) | How to run it: prerequisites in order, the terminal game, the server and the client. No rules and no architecture -- those have owners below. Capped at 400 lines; anything longer has an owner below. |
| [`shared/docs/using_the_client.md`](shared/docs/using_the_client.md) | How to PLAY it on a screen: the mouse, the colours, the phase bar, the chain, packing a bag. Split from `README.md`, which was two documents wearing one title -- a playtester needs this and one command, not both at once. |
| [`shared/docs/rules_overview.md`](shared/docs/rules_overview.md) | The game. Zones, the turn, buying, Fruits, transformation, the chain. Enough to hand a playtester — they should never need anything else to play. |
| [`shared/docs/rules_in_depth.md`](shared/docs/rules_in_depth.md) | Edge cases and precise rulings, for when a question comes up at the table. Damage and the End Phase, exhaustion, transformation as a state-based check, factions and tribes, the economy's intent. |
| [`shared/docs/effect-model.md`](shared/docs/effect-model.md) | How a card is **encoded**. The schema shape, selectors and the two contexts, queries, costs, attack patterns, what the frame can say, effect-text drift. |
| [`shared/docs/keywords.md`](shared/docs/keywords.md) | The keyword glossary. **Generated** — never hand-edited. |
| [`shared/cards/README.md`](shared/cards/README.md) | The card set: layout, and how to change a card. |
| [`shared/docs/design-ladder.md`](shared/docs/design-ladder.md) | How to make the cards **deeper**: the five rungs, what is expressible today with no engine change, and how to measure whether a card pass worked. Measured by `engine/tools/card_complexity.py`. |
| [`shared/protocol/`](shared/protocol/) | The contracts: `card_schema.json`, `effect_shapes.json`, `keywords.json`, and since Phase 2 `state.json` + `action.json` — the engine/client contract, with `examples/` and a generated `client/protocol/protocol.gd`. |

**`shared/` is what the engine and client consume.** Project management lives outside it, so that
`shared/`, `engine/`, `client/` and `assets/` hold only what the code needs:

| Document | Holds |
|---|---|
| [`project_management/ROADMAP.md`](project_management/ROADMAP.md) | Build order and phase status. Work only — no design questions. |
| [`project_management/open-questions.md`](project_management/open-questions.md) | Everything undecided, numbered Q1–Q58. |
| [`project_management/closed-questions.md`](project_management/closed-questions.md) | Every answered question, with the reasoning. The only place a ruling is argued. |
| `project_management/Stat Analysis.xlsx` | The original card spreadsheet. Imported once in 1d and no longer authoritative. |

---

# Communication & Writing Style Guidelines
 
## Tone & Readability
- Write in clear, direct, and conversational plain English.
- Target an accessible reading level: explain complex technical or conceptual ideas using clear analogies and concrete real-world examples rather than high-register academic abstractions.
- Keep sentence structures straightforward. Favor active voice and concise phrasing; avoid deeply nested clauses, repetitive qualifiers, and overly formal transitions.
 
## Vocabulary & Style Constraints
- Avoid "purple prose," esoteric vocabulary, pseudo-philosophical musings, or dense jargon unless a specific domain term is required.
- When specialized terminology is necessary, define it immediately in simple terms.
- Cut conversational fluff and meta-announcements (e.g., "In this section, we will delve into..."). Jump straight into the core explanation or solution.
 
## Structure & Scannability
- Prioritize high scannability: break long explanations into short paragraphs, bullet points, numbered steps, or concise markdown tables.
- Bold key terms and takeaways to make skimming effortless.
- If an explanation becomes overly theoretical, ground it with a practical "Why this matters" or code/usage example.

---

## Stack decisions

These were deliberate. Please flag it rather than silently reversing one.

| Decision | Rationale |
|---|---|
| **Python** for the engine | The RL ecosystem (PettingZoo, Gymnasium, sb3-contrib, PyTorch) is Python in practice. Card data comes from a spreadsheet, so balance iteration is a data edit + retrain. |
| **Godot 4.7** + **GDScript** for the client | Godot 4 with C# **cannot export to web at all** — a .NET runtime limitation, not a project setting. Web export is what gets playtesters a URL instead of an unsigned .exe. |
| **Standard Godot build**, not .NET/Mono | The .NET build can't export to web even for a 100% GDScript project. |
| **Compatibility renderer** | Godot 4 web export only supports Compatibility (WebGL 2.0). Forward+ and Mobile cannot export to web. |
| **C#**, not Rust, as the perf escape hatch | Only if Python throughput becomes the actual bottleneck. Owner knows C#; NativeAOT is ~20–50× faster and drops straight into the client with no IPC. Do not start here — the rules aren't stable yet. |

---

## Hard architectural rules

1. **No game logic in GDScript.** The client renders state and emits action IDs. Every rule,
   legality check, and chain resolution lives in the Python engine. If the client needs to know
   whether a move is legal, it asks the engine.
2. **Cards are data, not code.** No Python subclass per card. A card is
   `{cost, faction, stats, attack_pattern, [{trigger, effect, params}]}`. Keywords like Symbiosis,
   Lie in Wait, Conqueror, Breakthrough are parameterised effect atoms. This is what makes
   balance sweeps and automated cost-tuning possible later.
3. **The engine is deterministic given a seed.** Every game is replayable from
   `(seed, action_log)`. This underpins the tests, the RL training, and bug reports.
4. **Engine API shape:** `legal_actions(state) -> mask`, `apply(state, action) -> state`.
   Pure functions over plain data. No hidden mutable globals — a future C# port depends on this.
5. **The protocol schema is the contract.** A change to it should break a Python test and a
   GDScript type check in the same commit.
6. **The card JSON is the source of truth.** `shared/cards/` — not the spreadsheet, which since
   Phase 1d is a report generated back out of the JSON by `engine/tools/export_cards.py`. The
   importer is a one-shot migration and refuses to overwrite an existing card, which is the only
   thing protecting hand-modelled effects.

**The digital version implements the physical rules identically.** A computer could shuffle a
conveyor for free, but if the two versions diverge the playtest data stops transferring back to
the physical game, which is the entire point of building this.

---

## Design frame: Starter Bag vs Aedyn

"You pack a bag; the forest is random." The Starter Bag is chosen before the game. The Aedyn is
a FIXED shared 80-card pool.

- **The Aedyn carries variance. The Starter Bag and the Harvester carry skill.** A high-variance
  Aedyn card is doing its job. A high-variance starter card is a design failure, because it was
  chosen deliberately — and so is an unbalanced Harvester, which is a pre-game choice like the bag.
- **Carrying variance is not the same as having no ceiling** (Q62). Every card is measured; what
  differs is the rule it is read against. Harvesters and starters must **converge** toward 50%. An
  Aedyn card is read against a **band**: spread is fine, a card that wins 90% of the games it is
  bought in is not. `engine/tools/balance_report.py` states both rules on the tables it prints.
- Because the Aedyn is fixed and shared, balancing is one pool against itself, not an open
  combinatorial space. This is what makes the RL balance work tractable rather than degenerate.
- "Win rate when in deck" is therefore a **clean metric** here: every game draws from the same
  80 cards, so per-card numbers are comparable across every logged match. Phase 7 telemetry must
  capture per card: times seen in Observation, times bought, times cross-bought, win rate given
  purchase.
- **Balance order:** tune the Aedyn first with a FIXED Starter Bag held constant. One variable
  at a time — if both move you cannot attribute a win-rate shift to either. Starter pool
  expansion comes after.
- Expanding the starter pool reduces coincidence not through card count but because meaningful
  pre-game choice converts randomness into a decision the player owns. 10-from-12 is barely a
  choice; 10-from-60 is a real one.

## Variance model

Players drain their hand and draw 5 fresh cards every turn, from a 10-card bag (the starting
player draws 3 in the very first turn, Q78). Consequence:

There is no card-DRAW luck, only card-ORDER luck. Every player sees their whole bag roughly
every two turns. No brick hands, no dead draws. The only randomness is sequencing — whether the
right card appears on the turn its tile mattered.

Therefore: a starter card is broken when it is an AUTO-INCLUDE, not when it is powerful. Power
on a starter is symmetric because both players reliably see their good cards. Judge starters by
whether they dominate bag construction, not by raw strength.

The Root economy is the real constraint on bag construction. Root resets to 0 each turn and
starter cards generate it via exhaust effects, so the bag is simultaneously the army and the
entire income engine. **Provisions produces 1 Root from hand; a starter creature produces 2, but
only once summoned and only by exhausting, forfeiting its attack and movement that turn.** A
creature is therefore an investment with a payback period rather than a worse Provisions — which
is the whole reason a bag holds any. Combat stats trade directly against affording anything from
the Aedyn. Phase 4 check: if a greedy bot reliably affords 6-cost Aedyn cards by turn four, that
tension is not biting hard enough.

**Physical playability is a rules constraint.** A rule that is defensible on paper but needs
bookkeeping no table would actually do is the wrong rule, however clean it looks in an engine.
Most of `rules_in_depth.md` exists because of this; its card-facing twin, the frame-legibility
principle, is in `effect-model.md`.

---

## Build order

1. **Card schema** — JSON shape, imported from `project_management/Stat Analysis.xlsx`
2. **Protocol spec** — state snapshot + action envelope in `shared/protocol/`
3. **Engine core** — seeded determinism, full action log, pytest coverage
4. **Text renderer + random bot** — 10k games to crash-test the rules. Most rules holes surface here.
5. **WebSocket server + Godot client**
6. **PettingZoo env + MaskablePPO self-play**
7. **Balance dashboard**

The client comes *after* there is something to render. Building the view first leads to rules
leaking into the UI layer.

---

## RL notes (phase 6, not yet)

- Imperfect information (hidden hands, shuffled decks) → **not** AlphaZero territory. Self-play PPO
  with action masking, against a pool of frozen checkpoints to avoid strategy collapse.
- **Action masking is mandatory.** The raw space (move×tile, attack, summon, buy, activate, pass)
  is thousands of actions, ~20 legal per step.
- Observation: 5×6 feature planes (own/enemy, attack, damage, exhausted, movement, one per keyword)
  plus vectors for hand, Observation row, Root, deck counts.
- Reward: sparse ±1 on win. **Avoid HP-differential shaping** — it biases toward aggro and corrupts
  the balance conclusions the whole exercise exists to produce.
- Before RL: a heuristic bot + determinized MCTS over ~100k games finds most broken cards far
  cheaper. Log win rate by Harvester, card pick rate, win rate when a card is in deck, game length,
  first-player advantage.

---

## Conventions

- Godot generates `.godot/`, `*.translation`, `export_presets.cfg` — all ignored.
  `export_presets.cfg` especially, since it can hold signing credentials.
- Card art in `assets/art/placeholder/` is AI-generated and temporary; referenced by filename from
  card JSON so final art is a folder swap. The **card frame design is the owner's own work.**
- Repo is **public** since 2026-12-24, history included, so never commit a secret or anything
  personal. Code is MIT; cards, rules and art are all rights reserved. See `LICENSE`.
- **300-line max per file — code only** (Python, GDScript). Split before it grows past that.
  **Data files are exempt** (Q28): `keywords.json` and the card JSON are read by looking one thing
  up, not by reading them through, and splitting a registry to hit a line count makes it harder to
  find things, not easier. The limit exists to keep a unit of *behaviour* small enough to hold in
  your head; a table has no such unit.
- **Comment regularly.** Explain *why*, not just what, especially around rule/effect logic and any
  non-obvious Godot node wiring.
- **Readable over optimized.** Prefer the obvious, maintainable version of code over a clever/terse
  one — this applies especially in Godot/GDScript, where cleverness fights the "no game logic in
  the client" rule by making it harder to see what a script does.
- **Type hints everywhere in Python** (engine code). The engine is the source of truth and feeds
  tests + RL; type hints document the plain-data shapes required by hard rule 4 and catch
  mismatches early.
- **Every engine rule/effect change ships with a test.** Ties to hard rule 3 (deterministic,
  replayable) — no rule or effect atom lands without pytest coverage.

---

## Branching

Solo developer, public repo, AI-assisted changes. Branches exist for readability and
isolation, not for release management.

- `main` is the integration branch. It should always be in a working state.
- `dev` branches off `main` for ongoing work.
- Feature branches are named after ROADMAP phases, not invented feature names:
  `phase-1a-keyword-inventory`, `phase-3-chain-resolution`. The roadmap **is** the feature
  list.
- Merge into `dev`, then `dev` into `main` at phase boundaries.
- Tag playtester builds: `playtest-v0.1` etc. Tags mark known-good states; do not maintain
  long-lived parallel branches for that.
- Push to GitHub daily. The remote is the only backup.

---

## Conventional commits

Mandatory for every commit. This is a mechanical rule, follow it exactly.

Format: `type(scope): subject`

Types: `feat, fix, refactor, docs, test, chore, balance`
`balance` is custom: a card cost or stat change. Not a feature, not a fix. It exists so
`git log --grep="^balance"` answers "what did I change and why did the win rate move?"

Scopes: `engine, client, cards, protocol, rules, rl, docs`

Subject: imperative mood, lower case, no trailing period.
Body: explain WHY, not what. The diff already shows what.

For balance commits the body MUST state the reason and, once Phase 7 telemetry exists, the
measured effect. Example:

```
balance(cards): raise Trunkswinging Prowler cost 5 -> 6

Scout(4) is stronger with the shared Aedyn deck than it was with
split halves — milling now denies the opponent too. Win rate when
in deck was 61% over 20k self-play games.
```

---

## i18n

A **constraint** to follow from now on, not a system to build. Do not implement a
translation framework. Retrofitting the constraint is what's expensive; the framework can
wait until Phase 5.

Rule: no user-facing string is ever hardcoded in GDScript or Python. Card names, effect
text, keyword names and UI labels all resolve from a key.

Cards store keys, not display strings:

```json
{"name_key": "card.coral_koi_dragon.name"}
```

not:

```json
{"name": "Coral Koi-Dragon"}
```

Strings live in separate locale files. Target locales: `en`, `de` (the source rules
document is partly German, so German is a real target, not hypothetical).

**One rule reads a card's name, so translation can break it.** Tribe membership is "the name
contains the word". The engine matches the stable card id, so the *engine* is safe in any
locale — but a translator who renders "Beetle Matriarch" without a word for Beetle leaves a card
that is a Beetle by the rules and does not look like one on the table. A localised name must keep
the tribe word visible. `en.json` carries `tribe.*.name` keys for exactly this.
