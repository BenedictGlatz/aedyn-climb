# Open questions

Every unresolved design and rules decision, numbered so it can be answered by reference
("Q3: yes, own only"). Answered questions move to
[`closed-questions.md`](closed-questions.md) with their answer, and the decision graduates to
`CLAUDE.md` → *Resolved decisions* if the engine needs to know about it.

Each question states what it blocks, why it is genuinely open, and a recommendation. **Where
there is a recommendation, "yes" is a complete answer** — the reasoning is written out so it can
be rejected on its merits, not so that every question needs adjudicating.

A number is a **permanent identifier**. Closing a question leaves a hole rather than renumbering
the rest, and a new question takes the next free number wherever it lands thematically — so
numbers ascend within a group but not across the file.

| Group | Questions | Blocks |
|---|---|---|
| A. Effect model | *(none — all answered in 1b)* | Nothing. 1c models the answers. |
| B. Import | *(none — all answered)* | Nothing. Every 1d stub is modelled. |
| C. Engine rules | *(none — all answered)* | Nothing. Q56 – Q58 closed as the engine met them. |
| D. Balance | Q26 – Q27, Q33 | **Phase 7**, moved there from Phase 4: each needs an agent that chooses, which is Phase 6's output. |
| E. Housekeeping | *(none — Q54 answered in Phase 4)* | Nothing. |
| F. RL output | *(none — Q61 and Q62 answered in Phase 5 step 16)* | Nothing. The contracts are in `shared/protocol/action_index.json` and `results.db`. |
| G. Engine rules, from Phase 6 | Q63 – Q64 | **A balance pass.** Both were found by measuring, both are load-bearing today, and neither can be answered by more data. |

---

## A. Effect model — all answered

Every effect-model question raised by the hand-written cards was answered during Phase 1b. They
live in [`closed-questions.md`](closed-questions.md); 1c's job is now modelling, not deciding.

---

## B. Import — all answered

The 1d importer read 71 cards out of the sheet and refused to guess at 21 of them. Every one is
now modelled, and **no card in the set carries a `$todo` stub any more**. The reasoning for each
is in [`closed-questions.md`](closed-questions.md), under Q39–Q52 and Q55.

Answering them by *shape* rather than by card was the thing that paid: several questions turned
out to be three unrelated mechanisms wearing one heading (Q41, Q43), and two turned out to need
the same missing primitive as each other (Q47), which one change then served.

---

## C. Engine rules — all answered

**Empty, and it held.** Every rule the engine needs was answered before `legal_actions`
was written rather than discovered while writing it — Q19 to Q23 and Q35 to Q38. Phase 3 raised
three questions in five thousand lines and all three are [closed](closed-questions.md). **Q56**
was a protocol one — three answers the state schema had nowhere to write down. **Q57** was the
real thing, a keyword whose printed sentence did not say how far it reached: Jump. **Q58** came
out of it — whether a token is a creature.

## D. Balance — Phase 7, because each one needs a player

**How each of these is READ is now settled** — Q62, in
[`closed-questions.md`](closed-questions.md). Every card is measured; what differs is the
acceptance rule. Harvesters and the Starter Bag must **converge** toward 50%, because both are
chosen before the game and therefore carry skill. The Aedyn is read against a **band**, because it
is shared and random: spread is variance doing its job, and only a breach is a problem. What is
still open below is the measuring, which needs the agent.

**One thing Q62 settled that changes what Q26 and Q27 are for.** Per-CARD starter balance is not a
measurable question today: a starter is never in the Observation, and with the pool at eight cards
both players hold the same starters in every game, so win-rate-given-held is undefined for a
starter by construction. Q26's **ratio** is the whole of what can be measured until Q27 widens the
pool.

**Moved out of Phase 4 after the first runs.** A bot can only answer questions about the kind of
player it is. The random bot has no preferences, and the greedy bot buys the dearest card it can
reach *by definition* -- so handing it a discount and watching it buy the discounted card measures
the heuristic and not the rule. All three of these are questions about what a player **chooses**,
so they wait for Phase 6's agent and are answered in Phase 7 against the Phase 4 baseline.

