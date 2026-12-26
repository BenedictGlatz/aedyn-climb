# Rules — overview

**Everything you need to play a full game.** Originally transcribed from the rules PDF, which is
gone — this file replaces it, and rules changes are commits here rather than new PDF versions.

If a question comes up that this file does not answer — an edge case, an odd interaction, a
"but what if both at once" — the answer is in [`rules_in_depth.md`](rules_in_depth.md). You
should not need it to play. The keyword glossary is [`keywords.md`](keywords.md).

---

## What you need

- A **Starter Bag** of 10 cards and a **Harvester**, per player
- **The Aedyn**: one shared deck of 80 cards
- A **playing field of 5 columns by 6 rows**

## Zones

The shared Aedyn deck sits at the **middle-left of the board**. Everything else is per player and
sits on that player's own side of the table, so nobody ever reaches across.

| Zone | What is in it |
|---|---|
| **Playing Field** | The grid, **5 wide and 6 deep**. Where the battle happens. |
| **Deck** | Your Starter Bag, face down, at the start. |
| **Drained Zone** | Your drained cards, face up. They come back on your next reshuffle. |
| **Decay Zone** | Your decayed cards, face up. They are out of the game for good. |
| **The Aedyn** | The shared 80-card deck, face down, middle-left. |
| **Observation** | **Your** 3 face-up cards from the Aedyn, on your side. |
| **Observation Decay** | Cards decayed *out of your Observation*, before anyone owned them. |

**There are four decay piles and they never mix** — two Observation Decay (one per side) and two
Decay Zones (one per player). Which pile a card goes to depends on where it decayed from:

- Off your Observation, or from the refresh valve, or from Scout → **your Observation Decay**.
- Out of your hand, deck or field → **your Decay Zone**.

**When the Aedyn runs out, shuffle both Observation Decay piles back into it.** The Aedyn cannot
run out permanently. A player's Decay Zone is *never* reshuffled into anything — that is the whole
difference between Drain (comes back) and Decay (does not).

## Card layout

- **Border:** attack pattern
- **Background:** card picture
- **Upper right corner:** Root cost, in green
- **Middle:** name, Attack, HP, Movement
- **Bottom:** effects, with one glyph per row down the left edge — `∞` permanent,
  white `(1)` once per turn, turn arrow when exhausted. **The white (1) is not a price.**

---

## Setup

1. Shuffle all decks.
2. Rock Paper Scissors; the winner decides who starts.
3. Both players place their Harvester face down in the centre of their first row, then reveal
   at the same time. **The field is 5 columns wide, so a row has an exact centre** — the two
   Harvesters end up in the same column, facing each other five rows apart.
4. **Each player reveals 3 cards** from the Aedyn into their own Observation.

### Which way is forward

The two players sit at **opposite ends** of the field, and each plays their cards the right way up
*for themselves* — so a card is always read from its owner's seat, and one player's board is the
other player's board turned around.

This is what the border arrows mean. An arrow pointing "up" on a card points **away from its
owner, toward the opponent**, whichever side of the table that owner is sitting on. Nothing on a
card is printed twice for the two sides; you turn the card, not the rules.
5. Take turns.

## Winning

The opponent's Harvester reaches 0 HP. It stays on its tile — the game ends around it.

If **both** Harvesters fall in the same exchange there is no draw: the player whose turn it is
loses. There is no honour in killing the other Harvester while dying with it, and retaliation
cannot be declined, so only the active player chose anything.

---

## The turn

### Preparation Phase

1. Reset your Root to 0.
2. Drain your whole hand into your Drained Zone.
3. Draw 5 cards. **Only in the very first turn of the game, the starting player draws 3 instead**,
   to make up for going first. If you cannot draw that many, shuffle your Drained Zone back into your deck first.
4. You may exhaust your cards and activate their exhaust effects.

### Action Phase

