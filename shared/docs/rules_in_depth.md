# Rules — in depth

The edge cases. [`rules_overview.md`](rules_overview.md) is enough to play a game; this file is
what you open when a question comes up at the table and the overview does not settle it.

Everything here is a **ruling**, not a proposal. Where a ruling came out of a numbered question,
the number is cited and the full argument is in [`closed-questions.md`](../../project_management/closed-questions.md) —
this file says what the rule *is*, that one says why. Modelling questions (how an effect is
encoded, what a selector is) live in [`effect-model.md`](effect-model.md) instead.

---

## The principle behind most of these

> **Physical playability is a rules constraint.** A rule that is defensible on paper but needs
> bookkeeping no table would actually do is the wrong rule, however clean it looks in an engine.

The digital version exists to refine a **board game**, so wherever a ruling below looks like it
gave up some precision, this is usually why. It is the rules-side twin of the frame-legibility
principle in [`effect-model.md`](effect-model.md): that one governs what a card can *show*, this
one governs what a turn can *ask of the players*.

---

## Damage, HP and the End Phase

### Damage is tracked, never subtracted (Q10)

A card has a maximum HP and a number of damage marks. Nothing ever writes down a "current HP".
This matters because HP maximums change — buffs, auras, transformation — and a marked-damage
model gives the right answer every time without anyone recomputing anything.

### Creatures clear all damage at end of turn; Harvesters never do (Q10)

Chosen because tracking chip damage across turns on a dozen creatures is not something a physical
table will do.

**Consequence for balance:** damage that does not kill a creature *within the turn* is undone. So
removal that dodges damage entirely — Conqueror's decay, Drain, Paralyze, Exhaust — and anything
granting a second attack are worth more than their raw numbers suggest, and durable walls are
worth more than their stat lines.

### Losing a temporary +HP never kills (Q9)

The End Phase resolves **simultaneously**: a buff expiring and creature damage clearing are one
instant, not a sequence with a lethal gap in it. A card that survived the turn survives the turn
ending.

If losing a bonus *would* leave damage at or above the new maximum, **reduce the marked damage to
leave the card at 1 HP**.

This holds for **any** loss of a bonus, not only expiry in the End Phase — including moving out
of an aura mid-turn. On creatures the second clause barely matters, since their damage clears
anyway; it exists for Harvesters, which keep theirs.

---

## Winning

### A Harvester at 0 HP stays where it is (Q63)

It is not drained, it does not vacate its tile, and it goes to no pile. At a table the game simply
ends and the board stays as it is, so the win is read off the **HP where the Harvester stands**
rather than off it having been moved anywhere. This matters beyond tidiness: while a dead Harvester
was swept up like a creature, Conqueror's `ON_DRAIN` could fire on the end of the game.

### Both Harvesters falling at once: the player whose turn it is LOSES (Q64)

**There is no draw.** If an exchange leaves both Harvesters at 0 HP, the game is won by the player
who was **not** active.

*There is no honour in killing the other Harvester while dying with it.* A player who takes the
enemy down and falls in the same blow has not won — they have thrown themselves at the ending.
The rule follows the fiction, and the fiction here is also the fairer reading: **retaliation cannot
be declined**, so of the two players only the active one chose anything at all. Both Harvesters'
damage marks are public and never clear, so nobody is ever surprised by this — walking into a
mutual kill is a decision made with the numbers face up.

**This is a common outcome, not a formality.** Retaliation makes it 4.2% of measured greedy
self-play games, 23% of mirrors, and 97% of the Tharo mirror. In a mirror it means the whole
matchup can turn on who strikes first.

Worded about the **active player** rather than the attacker, because the last point of damage does
not have to come from a strike — a defender's `PERMANENT` row can land it during your turn, and
there is no attacker to name in that case. The player whose turn it is still chose to be there.

> **A mirror decided by who moves first is a statement about the combat maths, not about this
> rule.** If striking an equal defender always loses, the first player is in zugzwang in every
> symmetric position. That is worth re-measuring when `attack` and retaliation are next looked at;
> it is not a reason to award the trade differently.

---

## Striking — who you may hit, and what spills over

### Work out legal targets first, then apply Taunt (Q38)

Taunt is a constraint on **which** of your legal targets you must pick, and it is computed over
targets you could actually attack — never over raw geometry. In order:

