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
      Root-positive; the buy cost is the only price.

      *Corrected in Q5:* this entry originally added that costs were needed immediately, citing
      Nobb's Teleport as costing 1 Root. That was a misreading of the frame — the Teleport is
      free, and **no card in the set pays Root to activate anything**. The gain reading is
      unaffected; only the claim that a counterexample already existed was wrong.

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

## Closed in Phase 1b — the 2026-08 stat pass

- [x] **Q1 — Root-Induced Nobb's movement is 1, not 2.**

      The 2026-08 revision of `Stat Analysis.xlsx` adds a `Nobb Root-Induced` row reading
      **3 / 6 / 1**, which is what the printed frame already said. The earlier 3/6/2 was a
      recollection, and it is withdrawn.

      The transformation is therefore **+1 / +1 / +0** over the frame's 2/5/1 base. The stat
      delta was never the payload: normal Nobb cannot summon at all, and Root-Induced Nobb gains
      a summon range front and back plus the loss of the Teleport's self-damage. An extra
      movement point on top would have been the smallest part of the upgrade and is not needed
      to make the transform worth reaching.

      Useful side effect: on this card the sheet and the frame now **agree**, which is the first
      evidence for Q16 that the sheet is being reconciled toward the frames rather than diverging
      further. The base Nobb row still disagrees (3/5/2, `\^/`), so Q16 stays open.

      `nobb_root_induced.json` updated to movement 1; `CLAUDE.md`'s transformation example
      corrected from 3/6/2 to 3/6/1.

- [x] **Q2 — Doubling an effect means resolving the whole effect twice.**

      Option 2. One rule for every effect shape, rather than a rule plus a carve-out for static
      grants. An effect that grants a condition resolves twice and is simply still the grant —
      the case that looked undefined turns out to be harmless, so it does not need excluding.

      The consequence that matters for the engine: **repetition, never arithmetic.** A doubled
      `Symbiosis: Scout (2)` is *two separate Scout (2) resolutions*, not `Scout (4)` — two
      choices from two reveals, and each one decays a card. Same for a doubled buff: it is the
      buff applied twice, which stacks, rather than a buff with its number multiplied. Anything
      that reads the board between resolutions reads it twice, so the second resolution sees the
      result of the first. `MODIFY_EFFECT`'s parameter is named `repeat` rather than `multiplier`
      to make an implementation that multiplies numbers look wrong on sight.

      The sub-question — two Behemoths, 4× or 2×? — **cannot arise**: the Behemoth is
      `copies: 1` in a shared 80-card Aedyn, so a second one does not exist. Left unanswered
      deliberately. When a second modifier of any kind appears, resolving twice composes by
      nesting, which is what option 2 buys by not special-casing.

      Whose effects was already settled above — **own only** — so what is left from this card is
      the general shape of effects-as-operands, a 1c modelling job rather than a rules question.

- [x] **Q3 — Either side's Lie in Wait, and the triggering player chooses.**

      Both halves as recommended. Firing the opponent's is a genuine option, not a trap: their
      Craxolobster's "-1/0/0 to a card in range" is worth aiming at their own board, so the
      choice is interesting precisely because the effect is theirs.

      The second half is the one with teeth for the engine: **ownership and control separate.**
      Put an enemy Craxolobster in the Koi-Dragon's range and *you* pick which card takes the
      -1/0/0 — but the candidates are the cards in **Craxolobster's** range, not the
      Koi-Dragon's. An effect therefore resolves with its owner's geometry under someone else's
      choice.

      A target selector cannot be evaluated against an implicit "current card, current player"
      context. It needs both, and they can differ. That is a 1c modelling requirement, not just
      a ruling on one card.

      Coral Koi-Dragon's text is reworded to say so on the card, rather than leaving players to
      infer it: *"Trigger a Lie in Wait effect in range, yours or your opponent's. You choose its
      targets, from the range of the card it belongs to."*

- [x] **Q4 — Dynamic values are a general param type, over a closed vocabulary of queries.**

      Any param declared `int` accepts **either a literal or exactly one query object**. The
      query vocabulary is closed and now lives in `keywords.json` under `vocabularies.query`:

      - `count_of` — the size of a target selector's result (Inferno Phoenix: nearby Symbiosis
        cards; Root Bat's `(X Mana)` in 1d).
      - `count_of_events` — how many times something happened this turn (the old Nobb effect
        counting Swaps; Apex Ibex's `Draw (X)`).

      **Closed is the load-bearing half.** General-but-open would make Phase 6's feature vector
      unencodable; general-but-closed keeps it fixed-width, because every shape evaluates to a
      single int against the current state, so a query param encodes as the value it currently
      has.

      Consequences already applied:

      - `EXTRA_ATTACKS`'s bespoke `int_or_dynamic` param type is **deleted**, collapsing back to
        plain `int`. Keeping it would have implied the other 14 `int` params forbid queries,
        which is the opposite of the decision. A new `param_type` vocabulary plus a test now
        stops a type being invented in one entry.
      - A card-side test asserts every dynamic param uses a declared query shape, and exactly
        one — a dynamic value is one query, never a combination.

      **Left for 1c:** Apex Ibex reads *"Draw (X), then X cards in your hand decay"* — the same
      X in two atoms. That needs the query evaluated **once and bound**, not evaluated per atom,
      or drawing changes the number that then decays. It is a scoping rule rather than a new
      query shape, so it does not reopen this question.

- [x] **Q5 — A cost is part of the activation. And Nobb's Teleport is free.**

      Two answers, and the second one removes the only example the first had.

      **The rule, as recommended:** an effect whose atoms have no legal target is **not
      activatable at all**. Legality is checked before payment, so a cost never gets paid into a
      fizzle and refunds never arise. This is also exactly what Phase 3's action mask needs — an
      illegal activation must be absent from the mask, not attempted and rolled back.

      **The correction:** Nobb's Teleport costs nothing. The `1 Root` transcribed in Phase 1b was
      a misreading of a frame glyph. Both Nobb forms now carry `cost: null`, and their card text
      drops the `1 Root:` prefix.

      So **no card in the set has an activation cost.** Consequences:

      - The notation half of this question — `-N Root` in text, or a dedicated *Pay* keyword —
        is **deferred, not decided**. There is nothing to notate. Deciding now would be inventing
        syntax for a hypothetical card, and the first real one should pick the notation.
      - `cost` stays on the effect schema, explicit and `null` everywhere. The rule above is what
        it means when one appears; dropping the field would lose that.
      - The frame glyph that was read as a cost is now unexplained. That is **Q30**, because 1d
        will meet it again on other frames.

- [x] **Q6 — A faction is its colour. A tribe is a word in the card's name.**

      Two answers, and neither is the recommended one.

      **Factions are named by colour, full stop:** Green (jungle), Blue (ocean), Red (mountain),
      Yellow (steppe). Not "colour words are aliases resolved at import" as recommended — the
      colour *is* the name, and the landscape words are flavour that rules text never uses. So
      `faction` values are now `green | blue | red | yellow` in the registry vocabulary and in
      all eight cards, and 1d maps the sheet's `Attr.` column on the way in. `green cards` and
      `forest-creatures` were never two concepts; they are the same set said two ways.

      **This half was overturned in Q17** — the landscape is the canonical name and the colour is
      the rendering, so the values are `jungle | water | mountain | valley`. Kept as written
      because the reasoning below it, about tribes and about one axis rather than two, survived
      the reversal intact; only which word is canonical changed.

      **Tribes are not a field.** "Your Beetles" means *any card whose name contains "Beetle"* —
      Supersonic Beetle, Rayguard Beetle, Beetle Matriarch. Membership is readable off the
      printed card with no keyword and no lookup, which is exactly why it works at a physical
      table. That kills the recommended `subtypes: []` authored field: authoring it would let the
      data disagree with the name, and the name is the rule.

      **The i18n trap, and the fix.** Names are localised; "Beetle" is "Käfer" in German. If the
      engine matched the display string, the tribe would empty out on translation. So:

      - the engine derives membership from the stable **card id** (`beetle_matriarch` contains
        `beetle`), never from a localised string;
      - and a **translation constraint** follows — a localised name must keep the tribe word
        visible, or the rule stops being readable off the card, which was the whole point. A test
        now enforces both halves together.

      A `tribe` vocabulary (`beetle`, `shieldog`) is in `keywords.json` so the closed set is
      stated rather than inferred, with display names in `en.json`. 1d extends it as the rest of
      the set arrives.

      **Known risk, accepted:** substring matching is greedy, so a future card named e.g.
      "Beetlebane" joins the Beetles whether or not that was intended. That is inherent to a
      name-based rule and the fix is to rename the card, not to add an override field — an
      override would reintroduce exactly the data-disagrees-with-name problem this avoids.

- [x] **Q7 — Effect text is hand-authored for v1, with a drift test instead of a template engine.**

      As recommended. Generating text from atoms makes drift impossible but costs real upfront
      work and stiffens the wording, and the effect model is not settled enough to template
      against. Revisit when it is; nothing here forecloses it.

      The guard that replaces it: **every keyword a card uses must appear in that card's text** —
      both the statically declared ones and the ones its atoms invoke. It catches the drift that
      actually misleads a player (data says Fly, text does not) without pretending to check
      meaning.

      Two things had to be settled to make that test honest rather than annoying:

      - **Matching is per word, not on the whole name.** Cards inflect what they print: the
        `GAIN_ROOT` atom is "Gain Root" and Provisions prints "Gain 1 Root".
      - **Not every atom is a printed keyword.** `MODIFY_STATS` prints as `0/+3/0`,
        `MODIFY_EFFECT` as "double", `EXTRA_ATTACKS` as "may attack once for each…". Requiring
        their names in card text would only teach us to disable the test. The registry now
        carries a `printed` flag saying whether players read the word on a card; it is false for
        those three plus `MOVED_BY_EFFECT`, which is a rules term and appears on no card.

      The flag is worth more than this one test — it is the line between the vocabulary printed
      on cards and the vocabulary the engine uses internally, which nothing recorded before.

      **What this deliberately does not check:** whether the text says what the atoms *do*. A
      card whose text says "gain 2 Root" while its atom gains 3 still passes. Only generation
      closes that, which is the decision deferred above.

- [x] **Q8 — "Exhaust 3 nearby Symbiosis creatures" is a cost, and they are creatures, not cards.**

      As recommended: a **cost**, requiring exactly 3. With fewer than 3 nearby, the effect is
      unavailable — the board wipe does not happen at a smaller price. An 8-cost board wipe
      should be hard to turn on.

      Structurally it moved out of `atoms` and into `cost`, which makes `cost` a second kind
      alongside `root`: an **exhaust cost** is a target selector whose cards are exhausted to pay.
      Per Q5 legality is checked before payment, so there is never a partial exhaust to unwind.

      Two things fell out of it:

      - **`side: own` — overturned within the same phase.** The reasoning here was that a cost
        is paid out of what you control. The owner ruled otherwise: the cost may take a nearby
        *enemy* Symbiosis creature, and because costs resolve first, that creature is gone before
        the wipe hits what remains. Their Symbiosis board fuels the card that eats it. Kept here
        rather than rewritten, because the wrong general principle is the interesting part.
      - **The wording is "creatures", not "cards"** — the sheet says cards and the owner corrects
        it. 1d must not overwrite it back, same as Chomper's 2 Root.

      **And it raised Q31.** A cost needs someone to decide to pay it, so a cost on an
      `ON_EXHAUST` effect only makes sense if exhausting-for-value is the controller's own move.
      That was never stated, and the opposite reading — any exhaustion fires the staple — would
      mean the Phoenix's own wipe triggers every enemy staple it exhausts. The test that costs
      only sit where someone can choose to pay now allows `ACTIVATED` and `ON_EXHAUST`, and says
      why in the same breath.

- [x] **Q9 — Losing a temporary +HP never kills.** *(recommendation rejected)*

      The recommendation said it dies, via a state-based check after the buff expires. Rejected,
      on two grounds:

      1. **The End Phase is simultaneous.** The buff expiring and creature damage clearing are
         the same instant, not a sequence with a lethal gap in it. If you did not die during the
         turn, you do not die from the turn ending.
      2. **It has to be trackable on a physical board.** Nobody wants to work out, in cardboard,
         whether a buff wore off a half-instant before the damage cleared.

      The rule: **a card never dies from losing temporary HP.** If the loss would leave its
      damage at or above its new maximum, the marked damage is reduced to leave it at 1 HP.
      Stated for *any* loss of a bonus, not just End Phase expiry — a creature walking out of
      Frost's aura mid-turn is the same situation and must answer the same way.

      Consequences worth naming:

      - On creatures the second clause is nearly decorative, since their damage clears anyway.
        It exists for **Harvesters**, which do not clear damage — so an Adamant Pear on your
        Harvester can permanently erase damage above what its base HP could hold. That is the
        price of "never die from a wearing-off buff", and it is small: it needs a temporary-HP
        Fruit and a turn that would otherwise have killed you.
      - Written into `rules.md`'s End Phase, and into Phase 3's checklist as a test in both
        directions.

      This also set a general principle now recorded in `CLAUDE.md`: **the physical game is a
      constraint on the rules, not only on the card frame.** A rule that is correct but needs
      bookkeeping no table would do is the wrong rule.

- [x] **Q10 — Creatures clear all damage at end of turn. Harvesters never do.**

      Confirms the reading `rules.md` only ever hinted at parenthetically, and for the same
      reason as Q9: **tracking chip damage across turns on a dozen creatures is not something a
      physical table will do.** The rule is chosen to be playable, not to be maximally rich.

      It decides how combat feels, so it is worth stating the consequence plainly: **damage that
      does not kill a creature within the turn is undone.** Creatures are attritional only inside
      a turn. Trading blows across turns achieves nothing, and the Harvester is the only thing
      damage accumulates on — which is exactly what makes it the win condition rather than just
      the biggest creature.

      Balance follows from that, for Phase 4 to watch:

      - Effects that *finish* a creature in one turn are worth more than effects that soften it —
        multi-attack (Inferno Phoenix, Doralu), Breakthrough, Frenzy, and anything granting a
        second strike.
      - Effects that remove a creature without damage — Conqueror's decay, Drain, Paralyze,
        Exhaust — dodge regeneration entirely and should be priced against that, not against
        their damage equivalent.
      - A durable wall (Ice Golem, Turtle Lion) is far stronger than its stat line suggests,
        because chip damage against it resets every turn.

      Written into `rules.md`'s End Phase — where the rule belongs — rather than left in a
      parenthetical in the card-layout section. Phase 3 carries the test.

- [x] **Q11 — "Once per turn" is per card instance, and every Fruit needs a Consumer.**

      Yes to both, as recommended.

      **Per card instance.** A per-player counter would cap a seven-Provisions bag at 1 Root a
      turn and quietly delete the starting economy, so the limiter is scoped to the instance:
      you may eat every Provisions in your hand, each for its 1 Root. This is the kind of thing
      that is obvious at a table and easy to implement backwards.

      **A Fruit always needs a Consumer**, including Provisions, which never reads it. On turn
      one the only legal Consumer is your own Harvester.

      Deliberately **not** modelled as a per-card field. Requiring a Consumer is a property of
      `type: fruit`, so it is one rule rather than a rule plus an exception — and a field would
      let a card claim otherwise. Same reasoning as Q6's refusal of an authored `subtypes` field.

      Both written into `rules.md`'s Fruits section, with the tests carried on Phase 3's
      checklist.

- [x] **Q29 — A query binds once per resolution.**

      As recommended. Within one resolution of an effect, every mention of X is the same number:
      Apex Ibex's *"Draw (X), then X cards in your hand decay"* draws and decays the same count,
      and drawing cannot change the number that then decays. A **repeated** resolution is a new
      resolution and re-reads the board.

      The phrasing is the whole answer. "Bind once per *effect*" would break Q2 — a doubled
      effect must see the board its first resolution left behind — and "re-evaluate per *atom*"
      breaks Apex Ibex. Per resolution is the only scope that serves both, which is why it needed
      stating rather than assuming: each card on its own suggests the wrong general rule.

      Tests carried on Phase 3's checklist, in both directions: a draw that changes the hand size
      the second X reads, and a doubled effect that re-reads between its two resolutions.

- [x] **Paralyze is deleted.**

      Cut to keep counters off the table. Paralyze needed a token *and* a remembered duration
      per affected card; exhaustion marks the same state by rotating the card, which is
      self-evident from across the board and costs nothing to track. **Complexity should come
      from the cards, not from the bookkeeping.**

      Nothing was lost, because the two were the same effect. The definitions had identical
      clause lists — cannot move, declare attacks, retaliate, or activate effects — differing
      only in how long and how it was recorded. The 2026-08 stat pass had already moved Marco off
      "Strike: Paralyze (2)" onto "Strike: Exhaust the attacked card", so the set had stopped
      using it before the keyword was removed.

      What this settles by implication: **exhaustion may target an opponent's cards.** Coralwhipper
      and Marco both exhaust the card they strike. And the End Phase untaps only the **active
      player's** creatures — `rules.md` said "untap each creature", which was ambiguous and, read
      the other way, would have made exhausting an enemy pointless. So:

      - exhausting your own card costs you the rest of *this* turn;
      - exhausting an enemy card costs them their *next* turn with it;
      - which is what makes "cannot retaliate" in the definition load-bearing rather than dead
        text: Coralwhipper strikes, exhausts, and the follow-up attacks come in unanswered.

      This leaves **Q31 more important, not less.** With no Paralyze, enemy exhaustion is the only
      lockout in the game, so whether an `ON_EXHAUST` staple fires when the *opponent* exhausts
      the card decides whether that lockout is a tempo attack or a gift.

- [x] **Q31 — A staple fires only when its controller exhausts the card themselves.**

      Exhausting is a **move you make**, and the card frame says so: the exhaust row carries a
      turn-arrow glyph, the same way the once-per-turn row carries a (1). An opponent exhausting
      your card inflicts the state and triggers nothing.

      Without this, every enemy-exhaust effect would pay its own victim — strike a Coralwhipper
      and its controller collects the 1 Root and the Draw off its own staple. It also keeps Q8's
      costs coherent, since a cost needs someone who chose to pay it.

- [x] **Q30 — The frame's white (1) is the once-per-turn marker, not a Root cost.**

      Answered by reading Coralwhipper's frame, which shows all three effect rows at once:

      | Glyph | Row | Trigger |
      |---|---|---|
      | ∞ | permanent effect | `PERMANENT` |
      | (1) | once per turn | `ACTIVATED` |
      | turn arrow | when you exhaust it | `ON_EXHAUST` |

      Three glyphs, three rows, and they map exactly onto the spreadsheet's three effect columns
      and onto the `trigger` vocabulary 1b already chose. Root is a separate **green** symbol —
      the buy cost in the top-right corner and the gain on Coralwhipper's exhaust row are both
      green; the once-per-turn (1) is white.

      So Nobb's Teleport was never priced at 1 Root: the glyph read as a cost in 1b was the
      once-per-turn marker, which is why that effect already carried `once_per_turn: true`. Q5
      reached the same conclusion from the owner's word; this is the evidence for it.

      **What it means for 1d:** the frame is not merely authoritative over the sheet (Q16), it is
      *structured* — an importer can read a card's triggers off the glyph column rather than
      inferring them from which spreadsheet column the text sat in.

- [x] **Retaliation survives its own exchange.**

      A strike and its retaliation are **one exchange**, and nothing resolving inside it can take
      the retaliation away: a creature exhausted, pushed or moved by the very attack it is
      defending against still strikes back. Resolve the exchange, then apply what the effect did.

      Without it, "Strike: Exhaust the attacked creature" means attacking with total impunity
      forever — and on Coralwhipper, whose 1 damage is undone every turn anyway by Q10, that is
      risk-free lockdown on a 2-cost with no decision in it. With it, Coralwhipper takes the
      retaliation, and parking a big creature where tapping it costs the Coralwhipper is real
      counterplay.

      Stated about **retaliation**, not about Strike ordering, on purpose: Dan Root-Induced grants
      "Strike: +1/0/0", and a damage buff must resolve *before* damage. A blanket "Strike effects
      resolve after the exchange" would break that card. It also generalises to Push, which has
      the identical hole.

      **This is also what makes tapping safe to read.** The objection to rotating cards was that
      a tapped card's border arrows point the wrong way — but a tapped card cannot attack,
      retaliate or trigger, so its range never needs reading. The one remaining hole is cards
      that read *another* card's range, which is Q32.

- [x] **Q32 — An exhausted card projects no range for any other card's effect.**

      As recommended, generalising the wording Jump already used. Rayguard Beetle's "may attack in
      range of your Beetles" ignores an exhausted Beetle; Temporal Shifter's "in range of your
      mountain cards" ignores exhausted mountain cards. An exhausted card is out of range of everything
      and a reference point for nothing.

      This closes the last hole in tapping as a physical marker. The objection to rotating cards
      was that it rotates their printed arrows — but if a tapped card neither acts nor projects,
      **its orientation never has to be read by anyone**, and the rotation is pure signal: this
      card is out until it untaps.

      Jump's "one of your own *unexhausted* cards" stops being a special case and becomes an
      instance of the general rule.

---

## Closed in Phase 1b — the shared-Aedyn economy

- [x] **Q24 — The Aedyn reshuffles from the Observation decay. Player decay never returns.**

      Neither listed option — not "reshuffle once then hard stop" and not "never reshuffle, treat
      it as a clock". The answer is a **restriction on the source**, and it turns out to need the
      decay piles separated first.

      **There are four decay piles.** The table layout gives each player a column: shared Aedyn
      deck in the middle, then that player's 3-card Observation, then that player's **Observation
      Decay** — so a card decaying off a row lands on the pile it already sits beside, with
      nobody reaching across the table. Separately each player keeps their own **Decay Zone** for
      the battle, as `rules.md` describes.

      - The Aedyn refills from **both Observation Decay piles** when it runs out.
      - A player's Decay Zone feeds **nothing**. Owned cards decay permanently — that is the
        entire Drain/Decay distinction.
      - Therefore **a starter card can never reach the Aedyn**, and this needs no rule of its own:
        a starter can only decay out of a hand, deck or field, and that route ends in a pile the
        Aedyn never draws from. A bought Aedyn card is owned now and does not go back either.

      Why unlimited rather than once: a hard stop is a second rule, and the loop it guards against
      may not be worth doing. **Mill stops being a win condition** and becomes a tempo attack on
      the opponent's row, which is the healthier shape anyway — mill-to-stall was the outcome
      worth designing out, and this does it without a clock.

      For the engine: the decay zone is **per owner and per side**, never global, so any effect
      counting decayed cards must name which of the four; and the mid-game reshuffle is a seeded
      random event the replay log has to record.

- [x] **Q25 — The cross-buy surcharge stays flat, and that is the mechanic.**

      No scaling. The +1 Root is fixed for the whole game, and the changing *relative* weight is
      the point rather than a decay in the rule's usefulness.

      Early, 1 Root is a third of a turn's income: your own Observation is the safe buy and
      reaching across is a real cost. Late, the surcharge is rounding — so **nothing on your side
      of the table is safe any more**, and the opponent's row is effectively a second row they
      can take from. The tax reads as a rising threat rather than an "early-game threat,
      late-game freebie", which was the framing that made the question look like a problem.

      Phase 4 still watches the flat tax against the flat 1-Root refresh valve, since both are
      priced in the same currency and one dominating the other is measurable rather than
      arguable.

---

## Closed in Phase 1b — ahead of the 1d import

- [x] **Q12 — Root is canonical. "Mana" is a spreadsheet-only word.**

      The importer renames on the way in; nothing in the repo has to change, because *Mana*
      appears in no file — only in all 133 rows of `Stat Analysis.xlsx`, whose `(N Mana)` effect
      notation becomes `(N Root)`.

      Worth stating rather than assuming, since it is the kind of rename that gets half-applied:
      the 1d importer must also catch `Mana` inside effect *text*, not just in the cost column.

- [x] **Q13 — `TODO_LONGSHOT` is named Blind Spot.**

      Longshot was rejected, and so were both listed alternatives, for the same reason: *Longshot*,
      *Standoff* and *Siege* all advertise **reach**, and reach is not what the keyword says. The
      card's pattern already states how far it hits. The entire content of the keyword is the
      **hole up close** — so the name is the hole.

      **Blind Spot**: the adjacent ring is the card's blind spot. It cannot hit what stands next
      to it, which is also exactly why it cannot retaliate against an adjacent striker — one image
      covers both halves of the rule instead of the second half needing to be memorised
      separately.

      Renamed everywhere: `BLIND_SPOT` in `keywords.json`, `keyword.blind_spot.*` in `en.json`,
      `keywords.md` regenerated, `CLAUDE.md`'s frame-legibility section and the ROADMAP sign-off
      line. The `TODO_` prefix is gone, which was the point of putting it there.

- [x] **Q14 — `x` is the four diagonals. `^x2` no longer exists.**

      Confirmed rather than inferred, which was the point of asking: `x` means top-left,
      top-right, bottom-left, bottom-right — `NE=1, SE=1, SW=1, NW=1` in the radial encoding.

      So `x` is the diagonal counterpart of `O`: `O` is all eight neighbours at reach 1, `x` is
      the four corners only. Added to `CLAUDE.md`'s translation table with both facts, because
      the pair is easier to remember than either glyph alone.

      This mattered beyond attack patterns: **summon range uses the same encoding**, and Bronn
      Root-Induced's summon range is `x`. Guessing "diagonals" wrongly would have put a
      Harvester's summon tiles in the wrong four places.

      The `^x2` half was already dead — the 2026-08 stat pass rewrote the sheet's contiguous
      reach as `(1,2)` throughout, which is the existing `N=2`.

- [x] **Q15 — Feastweaver is `<\ />`. Copies 2 and 3 are the typo.**

      `W=1, NW=1, NE=1, E=1` — a four-way fan with **no forward attack**. The card hits both
      sides and both forward diagonals and cannot hit the tile straight ahead of it, which is a
      real shape rather than a transcription artefact: something walks up the middle lane at it
      and Feastweaver cannot answer.

      The `<^>` of copies 2 and 3 is what a mistake looks like — it drops the diagonals and adds
      the one direction the card is defined by not having. Corruption loses detail; it rarely
      invents a hole this specific.

      **No heuristic follows from this.** "The more specific copy wins" would be a rule invented
      from one data point, and the next disagreement may well be the sheet catching up rather
      than drifting. The 1d importer still **hard-fails** on duplicate rows that disagree, and
      each one gets adjudicated the way this one was.

- [x] **Q16 — The spreadsheet is authoritative now. The frames were folded into it.**

      The question assumed the two sources would keep diverging. They did not: the owner
      reconciled `Stat Analysis.xlsx` against the printed frames on 2026-08-19, so **1d imports
      the sheet directly** rather than parsing it and then reconciling. No list of "which cards
      are printed" is needed, which was the expensive half of the recommendation.

      Verified rather than assumed, by re-reading the file. Base Nobb — the row that forced this
      question — now reads **2/5/1 with an empty summon cell**, exactly what 1b transcribed off
      the frame. One cell still differed, and the owner ruled for the sheet:

      **Nobb's attack pattern is `\^/`, and the transformation trades it away.** Base Nobb attacks
      straight ahead and on both forward diagonals; Root-Induced Nobb is `\ /` and cannot attack
      straight ahead. So the transform is +1/+1 **and the loss of the forward attack** — an
      upgrade carrying a real downside, which is worth recording precisely because it reads like
      a transcription slip. `nobb_apprentice.json` updated to `N=1, NE=1, NW=1`.

      **The importer's one hard stop** is what the owner asked for: duplicate names whose rows
      disagree. A full scan of all 145 First Set rows found exactly one — Feastweaver, already
      answered in Q15. Everything else is internally consistent, so 1d can trust the sheet and
      fail loudly on the narrow case where it cannot.

- [x] **Q17 — Factions are landscapes. The place names are places. There is no advantage wheel.**

      Three answers, and the first one **reverses half of Q6**.

      **Superseded in part:** the green faction's landscape name is **Forest**, not Jungle —
      see *The green faction is Forest* below. Everything else in this entry stands.

      **The landscape is the name:** Jungle, Water, Mountain, Valley. Q6 had made the colour
      canonical and demoted the landscapes to flavour; the owner prefers it the other way, and
      the reason holds up — the world is made of landscapes, while a colour is how a frame prints
      one. `faction` values are now `jungle | water | mountain | valley` across the registry, all
      eight cards and `en.json`. The colours survive as the frame's visual coding (green, blue,
      red, yellow), so nothing about reading the board changes.

      Q6's structural half is untouched: still **one** faction axis, so "your mountain-creatures"
      and "your red cards" remain the same set — `mountain` is simply now the name and `red` the
      rendering.

      **Steppe is Valley.** The `Attr.` column says Steppe, cell J15 says Valley, and Valley wins;
      1d maps it on the way in. *Ocean* for Water is dropped in the same breath.

      **Tenagu, Owiya, Balson Peaks and Lowica are places** — the Jungle place, the Water place,
      the Mountain place, the Valley place. Locations in the world, never rules text, and now
      recorded that way in the two `keywords.json` notes that had called Formation and Ambush
      "Lowica/White" and "Tenagu/Green" mechanics.

      **No advantage wheel.** `Jungle > Water > Mountain > Valley > Jungle` on the Overview sheet
      is not a mechanic. Nothing reads it, and combat maths ignores it — which was the half of
      this question that could have changed every damage calculation in the game.

      **What it opened:** the owner wants a Harvester's faction to matter mechanically, and
      floated a home-faction discount in the Observation. That is a new rule rather than an answer
      to this one, so it is **Q33**.

