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

- **One shared 80-card Aedyn deck**, placed at the middle-left of the board.
- **Each player has their own Observation of 3 cards**, on their own side. The conveyor (new
  card in slot 1 each turn, slot 5 decays) is REMOVED — it was tedious upkeep, forced one
  player to operate the deck on the other's behalf, and burned ~30 cards per game to decay for
  nothing.
- **Refill on demand, never on a timer.** A slot only refills when a card leaves it. Board
  state therefore only changes when something actually happened.
- You normally buy from **your own** Observation.
- **Cross-buy:** you may buy from the opponent's Observation for **+1 Root**. Nothing needs
  reaching for — you point, they hand it over. Preserves the "if I don't take it, they will"
  tension that private rows would otherwise remove.
- **Refresh valve:** once per turn you may pay 1 Root to decay one card in your own Observation
  and refill it. Exists because 3 slots is small and a row of three unaffordable cards would
  otherwise freeze with no way out. Guarantees no stuck row without needing the right card in
  hand.
- **Scout** is now unambiguously about **your own** Observation: the chosen card goes into your
  Observation and one of your Observation's cards decays. Scout is the premium version of the
  refresh valve — choose from several instead of taking what comes.
- **Opening reveal is 3 and 3**, not 3 and 2.
- Physically, deck sits at the middle-left of the board; each player's Observation sits on
  their own side, so both players can operate their own row without reaching across the table.

**Consequence to price in:** with a shared deck, Scout remains a *denial* tool — milling burns
cards the opponent could have bought — and the denial angle sharpens further now that Scout also
manages a smaller, private 3-slot row. Scout(4)/Scout(5) cards probably need re-costing.

**Further consequences:**
- The deck-out open question largely closes. Refill-on-take burns far fewer cards than the
  conveyor did. Confirm empirically in Phase 4.
- The 3/2 opening split was a first-player-advantage lever and is now gone. If Phase 4 shows the
  starting player winning 55%+, the opening reveal is one of the few knobs left.
- 6 cards face up instead of 5, and private rows raise between-player variance. Measure it,
  don't assume the refresh valve absorbs it.
- Phase 4 must check that the refresh valve (1 Root) and the cross-buy (+1 Root) actually
  compete for the same marginal Root rather than one dominating.

The digital version implements this **identically**. A computer could shuffle a conveyor for
free, but if the two versions diverge the playtest data stops transferring back to the physical
game, which is the entire point of building it.

### Harvester transformation (Normal → Root-Induced)

Not in the rules PDF at all. A Harvester with a DNA symbol transforms when its condition is met
(e.g. Nobb: HP ≤ 3).

- **Track damage, not current HP.** Nobb is 2/5/1 → 3/6/2. At 3 HP (2 damage marked),
  transformation gives max 6 with 2 damage = 4 HP, then `ENTER: HEAL(2)` → 6.
- **The printed card frame is authoritative for stats, not `Stat Analysis.xlsx`.** Established in
  Phase 1b: the sheet has Nobb at 3/5/2 with attack pattern `\^/` and an effect about counting
  Swaps. The card says 2/5/1, `\ /`, and "Teleport, deal 1 damage to Nobb". Nothing matches, so
  the sheet is stale wherever a printed card exists. The 1d importer must treat it accordingly.
- **State-based check, not a chained trigger.** Evaluated after a chain fully resolves; mandatory;
  cannot be responded to. Consistent with the existing "Strike is cancelled if HP reaches 0 in the
  same chain" rule.
- Transformation **counts as entering the field** (Root-Induced Nobb has `ENTER: HEAL(2)`), but the
  Harvester keeps its tile, keeps its damage, does **not** become exhausted, and the change is
  one-way.

---

## Design frame: Starter Bag vs Aedyn

"You pack a bag; the forest is random." The Starter Bag is chosen before the game. The Aedyn is
a FIXED shared 80-card pool.

- **The Aedyn carries variance. The Starter Bag carries skill.** A high-variance Aedyn card is
  doing its job. A high-variance starter card is a design failure, because it was chosen
  deliberately.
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

Players drain their hand and draw 5 fresh cards every turn, from a 10-card bag. Consequence:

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
is the whole reason a bag holds any. Combat stats trade directly against affording anything from the Aedyn.
Phase 4 check: if a greedy bot reliably affords 6-cost Aedyn cards by turn four, that tension is
not biting hard enough.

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
- **Summon range** uses the identical encoding, and is **not exclusive to Harvesters** — a
  creature may carry one too. During the Summon Step a creature may be placed on any unoccupied
  tile shown by a summon arrow on any of your cards, so the number of summons available in a turn
  is the number of free summon tiles you control, not a flat one per turn.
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

### Starter and Aedyn cards share one schema

ONE card schema with a `source` field (`"starter" | "aedyn"`), not two types.

Evidence: the starter card Chomper (2 attack / 2 HP / 0 movement, CONQUEROR + TAUNT, exhaust
effect producing 2 Root) is structurally identical to an Aedyn creature apart from having no
cost. Starter cards use the same factions and the same keyword vocabulary. Two types would
duplicate everything for one absent field.

Cost is therefore **nullable**. Decide explicitly in Phase 1 whether a starter's missing cost is
`null` or `0` — the two behave very differently the first time an effect reads "cards costing 2
or less." Chomper is added to the Phase 1b hand-written example cards as a seventh case,
specifically to exercise the null-cost path, and **Provisions** as an eighth — it is the only
`source: "starter"` + `type: "fruit"` card, and the only one with no combat stats at all.

---

## Open questions

- **Deck-out (largely closed).** With refill-on-demand Observations, far fewer cards burn than
  the old conveyor consumed — the shared 80-card Aedyn should last far longer. Still confirm
  empirically in Phase 4 rather than assume it away. If it does still matter: reshuffle the
  Aedyn decay pile once then hard stop, or never reshuffle and treat it as a clock. Mill-to-stall
  is a strategy an RL agent will find — treat that as a signal, not a bug.
- **Chain priority windows.** The hardest engine piece. Every window where a player could respond
  is one decision point, with "pass" as an action. Design this before writing effects.
- **Effect text vs. effect data drift.** If rules text is hand-translated prose while the engine
  executes structured atoms, the two can disagree and players will trust the text. Decide in
  Phase 1c whether effect text is authored per-locale or *generated* from the effect atoms via
  templates — generation is more upfront work but makes drift impossible.
- **Cross-buy surcharge scaling.** The +1 Root cross-buy tax is fixed on a variable income. At
  turn-three income of 3-4 Root it is a third of the turn; late game it is rounding. Decide
  whether it should scale, or whether "early-game threat, late-game freebie" is the intended
  shape. Either is defensible; it should be deliberate.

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