1. Find the attacker's legal targets: its printed pattern, the **nearest card in each direction**
   (a card standing behind another is not a target unless the attacker has Shoot High), friendly
   fire off, and an exhausted attacker projecting no range at all.
2. **One** of those has Taunt → if you attack, it must be that one.
3. **Two or more** have Taunt → the constraints contradict each other and **the attacker cannot
   strike at all this turn.**
4. **None** → choose freely.

Taunt never makes attacking *mandatory*. Declining to strike is always legal; case 3 is the
stronger statement that even the Taunt cards themselves cannot be hit.

**This makes reach and position matter more than stats.** Some consequences, all of which follow
from the order above rather than from extra rules:

- **Two Taunt creatures in a line lock nothing.** The far one is behind the near one, so it is not
  a legal target and never constrained anybody. A reach-2 attacker walks into that pair and hits
  the front card.
- **Two Taunt creatures in different directions lock everything.** Left and right, or front and
  side: both are legal targets, both demand the attack, and the attacker stands there.
- **Shoot High is a liability here.** It makes the card *behind* a legal target too, so a line of
  two Taunt creatures locks a Shoot High attacker that an ordinary one would have struck through.
  A keyword that is otherwise pure upside has a real cost against a Taunt board.
- **Longer reach is easier to lock**, because it sees more legal targets. The narrow attacker is
  the one that keeps swinging.
- **Your own Taunt creatures never constrain you** — friendly fire is off, so they were never
  legal targets.
- **Retaliation is not a choice**, so Taunt does not touch it. A locked attacker still strikes
  back when it is attacked.

**An exhausted card still Taunts.** Q32 says an exhausted card projects no *range*; being a target
is not projecting anything, and a tapped body is still the obvious thing on the board to hit. One
rule rather than a rule with an exception.

### Breakthrough spills over remaining HP, not maximum (Q37)

Damage beyond the target's **remaining** HP — its current maximum less the damage already marked
on it — goes to the enemy Harvester.

So **softening a wall makes it a worse wall.** Chip a 3 HP creature for 2 and a 5-attack
Breakthrough creature now spills 4 rather than 2.

The thing that keeps this from being a free Harvester clock is the End Phase rather than the
arithmetic: **creature damage clears every turn**, so the softening and the breakthrough have to
happen in the *same* turn and cost two attackers, one of which spends its Strike on a creature it
does not kill. Watch it in Phase 4 anyway — three cards carry Breakthrough, and Granite Magora
grows permanently every time it reaches a Harvester.

---

## Exhaustion

The basics are in the overview. Five rulings keep exhaustion from being oppressive, and all five
matter to the engine.

### The End Phase untaps only the ACTIVE player's cards

This is the one people get wrong at the table, and the misreading is always the same: *exhaustion
lasts until end of turn.* It does not. It lasts until **its controller's** End Phase.

So the two directions cost different things:

- exhausting **your own** card costs you the rest of *this* turn with it;
- exhausting **an opponent's** card costs them their *next* turn with it, because your End Phase
  does not untap their board.

