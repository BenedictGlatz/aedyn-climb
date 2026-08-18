# Open questions

Every unresolved design and rules decision, numbered so it can be answered by reference
("Q3: yes, own only"). Answered questions move to `CLAUDE.md` → *Resolved decisions* and are
struck from this file; the phase-by-phase record of what was decided stays in `ROADMAP.md`.

Each question states what it blocks, why it is genuinely open, and a recommendation. **Where
there is a recommendation, "yes" is a complete answer** — the reasoning is written out so the
recommendation can be rejected on its merits, not so every one needs adjudicating.

| Group | Questions | Blocks |
|---|---|---|
| A. Effect model | Q1 – Q10 | Phase 1c. These are the ones to answer now. |
| B. Import | Q11 – Q17 | Phase 1d, when 133 rows get parsed. |
| C. Engine rules | Q18 – Q21 | Phase 3. |
| D. Balance | Q22 – Q25 | Phase 4, and most want data rather than a decision. |
| E. Housekeeping | Q26 | Nothing. |

---

## A. Effect model — answer before Phase 1c

### Q1 — Root-Induced Nobb's movement: 1 or 2?

The printed card frame reads **3 / 6 / 1**. You said **3/6/2**. Normal Nobb is 2/5/1, so the
frame makes the transformation `+1/+1/+0` and your figure makes it `+1/+1/+1`.