- [x] **Q18 — `ENTER` fires when the card enters the field. It is used once, not twelve times.**

      The definition, from the owner: **the effect triggers when the card enters the field.** That
      matches what `rules.md` and the registry already said, so nothing about the keyword changes.

      The count did change, in the opposite direction from expected. Scanning all 145 First Set
      rows for the word finds 13 hits, and **12 of them are not this trigger** — they are
      `Enter Root-Induced State when ...` in column P, which is the *transformation condition* and
      is already modelled as `transformation.condition`. Column P is titled "Effect 4 (Evolution,
      Harvester specific)", so the sheet is consistent; the English word is simply overloaded.

      **Exactly one row uses the trigger:** Nobb Root-Induced, `Enter: Heal (2), Jump`. And it
      sits in column M, the *Permanent* column — more evidence for Q30 that the frame's glyph
      column is authoritative over which spreadsheet column the text landed in.

      **1d must not conflate the two.** An importer matching `/^Enter/` produces twelve Harvesters
      with a phantom ENTER trigger and no transformation condition, which is the worst possible
      failure: every card still imports and every Harvester is wrong.

      **The wider worry is settled too.** The question was really "if `ENTER` is missing, what else
      is?" — the same scan found effect text on every row but one (Ricon Root-Induced, now Q34),
      so the columns are not systematically incomplete.

      **One thing it turned up for the engine:** the four transformation conditions are HP ≤ 3,
      buying a 7+ card from the Observation, 3+ Symbiosis cards nearby, and *the enemy Harvester
      transforming*. That last one is self-referential — one flip can cause the other — so the
      state-based check has to re-run until the board is stable rather than evaluating once.
      Written into `CLAUDE.md`'s transformation section.

- [x] **Provisions is four faction variants of 7, not one card of 28.**

      Found by the same scan. Provisions occupies 28 rows — 7 each in Jungle, Mountain, Steppe and
      Water — identical apart from the `Attr.` column, which reads like a duplicate conflict and
      is not one.

      Each faction's starter bag holds **its own** Provisions, tagged to that faction. This is not
      cosmetic: it decides whether "your Jungle cards" counts the seven Provisions sitting in a
      Jungle bag, and a Jungle bag is mostly Provisions. The alternative — one colourless card —
      would have needed a nullable `faction`, a new field shape with its own rules, for a card
      that would then count for nothing.

      1d writes four cards. The hand-written `provisions.json` is the Jungle one and keeps its
      current id until 1d picks the naming scheme for the set.

- [x] **Q34 — Ricon Root-Induced is effectless on purpose. The transformation removes a drawback.**

      Not an unfinished card. Base Ricon reads *“Each time you play a creature, Discard a card”*
      — a **cost attached to summoning** — and the Root-Induced form simply does not have it. The
      payload of the transformation is the deletion, which is why the effect columns are empty.
      Same pattern as Nobb, whose Teleport loses its self-damage clause on transforming; a
      Root-Induced form is not obliged to gain anything.

      What the empty row is actually worth: Ricon's summon cell is `<>`, so he has **two summon
      tiles, left and right**, and summon capacity is the number of free summon tiles you control
      rather than one a turn. Base Ricon pays a card for every creature he puts down; Root-Induced
      Ricon gets **two summons a turn for free**, against the one a normal Harvester manages. The
      flanks are arguably strong squares to arrive on, too. That is a large payload written as an
      absence.

      **A second half the question missed, found on re-reading both rows:** base Ricon has **no
      Range cell at all** — he cannot attack — and Root-Induced Ricon's reads `\^/, / v \`, six
      directions at reach 1. So the transformation also grants an attack pattern from nothing. The
      row is only effectless in the effect columns; it is not a blank upgrade.

      Two things for 1d, both of which would otherwise get “fixed” by a well-meaning importer:

      - **An empty effect row is valid input, not a parse failure.** No `TODO` stub for row 76,
        and no stub for its empty Range cell on row 75 either.
      - Base Ricon's text still says **Discard**, which 1a ratified into deletion (Discard is Drain
        applied to a card in hand). The importer rewrites it — that instruction stands unchanged.

      **Kept as printed, flagged for playtesting**, not for redesign: unconditional two summons a
      turn is the kind of thing that reads fine and measures badly, so Phase 4's first balance pass
      watches Ricon's win rate and board size specifically.

---

## Closed in Phase 1d — housekeeping

- [x] **Q28 — The 300-line file limit is about code. Data files are exempt.**

      Adopted as recommended. `CLAUDE.md`'s Conventions section now says so explicitly rather
      than leaving `keywords.json` (~900 lines) and 71 card files in permanent violation of a
      rule nobody intended to apply to them.

      The reason the limit exists is that a unit of **behaviour** should be small enough to hold
      in your head at once, and a file is the unit you open. A data file has no such unit: nobody
      reads `keywords.json` through, they look one entry up. Splitting it to hit a line count
      would add a "which file is ABSORB in?" question that does not currently exist, and buy
      nothing — the registry is already indexed by `id`, which is a better index than a filename.

      The limit still bites where it should. The 1d importer was split into six modules under
      `engine/tools/importer/` for exactly this reason, and the split is by how each part fails
      — reading the sheet, decoding the attack art, parsing printed text — rather than by line
      count, which is what the rule is trying to produce.

      One consequence worth stating, since it is the obvious next argument: **the card set is
      still split into folders, and not because of this rule.** `shared/cards/` is organised by
      `(source, type)` so a human can navigate it, and that layout is asserted by a test. Had the
      300-line limit applied to data, the split would have been driven by size instead and would
      have cut across the kinds of card, which is the wrong seam.