That asymmetry is the whole point of an effect that taps an enemy — Marco's `Strike: Exhaust the
attacked card` and Coralwhipper's are the two in the set. Read the other way, "untap each
creature" would make exhausting an enemy pointless, which is what Q30 settled. It is also what
makes *cannot retaliate* load-bearing rather than dead text in the definition: Coralwhipper
strikes, exhausts, and the follow-up attacks come in unanswered.

The overview says this in the End Phase and again under Exhaustion. It is restated here because
this is the document you reach for when the question comes up mid-game.

### A staple fires only when its controller exhausts the card (Q31)

The frame's turn-arrow glyph marks *a move you make*. An opponent exhausting your card triggers
nothing — otherwise every enemy-exhaust effect would pay its own victim.

### Retaliation survives its own exchange

A creature exhausted, pushed or moved **by the very attack it is defending against** still strikes
back. Resolve the exchange first, then apply the effect.

Worded about retaliation rather than about Strike ordering on purpose: `Strike: +1/0/0` must still
resolve *before* damage. Without this rule, "Strike: Exhaust the attacked creature" would mean
attacking with total impunity, forever.

### An exhausted card projects no range (Q32)

So it cannot be the reference point for another card's effect either — "in range of your Beetles"
ignores an exhausted Beetle, and Jump's "unexhausted" wording is an instance of the general rule
rather than a special case.

### Decaying replaces exhausting (Q39)

A `(Decay)` price is paid **instead of** tapping, not on top of it. Five cards print it —
Venomplum, Aquagem, Dreadcoil Leviathan, Turtle Lion, Enigma Berries — and the card goes to the
Decay Zone, so there is nothing left on the table to turn sideways.

The general form, which matters once a card exists that could do both: **a card that decays does
not also exhaust.** Nothing in the set has a decay effect *and* an exhaust effect, and none should
— the two are alternative ways of spending the same card, and a frame that drew both glyphs on one
row would be asking a player to pay twice for one activation.

They therefore share the frame's **third row**, the one that means *spend this card*, and are told
apart by the glyph: the turn arrow for exhausting, its own symbol for decaying. Worth the second
symbol because the difference is permanence — an exhausted card comes back at your End Phase, a
decayed one is out of the game — and that is not something a player should have to read the text
to discover.

### Why tapping is safe as a physical marker

Rotating a card changes which way its printed border arrows point. Since a tapped card neither
acts nor projects range, its orientation never has to be read by anyone — so the rotation is pure
signal and carries no risk of misreading the pattern.

---

## Summoning by effect (Q51)

The **Summon Step** is bounded by summon arrows: you place a creature on a free tile shown by one
of your cards, and the number of summons you get is the number of free summon tiles you control.

**An effect that says where a card goes is not bound by that.** If a card's text names a
destination, that destination is legal, whether or not any summon arrow reaches it. The only
thing that stops it is the tile being **occupied**.

Bronn is the worked example, and shows why the two never conflicted: his printed summon arrow
points **west**, while his effect summons a Shieldog **in front**. Both are true at once — the
arrow governs his ordinary Summon Step, and the effect carries its own destination. A future card
reading *"may be played in front of your Harvester"* works the same way and needs no arrow there.

Three consequences worth stating, because an implementation guesses each of them wrong by
default:

- **An effect-summon does not consume your Summon Step.** The Step is an action you take in your
  own turn; an effect that summons is not that action. Bronn's fires in the *opponent's* turn,
  where you have no Step at all.
- **A mandatory effect is not an offer.** Bronn's Shieldog sits on the permanent row, so it
  happens; a once-per-turn row would be an activation the player may decline. That is the
  difference between the two glyphs, and it is the whole reason the row matters.
- **A summon may be temporary.** "Sacrifice it at the end of this turn" is the summon's
  *lifetime*, not a second effect waiting to fire — so no end-of-turn trigger is involved.
  Whether the Shieldog then reaches the Decay Zone or simply ceases to exist is **Q20**, and
  Bronn makes that question recurring rather than occasional: one token every opponent turn, for
  the whole game.

---

## Harvester transformation

The overview covers what happens. These are the parts that only matter once effects are flying.

### It is a state-based check, not a chained trigger

Evaluated **after a chain fully resolves**. Mandatory, and it cannot be responded to. This is
consistent with the existing "a Strike is cancelled if HP reaches 0 in the same chain" rule.

### The check re-runs until the board is stable

One of the four conditions is *"the enemy Harvester transforms"*, which makes transformation
self-referential: one Harvester flipping can flip the other. A single pass would leave a Harvester
that should have transformed sitting untransformed until something unrelated happened, so the
check repeats until nothing changes.

The condition is written to read **board state** ("is the enemy Harvester transformed?") rather
than to catch an event, which is exactly what makes re-running it safe.

### Entering the field, without being summoned (Q18)

Transformation counts as entering the field, so an `Enter:` effect on the Root-Induced form fires
— but the Harvester keeps its tile, keeps its damage, is **not** exhausted, and the change is
one-way.

This is not a special case invented for one card: the only card in the whole set that uses the
`ENTER` trigger at all *is* a Root-Induced form, so transformation is the only way that trigger
ever fires.

### Transformation can cost you something

Nobb is 2/5/1 `\^/` → 3/6/1 `\ /`. The Root-Induced form gains +1/+1 **and loses the ability to
attack straight ahead**, keeping only the two forward diagonals. Recorded loudly because it reads
like a transcription error and is not one (Q16) — an upgrade with a real downside on it.

---

## The three Steps

### A Step is entered, not merely finished (Q59)

You say which Step you are in before you act in it. Nothing on the board is legal until you have:
in the Preparation Phase there is no move, no summon and no strike, and the Action Phase begins
the moment you enter your first Step.

**A Step is spent the moment it is entered.** Entering the next one leaves the one you were in,
and a Step you have left is never available again — so the three are still *any order, each once*,
with *once* counting having been in the Step rather than what you did there. A player may still
move two cards and then a third: that is all one Movement Step.

There is no way to leave a Step without entering another or ending the turn, because there is
nothing to gain by it. Leaving early can only cost a player something, and an action that can
only ever hurt is a trap at the table and a wasted index in the Phase 6 action space.

**What belongs to no Step stays available throughout the turn**, Preparation included: buying from
the Observation, the refresh valve, eating a Fruit, and activating an effect. That is what keeps
the Preparation Phase what it is — where Root is made and cards are bought — rather than a phase
in which a player may do nothing at all.

---

## The chain (Q23)

The overview is enough to play. This is the exact model, because the chain is the one part of the
game where a vague rule and a precise implementation come apart quietly.

**What the set actually asks for.** Three cards in the whole First Set can respond to anything —
Bulwark Shieldfruit, Fire Berries and Vortex Bloom, all Fruits, all `(Quick)` — and all three are
answers to a Strike. Seventeen more effects fire off a board event. That is the entire job. The
model below is sized to it, and deliberately does not build the priority machinery a game with a
face-down trap zone needs, because Aedyn Climb has no face-down anything and every response comes
from a hand whose size both players can see.

### A link is added, then everyone gets a say

A chain is a stack of **links**. Adding one opens a **window**: the **active player** is asked
first, then the other. Adding another link opens a new window on top of it. When a window
completes with neither player adding anything, the chain resolves **from the back**.

**You may chain to your own link.** Eating Fire Berries and then chaining Bulwark Shieldfruit onto
it is legal and is the intended way to stack answers.

Asking the active player first is the same rule as the trigger ordering below, on purpose: where
two players want the same moment, the turn's owner goes first. One principle, used twice.

### Only Quick effects respond

A normal effect may **start** a chain and may never **join** one. This is what the printed
`(Quick)` buys, and without the restriction the word would mean only "in the opponent's turn"
while every other effect kept full response rights in your own.

It costs the turn player something real: you cannot hold a normal effect back to see whether the
opponent answers, then commit. You could always have activated it first, and that is the trade.

### Buying is not a link

You may buy at any time in your turn, but buying is not an effect and starts no chain, so nobody
responds to it and it cannot be done while a chain is open.

### Prices and targets are locked when the link is added

Q5 already made the cost part of the activation. The same instant fixes the targets. At
resolution the board may have moved on, and then:

- targets that are gone are **skipped**;
- if **every** target is gone, the link does nothing at all;
- **the price is never refunded.**

This is what makes Vortex Bloom worth its 1 Root. Whirl the defender in response to a Strike and
the attacker's printed pattern no longer reaches it, so the Strike resolves against nothing. The
Root and the Fruit are spent either way.

### Triggers wait for the chain to empty

An effect that triggers **while a chain is resolving does not interrupt it.** Triggers are
collected as they fire; when the chain is empty they go on together as a **new chain**, which has
its own windows and can therefore be responded to. Then the state-based checks run — deaths,
Harvester transformation — and the whole cycle repeats until a pass changes nothing.

The loop is not decoration: Turtle Lion watches Lie in Wait fire, and both Doralu forms watch
Conqueror, so one trigger firing is routinely the thing that fires the next.

### Several triggers at once

The **active player's triggers go on the chain first**, then the other player's. Each player
**orders their own** — two Lie in Wait creatures both seeing the same enemy step into range is an
ordinary board state, and which fires first can decide whether the second still has a target.

Whether a trigger happens at all is not part of this: the frame's glyph already decides it (Q51).
A permanent row happens; a once-per-turn row is an offer the player may decline.

### Inside a Strike

A Strike is one link, and resolving it runs in a fixed order:

1. `ON_STRIKE` effects resolve — this is why `Strike: +1/0/0` reaches the damage step in time.
2. Damage and retaliation apply **simultaneously**, which is why a creature exhausted or pushed by
   the very attack it is defending against still strikes back.
3. `ON_KILL` and `ON_DAMAGE_DEALT` fire, and go onto the **new** chain with every other trigger.

A Strike is cancelled if the striker's HP reaches 0 in the same chain.

### Several Fruits on one Consumer (Q22)

Each Fruit is its own link, so the ordinary rule applies and **the last one eaten resolves
first.** No Fruit exception, and no second ordering rule to remember.

The consequence is worth stating because it surprises people: a Fruit added later **cannot** see
what an earlier one did, while the earlier one sees the later one's result. If you want Fire
Berries' +2 attack to be counted by something, that something must be added to the chain *before*
the Berries.

Two Fruits changing the same stat both apply, and the changes **add**. There is no cap and no
"most recent wins".

### What an implementation gets wrong by default

- **A window with no legal response is not a window.** Where a player has nothing they could
  legally add, the engine does not ask. This is invisible at a table — nobody offers a response to
  an opponent holding no Quick Fruit — and it is what keeps the Phase 6 action space from
  acquiring a decision point after every single move.
- **A new link means a new window**, including for a player who just passed in the previous one.
  Passing declines the current board, not the rest of the chain.

---

## When a condition is read (Q36)

Symbiosis carries `while another Symbiosis card is nearby`; Bronn's Shieldog carries `while it is
not your turn`. The rules said a condition is *checked* and never said *when*.

**Two rules, split by whether anybody is choosing:**

- **A static effect is continuously true.** A permanent effect that grants something is on while
  its condition holds and off the moment it stops. Walk a second Symbiosis creature next door and
  the grant is live immediately; walk it away and the grant is gone.
- **An activated effect is checked when it is activated**, and not again. The board you look at
  is the board in front of you when you use the card.

The **state-based check after a chain resolves** is where the board is reconciled — the same
checkpoint transformation already uses. That is one rule a physical table can follow: things that
are simply true are true continuously, and things you *do* are judged when you do them.

**A condition that lapses mid-chain does not un-do the activation.** Q23 locks an effect's price
and targets when it goes on the chain, and its condition is locked in the same instant. If the
Symbiosis creature next door dies before the link resolves, the effect still resolves — a stale
*target* is skipped, but a lapsed *condition* is not rechecked. Otherwise every response would be
a way to cancel an activation, which is a much bigger card than any Fruit in the set.

**Bronn's Shieldog appears mid-turn**, and this is the case worth stating because the bookkeeping
falls on the player who is *not* choosing. The token needs the tile in front of Bronn free. If
that tile is occupied when the opponent's turn begins and the occupant moves away, the Shieldog
appears at that moment — so an opponent has to remember that vacating the tile hands Bronn a
blocker. That is real bookkeeping, and it is accepted here because the alternative is worse: a
"checked only at the start of the turn" rule would make the same effect fire or not depending on a
moment nobody can see on the board.

---

## Zones — where a card goes when it leaves play

The overview lists the zones. These three rulings say which one a card lands in, and all three
are enforced by `shared/protocol/state.json` rather than only written down here.

### A spent Fruit drains (Q19, timing revised by Q60)

A Fruit that has been eaten goes to its owner's **Drained Zone**, like any other spent card, and
comes back on the next reshuffle.

It goes there **as soon as its own effect has resolved**, not at the end of the turn. Every Fruit
in the set is a single activated row that resolves once, so a spent one left standing on its
Consumer was a card doing nothing on a tile for the rest of the turn — and a card on the board
that means nothing is the worst thing a board can hold.

The window in which a Fruit is on the field at all is therefore *eaten, not yet resolved*, which
is exactly the window [Q35](#a-fruit-goes-wherever-its-consumer-goes-q35) is about: a chain
resolves from the back, so a response that kills the Consumer runs before the Fruit does.

The `(Decay):` clause that Venomplum, Aquagem and Enigma Berries print is an **opt-in**: a bigger
payoff bought by giving the card up for good. If decaying were the default, those clauses would
be charging for something the player was going to get anyway. It is paid at activation and is
unaffected by any of this.

### A token is a creature (Q58)

**A token is a sub-category of creature, not a sibling of one.** Anything that asks about
creatures means tokens too: a board wipe over *enemy creatures* takes a Shieldog, Venomous kills
one, Lie in Wait fires when one steps into range, and creature damage clears off one at the End
Phase.

The `type` field keeps `token` as its own word, and that is not a contradiction — a token really
is different, but the difference is in **where it comes from and where it goes**, not in what it
is on the board. It is created rather than drawn, it is never bought and never in a bag, and it
enters no zone at all when it leaves the field (Q20). None of that makes it a different kind of
body standing on a tile.

So `of: creature` and `where: {type: creature}` both match a token, and `of: token` is the
narrower word for the cards that mean only tokens.

### A token ceases to exist (Q20)

A token that leaves the field enters **no zone at all**. It is not drained, not decayed, and not
counted by anything afterwards.

Bronn's Shieldog is why this is a rule rather than a detail: it is summoned every opponent turn
for the whole game (Q51), so a token that reached the Decay Zone would leave the pile full of
cards that were never bought and never drawn, and every count over that pile would have to
exclude them by hand.

### Jump is one move, and the landing is free (Q57)

*"This card can move onto one of your own unexhausted cards and then into that card's attack
range, landing only on a free tile."* Two halves, and each needed a ruling.

**Moving onto the friendly card is the whole permission.** An occupied tile is otherwise closed,
and Jump opens exactly one: your own side's, unexhausted. Getting there costs movement points
like any other move.

**The hop into that card's range costs nothing.** Jump is a frog's mobility — a card that moves
freely around the board — not a manoeuvre a card saves up for. Any reading that charged for the
landing would make the keyword unusable on Nobb, who has one movement point and prints it.

**It is one move in the Movement Step, never two.** A player who moved onto a friendly card and
then found every tile in its range occupied would have to be allowed to take the move back, and a
rule that needs an undo is not a rule a table follows. So the engine only ever offers a jump that
can complete, and the whole thing is one action.

A jump **counts as Moved by Effect**, with the two below.

### Moved by Effect: Jump, Swap and Teleport — not Fly (Q21)

Lie in Wait triggers on a card being *Moved by Effect*, so the boundary has to be exact.

**The test is who decided, not how far the card went.** Fly changes what an ordinary move may
pass over, and the move is still the card's own Movement Step, so it is **not** Moved by Effect.
Jump, Swap and Teleport each put a card somewhere because an effect said so, and all three are.

Teleport is the one the rules had never stated either way. It is Moved by Effect, with the other
two.

---

## Factions and tribes

### A faction is a landscape (Q6, revised by Q17)

**Forest, Water, Mountain, Valley.** The colour is how the frame prints one — Forest green, Water
blue, Mountain red, Valley yellow — so *"your mountain creatures"* and *"your red cards"* are the
same set. The landscape is the name; the colour is the rendering.

**A colour word never appears in rules text**, and neither does *Jungle*. The green faction is
**Forest**: that is what Dan Root-Induced prints, and the frame outranks the spreadsheet (Q16),
which called it Jungle. Both older words survive only in the importer, which maps them on the way
in so re-reading an old copy of the sheet still lands on the right one.

**Tenagu, Owiya, Balson Peaks and Lowica are places**, not factions — the Forest place, the Water
place, the Mountain place, the Valley place. They name locations in the world and never appear in
rules text.

**There is no faction advantage wheel.** The `Forest > Water > Mountain > Valley > Forest` cycle
on the spreadsheet's Overview tab is not a mechanic; nothing reads it and combat maths ignores it.

### A tribe is a word in the card's name (Q6)

*"Your Beetles"* means any card whose name contains "Beetle". No keyword, no field — readable
straight off the printed card at a physical table.

For the engine and for translators this has one consequence, which is in the i18n section of
`CLAUDE.md`: membership is matched on the stable card **id**, never on the display string, and a
localised name must therefore keep the tribe word visible.

---

## Fruits

The overview has the rules. Two of them are easy to implement backwards, so they are restated
here with the reason (Q11):

- **A Fruit is always set on a Consumer**, including Provisions, whose effect never refers to
  one. This is a property of *being a Fruit*, never a per-card exception — one rule instead of a
  rule plus a list.
- **"Once per turn" is scoped to the card instance, not the player.** A per-player counter would
  cap a seven-Provisions bag at 1 Root a turn and delete the starting economy outright.

### A Fruit's effect pays the Consumer's controller (Q67)

Feed a Fruit to your opponent's card and the Fruit's effect pays **them**. It is what a table
reads off "the Fruit is fed to that card", and it is the only thing that makes the Consumer of a
Provisions a real choice: Provisions never mentions its Consumer, so under the older rule —
everything pays the player *resolving* — setting it on the enemy Harvester changed nothing at all,
and the Phase 6 agents did it constantly for no reason beyond the mask offering it. Now it is a
gift, so you only do it when reaching that tile is worth the Root.

**This is a rule about Fruit, not about gaining Root.** Everything else still pays the player
resolving, which is what makes Coral Koi-Dragon firing an enemy card's effect pay *you*: that card
is about firing another card's effect, not about feeding. Keeping the two apart is the whole
ruling — widening it to every gain would rewrite Koi-Dragon by accident.

The rejected alternative was to forbid setting a Provisions on an enemy card outright. It works,
and it costs an exception to "a Fruit may be eaten off any card" — a special case bought to
legislate away a choice that prices itself perfectly well.

### A Fruit may restrict who eats it (Q41)

Abyssal Tempora prints *"can only be eaten by blue cards"* — its Consumer must be a Water card.
It is the only Fruit in the set that restricts, and the restriction is an **eligibility rule**:
it narrows which cards are legal Consumers, and does nothing at all once the Fruit is eaten.

Two things it does not change. The Consumer may still be **your opponent's** card — a restriction
names a kind of card, never a side — and every other Fruit is unaffected, since needing *a*
Consumer remains a property of being a Fruit rather than something a card declares.

That it is a 7-cost board wipe eatable only by a Water card is the point: if you control no Water
card it is dead in hand, which is most of its price. Worth watching in Phase 4, because on a
non-Water Harvester it may be dead too often to be worth its slot.

### A Fruit goes wherever its Consumer goes (Q35)

A Fruit is set *on* a card. When that card leaves the field — drained, decayed, or removed any
other way — the Fruit leaves with it and is spent, because there is nothing left for it to sit
on. This is a property of the board, not of any card that does the removing.

Inferno Phoenix is where it came up: its wipe takes **enemy creatures**, not enemy cards, so it
never targets a Fruit — and Fruits still leave the field with the creatures they were set on.

### Responding to a Consumer's death (Q22)

A Fruit **may** be eaten in response to its Consumer dying, and this needs no rule of its own: a
chain resolves from the back, so a response added after the lethal effect resolves before it. If
the ordering lets the response onto the chain, it works.

Only a `(Quick)` Fruit can actually do this, since only a Quick effect may join an open chain —
and if the Consumer dies anyway, the Fruit's own effect finds no target and does nothing, with
nothing refunded. Several Fruits on one Consumer are covered by
[the chain](#the-chain-q23): each is its own link, so the last eaten resolves first.

---

## The economy, and why it is shaped this way

The overview states the numbers. These are the intentions behind them, which matter when
balancing rather than when playing.

- **The cross-buy surcharge is flat forever** and deliberately does not scale with income. Early,
  when 1 Root is a third of a turn, it makes your own row the safe buy and reaching across a real
  decision. Late, when it is rounding, nothing on your side of the table is safe any more — the
  opponent's row is effectively a second row they can take from. Rising threat as the game goes on
  is the intended shape, not a side effect.
- **The faction exemption is what makes a Harvester's colour decide something** (Q33 variant 1).
  Q17 asked for the faction to matter and it did not: it gated nothing, no rule read it, and two
  players with different Harvesters bought from the Aedyn on identical terms. Waiving the
  surcharge for your own colour costs one number and produces a real tension — your colour is
  worth reaching for, and the opponent can see which of their cards you are reaching for.

  Stated as *the surcharge does not apply* rather than as *a discount*: nothing ever drops below
  its printed price, so there is no floor to argue about and your own row is untouched. The wider
  variants — a discount on your own row, dropping the surcharge outright — are still open, and
  they are the ones that would put a second variable into the balance order.
- **The refresh valve exists to guarantee no stuck row.** Three slots is small, and a row of three
  unaffordable cards would otherwise freeze with no way out.
- **Mill is a tempo attack, never a clock.** Because the Aedyn reshuffles from the two Observation
  Decay piles, it cannot deck out, so burning cards costs the opponent options rather than the
  game (Q24).
- **A starter card can never enter the Aedyn**, by construction rather than by a rule saying so: a
  starter can only ever decay out of a hand, deck or field, and that route ends in a Decay Zone
  the Aedyn never draws from.

### Open at the table

`Scout(4)` and `Scout(5)` are probably mispriced under the shared deck — milling now denies the
opponent too, and Scout also manages a smaller, private 3-slot row. Flagged for Phase 4 rather
than changed on paper.
