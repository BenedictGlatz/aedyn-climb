# The design ladder

How to make the cards deeper, in what order, and how to tell whether it worked.

`effect-model.md` owns how a card is **encoded**. This document owns what a card is **worth
playing for** — the axes along which the set can get more interesting, which of them are free
today, and the measurements that say whether a change moved anything.

Everything here is measured by `engine/tools/card_complexity.py`, straight from `shared/cards/`.
Re-run it after a card pass. The numbers quoted below are the state of the set at the time of
writing, and they are quoted so a later reader can see which way things moved.

---

## The five rungs

Each card sits at the highest rung it reaches. **A higher rung is not a better card.** A set that
is all rung 4 is unreadable and unplayable at a physical table; the ladder measures the *shape of
the distribution*, not the quality of a card.

| Rung | What it is | What changes for the player |
|---|---|---|
| **0 vanilla** | Stats and nothing else | Priced entirely by the combat maths. The decision is *whether to buy it*, and it is made once. |
| **1 activated** | An effect you choose to use, on your own turn | Adds a decision, but a private one. Nothing about the opponent changes what it is worth. |
| **2 triggered** | Fires on a board event **you** caused | Adds *timing*. The card rewards sequencing — strike before you move, summon before you activate. |
| **3 reactive** | Can matter during the **opponent's** turn | Adds a second player to the decision. They must now play around something. This is the rung that turns two solitaires into a game. |
| **4 engine** | Its value depends on **which other cards** are in play | Adds construction and board-building. Two cards are worth more together than apart. |

Rungs 3 and 4 are independent axes wearing one scale, and conflating them is the mistake this
document exists to prevent. **Rung 4 is synergy; rung 3 is interaction.** A card can have deep
synergy and still be resolved entirely unopposed.

---

## Where the set is today

70 playable cards, tokens excluded.

```
  0    1    1.4%  vanilla
  1   22   31.4%  activated
  2   11   15.7%  triggered
  3    7   10.0%  reactive
  4   29   41.4%  engine
```

**The diagnosis is sharper than "the cards are simple", and it is the opposite of what the shape
of the set first suggests.** 41% of cards are on the engine rung — the set is *not* short of
synergy. Beetle Matriarch cares about Beetles, Thunderstorm Behemoth modifies other effects,
Inferno Phoenix reads the board. What the set is short of is **interaction**:

> **7 of 70 cards — 10% — can do anything at all on the opponent's turn.**
> Three Quick Fruits (Bulwark Shieldfruit, Fire Berries, Vortex Bloom) and four Lie in Wait
> creatures (Blinding Lumoth, Craxolobster, Dreadcoil Leviathan, Timid Megalodon).

Everything else resolves unopposed, decided by its controller on their own turn. The trigger
histogram says the same thing from the other side: **52 `ACTIVATED` and 24 `ON_EXHAUST` against
12 printed triggers in the whole set that fire on a board event**, of which only 4 fire on
something the opponent did.

That is the real content of "normal monsters with some basic traps and spells". The traps exist —
there are exactly seven of them.

---

## What Yu-Gi-Oh actually did, and which half to copy

Yu-Gi-Oh got deeper along **both** axes and they arrived at different times and cost different
things.

**The interaction half (rung 3) is the one to copy.** Trap cards, and later hand traps, meant
every turn was played into a possible answer. The change was not that cards got stronger — it was
that the *opponent's* held card became part of your decision, so a turn became a read rather than
a sequence. This game already has the machinery: the chain was designed in Phase 2 (Q22, Q23),
`pending.priority`, RESPOND windows and the client's decision bar all exist and are tested. **The
rails are built and three Fruits are riding them.**

**The engine half (rung 4) is the one to be careful with.** Yu-Gi-Oh's search-and-combo era is
also where it stopped being a game of turns for many players — a long enough combo is a solitaire
that ends with the opponent already dead. The failure mode is specific and worth naming: *when a
combo's length stops being bounded by a resource, the game becomes a check on whether you drew
the combo.* Aedyn Climb has a natural bound Yu-Gi-Oh lacks — Root resets to 0 every turn — and
that bound should be defended rather than designed around.

**The axis Yu-Gi-Oh does not have is positioning**, and it is this game's own. Thirty tiles,
card-local attack patterns, Taunt, Fly, Jump, range. A card that changes *where* things are is
doing something no Yu-Gi-Oh card can, and the roadmap already names positioning as what Phase 7
wants the skill to be. `PUSH`, `MOVE`, `DIVE` and `TELEPORT` all have handlers and between them
are printed on a handful of cards.