- [x] **Q53 — `CLAUDE.md` is architecture only. The rules split in two.**

      Adopted, with the owner's two amendments. `CLAUDE.md` went from **677 lines to 268**.

      **`rules_overview.md` must be enough to play.** That was the amendment that shaped the
      split: the overview is not a summary with the interesting parts elsewhere, it is the whole
      game — so the shared Aedyn deck, the three-card Observation, the cross-buy, the refresh
      valve, the four decay piles and Harvester transformation all moved *into* it, out of
      `CLAUDE.md` where a playtester would never have found them. A playtester should be able to
      sit down with that one file and play. `rules_in_depth.md` is what you open when a question
      comes up at the table, not before.

      **Three destinations, not two**, because the *Resolved decisions* block was two subjects
      wearing one heading:

      - `rules_overview.md` — the game.
      - `rules_in_depth.md` — edge cases and precise rulings. Damage and the End Phase,
        exhaustion's three sub-rules, transformation as a state-based check that re-runs until
        stable, factions and tribes, the economy's intent.
      - `effect-model.md` — how a card is *encoded*. It gained attack patterns and the ASCII
        reading, the frame's glyph column, the frame-legibility principle, effect-text drift, the
        one-schema decision and `repeat`-means-repeat.

      **What `CLAUDE.md` kept**, per the new ruling now written at the top of it: the stack, the
      hard architectural rules, the design frame, the variance model, the build order, the
      conventions, and an index of where everything else went. Plus one new hard rule — the card
      JSON is the source of truth — because that is exactly the kind of thing an agent gets wrong
      on an unrelated task if it is not in front of them.

      **The rule that keeps it from regrowing**, which is the actual answer rather than the
      cleanup: *a decision belongs in `CLAUDE.md` only if an agent would get the next unrelated
      task wrong without it*, and *the reasoning for a ruling lives in `closed-questions.md`
      exactly once* — `CLAUDE.md` may state a ruling, never re-argue one. Both are written into
      the file itself, in a section called "What goes in this file".

      Timed before Phase 2 deliberately: Phase 3 adds rules faster than any other phase, and it
      is cheaper to add them to the right file than to move them afterwards.

      **Follow-on, same pass: project management moved out of `shared/`.** `shared/` exists for
      what the engine and client consume, and a roadmap is not that. `ROADMAP.md`,
      `open-questions.md`, `closed-questions.md` and `Stat Analysis.xlsx` now live in
      `project_management/`, leaving `shared/docs/` holding only the rules, the effect model, the
      generated glossary and the archived PDF. The spreadsheet went with them because nothing in
      `shared/` reads it any more — it is the historical import source and a balance-analysis
      artefact, and `card_export.xlsx` is generated alongside it for the same reason.

      The three question-integrity tests in `test_keywords.py` failed on the move and were
      repointed, which is the small proof that the split is real rather than cosmetic: something
      does depend on those files, and it is the test suite rather than the game.

---

## Closed after Phase 1d — import stubs

- [x] **Q39 — Decaying replaces exhausting. `(Decay)` is a price, not a trigger.**

      Confirmed as recommended, on the owner's own evidence: **no card in the set has both a
      decay effect and an exhaust effect.** So the two never have to coexist on one frame, and
      the reading the 1d importer took stands — `(Decay):` is a cost and the effect it prices is
      `ACTIVATED`.

      **Where it prints was settled straight afterwards, and not where the trigger implies.**
      Exhaust and decay share the frame's **third row** — the one that means *spend this card* —
      and are separated by glyph rather than by row: the turn arrow for exhausting, its own
      symbol for decaying. The price, not the trigger, is what puts an effect there; filing a
      decay-priced effect by its `ACTIVATED` trigger would put those five cards one row too high.
      The second glyph earns its place because the difference is permanence, and a player should
      not have to read the text to find that out.

      The general statement, which is what makes this a rule rather than five transcriptions: a
      card that decays does **not** also exhaust. They are alternative ways of spending the same
      card. A decayed card is in the Decay Zone with nothing left to turn sideways, so a frame
      drawing both glyphs on one row would be charging twice for one activation.

      Ratifies `decay` as the fourth cost kind alongside `root`, `exhaust` and `drain` — Q5
      listed three on the evidence available in 1b, and this is the same shape, a selector whose
      cards are spent.

      **What changed on disk:** the five cards — Venomplum, Aquagem, Dreadcoil Leviathan, Turtle
      Lion, Enigma Berries — lost the `$todo` note flagging the reading, since the reading is now
      the rule; the importer stopped emitting it; and the rule is written into
      `rules_in_depth.md` under Exhaustion. The modelling itself did not move a byte, which is
      the point — 1d guessed, said so on every affected card, and the guess was right.

- [x] **Q40 — `ON_KEYWORD_TRIGGERED`, the one trigger that takes a parameter.**

      Adopted as recommended. Every other trigger names a board event; this one names *another
      effect firing*, so it carries `trigger_params` alongside `trigger`. Doralu Twinhorn, Doralu
      Root-Induced and Turtle Lion are modelled, and the three `$todo` stubs are gone.

      The engine was already committed to the idea — the query vocabulary has carried
      `count_of_events {event: "keyword_triggered"}` since 1c, so a keyword firing is an
      observable event whether or not anything watches for one. Q40 only adds the watching.

      **Two things the modelling forced, neither of them in the recommendation:**

      - **`side` is required on `trigger_params`.** *Whose* Conqueror is not a detail a card may
        leave to the widest reading — the same rule the schema already applies to a filtered
        selector, and for the same reason. Doralu watches `own`, because handing the opponent's
        conquering creature a second attack would be a card that harms its owner. Turtle Lion
        watches `any`, which is what the registry note on Lie in Wait already said it did, and
        the damage lands wherever its controller points it regardless.
      - **`role: "source"` joined the event roles** — the card whose keyword fired. Doralu grants
        the extra attack to *that* creature, and none of `intruder`, `defender`, `victim` or
        `attacker` names it. `attacker` was the near-miss and is wrong: Conqueror fires on a
        drain, which need not have come from an attack, so the role would be a lie in exactly the
        cases that make the card interesting.

      The schema ties the parameter to the trigger in both directions, so neither half can drift
      from the other. The effects print in the **permanent** row: nothing is activated, the card
      simply watches. The drift test now also requires an effect's text to name the keyword it
      watches, since that is the whole condition for it firing.

- [x] **Q41 — Three prohibitions, three different answers. No general RESTRICT atom.**

      Adopted as recommended, and the recommendation's own argument held up: each of the three
      dissolved into something else, which is why a catch-all would have been a fourth thing
      nobody needed.

      | Card | Prints | Is |
      |---|---|---|
      | Granite Magora | "your creatures don't take damage this turn" | `ABSORB` over all your creatures, with a duration |
      | Abyssal Tempora | "can only be eaten by blue cards" | not an effect at all — an eligibility rule |
      | Dan | "can't summon until end of turn after using this effect" | `PREVENT_SUMMON`, the one new thing |

      **Abyssal Tempora needed a field after all, and that is not a contradiction.** The rule
      lives in the legality code, as recommended; what the legality code cannot do is read *which*
      cards out of prose, so the parameter lives on the card as `eaten_by`. Q11 refused a per-card
      field for "a Fruit needs a Consumer" because that is true of every Fruit and a field would
      let one claim otherwise. This is the opposite case: it is true of exactly one Fruit.

      **It is a `where`, not a colour-or-type field.** The owner asked whether the property should
      carry a faction or a type; the answer is that `where` already says both, plus tribe, keyword
      and cost, so reusing it means no new vocabulary and a Harvester-only or Beetle-only Fruit
      works the day someone prints one. `null` on the other sixteen, stated either way so a
      restriction cannot be lost by omission, and **silent about side** — a Consumer may be the
      opponent's card and a restriction names a kind of card, never an owner.

      **`PREVENT_SUMMON` targets a card.** The summon step belongs to the Harvester, so
      `{select: "self"}` says *this Harvester cannot summon this turn*, which is what Dan means,
      and the atom stays card-targeted like every other. Kept narrow on purpose: one prohibition,
      one atom, generalise when a second card prohibits a second thing.

      **What it turned up:** `ABSORB` still cannot tell Bulwark Shieldfruit's *next* damage from
      Granite Magora's *all* damage — the new `duration` separates how long, not how many times.
      Raised as **Q55**.

      **One printed line changed.** Granite Magora's row now reads *"Absorb all damage to your
      creatures this turn"* rather than *"Your creatures don't take damage this turn."* Same rule,
      but Absorb has a glossary entry with a consequence the plain wording hides — absorbed damage
      does not count as damage taken — and a player who cannot see the word cannot look it up. The
      per-row drift test is what caught it.

- [x] **Q42 — Mobilize already said it. No `PUT_ON_TOP_OF_DECK` atom.**

      Adopted as recommended, and then further: the owner's instruction was to use the keyword if
      one already exists, and one does for **both** halves, not just the delayed one. Mobilize is
      "when you take this from the Observation it goes on top of your deck instead of into the
      Drained Zone" — which is the whole of what Rayguard Beetle's immediate clause says too. So
      the recommended `PUT_ON_TOP_OF_DECK` was not added. Two ways to say one thing is what the
      registry exists to prevent, and the registry had already spotted this itself: the notes on
      MOBILIZE and OBSERVE both said in 1a that these clauses *were* Mobilize written longhand.

      All three cards are now one shape:

      ```json
      {"effect": "GRANT_KEYWORD", "target": {"select": "next_acquired"},
       "params": {"keyword": "MOBILIZE", "duration": "END_OF_TURN"}}
      ```

      **`next_acquired` is the one addition** — a selector naming a card that does not exist yet,
      resolved when the acquisition happens. It is *acquired* rather than *bought* on purpose:
      Rayguard's Observe is free and still counts. That one word is what lets "the next card you
      acquire" be an ordinary grant instead of a new category of pending effect, which is the
      half of the recommendation that mattered.

      **Rayguard Beetle needs no back-reference.** The grant is placed *before* the Observe in the
      atom list, so it looks forward onto the card the Observe acquires. The other ordering would
      have needed an atom that reads what the atom before it did — Q43's problem, and not one
      worth borrowing to solve this one.

      **One reading, since confirmed by the owner.** Trunkswinging Prowler's grant is bounded to
      the turn although its text prints no bound, matching Valorheart Berries, which prints "this
      turn". An unbounded pending effect is exactly the bookkeeping no table would do, so the
      physical-playability constraint decided it and the owner ratified it.

- [x] **Q43 — A condition may sit on an atom. Three cards, three different mechanisms.**

      Adopted as recommended, and the recommendation's two pieces both landed: an optional
      `condition` on an atom, with the same grammar the effect already uses, and one new `select`
      value, `previous_target`, for the card an earlier atom resolved on.

      What the recommendation did not predict is that **only one of the three cards needed the
      back-reference**, which is the same shape Q41 had — one question, three mechanisms:

      | Card | Actually reads | Modelled as |
      |---|---|---|
      | Thunderhoove | the card the previous atom decayed | atom `condition` over `{select: "previous_target"}` |
      | Crowngourd | whether the Consumer triggered Conqueror this turn | atom `condition`, but over an ordinary event count |
      | Granite Magora | the card it just damaged | **no atom condition** — `ON_DAMAGE_DEALT` with an effect condition |

      **`where` was relaxed onto the unfiltered selectors**, and this is the change with the
      widest reach. The old rule forbade `where` anywhere except `one`/`all`/`exactly`/`up_to`.
      The honest rule is narrower: `of` and `side` are how candidates are *found*, so they belong
      to those four; `where` *narrows what was already picked out*, so it belongs anywhere except
      `none`, where nothing was picked. That one relaxation expresses both Thunderhoove's "was it
      a Mountain card" and Magora's "was the thing I damaged a Harvester", as `count_of` compared
      against 1 — **without** a new `matches` condition, which would have been a second way to
      say something `compare` already says. The schema's own note against a bespoke
      `stat_at_most` is the precedent.

      **`count_of_events` gained `keyword` and `by`.** Crowngourd forced both. `where` filters the
      card an event was *about* — Doralu's transformation counts cards bought at 7+ — and there
      was no way to name the card that *did* it, nor which keyword fired. `where: {has_keyword:
      "CONQUEROR"}` is the trap: a card that merely has Conqueror may have triggered anything.

      **Granite Magora changed rows.** The sheet had it in the once-per-turn column; nothing
      about "if this card damages Harvesters" is activated, so it is a trigger and prints under
      the ∞. Q30 settled that the frame's glyph outranks the column, and this is the second card
      to exercise it after Nobb Root-Induced's `Enter:`. **Worth a look at the frame** — if the
      printed glyph is the white (1), the reading is wrong and the clause means something else.

      A note for Phase 3, since it reads like a bug and is not: Magora now carries **two**
      `ON_DAMAGE_DEALT` effects, its own and Breakthrough's. They compose — Breakthrough is how a
      Magora that killed a creature reaches the Harvester in the first place, which then satisfies
      its own rider.

- [x] **Q44 — `chooser` on the selector. Whose cards and who picks are different questions.**

      Adopted exactly as recommended. `side` says whose cards are eligible; `chooser` says who
      points at one. Timid Megalodon is the only card in the set where they disagree — your
      effect, their creatures, their choice — which is the whole argument for a field rather than
      a special case: one word, and the two-context resolver 1c already built does the rest.

      Two constraints keep it from spreading:

      - **Omitted means the resolving player**, and no card writes `"resolver"` out. A default
        that is also spellable would be two ways to say one thing.
      - **Only on `one`, `exactly` and `up_to`.** `all` takes every match and nobody chooses
        anything, so a chooser there would be decoration.

      The `where: {zone: "field"}` on Megalodon's target is doing real work rather than restating
      the default: "one of his creatures **on the field**" excludes the ones already in hand or
      drained, and Q19's answer about where a Fruit goes will decide whether more effects need to
      say this out loud.

- [x] **Q45 — `GRANT_EFFECT`, and the split between an effect and a printed row.**

      Adopted as recommended. `GRANT_KEYWORD` hands out a flag; this hands out a whole triggered
      effect with a trigger, target and params of its own. Dan Root-Induced gives his Jungle
      creatures `Strike: +1/0/0`, and it is his entire payload — the argument for not deferring a
      one-card atom is that a Harvester which does nothing after transforming cannot be balanced
      in Phase 4.

      **What it forced was a schema split, and that is the part worth keeping.** The granted
      record is an `effect_shape`: the effect record *without* `text_key`. A text key is a claim
      on a printed row, and a granted effect has no row — the granting card's row prints it. The
      same split retired a hack next door: the canonical keyword expansions in
      `effect_shapes.json` are templates rather than rows, and the test that validates them had
      been injecting a placeholder text key to get them through. Now it validates them as what
      they are.

      **One transcription reading, and it changed a printed word.** The card says "your
      Forest-creatures". *Forest* is not a faction name anywhere in the game — Q17 settled the
      four as Jungle, Water, Mountain and Valley, with green/blue/red/yellow as the frame's
      colours. Dan is Jungle, and a Harvester buffing its own faction is the obvious design, so
      it is modelled as `{faction: "jungle"}` and the row now reads "your Jungle creatures". A
      player cannot look up a faction the game never names.

- [x] **Q46 — `ON_SUMMON`.**

      Adopted as recommended. Ricon's "each time you play a creature, Discard a card" is its only
      user today, but the summon step is one of the three things a turn is made of, and the
      trigger will be wanted again.

      Bare word, no parameter — a trigger fires for the events of the card carrying it, so "each
      time **you** play a creature" needs nothing said out loud. That keeps `ON_KEYWORD_TRIGGERED`
      the only parameterised trigger, which was Q40's whole point.

      The Discard half was already ratified in 1a: it is Drain over `zone: hand`, and 1a
      instructed that Ricon's text be rewritten to say so. Done — the row now reads "drain a card
      from your hand", which is also what makes it pass the drift test.

      **Cleared a stale marker while here.** Ricon Root-Induced carried a `$todo` saying its empty
      effect columns were "more likely a gap in the sheet than a card that does nothing. Check the
      frame." Q34 checked, and ruled the emptiness deliberate: the transformation's payload is the
      **deletion** of this very drawback. The note contradicted a closed ruling, so it is gone.

- [x] **Q55 — `ABSORB` gains `times`.**

      Adopted as recommended. Two optional caps on different axes: `amount` bounds how much of
      one hit is prevented, `times` how many hits are prevented at all. Both omitted mean
      unlimited, so Bulwark Shieldfruit says `times: 1` and Granite Magora says nothing.

      Without it Bulwark read as the far stronger card — a 3-cost Quick Fruit making its Consumer
      immune for a turn, rather than eating one hit. The rejected alternative, a duration value
      meaning "until it fires once", would have put a count inside the time axis and stopped
      composing with the two real durations.

- [x] **Q49 — X is the player's choice. Draw as many as you like, decay the same number.**

      The owner's ruling, and neither of the readings the question guessed at. **Decaying means
      the cards do not come back**, so the card sells depth for selection: draw as deep as you
      need and pay for it out of the same hand. Two uses, and they are opposite ends of a game —
      a last all-out attack that has to find exactly the right card, or a quiet turn spent
      slimming the bag so the cards you kept come round faster.

      That makes the printed card complete after all. Nothing says what X counts because **X is
      not a count** — every other X in the set is defined in its own sentence because every other
      X is a reading, and this one is a decision.

      **A fifth dynamic value, `choose`.** Q4 made any int on a card either a literal or one
      dynamic object; the four that existed all read the board, and this one asks the player.
      `min: 0` is written out because declining is a real option. No `max`: the card prints no
      cap, so what can actually be drawn is a legality question — the same division of labour
      that puts `eaten_by` on a Fruit and the eating rule in the legality code.

      **It makes Q29 load-bearing rather than convenient.** "A value binds once per resolution"
      was nearly free while every X was a board read: the second read would usually give the same
      answer. With a choice it is the rule that makes the card work at all, since two bindings
      would be two different numbers and "draw 5, decay 2" is not what the card says. Both
      mentions are written as the same expression and bound once, and a test pins that.

      Modelled on the exhaust row, where the sheet had it. Worth noting for Phase 4: exhausting
      forfeits the attack, so the all-out-attack use costs Apex Ibex's own 5 damage that turn.

