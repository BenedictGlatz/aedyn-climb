# Closed questions

The archive. Every design or rules question that has been answered, with the answer and the
reason — so a decision can be revisited on its merits rather than re-argued from scratch.

Still-open questions live in [`open-questions.md`](open-questions.md). Decisions the engine has
to know about also graduate to `CLAUDE.md` → *Resolved decisions*; this file is the record of
*why*, which `CLAUDE.md` deliberately does not carry.

Entries are grouped by the phase that closed them, newest phase last.

---

## Closed in Phase 1a — keyword inventory

- [x] **Drain / Decay / Discard — three words, two concepts.**

      **Discard is deleted.** Drain puts a card into its owner's Drained Zone — soft, returns on
      the next reshuffle — and means the same thing whether the card came from hand or from the
      field. Decay puts it in the Decay Zone, out of the game for good. *Discard* was an exact
      synonym for draining from hand and bought nothing. Ricon and Royal Sovereign must be
      rewritten to say Drain when 1d imports them.

- [x] **`Exploration` was a cut mechanic.**

      **Deleted.** Removed from the keyword registry and from the chain-starters list in
      `rules.md`. The Ideas sheet still mentions "evolutions in an exploration" under Hide; that
      is dead text too.

- [x] **Movement geometry — never stated anywhere.**

      Default movement is **orthogonal only, like a rook**; 1 movement point per tile; a card
      cannot move through an occupied tile. **Move Diagonally** adds diagonal steps at **1**
      point each — not 2 — and they may be taken **even when both adjacent orthogonal tiles are
      occupied**.

      That last clause is the one an implementation will get wrong: the diagonal is a step in its
      own right, not a shortcut through those two tiles, so it cannot be built as orthogonal
      pathfinding with a discount. Written into `rules.md` under the Movement Step.

- [x] **"Nearby" and diagonals.**

      **Nearby is all 8 adjacent tiles; movement is 4-directional.** The game has two different
      adjacency rules on purpose: *targeting* adjacency is 8, *movement* adjacency is 4.

      Recorded loudly because that split is exactly what gets implemented inconsistently — the
      engine must **not** share one `neighbours()` helper between them. Affects Symbiosis, the
      most-used keyword in the set.

---

## Closed in Phase 1b — hand-written cards

- [x] **The spreadsheet's `Type` column conflates two orthogonal fields.**

      The five values (Harvester, Starter, Creature, Fruit, Token) mix **where a card comes
      from** with **what a card is**. Provisions is `Type = Starter` yet its frame carries the
      Fruit symbol; Chomper is also `Type = Starter` and is a creature.

      **Split into `source` × `type`.** `source` is `starter | aedyn`; `type` is
      `harvester | creature | fruit | token`. This also dissolves the old "Token is a mysterious
      fifth type" question — a Token is simply a type with no source. Only its lifecycle is still
      open (Q20).

- [x] **Is a starter's cost `null` or `0`?**

      **`null`.** The sheet writes `0`, but it writes `0` for Harvesters too, and those cannot be
      bought at any price — so the `0` means *not applicable*. `null` also keeps starters out of
      any effect reading "cards costing 2 or less".

      The owner's reason is the better one: `0` would mean a printed `0` in the card's top-right
      corner, and there isn't one.

- [x] **How many summons per Summon Step?**

      **As many as you have free summon tiles.** A creature may be placed on any unoccupied tile
      marked by a summon arrow on any of your cards — and summon arrows are **not exclusive to
      Harvesters**, a creature can carry one too.

      So summon rate is a board property both players build up, not a flat one per turn.
      Consequence for Phase 4: creature-heavy bags get *better* as the board grows, so the
      bag-composition check must run over full games, not opening hands.

- [x] **`(N Mana)` on cards: gain or cost?**

      **A positive `(N Mana)` is always a gain.** Every Fruit is therefore free to eat and
      Root-positive; the buy cost is the only price. Costs exist separately and turned out to be
      needed immediately, not eventually — Nobb's Teleport costs 1 Root to activate. Their
      notation is Q5.

- [x] **Does Thunderstorm Behemoth double the opponent's Symbiosis effects too?**

      **No — own only.** The card text reads "all Symbiosis effects", which taken literally would
      include the opponent's, but doubling the opponent's Symbiosis on an 8-cost card is not the
      intended shape. What *doubling* means at all is still open (Q2).

- [x] **Is Root-Induced Nobb's stat line an inference?**

      **Not any more — it is printed.** The earlier 4/6/2 was derived from the spreadsheet's
      3/5/2 base plus an assumed `+1/+1/+0` delta, and both halves of that were wrong: the frame
      reads 2/5/1 → 3/6/x. Only the movement value is still disputed (Q1).

      This is what forced Q16: the sheet was stale for this card in stats, attack pattern **and**
      effect simultaneously.

- [x] **Stat mismatches between the spreadsheet and `CLAUDE.md`.** *(closed, then overturned)*

      Originally closed in favour of the spreadsheet — `CLAUDE.md` was corrected to Nobb 3/5/2
      and Chomper 2/2/0. Phase 1b **overturned the Nobb half**: the printed frame says 2/5/1,
      which is what `CLAUDE.md` had said all along.

      Kept here rather than deleted, because the reversal is the point. The general question of
      which source wins is now Q16.

---

## Rebalances

Card changes made for balance reasons rather than to fix an error. Each also has a
`balance(...)` commit; this is the summary.

- [x] **Starter creatures produce 2 Root on exhaust, not 1.**

      At 1 Root a starter creature was strictly dominated by Provisions: identical output, but
      the creature first has to occupy a summon tile, reach the field, and then forfeit its
      attack and movement to pay out, while Provisions pays from hand for free.

      That made the removed 7-Provisions/3-creature rule a **floor rather than a ceiling** —
      nothing explained why a bag would hold any creatures at all, and the optimum drifted toward
      9 or 10 Provisions. At 2 Root a creature becomes an investment with a payback period.

      No measured effect yet; Phase 7 telemetry does not exist. Verification is Q26.
