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
| C. Engine rules | Q19 – Q23, Q35 – Q38 | Phase 3. |
| D. Balance | Q26 – Q27, Q33 | Phase 4, and most want data rather than a decision. |
| E. Housekeeping | Q54 | Nothing yet. Q54 is tooling, and wants a schema change before Phase 5. |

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

## C. Engine rules — answer before Phase 3

- [ ] **Q19 — Where does a Fruit go once eaten?**

      `rules_overview.md` says Fruits are active until end of turn, but never says where a spent Fruit
      ends up. Drained Zone (returns on reshuffle) or Decay Zone (gone for good)? The difference
      is whether an expensive Fruit is a reusable engine piece or a one-shot.

      Note that several Fruits have a separate `(Decay): …` clause — Venomplum, Enigma Berries,
      Aquagem — which implies decaying is an *optional extra*, and therefore that the default is
      draining.

      > **Recommendation:** Drained Zone by default; the `(Decay)` clause is an opt-in for a
      > bigger payoff. Otherwise those clauses are meaningless.

- [ ] **Q20 — Token lifecycle**

      Shieldog (summoned by Bronn) is `type: token`. When it leaves the field, does it decay into
      the Decay Zone, or cease to exist? It has no owner's deck to return to.

      > **Recommendation:** ceases to exist and never enters any zone. Otherwise tokens pollute
      > the decay pile and any effect that counts it.

      **Q51 made this recurring rather than occasional.** Bronn's Shieldog is not a one-off: it
      is summoned every single opponent turn, for the whole game, and expires at the end of each
      one. If a token reaches the Decay Zone, a long game leaves twenty Shieldogs in it, and
      every "let a drained card decay" and every count over the decay pile has to step around
      them. Bronn Root-Induced also buffs Shieldogs, so the pile would fill with cards that were
      never bought and never drawn.

- [ ] **Q21 — Jump, Fly and Teleport against occupied tiles**

      How each interacts with occupied tiles, and which count as *Moved by Effect* (which is what
      Lie in Wait keys off). Fly is recorded as **not** Moved by Effect; Jump and Swap are.
      Teleport is unstated.

- [ ] **Q22 — Fruit timing edge cases**

      Chaining several Fruits onto one Consumer; Fruits placed on the opponent's cards; whether a
      Fruit can be eaten in response to the Consumer dying.

- [ ] **Q23 — Chain priority windows**

      The hardest engine piece, and this file is now its only home — it used to be listed in
      `CLAUDE.md` too, which is the wrong place for a question.

      Every window where a player could respond is a decision point with "pass" as an action, so
      the design decides both the rules (who may respond to what, and when a chain closes) and
      the size of Phase 6's action space. Needs designing before effects are written, not after.

---

- [ ] **Q35 — Does "all enemy cards" take tokens and attached Fruits with it?**

      Inferno Phoenix drains every enemy card on the field that is not a Harvester. The selector
      says `of: card`, which is deliberately wider than `creature` — but it is not obvious that
      the owner meant it to sweep up a Shieldog token and a Fruit sitting on a creature along
      with the creatures themselves.

      1c does not block on this: the grammar expresses either answer, and the only edit is one
      `where` clause. It is next to Q20, which asks what a token becomes when it leaves the
      field.

      > **Recommendation:** yes, everything non-Harvester goes, and a Fruit set on a drained
      > creature goes with its Consumer regardless. A board wipe that leaves fruit hanging in
      > mid-air is harder to explain at a table than one that clears the board.

- [ ] **Q36 — When is a Symbiosis condition re-evaluated?**

      Flagged in the registry since 1a and handed to 1c, which modelled it without answering it:
      a Symbiosis effect carries `condition: count_of(nearby Symbiosis) at_least 1`, and the
      condition is checked — but the rules never say *when*. Continuously, so walking a second
      Symbiosis creature next door mid-turn switches the effect on immediately? Or at defined
      checkpoints only?

      It matters most for `PERMANENT` effects that grant something, and for whether an effect
      that was available when a chain started is still available when it resolves.

      > **Recommendation:** continuously true for anything static (a grant is on while the
      > condition holds, off when it stops), and evaluated at activation time for anything a
      > player activates — with the state-based check after a chain resolves as the one point
      > where the board is reconciled, the same checkpoint transformation already uses. That is
      > one rule a physical table can actually follow: you look at the board when you use the
      > card.

      **Q51 gave it a second card and a sharper case.** Bronn's Shieldog is a `PERMANENT` effect
      conditioned on `is_active_player: false`, and it can only place the token if the tile in
      front is free. So: the tile is occupied when the opponent's turn begins, and the occupant
      moves away mid-turn — does the Shieldog appear then? "Continuously true for anything
      static" says yes, which means an opponent must remember not to vacate that tile. That is
      exactly the bookkeeping the physical-playability constraint exists to catch, and it is a
      better test of the recommendation than Symbiosis is, because here the *board* changes
      rather than the effect's own availability.

