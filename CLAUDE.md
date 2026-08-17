# Aedyn Climb

Digital prototype of **Aedyn Climb**, a tactical deckbuilding board game played on a 6×5 grid.
Two players each control a **Harvester** and summon **Creatures** to reduce the opponent's
Harvester to 0 HP. Cards are bought from a shared market (**the Observation**) fed by a shared
80-card deck (**the Aedyn**).

The digital version exists to **refine and balance the physical game**, not to ship as a product.
Two consumers of the same engine: a playable client for human playtesting, and a self-play RL
setup for automated balance testing.

See `shared/docs/ROADMAP.md` for the build order and current phase status.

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

---

## Game rules — decisions already made

These deviate from `shared/docs/rules.md` and supersede it.

### Shared Aedyn deck (replaces "split the deck in half")

The split existed to solve table reachability, but made the two halves functionally separate decks
with random unequal faction distributions, and left deck-out undefined.

- **One shared 80-card Aedyn deck.** Scout draws from its top.
- **The Observation is a conveyor**: 5 ordered slots. A new card enters at slot 1 each turn; the
  card in slot 5 decays. Self-cleaning market, creates buy-now urgency, and gives Scout a natural
  formalisation (Scout already inserts a chosen card and decays one).
- Physically, deck and Observation sit along the long side of the board; only the active player
  handles them.

**Consequence to price in:** with a shared deck, Scout becomes a *denial* tool — milling burns
cards the opponent could have bought. Scout(4)/Scout(5) cards probably need re-costing.

### Harvester transformation (Normal → Root-Induced)

Not in the rules PDF at all. A Harvester with a DNA symbol transforms when its condition is met
(e.g. Nobb: HP ≤ 3).

- **Track damage, not current HP.** Nobb is 2/5/1 → 3/6/1. At 3 HP (2 damage marked),
  transformation gives max 6 with 2 damage = 4 HP, then `ENTER: HEAL(2)` → 6.
- **State-based check, not a chained trigger.** Evaluated after a chain fully resolves; mandatory;
  cannot be responded to. Consistent with the existing "Strike is cancelled if HP reaches 0 in the
  same chain" rule.
- Transformation **counts as entering the field** (Root-Induced Nobb has `ENTER: HEAL(2)`), but the
  Harvester keeps its tile, keeps its damage, does **not** become exhausted, and the change is
  one-way.

---

## Resolved decisions

### Attack pattern encoding

Replaces the spreadsheet's ASCII notation (closes the former "Attack pattern representation"
open question). Patterns are an 8-direction radial map:

```json
{"N": 2, "NE": 1, "E": 2, "SE": 0, "S": 0, "SW": 0, "W": 2, "NW": 1}
```

Each value is max reach in that direction; `0` means the card cannot attack there.

- **Ranges are always contiguous.** `N=2` means the card hits at distance 1 *and* 2. There is
  no way to express "reach 2 but not 1" in a pattern — see the frame-legibility principle below,
  which is why that gets pushed into a keyword instead.
- **Card-local coordinates.** `N` means forward, toward the opponent. The engine applies player
  orientation at resolution and render time. No mirrored duplicate cards.
- **Whirl** (rotate 180°) becomes `rotated[i] = pattern[(i+4) % 8]` over the array form — the
  main reason for this encoding.
- **Harvester summon range** uses the identical encoding.
- Named keys in JSON for readable diffs; array form internally, where it doubles as an RL
  feature vector.

Translation reference from the spreadsheet's ASCII (commas in the ASCII are line breaks in the
art — top row / bottom row — and carry no meaning):

| ASCII | Pattern |
|---|---|
| `\ ^ /` | N=1, NE=1, NW=1 |
| `O` | all eight = 1 |
| `^(1,2)` | N=2 |
| `\ ^(2)v /` | NW=1, N=2, NE=1, S=1 |
| `<(2) \ ^(2) / >(2)` | W=2, NW=1, N=2, NE=1, E=2 |

### Frame-legibility principle

> If the card frame cannot display it unambiguously, it is not a pattern property — it becomes
> a keyword.

The card frame draws attack arrows on the card border, readable across a crowded board. A
border chevron encodes direction and reach, but cannot encode a *gap*: two parallel arrows on
one edge could mean two directions or two distances, with no convention to disambiguate. So
range gaps are keywords, not patterns.

First instance: **Longshot** (working name) — cannot attack at range 1. Stated explicitly
rather than left to be derived: because retaliation requires the creatures to be in range of
each other, a Longshot creature struck from an adjacent tile **cannot retaliate**. That
downside is intended.

---

## Open questions

- **Deck-out.** 80 shared cards with two buyers and Scout milling runs dry. Options: reshuffle the
  Aedyn decay pile once then hard stop, or never reshuffle and treat it as a clock. Mill-to-stall
  is a strategy an RL agent will find — treat that as a signal, not a bug.
- **Chain priority windows.** The hardest engine piece. Every window where a player could respond
  is one decision point, with "pass" as an action. Design this before writing effects.
- **Effect text vs. effect data drift.** If rules text is hand-translated prose while the engine
  executes structured atoms, the two can disagree and players will trust the text. Decide in
  Phase 1c whether effect text is authored per-locale or *generated* from the effect atoms via
  templates — generation is more upfront work but makes drift impossible.

---

## Build order

1. **Card schema** — JSON shape, generated from `shared/docs/Stat Analysis.xlsx`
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
- Observation: 6×5 feature planes (own/enemy, attack, damage, exhausted, movement, one per keyword)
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
- Repo is private during rules churn.
- **300-line max per file.** Split before it grows past that, in both GDScript and Python.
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

Solo developer, private repo, AI-assisted changes. Branches exist for readability and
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

This affects the Phase 1 card schema directly. Cards store keys, not display strings:

```json
{"name_key": "card.coral_koi_dragon.name"}
```

not:

```json
{"name": "Coral Koi-Dragon"}
```

Strings live in separate locale files. Target locales: `en`, `de` (the source rules
document is partly German, so German is a real target, not hypothetical).