- [ ] **Q26 — Starter bag composition, now that 7/3 is not a rule**

      Starter creatures were rebalanced from 1 Root to 2 on exhaust, so a creature is an
      investment with a payback period rather than a strictly worse Provisions. Verify the
      payback is short enough: run **7/3 against 9/1 and 5/5**, over full games rather than
      opening hands — summon capacity grows during a game, so creature-heavy bags improve as the
      board fills.

      **Owner's answer (Phase 5 step 16): train on a FIXED 7/3 bag, and pay for the sweep
      separately.** The baseline agent holds 7/3 across all 144 Harvester pairs — one variable at
      a time, applied to the agent itself, and the same constant Phase 4 held so the numbers stay
      comparable. Varying the bag during training averages the policy over compositions, and the
      ratio comparison then measures the agent's adaptability rather than the bag.

      But the naive fix is biased the other way, and the plan pays for it rather than ignoring it:
      an agent trained only on 7/3 and then *evaluated* on 9/1 and 5/5 is out of distribution, so
      it plays the unfamiliar bags badly for reasons that have nothing to do with the bags, and
      7/3 wins by construction. So the sweep is **one fine-tune per ratio from the shared baseline
      checkpoint, at equal step budget**, each evaluated against its own ratio's opponent pool.
      Equal budget is what makes it a comparison; the shared starting point is what stops it being
      three unrelated runs. `train.py --start-from` and the manifest's `parent` exist for this.

      The same trap does **not** apply to the Harvester matrix: one agent sees all twelve
      Harvesters on both seats during training, so none is out of distribution and no per-Harvester
      fine-tune is needed. Worth stating because the two look like the same problem and only one
      is.

      **Owner's answer (Phase 4 entry): 7/3 is the constant the dumb bots hold, and the bag
      stops being a derivation.** Two separate things, and only the first is a balance ruling:

      - The random and greedy bots run **7/3**, so every Phase 4 number is measured against one
        bag. 9/1 and 5/5 are sweeps run deliberately, never the default.
      - **The bag becomes an input to `new_game`, not something read off each card's `copies`.**
        A smarter bot chooses its bag, and so does a human player — that is the point of the
        Starter Bag in the design frame, and hardcoding the composition into the card data means
        the choice can only be expressed by editing the card set. The default stays 7/3, so
        nothing changes for a caller that does not ask.

      This does **not** open Q27. The starter *pool* is still five cards, so a customised bag is
      today a choice of ratio and nothing else; widening the pool still waits on the Aedyn being
      tuned.

- [ ] **Q27 — There is no bag construction space yet**

      The starter pool is five cards: Provisions plus one creature per faction. Removing the
      composition rule is a rule removal today and a feature later. Per `CLAUDE.md`, expanding
      the starter pool comes **after** the Aedyn is tuned — one variable at a time.