Both are plausible — the transform is already a large upgrade (it grants a summon range from
nothing and drops the Teleport's self-damage), so an extra movement point is not obviously too
much. But the card image and the instruction disagree and I would rather not pick.

`nobb_root_induced.json` currently holds **2**, on your word, flagged in its `$todo`.

> **Recommendation:** trust the frame (movement 1) unless the frame is out of date. Ask
> specifically because Q16 makes the frame authoritative everywhere else.

### Q2 — What does "double a Symbiosis effect" mean? *(Thunderstorm Behemoth)*

The hardest question in the set, and the reason Thunderstorm Behemoth is in the 1b eight.

"Double all Symbiosis effects" takes **effects as operands**. That is well-defined when the
effect *does* something — resolve it twice, gain 2 Root instead of 1. It is undefined when the
effect *grants a static condition*, and Symbiosis is used both ways across the set. Doubling
"this card counts as a Symbiosis card" means nothing.

Options:

1. **Doubling only applies to effects that produce a quantity** — numbers get multiplied,
   static grants are untouched. Predictable, and it never has to answer "what is two of a
   condition".
2. **Resolve the whole effect twice.** Simple to state, but a static grant resolving twice is
   still just the grant, so it silently becomes option 1 for half the cards while looking like a
   general rule.
3. **Restrict the card to numeric Symbiosis effects** and let the text say so.

Also: **if two Behemoths are on the field, is it 4× or still 2×?**

> **Recommendation:** option 1, and doubling is **not** cumulative — a second Behemoth does
> nothing. Both choices keep the effect model from needing an arithmetic of conditions.

Answered: `side: own` (confirmed — the card only doubles *your* Symbiosis effects).

### Q3 — Can Coral Koi-Dragon fire the *opponent's* Lie in Wait?

"Trigger a Lie in Wait effect in range" does not say whose. The card currently allows either
side. Firing the opponent's is usually bad for you, which makes it an interesting option rather
than a mistake — but it may not be intended.

Second half, and the harder one: **if the triggered effect needs its own target, who chooses,
and measured from whose range?** Craxolobster's Lie in Wait is "a card in range gains -1/0/0" —
in range of Craxolobster, presumably, but chosen by the Koi-Dragon's controller or by
Craxolobster's?

> **Recommendation:** allow either side (it is a real decision, not a trap), and the **triggering
> player chooses**, from the range of **the card that owns the effect**.

### Q4 — Are dynamic values a general parameter type, or a one-off?

Inferno Phoenix attacks once per nearby Symbiosis card, so its count is read off the board at
resolution rather than printed. Nobb's old sheet effect counted Swaps this turn, so this is not a
single card's quirk even if only one 1b card needs it.

If dynamic values are general, **every integer parameter becomes int-or-query**, and the RL
feature encoding in Phase 6 has to cope with parameters that have no fixed value. If they are a
special case, the second card that needs one forces a refactor.

> **Recommendation:** general, but with a **closed vocabulary of query shapes** (`count_of` a
> target selector, `count_of_events` in the current turn). Open enough to reuse, narrow enough
> to encode as a fixed-width feature.

### Q5 — Effect activation costs: notation, and does the cost gate the effect?

Nobb's Teleport costs **1 Root to activate**, which is a different number from a card's buy cost
in the top-right corner. The 1b cards model this as `"cost": {"root": 1}` on the effect.

Confirmed already: a positive `(N Mana)` in effect text is always a **gain**. So costs need their
own notation. Two questions left:

- **Notation:** `-N Root` in the text, or a dedicated *Pay* keyword?
- **Gating:** if the cost is paid and the effect then cannot resolve (no legal target), is the
  Root refunded?

> **Recommendation:** a cost is part of the activation, so an effect with no legal target is
> **not activatable in the first place** and the question of refunds never arises. That is also
> what the action-mask in Phase 3 needs — legality checked before payment, never after.

### Q6 — Tribes and subtypes

Cards reference "your Beetles", "a non-forest creature", "green cards", "blue cards",
"mountain-creatures", "can only be eaten by blue cards". None of these are factions, keywords,
or types, so nothing in the schema holds them yet.

Needs a `subtypes` field on the card schema. Two sub-questions:

- Is **forest** a synonym for **Jungle**? Is **green** a synonym for Jungle too?
- Are colours a separate axis from factions, or the same axis under a second name?

> **Recommendation:** one `subtypes: []` field for creature tribes (Beetle, …), and treat colour
> words as faction aliases resolved at import — not stored twice.

### Q7 — Is effect text authored, or generated from the effect atoms?

Carried over from `CLAUDE.md`. If rules text is hand-written prose while the engine executes
structured atoms, the two can disagree, and players will trust the text.

Generating text from atoms via templates makes drift impossible, at the cost of stiffer wording
and real upfront work. `keywords.md` is already generated this way, so the pattern is proven at
small scale.

> **Recommendation:** author by hand for v1, but **add a test that every card's text mentions
> every keyword its atoms use**. Catches the drift that actually matters without committing to a
> template engine before the effect model has settled.

### Q8 — Inferno Phoenix: "Exhaust 3 nearby Symbiosis cards" — cost or effect?

If it is a **cost**, then having fewer than three nearby Symbiosis cards makes the whole
activation illegal. If it is an **effect**, it exhausts as many as it can and the second half
("exhaust all enemy creatures") happens regardless.

The difference is large: as a cost it is a real constraint on an already strong card; as an
effect it is nearly free.

> **Recommendation:** a **cost**, requiring exactly 3. An 8-cost board wipe should be hard to
> turn on. Also confirms whether "nearby Symbiosis cards" means *your own* — currently assumed.

### Q9 — Temporary +HP expiring while damage is marked

Adamant Pear gives `0/+3/0` until end of turn. The engine tracks **damage**, not current HP. So a
2 HP creature buffed to 5, dealt 4 damage, survives the turn at 1 — and at end of turn its
maximum drops back to 2 with 4 damage marked.

Does it die? Is the damage capped at the un-buffed maximum? Is the excess discarded?

This is the same machinery as Harvester transformation, and it must give the same answer in both
directions.

> **Recommendation:** it **dies** — a state-based check after the buff expires. Consistent,
> requires no special case, and makes temporary HP a genuine gamble rather than a free save.

### Q10 — Fruits: per-card limits and the Consumer requirement

Two small confirmations that shape the economy:

- **"Once per turn" is per card, not per player** — you may eat every Provisions in your hand,
  each giving 1 Root. The engine must scope the limiter to the card instance.
- **Does a Fruit always need a Consumer?** `rules.md` says a Fruit is set on a card, but
  Provisions never reads its Consumer. On turn 1 the only legal Consumer is your own Harvester.

> **Recommendation:** yes to both — per-card limit, and a Fruit always needs a Consumer even
> when it ignores it. Keeps one rule instead of a rule and an exception.

---

## B. Import — answer before Phase 1d

### Q11 — "Mana" or "Root"?

The spreadsheet says *Mana* on all 133 rows; `rules.md` and `CLAUDE.md` say *Root*. Confirm Root
is canonical so the importer renames rather than preserves.

> **Recommendation:** Root. Nothing else uses Mana.

### Q12 — The Longshot name

Working name for "cannot attack at range 1". Alternatives: **Standoff**, **Siege**. It is in the
schema as `TODO_LONGSHOT` — deliberately unmistakable so the rename is forced rather than
forgotten. Decide before 1d writes 80 files against it.

### Q13 — Attack pattern glyphs `x` and `^x2`

Neither is in `CLAUDE.md`'s translation table. `x` is used by Dalora, Crimson Nightstalker and
Coralwhipper and appears to mean the four diagonals. `^x2` is used by Tharo and is unclear —
possibly "attack twice forward" rather than a range at all.

Must be confirmed, not guessed: a Harvester's summon range depends on `x`.

### Q14 — Duplicate cards whose data disagrees

Thunderhoove's two copies have different attack patterns (`\ ^(2) /, / \` vs `\(2) ^ /(2), / \`).
Feastweaver's three copies likewise (`<\ />` vs `<^>` twice). One of each is a typo. The importer
must **not** silently pick one — which is right?

### Q15 — Two faction naming systems, and a fifth name

- Overview sheet: **Tenagu** (Green), **Owiya** (Blue), **Balson Peaks** (Brown), **Lowica**
  (White).
- First Set sheet: **Jungle**, **Water**, **Mountain**, **Steppe**.
- Overview cell J15: a cycle `Jungle > Water > Mountain > Valley > Jungle`, using **Valley**, not
  Steppe.

Are Tenagu/Owiya/… place names for the same four factions, or a separate concept? Is Valley an
old name for Steppe? **And is that cycle a real mechanic?** A faction advantage wheel appears in
no rule and would change combat maths everywhere.

### Q16 — Is the printed card frame authoritative over the spreadsheet?

Phase 1b found the sheet stale for Nobb in **stats, attack pattern and effect simultaneously** —
sheet says 3/5/2, `\^/`, "gain 1 Root per Swap this turn"; the card says 2/5/1, `\ /`, "Teleport,
deal 1 damage to Nobb". Nothing matched.

If the frames are generally newer, the 1d importer cannot trust the sheet for any card that has
one, and needs a list of which cards are printed.

> **Recommendation:** frame wins wherever one exists. Also worth knowing **how many** cards have
> printed frames — if it is most of them, the importer's job changes shape entirely.

### Q17 — `ENTER` is defined but used by no card

Defined in `rules.md`, used by zero First Set rows. Either the sheet's effect columns are
incomplete, or the keyword was written speculatively. Root-Induced Nobb uses it, so it stays
either way — but if the sheet is incomplete, other effects are missing too.

---

## C. Engine rules — answer before Phase 3

### Q18 — Token lifecycle

Shieldog (summoned by Bronn) is `type: token`. When it leaves the field, does it decay into the
Decay Zone, or cease to exist? It has no owner's deck to return to.

> **Recommendation:** ceases to exist, and never enters any zone. Otherwise tokens pollute the
> decay pile and any effect that counts it.

### Q19 — Jump, Fly and Teleport against occupied tiles

How each interacts with occupied tiles, and which count as *Moved by Effect* (which is what Lie
in Wait keys off). Fly is already recorded as **not** Moved by Effect; Jump and Swap are. Teleport
is unstated.

### Q20 — Fruit timing edge cases

Chaining several Fruits onto one Consumer; Fruits placed on the opponent's cards; whether a Fruit
can be eaten in response to the Consumer dying.

### Q21 — Chain priority windows

The hardest engine piece, carried from `CLAUDE.md`. Every window where a player could respond is
a decision point with "pass" as an action. Needs designing before effects are written, not after.

---

## D. Balance — Phase 4, mostly wants data not a decision

### Q22 — Deck-out

Refill-on-demand Observations burn far fewer cards than the old conveyor, so the shared 80-card
Aedyn should last. Confirm empirically. If it still bites: reshuffle the decay pile once then hard
stop, or never reshuffle and treat it as a clock?

### Q23 — Cross-buy surcharge scaling

The +1 Root cross-buy tax is flat on a variable income — a third of a turn early, rounding late.
Scale it, or is "early-game threat, late-game freebie" the intended shape? Either is defensible;
it should be deliberate.

### Q24 — Starter bag composition, now that 7/3 is not a rule

Starter creatures were rebalanced from 1 Root to 2 on exhaust, so a creature is an investment
with a payback period rather than a strictly worse Provisions. Verify the payback is short
enough: run **7/3 against 9/1 and 5/5**, over full games rather than opening hands — summon
capacity grows during a game, so creature-heavy bags improve as the board fills.

### Q25 — There is no bag construction space yet

The starter pool is five cards: Provisions plus one creature per faction. Removing the
composition rule is a rule removal today and a feature later. Per `CLAUDE.md`, expanding the
starter pool comes **after** the Aedyn is tuned — one variable at a time.

---

## E. Housekeeping

### Q26 — The 300-line file limit versus data files

`CLAUDE.md` sets a 300-line max per file. `keywords.json` is already ~800 lines and the 1d card
JSON will be far larger however it is split.

> **Recommendation:** amend the rule to apply to **code**, not data. Splitting a registry to hit
> a line count makes it harder to read, not easier.