Three steps, **in any order, each once per turn**. You **say which step you are in** before you
act in it, and doing so ends the one you were in — so a step is spent by being entered rather than
by being finished, and a step you have left is not one you can go back to. Buying, eating a Fruit
and activating an effect belong to no step and stay available throughout the turn, Preparation
included.

- **Movement Step** — move your cards, up to each card's Movement.
  - Cards move **horizontally and vertically only, like a rook**. Each tile costs 1 movement
    point, and a card cannot move through an occupied tile.
  - **Move Diagonally** lets a card step diagonally for **1** point, and it may do so **even when
    both tiles beside it are occupied** — the diagonal is a step of its own, not a shortcut.
  - Movement is calculated all at once, not tile by tile. Activate effects before or after a
    card's move, not during it.
- **Summon Step** — place a creature on any unoccupied tile shown by a summon arrow on any of
  your cards. **Summon range is not exclusive to Harvesters**; some creatures carry one too, so
  the number of summons you get is the number of free summon tiles you control.
  - Creatures enter the field **exhausted**, unless the card says otherwise (Swift).
- **Strike Step** — fight with each of your creatures.
  - The target must be **in range** of the attacking card's printed pattern.
  - If they are in range of *each other*, one **strikes** and the other **retaliates**.
  - Friendly fire is always off.
  - A card with reach greater than 1 can only strike the **nearest** card in a direction, unless
    an effect says otherwise — a card standing behind another is not a target.
  - **Taunt:** if a card you could attack has Taunt, you must attack that one. If **two** of your
    legal targets have Taunt, you cannot attack with that card at all — you can never satisfy
    both. Two Taunt creatures standing in a line do not do this, because the one behind was never
    a legal target; two standing in different directions do.
  - You never have to attack.
  - **An exhausted card projects no range.** It cannot strike, cannot retaliate, and cannot be
    the reference point for another card's effect. It can still be attacked, and still Taunts.

### End Phase

Everything here happens **simultaneously**.

- Untap **your** cards — your Harvester too, not only your creatures. The opponent's stay as they
  are, so a card you exhausted during your turn costs *them* their next turn with it.
- **Creatures regenerate:** remove all damage from every creature, both players'. **Harvester
  damage is permanent** and never clears.
- Temporary stat changes expire.
- Declare the end of your turn.

Because the End Phase is simultaneous, **nothing ever dies from the turn ending.** A card that
survived the turn survives the transition, even if it loses temporary HP.

Because creature damage clears every turn, **damage that does not kill within the turn is
undone.** The Harvester is the only thing damage accumulates on, which is what makes it the win
condition.

---

## Buying from the Observation

You may buy at any time during your turn, unless something says otherwise. A bought card goes
into your **Drained Zone** — you get it on your next reshuffle, not this turn.

- **Your own Observation** costs the card's printed Root price.
- **Cross-buy:** you may buy out of your **opponent's** Observation for **+1 Root**. The
  surcharge is flat and never scales, so it matters early and stops mattering late — by then
  nothing on their side of the table is safe either.
- **Your own faction is not surcharged.** A card of your Harvester's faction costs its printed
  price out of *either* row. So your colour is what you reach across the table for, and a player
  watching their own Observation knows which of their cards are not safe.
- **Refresh valve:** once per turn, pay **1 Root** to decay one card in your own Observation and
  refill it. This is what stops a row of three unaffordable cards from freezing.
- **Refill on demand.** A slot refills only when a card leaves it, never on a timer.

**Scout** always refers to **your own** Observation: the chosen card goes into your Observation
and one of your Observation's cards decays. It is the premium version of the refresh valve —
choose from several instead of taking what comes.

---

## Fruits

A Fruit is **set on a card**, and that card is its **Consumer**. A Fruit is spent as soon as its
effect has resolved: it goes to its owner's Drained Zone and comes back on the next reshuffle.

- **Every Fruit needs a Consumer**, even one whose text never mentions it — Provisions is still
  set on a card. On turn one the only legal Consumer is your own Harvester.