- [ ] **Q33 — Should a Harvester's faction discount its own cards?** *(variant 1 adopted in
      Phase 5; variants 2 and 3 still open — see [`closed-questions.md`](closed-questions.md))*

      **Variant 1 is in the engine**, behind `market.CROSS_BUY_EXEMPTS_OWN_FACTION`: the
      cross-buy surcharge does not apply to a card of your own faction. What remains open is
      whether to widen it to your own row (variant 2) or drop the surcharge outright (variant 3),
      and that is a Phase 7 measurement against variant 1 as the new baseline rather than
      variant 0. The table below is kept because it is the order the variants are to be measured
      in, and because variant 0 has to stay runnable for the comparison.


      Raised in Q17, where the owner asked for a Harvester's faction to *matter* rather than
      being a colour on a frame. Today it decides almost nothing: it gates nothing, it is read by
      no rule, and two players with different Harvesters buy from the Aedyn on identical terms.
      The proposal is that a Valley Harvester pays **1 less** for Valley cards in the Observation.

      It works, and the reason it works is the cross-buy. At **-1 on your own faction** and
      **+1 to reach across**, a card of your own colour in the *opponent's* row costs its printed
      price — net zero — while a foreign card in their row costs +1. So your colour is exactly
      what you reach across the table for, and the opponent watching their own row knows which of
      their cards are not safe. That is a real, readable tension produced by two numbers that
      already exist.

      What has to be decided with it:

      - **A floor.** `-1` on a 1-cost is a free card and on a 2-cost is half off, so the discount
        is regressive — it rewards buying many cheap home-faction cards rather than reaching for
        a big one. Recommend **minimum 1 Root**, never free.
      - **Whether it is capped per turn.** Uncapped is simpler and probably equivalent in
        practice, since Root is scarce enough that most turns buy one card. Recommend uncapped
        until Phase 4 says otherwise.
      - **It puts a second variable into the balance order.** `CLAUDE.md` says tune the Aedyn
        with the Starter Bag fixed, one variable at a time. A home-faction discount makes each
        faction's slice of the Aedyn a Harvester-choice factor, so a faction with a strong cheap
        curve makes its Harvester the best Harvester. Measure Harvester win rate **before** and
        **after** switching it on, or the effect cannot be attributed.

      > **Recommendation:** yes, flat -1 with a floor of 1, uncapped, stacking with the cross-buy
      > as described. Implement it behind a flag so Phase 4 can run both, because this is
      > precisely the kind of rule that is obviously good on paper and measurably warping in
      > 10,000 games.

      **Owner's answer (Phase 4 entry): test the narrow version first, and widen only if the
      data asks for it.** Four rule variants behind one flag, measured in this order:

      | Variant | Own row | Opponent's row, your faction | Opponent's row, other faction |
      |---|---|---|---|
      | **0** baseline, today | printed | +1 | +1 |
      | **1** *adopted, Phase 5* | printed | **printed** | +1 |
      | **2** widen to your own row | **-1**, floor 1 | printed | +1 |
      | **3** drop the surcharge | printed | printed | printed |

      Variant 1 is the recommendation's cross-buy half on its own, and it is better stated as
      *the cross-buy surcharge does not apply to a card of your own faction* than as a discount
      that cancels a surcharge — one number instead of two, and it is what a table would say. It
      also makes the floor question moot, since nothing drops below its printed price. The floor
      of 1 only bites in variant 2.

      Order matters because variant 1 changes nothing about the *cheapest* line of play — your
      own row is untouched — so it isolates the intended effect: your colour is what you reach
      across the table for. Only if that turns out to be too weak to change buying behaviour
      does variant 2 (regressive, and a second balance variable per `CLAUDE.md`) get its run, and
      variant 3 is the control that says whether the +1 is carrying its weight at all.

      Non-economic alternatives, if the discount does warp: give each Harvester a faction-keyed
      ability instead (a Water Harvester's cards Swim, a Mountain Harvester's summon range is
      wider), which makes the colour matter without touching the Root economy at all.

---

## E. Housekeeping

**Q28** and **Q53** are answered and live in [`closed-questions.md`](closed-questions.md): Q28
exempted data files from the 300-line limit, and Q53 cut `CLAUDE.md` to architecture only and
split the rules into [`rules_overview.md`](../shared/docs/rules_overview.md) and
[`rules_in_depth.md`](../shared/docs/rules_in_depth.md).

**Q54 is answered** and lives in [`closed-questions.md`](closed-questions.md): the card renderer
is a **Godot scene built from the card JSON**, because the client must draw a card anyway and the
real choice was one implementation or two. It carries two obligations into Phase 5 — the frame-row
derivation must not be written a second time in GDScript without a test pinning it to the Python
one, and the locale files need a generator into Godot's own translation format.

**Group E is now empty.**

---

## G. Engine rules, raised in Phase 6