- [x] **Q50 — Verdant Scalehunter's buff lasts until end of turn.**

      Adopted as recommended. A permanent, repeatable board buff on a 2-cost creature is not a
      card, and every other activated stat buff in the set states its expiry. The row now prints
      the duration rather than leaving it to be inferred.

      **`side: any`**, following the printed "all nearby cards" and Inferno Phoenix's precedent
      for the same phrase — a neighbouring enemy Symbiosis card is buffed too. That reads as a
      drawback and is arguably the point: Symbiosis is the mechanic named after mutual benefit,
      and it gives the mirror match a real question about where to stand.

- [x] **Q51 — Bronn's Shieldog is mandatory, and an effect brings its own summon legality.**

      The owner's ruling, and it dissolved the question rather than answering its three parts
      one at a time.

      **It is not an activation, so `quick` is not what it needed.** Quick says *when you may
      activate* — either player's turn, as a response. This effect sits on the **permanent** row,
      so nothing is activated and nothing may be declined: the Shieldog is summoned. A
      once-per-turn row would have been the optional version. That is the difference between the
      two glyphs doing real work, and it is why `quick` stays `false` on a card whose whole point
      is that it happens in the opponent's turn.

      Modelled as `PERMANENT` with `condition: {is_active_player: false}`, which is what "in your
      opponent's turn" means, and `SUMMON` with `duration: END_OF_TURN`, which is what "sacrifice
      it at the end of this turn" means. **No end-of-turn trigger was needed** — the expiry is
      the summon's lifetime, not a second effect waiting to fire. That was the third of the
      question's three gaps and it turned out not to be a gap.

      **The transcription worry was not a conflict.** Bronn's printed summon arrow points west
      while his effect summons in front, and the question assumed one of the two was stale. Both
      are right: the arrow governs his ordinary **Summon Step**, and the effect carries its own
      destination. Nothing needs re-reading off the frame.

      **The general rule, which is the part that outlives these two cards:** *an effect that says
      where a card goes is not bound by any summon arrow.* If a card's text names a destination,
      that destination is legal; only the tile being occupied stops it. A future card reading
      "may be played in front of your Harvester" works with no arrow there. Written into
      `rules_in_depth.md` with its two corollaries — an effect-summon does not consume your
      Summon Step, and a mandatory effect is not an offer.

      **Two open questions got sharper, and neither is new.** Q36 gains a better test case than
      Symbiosis: if the tile in front is occupied when the opponent's turn starts and frees up
      mid-turn, does the Shieldog appear then? Q20 stops being occasional — Bronn makes a token
      every opponent turn for the whole game, so whether a token reaches the Decay Zone decides
      whether that pile fills with cards nobody bought.

      **1a's outstanding instruction is finally carried out.** Sacrifice was ratified into
      deletion in 1a — it is Decay applied to your own card — with a note that Bronn Houndmaster
      be rewritten to say so. The row now reads "it decays at the end of that turn".

- [x] **Q52 — Ricon's attack drops to 0. Rayguard Beetle's blank Range cell is deliberate.**

      Two cards, two different answers, which is why the question kept them together.

      **Ricon: attack 1 → 0**, as recommended and for the owner's reason — it is the more
      intuitive card. His Range cell is blank, so the attack value was data he could never use:
      a stat that reads as a threat on the table and does nothing. Zero says what the card does.
      It also sharpens what he is. Base Ricon pays a card for every creature he plays and cannot
      attack at all; the Root-Induced form drops the drawback *and* gains a six-direction
      pattern, so the transformation goes from "cannot fight" to "fights from six sides", which
      is a much clearer payload than a +1 would have been.

      Not filed as a rebalance. Nothing about how the card plays changes, because an attack value
      with no range was already unusable — this is the data catching up with the frame.

      **Rayguard Beetle: the blank cell is correct as printed.** Its range is *borrowed* —
      "this creature may attack in range of your Beetles" — so there is nothing to print on it.
      The empty cell is the card working, not a gap in the sheet.

      **The borrowing itself moved to Q47**, because it needs the same missing primitive Temporal
      Shifter does: `in_range_of` takes an anchor (`self`, `consumer`, `event`) and neither card
      has one — both want the range projected by *a set of cards a selector picks out*. Q47 was
      already about that gap for a destination; it now covers attack legality too, which is the
      harder half, since a card whose geometry is a function of the board rather than a printed
      pattern is a genuinely new thing and has to interact with Q32's "an exhausted card projects
      no range".

- [x] **The green faction is Forest. Jungle and the colour words are both retired.**

      The owner's ruling, and the cards were right all along: Dan Root-Induced prints "your
      Forest-creatures", and Q16 already says the frame outranks the spreadsheet, which called it
      Jungle. Q17's half-answer stands otherwise — the landscape is the name, the colour is the
      rendering — but the landscape word for green is **Forest**.

      **This overturned a change I had made two questions earlier.** Q45 rewrote Dan
      Root-Induced's printed row from "your Forest-creatures" to "your Jungle creatures", on the
      grounds that a player cannot look up a faction the game never names. The reasoning was
      right and the direction was backwards: the fix was to name the faction Forest, not to
      rename the card.

      `faction: "jungle"` is now `"forest"` in the vocabulary, the schema, all 71 cards and every
      selector that filters on it; `provisions_jungle` is `provisions_forest`; `faction.forest.name`
      is "Forest". Both older words survive in one place only — the importer's `FACTIONS` and
      `FACTION_WORDS` maps, so that re-reading an old copy of the sheet still lands on the right
      word, the same way *Steppe* has mapped to Valley since 1d.

      **The colour goes with it.** Rules text never says "green cards"; it says Forest cards.
      Temporal Shifter was the last card printing a colour and now reads "your Forest cards". The
      colours are the frame's visual coding and nothing else.

- [x] **Q47 — `in_range_of` takes a selector. One change, two cards, two different uses.**

      Adopted as recommended, including the check it asked for first: **`in_range_of` does mean
      the same thing about a tile as about a card.** A card is in range when the tile it stands on
      is, so the tiles are the primary object and the card predicate is the derived one. There is
      no second geometry, which is what made the rest of the answer cheap.

      | Card | Prints | Wants |
      |---|---|---|
      | Temporal Shifter | "move to a tile in range of your Forest cards" | a destination inside that union |
      | Rayguard Beetle | "may attack in range of your Beetles" | its whole attack range, borrowed |

      `in_range_of` now takes an anchor **or a selector**, whose cards' ranges are unioned. Q32
      applies per lender: an exhausted Beetle projects no range and so lends none, which
      `rules_in_depth.md` had already used as its worked example of that rule before there was a
      card doing it.

      **`chosen_tile` gained a `where`, over its own two-predicate vocabulary.** Not the card
      `where`: a tile has no faction, keyword or cost, and reusing that one would let a card ask
      a tile whether it is exhausted. `tile_where` holds exactly the two geometric predicates,
      which are the two that mean anything about a tile. Only `chosen_tile` takes it — the other
      two locations each name a single tile, so there would be nothing to narrow.

      **`EXTEND_RANGE` for Rayguard**, as recommended: a permanent effect rather than a pattern.
      It **adds** the lent union to the card's own pattern instead of replacing it, so a card with
      no pattern ends up with exactly the lent one and a card that had one would keep it. That is
      what makes the empty Range cell (Q52) come out right rather than needing a special case.

      With this the import group is down to Q48 alone.

- [x] **Q48 — `any_of` is the OR, and `is_self` is the card that is its own target.**

      Not as recommended, and the owner's design intent is why. The question's fallback was that
      the base form is simply the weaker card and should be re-worded to `and/or` — a text change
      instead of a model change. The owner rules the opposite: **base Butch whirls one, and
      Root-Induced whirls one or two**, and that difference is the whole reason the
      transformation is worth taking. So the exclusivity is the card, and it has to live in the
      data rather than only in the printed sentence.

      **The recommendation's "easy half" was not easy.** Modelling `and/or` as two `up_to: 1`
      atoms needs a selector whose candidate set is exactly the owning card, and there was none:
      `select: "self"` names that card but is mandatory — it cannot be declined, so it cannot be
      the optional half of "and/or" — and no predicate identified the owner, since `nearby` and
      `in_range_of` both *exclude* their anchor. Both halves needed something, not just the base
      form.

      Two additions, each answering a different half:

      - **`any_of` inside `where`** — the OR 1c deferred, spelled like the condition grammar's
        existing `any_of` so it is one idea in two places rather than a new one. "Butch or a card
        in range" is two **disjoint** candidate sets, which no amount of ANDing joins.
      - **`is_self` as a predicate** — the owning card as something a filter narrows *to*, rather
        than a mode that selects it. That is the piece that lets `up_to` make it optional.

      **Rejected: `include_self: true`**, which the question recommended. It widens where every
      other member of `where` narrows, which reads wrong on a line people scan quickly; and it
      still would not have given the Root-Induced form its optional self, so it solved the
      smaller half of the problem and left the larger one.

      **The two-atom split is load-bearing, not stylistic.** `up_to: 2` over the union would let
      Root-Induced whirl *two cards in range*, which the card does not say. One slot per
      candidate set is what makes it "one of each, either or both". The base form's `exactly: 1`
      over the union is what makes it "one, not both", so the exclusivity costs no extra rule.

      One thing deliberately not enforced: the owner describes the Root-Induced form as 1–2
      targets, but both effects are once-per-turn activations, so choosing zero is the same as
      not activating. The floor of 1 is descriptive, and an engine that checked it would be
      forbidding something a player can do anyway by doing nothing.

      **`is_self` and `select: "self"` are close enough that someone will try to collapse them**,
      so the distinction is written into `effect-model.md` and pinned by a test: the first is a
      filter and can be optional or combined, the second is always exactly one card and can be
      neither.

      With this **every 1d import stub is modelled** and no card in the set carries a `$todo`.

- [x] **Doubling is idempotent. `repeat` states, it does not multiply.**

      Left open on Thunderstorm Behemoth's card since 1b and marked a Phase 3 chain question:
      with two Behemoths on the field, do Symbiosis effects resolve four times or twice? The
      owner rules **twice**. The card says Symbiosis effects trigger twice, and a second card
      saying the same thing does not say something bigger.

      So `repeat` is a **state the effect asserts**, not a multiplier that composes. That
      overturns a note that had been sitting in the registry since 1c — *"composition is by
      nesting: two doublers on one effect are four resolutions, which is what resolve-N-times
      buys by not special-casing"* — which was a general claim made from the shape rather than
      from a card. The card's own sentence is the better authority.

      Nothing in the set is affected: the Aedyn holds one Behemoth. The rule matters for the
      shape, not for this card.

      **Deliberately undecided:** what happens when a suppressor (`repeat: 0`) and a doubler
      (`repeat: 2`) name the same keyword. Nothing in the set does — Crimson Nightstalker
      suppresses Lie in Wait, Behemoth doubles Symbiosis — so no rule was invented for it. The
      obvious answer if a card ever needs one is that suppression wins, since "doesn't trigger"
      is absolute, but that is a guess and is recorded as one.

- [x] **`MODIFY_EFFECT` states a duration. Crimson Nightstalker did not work without one.**

      Not a refinement — a card that was broken as modelled. `repeat: 0` said Lie in Wait
      resolves zero times and said nothing about when that stops, so one Nightstalker exhausting
      once turned the keyword off **for the rest of the game, for both players**. Three copies of
      it are in the Aedyn and four cards carry Lie in Wait, so it was not a corner case.

      It hid behind the other three users, all **permanent auras** — Thunderstorm Behemoth and
      both Eery forms — where the effect's own permanence carries the duration and the question
      never arises. A one-shot that changes a lasting state is what exposes it, and there is
      exactly one.

      `duration` is now required, as it already was on `MODIFY_STATS` and `GRANT_KEYWORD`: a
      change with an unstated end is the bug, not the default. Nightstalker is `END_OF_TURN`; the
      three auras are `PERMANENT`.

- [x] **Thunderstorm Behemoth doubles YOUR Symbiosis effects. The text changed, not the data.**

      The `side: own` reading has stood unconfirmed since 1b, next to a printed row saying "all"
      — the card and the data disagreeing, which is the drift Q7 exists to prevent, in the one
      form the keyword test cannot catch. The owner ratified `own` and the row now reads **"Double
      your Symbiosis effects."**

      **The distinction from Verdant Scalehunter is geometry**, which is what makes this a rule
      rather than a preference. Q50 read that card's "all nearby cards with Symbiosis" as `any`,
      buffing an adjacent enemy included — but *nearby* is eight tiles, so who gets hit is a
      positional trade-off the player chooses by where they stand. Behemoth's has no geometry at
      all: board-wide and unconditional, `any` would not pose a decision, it would tax the card
      whenever the opponent happened to be holding Symbiosis cards out of the same shared Aedyn.
      That is variance the player cannot act on, and the design frame asks cards to reward
      decisions.

      **Eery keeps `any`**, ruled alongside this one. Both Eery forms are the same shape as
      Behemoth — a board-wide permanent keyword-doubler — and they double *everyone's* Lie in
      Wait. So the two cards differ, on purpose.

      **Which turns out to leave the set with one rule and no exceptions: the printed text
      decides `side`.** "Your X" is `own`, an unqualified "all" or "a card" is `any`, "your
      opponent's" is `enemy`. Checking all 71 cards after the fact, every atom in the set already
      obeyed it — Behemoth was the *only* card whose text and data disagreed, which is exactly
      why fixing the text rather than the data was the right call. It bought a rule instead of
      an exception, and a test now pins it.

      The geometry argument above is still the reason Behemoth is *designed* as "your" rather
      than "all". It is not the modelling rule; the text is.

---

## Closed in Phase 2 — the protocol spec

Five questions closed here, and every one of them because the **state schema had to hold the
answer**. A zone a spent Fruit goes to, a zone a token may never be in, a flag Lie in Wait reads,
a chain that can be responded to, a selector that decides how wide a wipe is — none of these could
be left open by a document whose job is to say what a game looks like at a moment.

- [x] **Q19 — a spent Fruit goes to its owner's Drained Zone.**

      As recommended. Venomplum, Aquagem and Enigma Berries each print a separate `(Decay):`
      clause, which is only worth printing if decaying is the *opt-in* — a bigger payoff bought
      by giving the card up for good. Draining by default is what makes those three clauses mean
      something, and it keeps an expensive Fruit a reusable engine piece rather than a one-shot.

      It also keeps one rule for the whole zone system rather than a Fruit exception: a card
      leaves play by draining unless something says decay, exactly as a creature does.

- [x] **Q20 — a token ceases to exist and enters no zone.**

      As recommended, and Q51 is what makes it matter: Bronn summons a Shieldog **every opponent
      turn, for the whole game**. A token that reached the Decay Zone would leave twenty of them
      in it by the late game, and every "let a drained card decay" and every count over the pile
      would have to step around cards that were never bought and never drawn.

      This is a **schema constraint, not only a rule**. A token has no owner's deck to return to
      and no pile it belongs in, so `type: "token"` may only ever hold `zone: "field"`, and
      `state.json` says so — a token anywhere else fails validation rather than being caught by a
      rule nobody wrote down.

- [x] **Q21 — Jump, Swap and Teleport are *Moved by Effect*. Fly is not.**

      Teleport was the one the rules never stated, and it is *Moved by Effect* like the other
      two. The line is not about distance or about crossing occupied tiles: it is about **who
      decided**. Fly changes what an ordinary move may pass over, and the move is still the
      card's own Movement Step; Jump, Swap and Teleport all put a card somewhere because an
      effect said so.

      Lie in Wait keys off this, so an instance carries `moved_by_effect_this_turn` in the state
      snapshot — a flag that has to exist somewhere, and would otherwise have been re-derived
      from the action log every time it was asked for.

- [x] **Q22, in part — a Fruit may be eaten in response to its Consumer dying.**

      Answered by the chain, without a rule of its own: **a chain resolves from the back**, so a
      Quick effect added after the lethal one resolves before it. If the order allows the
      response to be added, it works; if it does not, it does not. That is the general mechanism
      doing its job, and inventing a "may respond to death" rule would have been a second way to
      say the same thing.

      **Q22 stays open** on its other half — chaining several Fruits onto one Consumer at once.
      That one is about ordering and simultaneity rather than legality, and it wants Q23's
      priority windows first.

- [x] **Q35 — Inferno Phoenix drains creatures, not cards.**

      `of: "card"` becomes `of: "creature"`, and the `type_not: "harvester"` predicate goes with
      it: the Harvester is not a creature (`rules_overview.md`), so the exclusion stops being
      something the card has to say.

      Worth recording precisely, because the reason given and the effect are different things.
      The Harvester was **already** excluded by that predicate, so the card as modelled was never
      the automatic win it looked like. What the ruling actually removes from the sweep is
      **tokens and attached Fruits** — the wider reading 1c flagged and left to this question.

      One consequence is forced rather than chosen: a Fruit set on a creature the wipe drains
      goes with its Consumer. It has nothing left to sit on. That is a property of the board, not
      of the Phoenix, and it holds for any effect that removes a Consumer.

      A `fix(cards)` commit rather than `balance(cards)`: this corrects a selector that was wider
      than the card meant, it does not retune a card that worked.

---

## Closed in Phase 2 — the chain

The two questions Phase 3 could not start without. Both were answered together because the second
turned out to be a special case of the first, and the recommendation was built from Yu-Gi-Oh's
chain — taking its structure, and rejecting the parts that exist to support a card pool this game
does not have.