- Unless the Fruit says otherwise, its effect refers to the Consumer.
- The Consumer may be **your opponent's** card.
- **A Fruit's effect pays the Consumer's controller**, unless the Fruit says otherwise. Feed a
  Provisions to an enemy card and *they* get the Root — so setting a Fruit on their side is a way
  to buy board access, never a free choice.
- Any card can eat multiple Fruits per turn.
- **"Once per turn" is per card, not per player.** You may eat every Provisions in your hand in
  the same turn, each for its 1 Root.

**Normal effect:** activatable in your turn, at any time.
**Quick effect:** activatable in **either** player's turn, at any time, as a response.

---

## Harvester transformation

A Harvester with a **DNA symbol** flips to its Root-Induced form the moment its printed condition
is met. Four conditions exist, one per Harvester group:

- your HP is 3 or less;
- you buy a 7+ cost card from the Observation;
- there are 3+ Symbiosis cards nearby;
- **the enemy Harvester transforms.**

Transformation is **mandatory, automatic and one-way.** It is not something you choose or respond
to — it happens as soon as the board says so, once everything else has finished resolving.

The Harvester **keeps its tile and keeps its damage**, and does **not** become exhausted. Because
damage is tracked rather than subtracted, a Nobb at 3 HP (2 damage on a 5 max) becomes a 6 max
with the same 2 damage — 4 HP — and then his `Enter: Heal (2)` takes him to 6.

Transformation **counts as entering the field**, so an `Enter:` effect on the Root-Induced form
fires.

---

## Exhaustion

Exhausting is turning a card sideways. An exhausted card cannot move, strike, retaliate or
activate effects, and **projects no range**.

- You exhaust your own cards to pay for their exhaust effects, which costs you the rest of that
  card's turn.
- **You may exhaust an opponent's cards** with an effect. Since the End Phase only untaps the
  active player's creatures, that costs them their *next* turn.
- **An exhaust effect only fires when its own controller exhausts the card.** An opponent
  exhausting your card triggers nothing.

---

## The chain

**A chain is resolved from the back.** The last thing added is the first thing to happen.

**Started by:** eating a Fruit · activating a non-permanent effect · summoning · moving ·
striking · a triggered effect firing. **Buying never starts a chain** — it is not an effect.

**Chainable in response: Quick effects, and nothing else.** A normal effect may *start* a chain
and may never join one. That is the whole difference the word `(Quick)` buys.

Each time something is added, both players get a chance to respond — **the player whose turn it
is first**, then the other. Responding adds to the chain and asks again. When neither adds
anything, the chain resolves from the back. You may respond to your own cards.

**What a card does is decided when you play it, not when it resolves.** You pay its price and
name its targets as you add it to the chain. If a target is gone by the time it resolves, that
part simply does not happen and you get nothing back — which is exactly what makes a 1-Root
Vortex Bloom worth holding: whirl the defender and the attack it was answering hits nothing.

A Strike is cancelled if the striker's HP reaches 0 in the same chain.

**Effects that trigger while a chain is resolving wait for it to finish**, and then go on a new
chain together — so a Lie in Wait that fires mid-resolution is answerable like anything else. If
several of yours trigger at once, you choose the order they go on in; the active player's go on
first. Keep going until nothing new happens.

---

## Effects — general

- **The Harvester does not count as a creature.**
- "Until end of turn" means the turn the effect was activated.
- A once-per-turn effect needs the card to be **unexhausted**. You may use it in your Preparation
  Phase and exhaust the card afterwards.
- Permanent effects are always on.
- **+X/+Y/+Z** is +X Attack, +Y HP, +Z Movement.

### Keywords

The glossary is [`keywords.md`](keywords.md), generated from
`shared/protocol/keywords.json`. It is the single source for what each keyword means, which cards
use it, and whether it is implemented, proposed, reserved or deferred.

It is kept out of this file deliberately: the engine reads the registry, so a definition edited
here and not there would silently disagree with the game. This document holds the *procedure*;
the glossary holds the *vocabulary*.
