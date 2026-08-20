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

## C. Engine rules — all answered

**Empty, and it held.** Every rule the engine needs was answered before `legal_actions`
was written rather than discovered while writing it — Q19 to Q23 and Q35 to Q38. Phase 3 raised
three questions in five thousand lines and all three are [closed](closed-questions.md). **Q56**
was a protocol one — three answers the state schema had nowhere to write down. **Q57** was the
real thing, a keyword whose printed sentence did not say how far it reached: Jump. **Q58** came
out of it — whether a token is a creature.

## D. Balance — Phase 4, mostly wants data not a decision

- [ ] **Q26 — Starter bag composition, now that 7/3 is not a rule**

      Starter creatures were rebalanced from 1 Root to 2 on exhaust, so a creature is an
      investment with a payback period rather than a strictly worse Provisions. Verify the
      payback is short enough: run **7/3 against 9/1 and 5/5**, over full games rather than
      opening hands — summon capacity grows during a game, so creature-heavy bags improve as the
      board fills.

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

      **Owner's answer (Phase 4 entry): test the narrow version first, and widen only if the
      data asks for it.** Four rule variants behind one flag, measured in this order:

      | Variant | Own row | Opponent's row, your faction | Opponent's row, other faction |
      |---|---|---|---|
      | **0** baseline, today | printed | +1 | +1 |
      | **1** *test first* | printed | **printed** | +1 |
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