- [x] **Q23 — Chain priority windows.** Yu-Gi-Oh's chain, sized to the cards that use it.

      **What the set actually asks for, counted before anything was decided:** three effects in
      the whole First Set can respond to anything — Bulwark Shieldfruit, Fire Berries and Vortex
      Bloom, all Fruits, all `(Quick)` — and **all three are answers to a Strike.** Seventeen more
      effects fire off a board event. That is the entire job. Every ruling below is sized to it,
      and the sizing is the decision: a chain built for a game with a face-down trap zone would
      have cost the same to design and far more to play.

      **The structure is Yu-Gi-Oh's, and most of it was already here.** Resolve from the back;
      links; costs and targets locked at activation (Q5 had already gone further than YGO, since
      an effect with no legal target is not activatable at all); two speeds, which is exactly
      Spell Speed 1 versus 2; triggers forming a new chain after the current one resolves, which
      is the checkpoint transformation already used. What was missing was only the window rule and
      what happens when the board moves under a locked target.

      **What was deliberately not taken from Yu-Gi-Oh:**

      - **A third speed.** No card responds to a response. Skipped permanently rather than
        reserved, because a tier nobody needs still has to be explained to every player.
      - **Face-down responses.** There is no set zone, so the only unknown is whether the opponent
        holds one of three Fruits — and after Phase 2 their hand is a count, not a mystery. The
        chain here is a timing rule, not a bluffing game, and the priority machinery YGO needs to
        support bluffing would be pure overhead.

      **The rulings**, all of which are now in
      [`rules_in_depth.md`](../shared/docs/rules_in_depth.md):

      1. **Only Quick effects may join a chain.** A normal effect starts one and never joins one.
         Without this, `(Quick)` would mean only "in the opponent's turn" while every other effect
         kept full response rights in your own — three cards pay for that word on their frame. It
         costs the turn player something real: you cannot hold a normal effect back to see the
         answer and then commit. You could always have activated it first.
      2. **A window per link.** Adding a link opens a window; the **active player** is asked
         first, then the other; adding another link opens a new window on top. The chain resolves
         when a window completes with nobody adding.
      3. **Either player may chain, including to their own link.** Taken from YGO against the
         original recommendation, which had proposed offering only the opponent. It is what makes
         eating Fire Berries and then chaining Bulwark Shieldfruit onto it legal, and that is the
         intended way to stack answers.
      4. **The active player is asked first**, which is the same rule as the trigger ordering
         below. One principle used twice rather than two rules — and it is the half of ruling 2
         that only became a question once 3 was answered, since "the offered player declines"
         stops naming anybody once both are offered.
      5. **Buying is not a link.** It is not an effect, so nothing responds to it and it cannot
         happen while a chain is open.
      6. **Locked targets can go stale.** At resolution, missing targets are skipped; if every
         target is gone the link does nothing; the price is never refunded. This is what makes
         Vortex Bloom worth 1 Root — whirl the defender and the attacker's printed pattern no
         longer reaches it.
      7. **Triggers wait for the chain to empty**, then go on together as a new chain with its
         own windows, then the state-based checks run, then the whole cycle repeats until nothing
         changes. The loop is load-bearing rather than defensive: Turtle Lion watches Lie in Wait
         fire and both Doralu forms watch Conqueror, so a trigger firing is routinely what fires
         the next one.
      8. **Simultaneous triggers: the active player's go on first, and each player orders their
         own.** Two Lie in Wait creatures seeing the same enemy step into range is an ordinary
         board state, and which fires first can decide whether the second still has a target.
      9. **A window with no legal response is not a window.** Engine-side and invisible at a
         table — nobody offers a response to an opponent holding no Quick Fruit. It is what stops
         Phase 6 from acquiring a decision point after every single move.

      **It cost the protocol exactly one addition**, which is the useful measurement. Phase 2 had
      reserved `pending.chain`, `pending.decision` and `pending.priority` without knowing the
      answer, and the window rule needed none of them changed: `priority` next to `active_player`
      already says which half of a window is open, and a link arriving is what opens the next.
      What was **not** foreseen is ruling 8 — ordering simultaneous triggers is a *player
      decision*, so the pool has to exist in the state while they decide. Hence `pending.triggers`
      and the `ORDER_TRIGGERS` decision kind, answered by `CHOOSE` with an `order` in one shot
      rather than one pick at a time.

- [x] **Q22 — Chaining several Fruits onto one Consumer.**

      Answered by Q23 rather than beside it, which is why it was worth waiting: **each Fruit is
      its own link**, so the ordinary rule applies and the last one eaten resolves first. No Fruit
      exception and no second ordering rule.

      The consequence is the part to sign off on, because it surprises people: a Fruit added later
      **cannot** see what an earlier one did, while the earlier one sees the later one's result.
      If Fire Berries' +2 attack is to be counted by something, that something goes on the chain
      *before* the Berries. That is LIFO doing what LIFO does, and the alternative — Fruits
      resolving in the order they were eaten — would have been a second ordering rule that
      contradicts the one printed in the overview.

      Two Fruits changing the same stat both apply and the changes **add**. No cap, no "most
      recent wins"; `modifiers` on an instance is a list for this reason.

      The other two halves closed earlier, in Phase 2: a Fruit may be eaten in response to its
      Consumer dying (the chain resolving from the back already gives it), and a Fruit on the
      opponent's card was ruled in `rules_overview.md`. Ruling 1 above narrows the first of those
      — only a `(Quick)` Fruit can actually make that response.

---

## Closed in Phase 3 — before the engine

The last three engine rules, answered before a line of `legal_actions` was written rather than
discovered while writing it. Group C of the open list is now empty.

- [x] **Q36 — A condition is read continuously if it is static, and at activation if it is not.**

      As recommended. The split is by whether anybody is *choosing*: a permanent effect that
      grants something is on while its condition holds and off the moment it stops, while an
      activated effect is judged against the board in front of the player when they use it. The
      state-based check after a chain resolves is the reconciliation point — the same checkpoint
      transformation already uses, so this adds no new moment to the turn.

      **Q23 landed between the recommendation and the answer, and sharpened it.** The chain locks
      an effect's price and targets when it goes on the chain; its condition locks in the same
      instant. So a condition that lapses mid-chain does **not** undo the activation — a stale
      *target* is skipped, a lapsed *condition* is not rechecked. The alternative would make every
      response a way to cancel an activation outright, which is a far bigger card than anything in
      the set, and none of the three Quick Fruits was priced to be it.

      **Bronn's Shieldog is the case that costs something**, and it was accepted with the cost
      visible. The token needs the tile in front of Bronn free, so an opponent who vacates that
      tile mid-turn hands Bronn a blocker at that moment. That is real bookkeeping falling on the
      player who is not choosing — but the alternative, checking only at the start of a turn,
      makes the same effect fire or not depending on an instant nobody can point at on the board.
      Continuous is the rule a table can actually follow, even when it is the rule a table
      occasionally forgets.

- [x] **Q37 — Breakthrough measures excess against REMAINING HP. Recommendation rejected.**

      The recommendation was to keep maximum HP, and the owner overruled it. Excess is damage
      beyond the target's current maximum **less the damage already marked on it**.

      This reverses the consequence entirely. Under the old reading a pre-damaged creature leaked
      *less*, so chipping a wall made it a better wall — which is backwards as a piece of
      intuition, and the reason the question was raised at all. Now softening a wall makes it a
      worse wall: chip a 3 HP creature for 2 and a 5-attack Breakthrough creature spills 4 instead
      of 2.

      **What stops it becoming the every-turn Harvester clock the recommendation feared is the End
      Phase, not the arithmetic.** Creature damage clears every turn, so the softening and the
      breakthrough must happen in the *same* turn and cost two attackers — one of which spends its
      Strike on a creature it does not kill. The combo is a turn's worth of setup for a burst, not
      a standing threat.

      Flagged for Phase 4 regardless, and the owner said so when ruling: three cards carry
      Breakthrough, and Granite Magora grows permanently every time it reaches a Harvester, so it
      is the one that compounds.

      The query vocabulary is untouched — `value_of: excess_damage` was always the number the
      damage event carries, and only what the event computes has changed.

- [x] **Q38 — Taunt is computed over legal targets, and two of them lock the attacker.**

      Modelled on Solar Flare Dragon: two of them and you cannot attack at all. Neither half of
      the recommendation survived, and the version that replaced it is better because it makes
      **position and reach** the counterplay rather than a tie-break rule.

      The order is: work out the attacker's legal targets first — pattern, the nearest card *in
      each direction*, Shoot High, friendly fire off — and only then apply Taunt. One Taunt among
      them must be the target; **two or more and the attacker cannot strike at all**; none and the
      choice is free. Taunt never makes attacking mandatory, so declining is always legal.

      Everything interesting falls out of that order rather than out of further rules:

      - **Two Taunt creatures in a line lock nothing**, because the far one is behind the near one
        and was never a legal target. This is the case the owner raised, and it is the reason
        Taunt had to be defined over legal targets rather than over range.
      - **Two in different directions lock everything.** Left and right, or front and side.
      - **Shoot High becomes a liability**, which is the consequence worth the whole ruling: it
        makes the card behind a legal target too, so a line of two Taunt creatures locks a Shoot
        High attacker that an ordinary attacker would have struck straight through. A keyword that
        was otherwise pure upside now has a board state it is worse on.
      - **Longer reach is easier to lock**, because it sees more legal targets. The narrow
        attacker keeps swinging.

      **An exhausted card still Taunts**, ruled here rather than left to be discovered. Q32 says an
      exhausted card projects no *range*; being a target is not projecting anything, and a tapped
      body is still the obvious thing to hit. One rule instead of a rule with an exception.

      Not hypothetical in any sense: Chomper is a starter and Bronn's Shieldog is summoned every
      opponent turn, so a Chomper walking up to a Shieldog is an ordinary board.

---

## Closed in Phase 3 — while writing the engine