- [ ] **Q37 — Breakthrough excess is measured against MAX HP. Still intended?**

      `rules_overview.md` defines the spill-over as damage beyond the target's **maximum** HP, not beyond
      its remaining HP. That is unusual enough that 1a flagged it for confirmation and 1c is
      where it came due, since `value_of: excess_damage` now writes the choice into the query
      vocabulary.

      The consequence is that a pre-damaged creature leaks **less** than a fresh one: a 5-attack
      Breakthrough creature killing a 3 HP creature that already had 2 damage spills 2, not 4.
      Chipping a wall first makes it a better wall.

      > **Recommendation:** keep max HP. It stops Breakthrough from being an every-turn Harvester
      > clock once a creature is softened up, and it is the reading already written down.

- [ ] **Q38 — Two opposing Taunts in range of each other**

      Taunt is a legality constraint: while this card is in another card's range, that card must
      attack this one. Two Taunt creatures in range of each other therefore each compel the
      other, and either both attacks are illegal or the rule has to yield.

      Not hypothetical — Chomper is a starter, and Bronn's Shieldog token also has Taunt, so a
      Chomper walking up to a Shieldog is an ordinary board state.

      > **Recommendation:** Taunt constrains the *attacker's choice among legal targets* and
      > never removes the option not to attack. With two, each player may attack the other's
      > Taunt card or not attack at all — the constraint is on *which* target, never on whether
      > to swing. That resolves the deadlock without a tie-break rule.

## D. Balance — Phase 4, mostly wants data not a decision

- [ ] **Q26 — Starter bag composition, now that 7/3 is not a rule**

      Starter creatures were rebalanced from 1 Root to 2 on exhaust, so a creature is an
      investment with a payback period rather than a strictly worse Provisions. Verify the
      payback is short enough: run **7/3 against 9/1 and 5/5**, over full games rather than
      opening hands — summon capacity grows during a game, so creature-heavy bags improve as the
      board fills.

- [ ] **Q27 — There is no bag construction space yet**

      The starter pool is five cards: Provisions plus one creature per faction. Removing the
      composition rule is a rule removal today and a feature later. Per `CLAUDE.md`, expanding
      the starter pool comes **after** the Aedyn is tuned — one variable at a time.

- [ ] **Q33 — Should a Harvester's faction discount its own cards?**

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

      Non-economic alternatives, if the discount does warp: give each Harvester a faction-keyed
      ability instead (a Water Harvester's cards Swim, a Mountain Harvester's summon range is
      wider), which makes the colour matter without touching the Root economy at all.

---

## E. Housekeeping

**Q28** and **Q53** are answered and live in [`closed-questions.md`](closed-questions.md): Q28
exempted data files from the 300-line limit, and Q53 cut `CLAUDE.md` to architecture only and
split the rules into [`rules_overview.md`](../shared/docs/rules_overview.md) and
[`rules_in_depth.md`](../shared/docs/rules_in_depth.md).

- [ ] **Q54 — Where does the card renderer live: a Godot scene, or a build-time tool?**

      Today a balance change is two edits: the card JSON, and the card face by hand in Photoshop.
      That is the standing cost of every `balance(cards)` commit, and it grows with the set — 71
      cards, 145 copies, and every cost tweak in Phase 4 wants the physical deck reprinted. The
      goal is that the owner supplies the background art and the frame is built in front of it.

      **The data is ready.** Cost, faction, type, name, attack and summon patterns (the border
      arrows), stats, keywords, art filename, the glyph beside each effect row (Q30, and the
      three-row mapping in [`effect-model.md`](../shared/docs/effect-model.md)), and — since the
      text split — one string per printed row. A card that still carries a card-level `text_key`
      is not print-ready, which gives the renderer an exact filter. Nothing further is needed
      from the schema.

      **What is open is where the drawing code lives.** Three shapes, and they are not equal:

      - **A Godot scene.** The client has to draw a card anyway, so one implementation serves the
        screen and the printer. Worth stating explicitly, since it looks like a violation and is
        not: drawing a card is *presentation*, not game logic, so hard rule 1 is untouched — the
        scene reads a card record and lays it out, it decides nothing. Cost: it cannot run before
        Phase 5, and exporting print-resolution PNGs from Godot is a viewport dance.
      - **A build-time tool** (SVG or HTML filled from the JSON, rasterised). Available today and
        scriptable into a print sheet, but the frame is the owner's own artwork and would be
        rebuilt in a language it was not designed in — and then rebuilt again in Godot later.
      - **Compositing the owner's exported PNG layers** with generated text and numbers. Keeps
        the artwork exactly as drawn and is the cheapest of the three, but pins row heights to
        whatever the exported frame assumes.

      > **Owner's lean: a Godot scene**, so the client and the print sheet share one
      > implementation rather than the frame being reimplemented twice. That defers the work to
      > Phase 5, which is a real cost — the Photoshop editing continues until then — so the
      > question is worth revisiting if a Phase 4 balance pass makes reprinting urgent.

      Two details for whichever it is: the third row needs **two glyphs**, turn arrow and decay
      (Q39), and `(Quick)` is still printed as a word where it probably wants a symbol.