- [ ] **Q63 — A dead Harvester is drained like a creature, and Conqueror can then decay it.**

      Found by the owner, reading the end state of a Tharo mirror: `p0_harvester` sat in the
      **Drained Zone** and `p1_harvester` in the **Decay Zone**. Neither is a place a Harvester
      should ever be.

      **What the engine does.** `checks._deaths` sweeps everything on the field at 0 remaining HP
      and calls `zones.drain` on it, with no exception for a Harvester -- and `zones.drain`
      describes itself as "soft removal: the card is back on the owner's next reshuffle". The
      asymmetry between the two zones is Conqueror: `checks.py` states that "Conqueror is written
      as an `ON_DRAIN` trigger that upgrades the drain to a decay", so a keyword written for
      killing creatures fired on a Harvester's death and moved it on to Decay.

      **What the rules say.** Nothing. `rules_overview.md` gives the win condition as "The
      opponent's Harvester reaches 0 HP" and says nothing about the card going anywhere, because
      at a physical table it does not -- the game simply ends and the Harvester stays where it is.

      **How much it bites today: less than it looks, but it is load-bearing in three places.**
      `state.player_to_act` returns `None` the moment a winner is recorded, so the game always
      ends and a drained Harvester is never actually reshuffled into a deck. What is real:

      - **The client can show it.** A Drained Zone is public and the pile browser opens it, so a
        finished game displays a Harvester sitting in a pile.
      - **The win condition is coupled to the zone move.** `checks._is_down` uses "no longer on
        the field" as its evidence that a Harvester died, precisely because the death sweep has
        already moved it. Fixing the drain therefore means fixing `_is_down` in the same commit.
      - **Conqueror interacts with a game-ending event.** Nobody designed that, and in a mutual
        kill it decides which pile a Harvester ends in.
      - **`state.json` permits it**, so no test would catch a regression.

      **It is also how the mutual-kill tiebreak became reachable.** Both Harvesters die in one
      sweep, both are drained, `_is_down` is true for both, and `_winner`'s two-down branch --
      which carries the comment "nothing in the set can actually produce this today" -- decides
      the game. It fires in **4.2% of all greedy games and 67 of 69 Tharo mirrors**. That half is
      Q64.

      > **Recommendation:** a Harvester at 0 HP **stays on the field** and the game ends. There is
      > a precedent for a card leaving without entering a zone -- Q20 ruled that a token "ceases
      > to exist entirely, not drained, not decayed" -- but staying put is closer to what a table
      > does, keeps the final board readable in the client, and makes `_is_down` a plain HP check
      > rather than an inference from a zone. Whichever is chosen, `state.json` should then forbid
      > a `harvester` in `drained` or `decay`, the same way Q20's field-only rule for tokens is
      > pinned by a test that reads `shared/cards/`.

- [ ] **Q64 — Both Harvesters dying at once is common, and the tiebreak was written for a case
      believed impossible.**

      `checks._winner` awards a mutual kill to the player who was **not** active, on the reasoning
      that "the player whose turn it is loses, since they chose the action that did it". The
      comment beside it says "nothing in the set can actually produce this today". That is false,
      and by a wide margin.

      Measured over greedy self-play on the current card set:

      | | mutual Harvester kills |
      |---|---|
      | all games | 60 / 1,440 (**4.2%**) |
      | mirrors | 28 / 120 (23%) |
      | the Tharo mirror alone | **67 / 69 (97%)** |

      The mechanism is retaliation. The greedy bot walks its Harvester at the enemy and strikes;
      the exchange kills both; the tiebreak hands the win to the defender. In a mirror the two
      sides are identical, so **the entire matchup is decided by who attacks first** -- which is
      why the Tharo and Marco mirrors sit at 4.3% for seat 0 while the slow mirrors sit near 50%.

      This also corrects a Phase 4 conclusion. "First-player advantage is not visible: 50.1%
      random, 52.0% greedy" is an **average of very large effects in both directions** -- the
      mirror diagonal runs from 4.3% to 71.0%. The aggregate was not wrong, but it was read as
      "there is no first-player effect" when what it actually says is "the effects cancel".

      **The reason this is a rules question and not a bug.** The tiebreak may well be the right
      rule -- punishing the aggressor for a trade they initiated is defensible, and it is what
      most games do. What is not defensible is that it was adopted as a formality for a case
      nobody expected, and is now deciding matchups. It deserves to be chosen on its merits.

      > **Recommendation:** keep the rule and write down that it is real, but re-measure once
      > `attack` and retaliation are looked at. A mirror decided 95/5 by who moves first is a
      > statement about the combat maths rather than about the tiebreak: if striking an equal
      > defender is always losing, then the first player is in zugzwang in every symmetric
      > position, which is a deeper problem than the tiebreak that reports it. Note that both
      > numbers come from the greedy bot, which walks its Harvester into combat; a player who
      > would not do that may never reach the situation at all.

---