- [x] **Q56 — Protocol 2.1. Three things the state could not write down.**

      Not a rules question. Every rule Phase 3 needed was already answered, exactly as the roadmap
      claimed — what was missing was somewhere in `state.json` to *record* three of the answers.
      Found by reading the schema against the card set before writing `legal_actions`, which is
      where they were cheapest to find.

      **1. A chain link could only be an effect.** `$defs/frame` was `{source, effect_index}`, and
      `rules_overview.md` lists moving, summoning and striking as chain starters beside effects
      while `rules_in_depth.md` says in as many words that *a Strike is one link*. So the one link
      the set's three Quick Fruits exist to answer — all three respond to a Strike — was the one
      link the schema could not hold. `state_strike_response.json` had papered over it with
      `effect_index: 0`, which is the Supersonic Beetle's SWAP activation; the fixture's own
      comment called it the Strike.

      **A frame therefore carries a `kind`:** `EFFECT`, `MOVE`, `SUMMON` or `STRIKE`, with
      `effect_index` on the first, `path` on the second and `tile` on the third — the same rule
      the card schema applies to `role` and `count`, that a field meaning something on one member
      of a union may appear only on that member. A Strike needs no field of its own: its defender
      is a locked target, so it rides in `chosen_targets` and goes stale like any other (Q23
      ruling 6), which is precisely how Vortex Bloom is meant to beat it.

      **The alternative considered and rejected** was a second field, `pending.action`, holding
      the action beneath an effects-only chain. It is sound — only a Quick effect may join a
      chain, so an action link is always the bottom and there is never more than one — and it
      would have been purely additive. It was rejected because it makes *resolve from the back*
      into two rules, one for the chain and one for what sits under it, to save a discriminator
      on a record that already has five optional fields.

      **2. Four atoms with a duration had nowhere to live.** `$defs/modifier` had slots for
      stats, a keyword, an effect and an extended range. It had none for `ABSORB` (Granite
      Magora's damage shield, Bulwark Shieldfruit's one-shot), `EXTRA_ATTACKS` (Doralu handing a
      second swing to the creature that just triggered Conqueror), `PREVENT_SUMMON` (Dan) or
      `MODIFY_EFFECT` (Crimson Nightstalker's `repeat: 0`) — all four of which the cards print
      with a duration, and all four of which an engine has to write down somewhere.

      The reason the gap survived Phase 2 is worth recording, because it is the same reason it is
      now small: **a `PERMANENT` effect is not stored at all.** Q36 made a static effect
      continuously true, so Apex Ibex's Breakthrough grant, Thunderstorm Behemoth's doubling,
      Rayguard Beetle's borrowed range and Inferno Phoenix's extra attacks are *derived* every
      time the board is read, and never become modifiers. Only the activated and triggered ones
      persist — which is four atoms, not fourteen.

      `absorb` is the one that needed a record rather than a value: a one-shot shield has to
      remember it has been spent, so it carries `used` beside the optional `amount` and `times`.
      An omitted `amount` still means all of it, which is what Q41 already decided.

      **3. Nothing said whether a card had moved or struck.** `steps_used` is per *player* — it
      says the Movement Step has been taken, not which cards took it — so the state as written let
      a creature walk its full movement and then walk it again, and strike as many times as its
      controller cared to. That the `EXTRA_ATTACKS` keyword exists is what says the base is one
      strike rather than unlimited. So an instance on the field now carries `moved_this_turn` and
      `attacks_used`, alongside the other field-only properties and forbidden off the field like
      the rest of them.

      **Two more fields joined 2.1 while the engine was being written**, and both are the same
      kind of gap — somewhere to keep an answer:

      - **`frame.choices` and `frame.repeats_left`.** Q23 locks a link's targets when it is
        added, so the answers have to live on the frame; and Q2 makes a doubled effect **two
        resolutions** whose second reads the board again, which cannot be one frame run twice
        with one set of answers. So a link that still owes a repetition creates the next frame as
        it finishes, and that one is asked its own questions against the board the first left
        behind. Q2's re-read then falls out instead of being arranged.
      - **`frame.event`.** A triggered effect waits in `pending.triggers` until the chain empties,
        so what the trigger was *about* has to survive in the state rather than in a local
        variable. Coralwhipper's `Strike: Exhaust the attacked creature` names a defender that was
        decided a chain ago.

      **And one clarification with no field behind it:** `pending.priority` now says in the schema
      what the engine relies on — null with a non-empty `chain` means the chain is *resolving*.
      Only a player's own action ever sets priority, so a link the engine adds during a resolution
      opens no window, and that one sentence is what removes the need for a `resolving` flag.

      **The version moved to `2.1`**, and `action.json` moved with it despite nothing in it
      changing: the eleven action types were already complete, because this was a gap in how the
      state records what an action *did*, not in what a player may *do*. One number naming two
      contracts is the failure the `const` exists to prevent, so both files carry the new one and
      `protocol.gd` was regenerated — hard rule 5's Python test and GDScript type check, in one
      commit.

- [x] **A keyword printed as a bare word had no effect behind it, and a printed row did not
      count as having its keyword.** Two halves of one sentence in `effect-model.md`, and the
      engine had implemented neither.

      *“`keywords: [...]` — the bare word. The card gains the keyword's canonical effect from
      `effect_shapes.json`.”* Nothing read that file. So Chomper's printed **Conqueror** was a
      word on a frame with nothing behind it, Mountain Imp's **Breakthrough** spilled nothing, and
      the seven shapes 1c wrote to prove its exit criterion were proving it to nobody. Found by
      the Breakthrough test rather than by reading, which is the argument for writing the tests
      the roadmap named rather than the tests the code suggests.

      The other half is the same sentence read backwards. *“A keyword printed **with** an effect
      after it is written out as an effect record carrying that keyword's trigger”* — and the card
      does not repeat the word in `keywords`, because the row **is** the keyword. So Craxolobster
      answered `has_keyword: LIE_IN_WAIT` with *no*, and Coral Koi-Dragon, whose entire printed
      text is firing somebody else's Lie in Wait, had nothing in the set to fire. Eery's doubler
      and Crimson Nightstalker's suppressor were looking at the same empty board.

      **Fixed by giving a card one effect list and one keyword set, each with one owner.**
      `effective.all_effects` numbers printed rows, then the canonical shapes of bare keywords,
      then granted effects; `effective.keywords` unions printed words, words implied by a printed
      row's trigger, stored grants and live auras. Three call sites had been building the first of
      those by hand and disagreeing about the second.

      Recorded here rather than as a fresh question because nothing was decided: the effect model
      already said both things, in one paragraph, and the engine simply had not done them.

- [x] **Q57 — Jump is one move, and the landing is free.** Owner's ruling.

      The printed sentence is *“this card can move onto one of your own unexhausted cards and then
      into that card's attack range, landing only on a free tile. It may move over other cards.”*
      The registry had flagged the occupied-tile half as open since 1a, and the engine met it
      immediately: read as a walk plus a hop, both paid for, Jump is **unusable on the only
      Harvester that prints it** — Nobb has one movement point and would need two.

      **Three rulings, and the third is the one that shapes the other two:**

      1. **Moving onto the friendly card is the whole permission.** An occupied tile is otherwise
         closed; Jump opens exactly one, your own side's and unexhausted. Reaching it costs
         movement points like any other move.
      2. **The hop into that card's range is free.** No second cost, no second point.
      3. **It is one move in the Movement Step, never two.** *“A two-step movement would be too
         complicated, since you would also have to be able to undo it if you can't jump”* — a
         player who moved onto a friendly card and found every tile in its range occupied would
         need the move back, and a rule that needs an undo is not a rule a table follows. So the
         engine only ever offers a jump that can complete.

      **Why it is cheap rather than expensive**, which is where the earlier recommendation had it
      backwards: *“Jump should be a mobile frog-like attribute to move freely on the board.”* The
      keyword is mobility, not a manoeuvre saved up for. Phase 4 measuring “is Jump taken too
      often” was the wrong question — being taken often is the point.

      **For Phase 5:** the client should draw a jump differently from an ordinary move, since one
      is Moved by Effect and the other is not, and a player needs to see which they are about to
      take before a Lie in Wait tells them.

- [x] **Q58 — A token is a sub-category of creature.** Owner's ruling.

      Raised by the engine, which had implemented the opposite. `of` and the `type` predicate
      share one flat vocabulary in which `creature` and `token` are different words, and the
      literal reading of a flat enum is that they are siblings — so Inferno Phoenix's wipe over
      *enemy creatures* left a Shieldog standing, Venomous could not kill one, and Lie in Wait
      did not see one step into range. Flagged for Phase 4 as “watch this” rather than fixed,
      which was the wrong call: it was a rules question wearing a vocabulary's clothes.

      **A token is a creature.** Everything that asks about creatures means tokens too.

      The `type` field still keeps `token` as its own word, and that is not a contradiction. A
      token really is different — created rather than drawn, never bought, never in a bag, and it
      enters no zone at all when it leaves the field (Q20). The difference is in **where it comes
      from and where it goes**, not in what it is standing on a tile. `of: token` remains the
      narrower word for a card that means only tokens; nothing in the set currently does.

      **Sharpest consequence:** Bronn's Shieldog is now caught by board wipes. Given that Bronn
      makes one every opponent turn for the whole game, a wipe that could not touch it was
      quietly making Bronn the best Harvester against exactly the cards meant to punish a wide
      board.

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

- [x] **Coral Koi-Dragon loses Fly, keeps Shoot High.**

      The 2026-08 stat pass rewrote the sheet's permanent-effect cell from `Fly, Shoot High` to
      `Shoot High` alone. An 8-cost 3/8/2 that both shot over units *and* moved over them had no
      board-position counterplay at all; with Shoot High only, its reach is unchanged but it can
      once again be walled off.

      No measured effect yet; Phase 7 telemetry does not exist.

- [x] **Inferno Phoenix: drain 3 nearby Symbiosis creatures, drain all enemy cards.**

      Was "exhaust 3 nearby Symbiosis cards, exhaust all enemy creatures". Both halves changed.

      **Why not exhaust-the-enemy:** a 6-cost permanent that shuts down the enemy board every
      turn for a price that refunds itself — the three tapped creatures untap at your own End
      Phase, and you were not attacking with them on a wipe turn anyway — is a lock rather than a
      card.

      **Why draining the cost fixes it:** the price is now permanent and self-limiting. It eats
      the Symbiosis creatures that power the Phoenix's own "attack once for each nearby Symbiosis
      card", so using it weakens the card that used it. A haymaker you assemble for, not a
      per-turn engine.

      **Why draining the enemy board is nonetheless fair at that price:** compare Abyssal Tempora,
      a 7-cost Fruit that drains *all* creatures including yours, one-shot. The Phoenix hits one
      side but pays three of its own creatures and needs three nearby Symbiosis creatures to
      exist in the first place.

      The cost may be paid with **either side's** nearby Symbiosis creatures, which is the sharp
      bit: draining an enemy Symbiosis creature both pays the price and removes a card before the
      wipe resolves. It also gives the Symbiosis mirror a genuine dilemma about parking Symbiosis
      creatures near an opposing Phoenix.

      No measured effect yet; Phase 7 telemetry does not exist.

      **Narrowed by Q35 in Phase 2** to *all enemy creatures*, which is what "cards" had been
      standing in for: tokens and attached Fruits were never meant to be in the sweep. The
      balance argument above is unaffected — it was always about the enemy board.


## Closed in Phase 4 — tooling

- [x] **Q54 — Where does the card renderer live?** **A Godot scene, built from the card
      JSON.**

      The deciding argument is not reuse, it is that the client has to draw a card anyway. The
      choice was never "a Godot scene or a build-time tool"; it was **one implementation or two**,
      because a build-time renderer gets rebuilt in Godot at Phase 5 regardless. The frame is the
      owner's own artwork, and rebuilding it twice in two languages is the expensive outcome.

      This looks like a violation of hard rule 1 and is not: laying out a card record is
      *presentation*. The scene reads a card and decides nothing.

      **One part of it is derived, and that is the part to be careful with.** Which of the three
      frame rows an effect prints in is not stored -- it is derived from the effect's trigger and
      its price (Q30, with Q39's decay glyph in the third row beside exhaust), and
      `engine/tools/export_cards.py` already derives it in Python. A second derivation in GDScript
      is the same hazard `protocol.gd` exists to remove, and it takes the same answer: **generate
      it, or pin the two against each other with a test.** Precomputing the row into the card JSON
      was rejected -- it would store something derived, which is the rule the board already keeps
      ("the board is derived, not stored").

      **The locale needs a build step.** The scene resolves `name_key` and `text_key`, and Godot
      has its own translation format -- already in `.gitignore` as `*.translation`. So
      `shared/locales/*.json` gains a generator into Godot resources: one source, two consumers,
      the same shape as `keywords.md` and `protocol.gd`.

      **What it costs:** the renderer cannot exist before Phase 5, so a card face is still edited
      by hand until then. That was accepted with the decision. If a Phase 7 balance pass makes
      reprinting urgent first, the fallback is compositing the owner's exported PNG layers -- the
      cheapest of the three options and the one that keeps the artwork exactly as drawn.

      **What was already ready:** cost, faction, type, name, the border arrows, stats, keywords,
      art filename, the glyph per effect row, and since the text split one string per printed row.
      A card that still carries a card-level `text_key` is not print-ready, which gives the
      renderer an exact filter for free.

      Two details for whoever builds it: the third row needs **two glyphs**, turn arrow and decay,
      and `(Quick)` is still printed as a word where it probably wants a symbol.


---

## Closed in Phase 5 — the client's first playtest

Both of these came out of the same session: the owner played the client, and the two things that
were wrong with it were rules rather than rendering.

- [x] **Q59 — a Step is ENTERED, not merely finished. `BEGIN_STEP` replaces `END_STEP`.**

      Owner's ruling, and the rules change is the point rather than a side effect of a UI one.

      The complaint was that a mis-drag on the board took a Step nobody meant to take. Under the
      old model there was no action that *began* a Step -- you began one by acting, and the
      engine read which Step was under way off the board (a card that had moved said Movement was
      open). So the first thing a player did with a card was also the thing that committed them
      to the Step, with no moment in between in which to change their mind.

      Now: `BEGIN_STEP` enters a Step, and nothing on the board is legal until one has been
      entered. Entering the next leaves the current one. **A Step is spent by being entered**, so
      the three are still any order and each once, with *once* counting having been in the Step.

      **`END_STEP` is gone rather than kept alongside.** With `BEGIN_STEP` doing the leaving,
      the only thing ending a Step on its own could do is lock a player out of it for nothing --
      a trap on the board, and in Phase 6 an index in the mask that no policy should ever pick.
      The action count is unchanged at eleven.

      **What this bought that is not about the UI:** `legal.open_step()` used to infer the open
      Step from `moved_this_turn` and its two siblings, which cannot tell a Step somebody entered
      from an effect that pushed a card during Preparation. `player.open_step` says it outright
      (protocol 2.3), and `client/ui/steps.gd` stopped having to read it out of the SHAPE of
      `legal` -- the inference step 9a was built around, which was correct and was never
      something a client should have had to do.

      **Preparation keeps its activations and its buying.** Only the three Steps are gated. Root
      is made by exhausting cards in Preparation and the Observation is bought from at any time,
      and neither is a Step; gating those would have made the Preparation Phase a phase in which
      a player may do nothing, and moved the whole economy behind a Step that has nothing to do
      with it.

      **The greedy bot had to learn to open doors.** Scoring `BEGIN_STEP` flat would have left it
      tied with ending the turn, and it would have spent whole games passing. It scores a Step by
      the best action that Step would unlock (`legal.actions_in_step`), which also keeps the order
      right -- move into range, then strike -- that the old engine gave it for free by offering
      everything at once.

- [x] **Q60 — a spent Fruit drains as soon as its effect resolves, not at the End Phase.**

      Owner's ruling. Q19's destination is unchanged and is still the Drained Zone; only the
      moment moves.

      Every Fruit in the set is a single `ACTIVATED` row that resolves once, so a spent one sat on
      its Consumer for the rest of the turn with nothing left to do -- and on the board that read
      as a card that still meant something. The playtest complaint was exactly that: a Provisions
      standing on a tile beside the creature that ate it.

      **What it costs, stated rather than discovered later:** a spent Fruit is no longer on the
      field to leave with a dying Consumer (Q35). Nothing is lost by that, because a Fruit only
      reaches the drain once its effect has already happened -- but the window in which Q35 can
      fire at all is now precisely *eaten, not yet resolved*, and its test had to be rebuilt to
      construct that board rather than drive an eat that resolves. A test that passes for the
      wrong reason is worse than no test, and this one would have.

      The `(Decay):` opt-in is untouched: it is paid at activation and sends the card somewhere a
      reshuffle cannot reach.

- [x] **Q33 variant 1 — the cross-buy surcharge does not apply to a card of your own faction.**

      Owner's ruling, taken in the client's second playtest and exactly the variant the owner's
      own Phase 4 answer said to test first. **Q33 is not closed by it**: variants 2 and 3 -- a
      discount on your own row, and dropping the surcharge outright -- are still open, and they
      are the ones that add a second variable to the balance order.

      This is the half of Q17 that had never been paid. A Harvester's faction gated nothing, was
      read by no rule, and two players with different Harvesters bought from the Aedyn on
      identical terms. One number changes that: your colour is what you reach across the table
      for, and the opponent watching their own row knows which of their cards are not safe.

      **Stated as a surcharge that does not apply, never as a discount.** One number instead of
      two, it is what a table would say out loud, and nothing ever drops below its printed price
      -- which makes Q33's floor question moot and leaves your own row untouched. Behind
      `market.CROSS_BUY_EXEMPTS_OWN_FACTION`, so variant 0 stays runnable: Q33 asks for Harvester
      win rate before and after, and a baseline that cannot be re-run is not a baseline.

      **Measured on the way in**, because Q33 asked for it. Thirty greedy-bot games each way, one
      Harvester pair: 30/30 finished both ways, mean game length 12.1 -> 12.3 turns, total
      purchases 619 -> 664 (+7%). The rule bites without stretching the game. That is a
      *sanity check and not the answer* -- the greedy bot buys the most expensive thing it can
      afford and has no view about colour, so what it cannot measure is the only thing the rule
      is for. Phase 6's agent is what tests whether a player reaches across the table for it.

      **It also put the price on the wire (protocol 2.4).** Until now the client showed the
      *printed* cost and let the greyed-out state carry affordability. With the exemption, the
      number on the card and the number you pay come apart, and which applies is a rule -- a
      client adding 1 to the opponent's row would be holding a rule it is not allowed to hold
      (hard rule 1). So a view carries `prices[row][slot]`, what THAT seat pays for each of the
      six slots, and the god document carries none: a price is a fact about a buyer and a slot.

      This is the opposite of what step 6 decided for effective stats, and the difference is the
      point. A card's stats are printed **on the card** and the client draws what is printed there
      with damage over the top. A price is printed nowhere, because it depends on who is buying.

      **What it cost elsewhere:** every random game moved, so the shared `random_match` fixture
      needed a seed that still reaches a winner -- and the seed now lives in `conftest.py` alone
      rather than in two files that were quietly required to agree.

---

## Closed in Phase 5 — step 16, what the RL agent emits

- [x] **Q61 — Three different things wear the word "output", and only one is fixed by the
      protocol.**

      The roadmap wrote this step down before there was an agent, for a stated reason: settling it
      late produces a strong agent that answers no balance question, which is the failure mode
      `CLAUDE.md` already warns about for reward shaping. Three answers, and each is a different
      artefact.

      **1. The action a policy picks is a CANONICAL FLAT INDEX**, defined in
      `shared/protocol/action_index.json` and coded in `engine/src/aedyn_climb/rl/action_index.py`.

      The alternative — an index into the list `legal_actions` happens to return — was rejected
      outright. That list is variable-length and its order is an implementation detail, so index 7
      would mean something different at every step; a policy cannot generalise over it, and a
      logged action stops replaying the moment enumeration order changes, which breaks hard rule 3.

      The design problem is that an action names instances by `iid`, a per-game string. So the
      space is **positional** — a card is named by where it stands — and **agent-relative**, with
      `own` always the player to act, so one policy plays both seats. That second property is the
      same decision the 3D board made in step 6 when it gave the seat to the camera and left the
      grid alone, and for the same reason: a mirror is invisible on a near-symmetric opening and is
      the bug class Phase 4 found by eye.

      **`MOVE`'s key is the engine's own dedup key**, which is the argument for the whole scheme.
      `offered_paths` already collapses routes to the shortest per `(destination, was_a_jump)`
      because, in its own words, "Phase 6 masks and indexes this list: duplicate actions split the
      probability mass of one move across several". The offer key *is* the index key. Nothing new
      was invented, and the redundancy that biases a uniform policy cannot come back.

      **The claim was tested rather than asserted**, and that test is what the rest of Phase 6
      rests on: over **545,465 offers** across fifty random and greedy games, every envelope
      encodes, decodes back to itself, and **no two offers collide**. Two of the three things that
      could have gone wrong were found by the sweep rather than by reasoning:

      - **`ACTIVATE` drops `cost_choices` from its key**, which is safe only because no card in
        the set offers two ways to pay for one effect. That is now a test, so a future card making
        the cost a real choice fails loudly instead of having one option discarded.
      - **`CHOOSE_TARGETS_MULTI` is the one non-positional index in the space**, and it is written
        down rather than hidden. Apex Ibex names X and must then pick exactly X cards, so the
        answer set is combinatorial and no fixed positional key can hold it. Exactly **one** such
        answer occurred in 545,465 offers. It is an ordinal into `legal_answers`' own deterministic
        enumeration: it costs generalisation on one card and keeps every other index meaning the
        same thing everywhere. A test asserts Apex Ibex is still the only card reaching it — a
        second one is a signal to design a real encoding, not to widen the bound.

      **2. What a balance pass reads is `engine/data/results.db`.** SQLite, pulled forward from
      Phase 7 deliberately. JSONL was right for Phase 4, where a run answered one question and was
      then finished with. Balancing is the opposite shape of work: the question is almost always
      *what changed since the last run*, and that is a join rather than a re-scan. A summary
      printed at the end of a script answers the question somebody thought of while writing it.

      Card definitions **stay as JSON in git**, exactly as the roadmap says. Nothing in the
      database is a source of truth; every row is regenerable by replaying `(seed, action_log)`.

      **3. What a run leaves behind is a checkpoint plus a manifest**, and the field that matters
      is `card_set_hash`. A balance change invalidates an agent — that is the entire point of
      Phase 7 — so an artefact that cannot say which card data produced it is a number nobody can
      trace. `balance_report.py` **refuses** to diff two runs whose hashes differ rather than
      averaging them, and the Phase 4 greedy sweep is imported as `legacy-unrecoverable` precisely
      because it predates Q33 variant 1 and its games were played at different prices.

      **One thing found the hard way, and it is the most useful part of this entry.** The bounds
      were set from that 50-game probe, where a hand reached 15 cards, so the bound was 16. A
      four-million-step training run then met a hand of **17** and died on the raise. The guard
      worked — it refused to clamp, because a silently truncated action is an agent trained on a
      lie — but a bound set from a probe is not a bound. Two changes came out of it: every bound
      now carries deck-scale headroom rather than probe-scale, and an unencodable action ends the
      **episode** with a full incident written to disk rather than ending the **process**. The
      information the raise was protecting is preserved; four hours of training is not thrown away
      to protect it.

- [x] **Q62 — What must be balanced, and what must only be capped.**

      Raised by the owner while reading Q61's plan, and it corrects a real overstatement: the first
      draft said the Aedyn needed no balancing at all. It does. **Variance is not the same thing as
      the absence of a ceiling**, and a card that wins ninety per cent of the games it is bought in
      is not variance doing its job — it is a card that decides who reaches it first.

      **Every card is measured. What differs is the acceptance rule.**

      | Pool | Chosen by | Rule |
      |---|---|---|
      | Harvesters | the player, before the game | **converge** toward 50% |
      | Starter Bag | the player, before the game | **converge**; no card an auto-include |
      | Aedyn | nobody — shared and random | **band**; spread is fine, a breach is not |

      The reasoning is `CLAUDE.md`'s own design frame carried one step further. It already says the
      Aedyn carries variance and the Starter Bag carries skill, and it is **silent about the
      Harvester** — which is a pre-game choice like the bag, and therefore carries skill too. That
      silence is why the N×N matrix had never been named as a first-class output. Both halves are
      now one line in the frame.

      **The band needs a number, and the number needs a correction that was not obvious.** The
      first honest look at the data showed `win rate given bought` tracking **cost** almost
      perfectly — 8-cost cards near 63%, 1-cost cards near 49%, monotonic all the way up. That is
      not a statement about those cards. It is reverse causation: a player who can afford an 8-cost
      card on turn 40 was already winning, and the purchase is a symptom of the lead rather than
      its cause. Read naively it would have argued for nerfing every expensive card in the set.

      So a card is judged against **its own cost peers**, and by the **median** of them rather than
      the mean — a cost bucket holds only a handful of cards, and with a mean a genuine outlier
      drags the baseline far enough to hide itself. A bucket below three cards falls back to the
      pool-wide median, since a two-card median *is* the midpoint and hides an outlier just as
      effectively. Both were found by a test written to check something else.

      Flags are raised on the **confidence interval**, not the point estimate: a card whose
      interval still straddles the band has not been shown to breach it. **Both tails count** — a
      card nobody ever wins with is dead weight in an eighty-card pool, which is a different
      failure from a card that wins on sight but a failure all the same.

      Under the Phase 4 greedy baseline, **no Aedyn card breaches the band.** That is a result, and
      the pool is left alone until an agent that actually chooses says otherwise.

      **A consequence worth writing down: starter-card balance is not a measurable question
      today.** A starter is never in the Observation, and with the pool at eight cards both players
      hold the same starters in every game — so win-rate-given-held is undefined for a starter by
      construction, not by omission. What is measurable is the **ratio** (Q26). Per-card starter
      balance waits for Q27 to widen the pool, which is the point at which a bag becomes a choice
      between cards rather than a choice of how many.

---

## Closed in Phase 6 — four rulings the measurements walked into

- [x] **Q63 — A Harvester at 0 HP stays on the field. The game ends; the card does not move.**

      Found by the owner reading the end state of a Tharo mirror: one Harvester in the **Drained
      Zone**, the other in **Decay**. Neither is a place a Harvester should ever be.

      `checks._deaths` and `combat._resolve_deaths` both swept everything at 0 remaining HP off
      the field with no exception, and `zones.drain` describes itself as "soft removal: the card
      is back on the owner's next reshuffle". The asymmetry between the two piles was Conqueror,
      an `ON_DRAIN` trigger written for creature kills, upgrading the drain to a decay and trying
      to drag the killer onto a tile nothing had vacated.

      The rules never said a dead Harvester goes anywhere, because at a table it does not. The
      game simply ends and the board stays as it is.

      **What it cost to fix, and the ordering lesson in it.** Exempting the Harvester from the
      death sweep broke an invariant nothing had written down: `checks.run` calls `dmg.cap_all`
      immediately after `_deaths`, and that was only safe *because* the sweep had already removed
      everything genuinely dead. With the Harvester still standing, the Q9 cap forgave the lethal
      damage that had just ended the game. Two attempts at fixing that failed before the real
      answer arrived — which was Q65, below, not a change to the ordering at all.

      Guarded by `test_no_harvester_ever_reaches_a_pile_across_many_games`, which reads
      `shared/cards/` rather than the schema: an instance carries a `card_id` and not a type, so
      `state.json` cannot express "no Harvester in Drained". Same division of labour as Q20's
      field-only rule for tokens.

- [x] **Q65 — Q9's protection is a CREATURE rule. A Harvester can die when a bonus wears off.**
      *(narrows Q9)*

      The owner's correction, and it goes to Q9's own argument rather than around it. Q9 rests on
      the End Phase being simultaneous: a creature's damage clearing and its buff expiring are one
      instant, so there is no lethal gap to die in. **A Harvester never clears damage (Q10)**, so
      for a Harvester there is no simultaneity to appeal to. The maximum falls, the damage is
      still marked, and it dies.

      Q9 extended the cap to Harvesters deliberately and named the price: an Adamant Pear on your
      Harvester could "permanently erase damage above what its base HP could hold… that is the
      price of *never die from a wearing-off buff*, and it is small". That consequence is what
      this reverses. It was the ruling's weakest part — a temporary bonus that quietly became a
      permanent heal on the one card that keeps its damage.

      `damage.cap_to_survive` now returns early for a Harvester, and
      `test_a_harvester_keeps_the_reduced_damage_after_losing_a_bonus` became
      `test_a_harvester_dies_when_a_bonus_wears_off_below_its_damage`. The creature half of Q9 is
      untouched and has a test of its own.

- [x] **Q66 — An `ABSORB` amount is a POOL that depletes, not a per-hit cap.**

      Q65 left Adamant Pear doing the wrong thing for a different reason. It printed *the Consumer
      gains 0/+3/0 until end of turn*, which is a temporary **maximum**: the damage still lands and
      is merely ceilinged for a turn. On a creature that is indistinguishable from a barrier
      because creature damage clears anyway; on a **Harvester** it merely postponed the death by a
      turn. The owner's intent was a barrier — "three damage is free this turn".

      `ABSORB` was already the right atom, already `v1`, already had an optional `amount`, and
      already had a handler. What it did not have was a card using the amount, and the
      implementation read it as a **per-hit cap that never depleted** — so `absorb 3` would have
      meant *three off every hit, all turn*, which is a far stronger card than the one intended.
      The bug was latent rather than live: Granite Magora omits the amount and Bulwark Shieldfruit
      prints `times: 1`, so nothing exercised the path.

      **`times` and `amount` answer different questions**, and keeping them apart is what makes the
      set's two barrier Fruits distinct rather than one being a worse copy of the other:

      | | shape |
      |---|---|
      | Bulwark Shieldfruit | the next **hit**, however big (`times: 1`) |
      | Adamant Pear | three **damage**, however it arrives (`amount: 3`) |

      The stored `amount` is now what is LEFT — the same kind of running record `used` already is,
      which is why it needed no new field and no protocol version. A spent shield reads `amount: 0`.

      One latent bug fixed alongside: the atom handed **one shared record to every target**.
      Harmless while every Absorb was unlimited or single-target; the moment an amount depletes,
      one card's damage would spend the shield on everybody else's.

      The Pear now reads *"Gain 2 Root. Absorb the next 3 damage taken by the Consumer this
      turn."* It is also no longer a card whose behaviour depends on an edge-case ruling: with the
      damage prevented rather than ceilinged, Q65 never comes up for it at all. **A card whose
      correctness rests on a rules edge case is a fragile card**, and that is worth more than the
      balance change.

      **Not yet measured.** On a creature this is roughly what the old version did; on a Harvester
      it is *stronger* than the post-Q65 stat buff, because prevented damage is prevented forever
      where marked damage never clears. It wants a run before it is called balanced.

- [x] **Q64 — Both Harvesters falling at once is a LOSS for the player whose turn it is. There is
      no draw.**

      The tiebreak `checks._winner` already had, kept — but kept **on its merits** rather than as
      the formality it was adopted as. The comment beside it read "nothing in the set can actually
      produce this today", and that was false by a wide margin: retaliation produces it in **4.2%**
      of greedy self-play games (60/1,440), **23%** of mirrors, and **97% of the Tharo mirror**
      (67/69). A rule nobody expected to fire was deciding whole matchups.

      **The owner's reason, and it is the one written on the cards' side of the line:** *there is
      no honour in killing the other person while also dying.* A player who takes the enemy
      Harvester down and falls in the same blow has not won the climb; they have thrown themselves
      at its ending. The fiction and the fairness agree here, which is why this needed no argument
      about win rates to settle:

      - **Retaliation is not a choice** (`combat._retaliation`). Of the two players in a mutual
        kill, exactly one chose anything, and it is the one who swung.
      - **Nobody is surprised by it.** A Harvester never clears damage (Q10) and its marks are
        public, so walking into a mutual kill is always a decision taken with the numbers face up.
      - A draw would also have been an *escape hatch*: the player who is behind gains a reason to
        seek one, which mutes exactly the difference between good and bad play that the Phase 6/7
        win rates exist to measure. And it is a third outcome the whole pipeline would have to
        carry — `matches.winner` is documented "NULL when unfinished; **never** 'half a win'", every
        metric filters on `winner IS NOT NULL`, and the RL reward is sparse ±1 by design.

      **Worded about the ACTIVE PLAYER, not the attacker.** The last point does not have to come
      from a strike — a defender's `PERMANENT` row can land it during your turn, and there is no
      attacker to name in that case. The player whose turn it is still chose to be there.

      **The alternative that was considered and rejected: chaining the two damages and resolving
      them back-to-front**, so the retaliation lands before the attacker's blow. It splits in two
      and neither half is worth having:

      - If both numbers are still read before either is applied — which is what
        `combat.resolve_strike` does, and what makes a defender exhausted *by the attack it is
        defending against* still hit back — then ordering the application changes **nothing**. The
        attacker's already-computed damage still lands, both Harvesters still fall, and the mutual
        kill still needs this ruling.
      - If instead dying between the two applications stops your damage landing, then it is not an
        ordering rule at all but a new one: *a dead card's computed damage is cancelled*. That
        makes attacking anything that can kill you back a pure loss rather than a trade, moves the
        real value of nearly every creature in the set toward defence, and buys the tiebreak at the
        price of the whole combat game. It also costs the table a second decision point: a Strike is
        **one link** (Q23), and splitting it opens a Quick Fruit window inside the commonest action
        in the game.

      One misreading corrected on the way, because it is an easy one to repeat: *"A Strike is
      cancelled if the striker's HP reached 0 in the same chain"* is the guard at the **top** of
      `resolve_strike`, about an **earlier link** having killed the striker. It is not about
      retaliation, which is computed and applied long after that check has passed.

      **Not a fix for the mirror.** A mirror that runs from 4.3% to 71.0% on the diagonal is a
      statement about the combat maths: if striking an equal defender always loses, the first
      player is in zugzwang in every symmetric position, and the tiebreak is the messenger. Worth
      re-measuring when `attack` and retaliation are next looked at. This also corrects a Phase 4
      reading — "first-player advantage is not visible: 50.1% random, 52.0% greedy" was an
      **average of very large effects in both directions**, so what it says is "the effects cancel",
      not "there is no effect".

      Guarded by `test_a_mutual_harvester_kill_is_a_loss_for_the_player_who_swung`, which reaches
      the position through a real exchange rather than by setting damage — a **Dan** mirror,
      because retaliation needs the two in range of *each other* and Bronn's pattern covers no
      direction whose opposite it also covers, so two Bronns can never trade at all. The
      active-player wording has its own test.

- [x] **Q67 — A Fruit's effect pays the CONSUMER'S CONTROLLER, not the player who ate it.**

      Variant **B**, scoped to the Fruit and deliberately not to `GAIN_ROOT`.

      **What was wrong.** `GAIN_ROOT` credits `context.resolver`, so feeding your own Provisions
      to the *enemy* Harvester paid **you**. Confirmed on `new_game(4242)`: `EAT_FRUIT p0_bag_01
      -> p1_harvester` left the Root at `[1, 0]`. The Phase 6 agents did it constantly, and that
      is the tell — Provisions never mentions its Consumer, so under the old rule the choice of
      Consumer changed nothing any policy could observe. It was a decision the game asked for and
      then ignored, and a policy with no reason to prefer one legal target picks whichever the
      mask happens to favour.

      **Why B and not C.** C — *Provisions may only be set on your own card* — kills the
      behaviour by legality, at the cost of an exception to "a Fruit may be eaten off any card".
      B kills it by economics: feeding the enemy is now a gift, so nobody does it unless the
      board access is worth a Root, which is a real decision. The choice prices itself instead of
      being legislated away, and the rules text stays one sentence with no special case.

      **Why the scope matters more than the rule.** Crediting the resolver is not an accident —
      it is what makes Coral Koi-Dragon firing an enemy card's effect pay *you*. So this is a rule
      about **Fruit**, not about `GAIN_ROOT`: *a Fruit's effect pays the Consumer's controller
      unless the Fruit says otherwise*. Koi-Dragon is about firing another card's effect rather
      than about feeding, and it is untouched. `params.to: "resolver"` is the "unless it says
      otherwise" half; no First Set card needs it, and it exists so a later Fruit that genuinely
      pays its eater can say so on its own face instead of by an exception in the engine.

      Guarded by `test_feeding_an_enemy_card_pays_the_enemy`, its own-card twin, and
      `test_the_fruit_rule_does_not_reach_gain_root_in_general` — which asserts the scope, because
      widening it to every `GAIN_ROOT` is the likeliest way to implement this wrongly.

      **It also found a server bug, which is the part worth remembering.** `session._act` promised
      that a misshapen action leaves the game standing, and a **float seat** — every number Godot
      parses out of JSON is a float, and `0.0 == 0` — was caught only because it eventually
      indexed `state["players"]` and raised, which `_act`'s catch-all turned into a polite error.
      Rerouting one `GAIN_ROOT` away from that index was enough for a float seat to sail through
      and mutate the game. A guarantee that depends on which line happens to index a list first is
      not a guarantee, so `_act` now checks the seat's type outright. The catch-all stays for the
      shapes nothing enumerates.

      **Worth about a percent, and deliberately taken between runs** rather than during one: it
      moves the world under every trained agent, so it invalidates the card set hash and every
      checkpoint measured against it.

---

## Closed in Phase 7 — making the measurements trustworthy

- [x] **Q68 — a run now records a fingerprint of the RULES, not just of the cards.** Option C:
      hash behaviour, not source.

      **The hole.** `card_set_hash` digests `shared/cards/`. Q67 edited no card file, so the hash
      was byte-identical either side of a change to who a Fruit pays — and `balance_report`'s
      refusal to compare across card sets is the guarantee the whole phase leans on. It would have
      averaged a pre-Q67 run and a post-Q67 one into one table and said nothing.

      **Why behaviour and not source.** Hashing `engine/src/` catches it, and catches a renamed
      variable and a reworded comment with it. A guard that fires on every refactor is a guard
      that gets ignored inside a week, and an ignored guard is worse than none because it is
      still quoted in the docs. `rules_hash` instead plays a fixed battery — three seeded games,
      mixed Harvesters, 120 actions each, driven by "always take the engine's first offer" — and
      digests the states it reaches. It moves when play moves. It cost 0.4s, cached for the
      process, and it changes under Q67 while `card_set_hash` does not, which is the test.

      The driver is deliberately a *bad* player. It does not need to be good, it needs to be
      reproducible and to touch enough rules to notice a change — and `legal_actions`' ordering is
      itself part of what gets fingerprinted, which is worth having.

      **An unknown warns; two known-and-different refuse.** Every run recorded before this column
      existed has NULL, and they all share ONE `unknown` bucket rather than one bucket each. One
      each would refuse every comparison between two pre-Q68 runs, including the sound ones
      already drawn — and a guard that fires on everything is the failure mode above, arriving by
      the other door. So an absence of evidence warns and says to check the git shas by hand; a
      difference between two recorded hashes is a fact and refuses.

      Guarded by four tests: the fingerprint is stable across calls, it moves when `GAIN_ROOT` is
      monkeypatched while `card_set_hash` holds still, an unrecorded hash lands in the shared
      unknown bucket, and the report refuses rather than printing the table it refused.

---

## Closed in Phase 7 — the Lie in Wait gap

- [x] **Q69 — the Lie in Wait snapshot is per LINK and gated on relocation.**

      Not really a ruling on the rule -- the rule was never in doubt. `keywords.json` says on
      SWAP that *one Swap can trigger two LIE_IN_WAIT effects*, says on CONQUEROR and on the bare
      MOVE atom that each *can trigger the opponent's LIE_IN_WAIT*, and
      `effects/triggering.enemies_entering_range`'s own docstring says a Swap fires two of these.
      None of it was reachable: the snapshot/diff pair had exactly four call sites, all in
      `movement.py`, so only the Movement Step and the Summon Step were ever bracketed. Teleport,
      Swap, Push, Conqueror's advance and effect-summons moved cards in silence.

      Found by eye in a recorded self-play game and confirmed on the frames:
      `dalora_vs_eery_seed500173` frame 159, a Warperry teleport walking Supersonic Beetle
      (3,0)->(4,1) into an enemy Craxolobster's range, and frame 253, a Swap doing the same.

      **What IS a ruling is where the diff goes, and it took a false positive to find out.**
      Lie in Wait is a comparison of who each watcher can see, and an exhausted card projects no
      range at all (Q32). So a diff taken around any link -- rather than around a link that
      relocates something -- reads an `UNTAP` on a watcher as an empty "before" and a full
      "after", and fires the trigger for every enemy already standing in range with nobody having
      moved. Zenzon (`Gain 1 Root` + `Untap`) is the live case; `WHIRL` and `EXTEND_RANGE` are the
      same class, because they change a range without moving a card.

      So: **`{MOVE, TELEPORT, PUSH, SWAP, SUMMON}` earn a snapshot and nothing else does**, and
      the check sits in `effects.resolve` -- once per link, not once per atom. Per-link is what
      makes a multi-target Push one movement as far as a watcher is concerned, and it is what
      stops SWAP being missed a second time, since `swap` bypasses `placement._place` entirely,
      which is how it escaped in the first place.

      Ordering needed nothing new. `fire_on` pools the trigger and Q23 ruling 7 keeps the pool
      waiting until the chain empties, and the existing promotion already splits by resolver and
      asks each side to order its own -- which is exactly what Q3 (either side's Lie in Wait, and
      the triggering player chooses) requires of a Swap that fires one per side.

      Two negatives are pinned by tests because both are easy to "fix" wrongly later: a Harvester
      entering range triggers nothing, since the printed text says *an opponent's creature* and
      the filter is on the intruder only -- a Harvester may still be the watcher; and an untap
      triggers nothing, which is the test that justifies the gate existing at all.

      Nine tests where there were **none**. The trigger had no coverage firing it, in either
      direction, which is most of why the effect-driven half went unnoticed for three phases.
      `rules_hash` is unchanged at `51fd06550fbe6750` and both goldens replay byte-identical --
      the fixed battery never happens to relocate a card into a watcher's range -- so nothing
      needed re-recording and no checkpoint was invalidated.

      **A second bug found beside it, fixed separately:** `cardflow.summon` never fired `ENTER`
      while `movement.resolve_summon` always has. Latent today, since the only printed `ENTER`
      row is on a Root-Induced Harvester and a Harvester is never effect-summoned. Deliberately
      not `ON_SUMMON` as well: that is the Harvester's *each time you play a creature*, a cost
      attached to the Summon Step (Ricon's drain), and Q51 already says an effect-summon is not
      that Step.

- [x] **Q70 — Lie in Wait fires only when the INTRUDER moved.**

      Answered by the owner, against what the engine was doing: *Lie in Wait should only trigger
      when the opponent moves and lands on a tile in attack range of the card that has Lie in
      Wait.*

      The engine compared who each watcher could see before against who it can see now, and that
      set also changes when the **watcher** moves. So a Craxolobster could walk up to a motionless
      enemy and collect a free `-1/0/0` off a card that never went anywhere. Nobody designed that;
      it fell out of implementing "entered my range" as a set difference, and it survived because
      the trigger had no test coverage at all until Q69.

      **The printed text was always right.** *Whenever an opponent's creature moves or is moved
      into this card's range* is about the intruder moving, and the keyword is called Lie in
      *Wait* -- the four cards that carry it are ambushers, not chargers. So this is the code
      being brought to the card rather than a rule being changed on the table.

      **What it cost to implement: a second half to the snapshot.** A set difference cannot
      express *who moved*, so `range_snapshot` now carries `visible` per watcher **and** `tiles`
      for the whole field, and a trigger needs both -- newly visible and standing somewhere other
      than where it was. Positions are taken for the entire field rather than for watchers only,
      because which cards are intruders is not knowable until after the move has happened.

      A Swap still fires two of these when both cards genuinely move; a Swap that carries the
      **watcher** to a stationary enemy now fires nothing, which is the same ruling seen from the
      other side and is the harder of the two tests.

      **A summon does NOT fire it, decided immediately afterwards.** Flagged rather than
      inherited, and then answered: appearing is not *moving*, and the keyword says *moves or is
      moved*. Lorewise the other reading is better -- you lie in wait and snap at whatever enters
      -- and it lost to two things at the table.

      The first is **Bronn's Shieldog**, a continuous summon maintained by a state-based check
      (Q36): it appears the instant the tile in front of him is free and leaves when the condition
      lapses, so over a game it arrives again and again with nobody choosing anything. If arriving
      fired Lie in Wait, an enemy watcher parked on that tile would collect a PERMANENT -1/0/0
      every other turn, for ever, for free. That is a farm, not an ambush.

      The second is that **summoning is the one action a developing player cannot decline**, so
      punishing it is a lockout with no counterplay but *do not develop*.

      It also **collapsed three paths onto one answer by deleting code rather than wiring a
      fourth**. The Summon Step snapshotted, an effect-summon inside a chain snapshotted after
      Q69, and `checks._ensure_summoned` -- which calls `cardflow.summon` directly and is how the
      Shieldog is maintained -- never did. Three summons, three behaviours. Now none of them fire,
      and `enemies_entering_range` enforces it from the other side too: an intruder that was not
      standing anywhere before did not move, whatever route put it on the board.

      No card text changes. *Moves or is moved into this card's range* already said so.

      `rules_hash` did not move, which is worth stating out loud because this **is** a rules
      change: the fixed battery never happens to walk a watcher into a stationary enemy. The two
      new tests failing against the old behaviour are the guard, not the hash.

- [x] **Q71 — `PREVENT_SUMMON` is player-level, and asked exactly once.**

      Kept the player-level reading and deleted the second check, as recommended.

      The engine asked the question twice and meant different things by the answers.
      `legal._summons` closed the **whole Summon Step** when the Harvester carried it, which is
      what Dan's card says -- *"Teleport. Can't summon until end of turn after using this
      effect"*, player-scoped English. `summoning.summon_tiles` separately removed the arrows of
      any single card carrying it, which is the card-level reading. Nothing recorded which was
      intended, and with both live a Harvester-targeted prevention silently deleted the tiles
      offered by that player's **creatures** -- the very thing `summoning.py`'s own docstring
      insists are not a Harvester privilege.

      The atom still lands on a card, because every modifier does, and the card is the Harvester.
      What it prevents is the player summoning at all.

      **It changes no game today, and the first test says why**: no creature in the shipped set
      has a summon arrow, so the deleted branch was only ever reachable in theory. That test fails
      the day a creature is printed with one, which is exactly when somebody needs to re-read this
      entry. The trap is removed before a card walks into it rather than after.


## Closed in Phase 7 — what the replays showed

- [x] **Q72 — Q67's economics do not price the choice, because Root does not survive the turn.
      The legality stays; the fix is agent-side and measured.**

      **What Q67 assumed.** Its ruling picked variant B over C precisely because "feeding the
      enemy is now a gift, so nobody does it unless the board access is worth a Root". Read that
      sentence against `turn.begin_turn`, which sets `side["root"] = 0` at the top of every turn,
      and against the fact that buying is illegal while a chain is open and otherwise is not the
      opponent's to do. **Root handed to the opponent during your turn is never spent by anybody.**
      It is not a gift; it evaporates. So the choice does not price itself, and B kills the
      behaviour no more effectively than doing nothing would.

      **What that cost.** Measured over seven recorded games of the searching agent
      (`client/replays/`, 808 `EAT_FRUIT` actions): 162 fed the actor's own Fruit to an opponent's
      card, in every single case with one of the actor's own cards also on offer. 76 of those were
      Provisions — a card whose entire text is "gain Root" — so they gave up a Root, gave the
      opponent one they could not use, and bought nothing at all. Roughly eleven a game. The plain
      checkpoint is worse: 1,306 of 4,645 over 144 games.

      **Why the legality still stays.** The owner's ruling, and it is the right one: the rule
      should read the same for every Fruit. Variant C would have to say *which* Fruits may only be
      fed to your own cards, and the honest boundary is not a card shape — Abyssal Tempora's
      `eaten_by` can leave an enemy water creature as the only legal Consumer in the game, so the
      same card is a blunder in one position and forced in another. A rule that needs the board
      state to say whether it applies is not a rule a table would keep.

      **So it is a scoring bug, not a rules bug, and it was scored.** `analysis/feeding.py`
      derives the dominated set from card data — no atom in the eaten row references the Consumer,
      *and* an own-controlled Consumer was on offer — and counts it. `greedy_bot._eat_fruit` now
      prices a feed by the Root the actor receives rather than a flat 12, which is what matters
      because greedy teaches the clones and generates the games the value net is fitted on. A
      searching agent could not see the difference either: `CriticEvaluator` scores end-of-turn
      positions, where Root has already been spent or reset, so the two feeds tie at every leaf.

      **The premise is load-bearing and is stated in the probe's docstring for that reason.** If a
      card is ever printed that reads an opponent's Root, or if Root is ever carried across turns,
      every number this produces becomes meaningless. Whether to make the gift real instead is
      re-opened as Q74.

- [x] **Q73 — the `expand` cut CAN drop a move that changes what is strikeable, and it does not
      matter. The bottleneck is the evaluator, not the cut.**

      **The hypothesis, which still looks right on paper.** `rl/search.plan_turn` keeps the prior's
      top `expand` children at every node below the root. A Movement Step offers fifteen to forty
      MOVEs, and the one that matters — the sidestep that puts the enemy Harvester on a diagonal —
      is *by construction* the one the policy ranks worst: the reward is sparse, the payoff is two
      actions away, and PPO was never rewarded for making one. At `expand=4` it is dropped at every
      node of every Movement Step. That is the shape of the bug the module already fixed once at
      the root, where an unanswerable win on `seed 900000` sat outside the policy's top five.

      So `expansion.unlocking_moves` was built to promote such a move past the cut — pure geometry,
      no `apply`, capped at two — and `test_search_expansion.py` demonstrates it finding a forced
      win the cut otherwise loses, at the production width of 16 and cut of 4.

      **It measures as a no-op, twice.** Against greedy over 144 games with `value3` scoring
      leaves: win rate **41.7% on against 41.0% off**, one game. And on `analysis/reach.py`'s own
      metric — the number it was built to move — the enemy Harvester went unstruck on **91.8%** of
      the turns it was reachable-only-by-moving **either way** (293 of 319 against 281 of 306).

      **Why, and this is the part worth keeping.** The root fix it was modelled on protects a
      *terminal* win, and `CriticEvaluator` scores those exactly at ±1 — so there, getting the
      action looked at IS the whole problem. A repositioning move has no terminal value: its worth
      is entirely the critic's estimate of the position it leads to, and `value3` was fitted on
      greedy-vs-greedy games in which nobody repositions to attack. **The beam is not failing to
      look at these moves. It looks, scores them with an evaluator that cannot see what they
      bought, and ranks them last anyway.** Widening what gets looked at cannot fix an evaluator.

      Shipped **off by default**, code and test kept, because the mechanism is real and one flag
      turns it on the day the critic can tell those positions apart.

      **Which is not the day this entry first guessed.** The obvious follow-on — that `value3` was
      fitted on the wrong distribution — was then measured and is false: `critic_probe.py` reports
      AUC 0.739 with the encoding seat to act and 0.732 with the opponent to act, the same number,
      so the off-distribution approximation `CriticEvaluator` warns about costs nothing here. The
      real finding is that probe's third measurement: **sibling spread 0.125 of the run-wide
      spread.** The critic tells a won game from a lost one and cannot tell two children of the
      same position apart, which is the only comparison a beam makes. So what is wanted is not
      more games from a different distribution but an objective that rewards ranking siblings —
      and that is now the roadmap item, rewritten.

      **`BEGIN_STEP` was going to be the follow-up and is not worth trying under this critic.**
      43% of the searching agent's turns still open with the Strike Step, but if promoting a move
      past the cut buys nothing, promoting a Step will not either.

- [x] **Q75 — the search was losing to the policy it wraps because it threw the policy's line
      away. Keeping one beam slot for it is worth ten points, before any other change.**

      **The symptom.** `search_probe` over 144 games against the post-Q72 greedy: the plain
      checkpoint 51.4%, the same checkpoint planning its turns 41.0%. The search took **52 of 52**
      unanswerable forced wins where the policy missed 8.1% of them, and lost the run anyway. That
      split is the diagnosis in one line: where the evaluator is EXACT — `CriticEvaluator`
      short-circuits a finished game to ±1 — searching helps; where it is an estimate, searching
      hurts. A search winning exactly where its evaluator cannot be wrong is not short of depth.

      **The mechanism is the optimizer's curse**, and Q73's sibling-spread number is what makes it
      quantitative: the critic's spread between the children of one position is 0.125 of its spread
      across a run, so the evaluation errors are the size of the differences being ranked. An
      argmax over thousands of candidate turns then does not find the best line, it finds the line
      whose error is most positive. The more the beam looks, the worse that gets.

      **The fix arrived by accident, which is worth admitting.** A trust region was the intended
      change — play the plan only when it beats the policy's own turn by more than the critic can
      resolve — and it needed a reference point, so `plan_turn` gained a reserved beam slot for the
      line the policy wanted. Without that slot the beam pruned the policy's line away and **248 of
      341 searches could not be priced at all**; the gate was reading a hole and letting every plan
      through. Reserving the slot dropped that to 4 of 267 — and, with no gate attached, took the
      search from 41.0% to 51.4%. Keeping a sane line in the pool is most of the cure, because the
      search can then only depart from it by outscoring it at every level.

      The trust region does add on top: **56.2% at 0.07 and 55.6% at 0.30**, a plateau rather than
      a knife-edge, with 0% of forced wins missed throughout. So the searching seat is now better
      than the policy at ordinary play AND keeps the finishing the policy does not have.

      **Three limitations, stated because the numbers are quotable and the caveats are not
      obvious.** n=144 puts the standard error near 4.1 points, so the reservation (~2.5 SE) is
      solid and the trust region's further 4.8 (~1.2 SE) is suggestive pending a 1440-game run.
      `policy_gap` prices the policy's opening using the best continuation **the search** found,
      which the policy has no obligation to follow, so it is systematically generous to the policy
      — the won-turn guard patches the worst symptom, which was forced wins missed going 0% → 8.3%
      the moment the comparison started working, but not the bias. And a deferral covers a whole
      turn, reopened only by a forced win, because re-searching every decision would cost thirteen
      searches a turn instead of one.

      **It does not repeal Q73.** The critic still cannot separate siblings; what changed is that
      the search no longer amplifies that weakness into a loss. A better critic is still the
      ceiling — this stops the search being worse than not searching, which is a different and
      much cheaper problem than making it good.

- [x] **Q76 — half the critic's blindness was an input problem: nothing it was handed changed
      when a creature moved.**

      Q73 measured the critic's spread between the children of one position at 0.125 of its spread
      across a whole run, and called the fix an objective that ranks siblings. That is still the
      structural answer, and it was not the cheap one.

      **What was actually wrong.** `value_features.py` exists because the critic could not find
      Harvester HP in 8,349 mostly-zero planes, so eighteen scalars were handed to it directly.
      None of the eighteen moves when a creature does. Work through what separates two children of
      one position: a strike changes HP and creature counts, a buy changes Root and deck size, a
      summon changes creature count, a feed changes Root and hand size — and a **move changes
      nothing at all**. So for the most common kind of sibling pair the critic was back to reading
      the planes, which is the exact thing the scalars were introduced to stop it having to do.

      **Six columns for what a move changes**: threat on each Harvester and the difference, bodies
      standing where one enemy strike would kill them, and Chebyshev distance from the nearest own
      body to the enemy Harvester. All geometry off `effective.covered_tiles`, so it cannot
      disagree with the rules about what reaches what, and the at-risk test is the one
      `analysis/exposure.py` scores a policy on so the feature and the metric agree.

      Measured on the same 20,778 positions, and then in play:

      | | value3 | value5 |
      |---|---|---|
      | AUC, all positions | 0.736 | 0.745 |
      | AUC, off-turn (what a beam leaf is) | 0.732 | 0.737 |
      | sibling spread | 0.0696 | 0.0999 |
      | **ratio** | **0.125** | **0.155** |
      | searching agent vs greedy | 56.2% | **59.0%** |

      Sibling spread up 44% against a run-wide spread up 16%. It also ran *faster* despite an 8%
      dearer encode, because the games got shorter — 21.0 turns against 22.1.

      **Why this route is nearly exhausted.** Two children of the same position in the same game
      carry the **same outcome label**, so a regression on outcomes can only separate them through
      features that happen to correlate with winning across the whole dataset. Hand-picking
      features works exactly as far as one can guess which correlations matter, and 0.155 is not a
      fixed critic. Targets that genuinely differ between siblings require bootstrapping from a
      deeper search, which is Q73's answer and still open.

      **It also nearly broke every earlier net, silently.** A saved net records its input width and
      nothing about which columns produced it. Adding a column therefore invalidates `value3.pt` —
      the one the search actually ran on — and not loudly: an old net handed six columns it has
      never seen returns confident nonsense rather than raising. `value_net.scalar_names_for`
      resolves the column set from the width, `LEGACY_NAMES` keeps the old eighteen addressable,
      and an unrecognisable width now raises. Worth remembering the next time a column is added.


- [x] **Q77 — the trust region reached the player and not the labeller, so the overnight clone was
      being taught the plans the gate exists to reject.** *(2026-09-09)*

      Q75 added the trust region to `rl/search_policy.SearchOpponent` and measured what it was
      worth. `rl/search_teacher.SearchTeacher` calls the same `search.plan_turn` and is the other
      consumer of a `Plan` — it is what labels decisions for `tools/clone_greedy.py`, which is
      stage 2 of `tools/overnight.sh` and gets a six-hour time box. It took every plan
      unconditionally.

      **The two ends are already measured, which is what makes this a defect rather than a
      preference.** An ungated search plays at 41.0%; the gated one plays at 60.3% over 1440 games.
      Cloning the ungated teacher is therefore not "cloning a slightly weaker expert" — it is
      copying, on purpose, the plans that were selected precisely because their evaluation error
      happened to be most positive. That is the optimizer's curse turned into a training target.

      **The fix is deliberately not a second implementation.** `WON` and `TRUST` are imported from
      `search_policy` rather than restated, and `SearchTeacher._worth_overriding` says outright
      that the argument lives in one place. The two consumers of a `Plan` drifting apart is the
      whole bug; a copied constant would be the same bug with a longer fuse.

      Three details carried across from the player, for the same reasons: the deferral is scoped to
      `(turn, player)` so a turn costs one search and not thirteen; a plan worth `>= WON` is taught
      whatever `policy_gap` says, because ±1 from a finished game is not the kind of estimate the
      gate distrusts; and an unpriceable plan is taught and counted, because a gate that fires on
      missing information fires at random.

      **What is NOT claimed.** No run has yet been trained through the gated teacher. The
      justification is that the teacher now plays the line that measured 60.3% instead of the one
      that measured 41.0%, not that a resulting student has been evaluated. The next
      `overnight.sh` produces that number.

## Closed in Phase 7 — going first

- [x] **Q78 — the starting player draws 3 cards instead of 5 in the very first turn of the game.**
      *(2026-12-26)*

      The first player won 58.9% and no rule made up for it. `league4` against itself, the same
      2,880 setups each, +-1.8 points:

      | first player's first hand | second player's extra Root | first player wins | run |
      |---|---|---|---|
      | 5 (before) | 0 | 58.9% | `league4-mirror` |
      | 4 | 0 | 56.6% | `q78-hand4` |
      | **3** | **0** | **53.5%** | `q78-hand3` |
      | 5 | 1 | 54.9% | `q78-root1` |
      | 5 | 2 | 54.7% | `q78-root2` |
      | 4 | 1 | 54.3% | `q78-hand4-root1` |
      | 3 | 1 | 49.9% | `q78-hand3-root1` |

      **The owner chose 3 cards and no Root, for simplicity.** 3 cards plus 1 Root was the only
      variant inside the 48-52% first aimed for, but the remaining 3.5 points were judged
      negligible: who wins depends far more on the Harvester (a spread of 23 points), and one rule
      at setup is easier to remember than two.

      Also considered and not measured: no attack in the first turn, and more HP for the second
      player, which would contradict the printed number.

      Side effect: that player goes through their 10-card bag slightly out of step. And the agent
      behind these numbers had only practised the old rule. Trained on this one for 9M more steps
      (`league5-mirror`), it gives the first player **55.0%**, within chance of the 53.5% above.