---

## What is free to write today

The most valuable section, because it is the difference between a data edit and an engine change.

**A card written from the list below costs a JSON edit and a test.** A card needing a new atom
costs an engine change, a schema change, a keyword-registry entry, a test, and a re-run of
everything measured before it.

**Triggers with a handler and no card at all:**

- `ON_DAMAGED` — *when this is damaged*. Reactive by construction: it fires on the opponent's
  Strike. The single cheapest way to add a rung-3 card to the set.
- `ON_DRAIN` — *when this is drained*. Conqueror's trigger, used by the keyword and by no card in
  its own right. A death-rattle.

**Triggers printed on one or two cards:** `ENTER`, `ON_SUMMON`, `ON_DAMAGE_DEALT`.

**Atoms with a handler and one or two users:** `ABSORB`, `DIVE`, `EXTEND_RANGE`, `GRANT_EFFECT`,
`MOVE`, `OBSERVE`, `PREVENT_SUMMON`, `PUSH`, `SUMMON`, `TRIGGER_EFFECT`, `UNTAP`. Several of these
were added for exactly one card during the 1d import and never used again — `PUSH` and `DIVE` in
particular are positional atoms sitting unused on the axis this game most wants to develop.

**`quick: true`** is a field on any effect, not a keyword and not a card type. Three Fruits carry
it. Nothing stops a creature's activated effect being Quick, and the chain already resolves it —
that is a one-word edit that moves a card from rung 1 to rung 3.

**Costs an engine change** — the seven `reserved` keywords have a slot in the registry and no
handler: Ambush, Charm, Double Strike, Hurt, Immovable, Leap, Sweeping Blow. Worth knowing they
are *not* free, since the registry listing them makes them look like they are.

---

## How to tell whether it worked

An enhancement has to be checkable, or the next pass is argued from taste. Five measurements, in
descending order of how much they say:

1. **Reactive share** — cards at rung 3, as a fraction of the set. `card_complexity.py`. The one
   number this document exists to move.
2. **Mean chain length per game**, and the share of turns containing a RESPOND window. A set with
   more Quick effects that produces no more chains has added cards nobody plays.
3. **Decision entropy** — how spread the trained policy's action distribution is at each step. A
   position where one action carries all the probability is a position with no decision in it,
   however many effects were printed on the cards. This is a Phase 6 measurement and needs the
   agent; it is the one that distinguishes *more options* from *more decisions*.
4. **Effects per card**, as a guard rather than a goal. 38 of 70 cards carry one effect and 6
   carry three. The frame prints three rows, so three is the physical ceiling.
5. **Game length**, as a second guard. If depth arrives as longer games rather than denser ones,
   the addition was cost rather than content.

---

## The order, and the two constraints

**Balance first, depth second.** `CLAUDE.md`'s balance order is one variable at a time, and a
card pass changes the game underneath every number measured before it. This is not a preference:
`manifest.card_set_hash` will refuse to compare an agent trained before a card change with one
trained after, which is the guard working as intended. Expect to retrain after a real pass.

**Two constraints bound the whole exercise, and both are already written down:**

- **Physical playability** (`CLAUDE.md`, `rules_in_depth.md`). A rule that is defensible on paper
  but needs bookkeeping no table would actually do is the wrong rule. Rung 3 is the rung this
  bites hardest — every reactive trigger is something both players must remember to check.
- **Frame legibility** (`effect-model.md`). The card frame prints three effect rows. A card whose
  text does not fit is not a card, whatever the schema will accept.

**A note on the Starter Bag specifically.** Depth added to a *starter* is judged differently from
depth added to an Aedyn card: the variance model says a starter card is broken when it is an
**auto-include**, not when it is powerful, because both players reliably see their whole bag every
two turns. A reactive starter is therefore a much bigger change than a reactive Aedyn card — it is
in every game, on both sides, from turn one.

---

## Related

- [`effect-model.md`](effect-model.md) — how to actually encode any of this
- [`rules_in_depth.md`](rules_in_depth.md) — the chain, and the physical-playability constraint
- [`keywords.md`](keywords.md) — the glossary, generated from the registry
- `engine/tools/card_complexity.py` — the measurements above
- `engine/tools/balance_report.py` — whether a change moved a win rate
