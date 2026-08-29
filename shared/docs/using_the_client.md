# Using the client

**How to play Aedyn Climb on a screen.** The rules themselves are
[`rules_overview.md`](rules_overview.md) -- this is only what the mouse does, what the colours
mean, and where each part of a turn is driven from.

Split out of `README.md`, which had grown into two documents wearing one title: how to RUN the
thing, and how to PLAY it. A playtester needs this one and one command; nobody needs both at once.

Everything below is the client rendering answers the engine sent. Nothing here is a rule -- if the
board will not let you do something, that is the engine, and the client is usually able to say
which rule (see *When a target you expected is not offered*).

---

## Moving, summoning and striking


* **Drag a card where you want it.** Press on a creature and the tiles it may reach light up;
  release on one and it goes. Press on a Fruit in hand and drop it on the card that should eat it.
  Green is your side of a move, red is the opponent's card you are about to strike or feed.
* **Or click twice**, if you prefer: click the card, then click a lit tile. Same actions.
* **Release anywhere unlit to change your mind.** Nothing is sent.
* Occasionally a tile lights that you can reach **two different ways** -- walking there, or
  jumping off one of your own cards. The client will not choose for you: it draws both routes and
  puts a numbered chip above the square, and you press the one you meant.

## The phase bar

The bar across the top is where a turn is driven from.

* **Press a Step to enter it.** Nothing on the board is legal until you do: in the Preparation
  Phase there is no move, no summon and no strike, which is what stops a mis-drag spending a Step
  you did not mean to take.
* A chip with a **hollow square** is a Step you may enter; a **filled square and an amber fill**
  is the Step you are in. A **struck-through** chip is spent -- and a Step is spent the moment it
  is entered, so pressing Strike while you are moving ends the Movement Step for good.
* **End Phase** ends your turn. The bar then reads *opponent's turn* and everything goes dark,
  which is the same emptiness a board with nothing lit is showing.

## The market and your Root

** Your Root total is top left, under the Root symbol; it resets to 0
every Preparation. Each of the six Observation cards shows **what you would pay for it** -- which
is the printed price out of your own row, a Root more across the table, and the printed price
again for a card of your own faction wherever it is. A card is **lit when you can buy it and grey
when you cannot**. Both numbers are the engine's answers rather than the client's. **Click a lit
card to buy it.**

## The refresh valve

** Once a turn, for 1 Root, you may decay one card in your own Observation and
turn over its replacement -- which is what stops a row of three cards you cannot afford freezing
you out of the market. A slot you may spend it on wears a **Refresh** chip beside it; press the
chip, not the card, since pressing the card buys it. The chip goes when the valve is spent, and it
never appears over the opponent's row, because the valve is never anyone else's.

## When a target you expected is not offered

** A card the geometry reaches that a *rule* is
withholding is drawn differently from one that is simply out of range: its square wears a hatched
grey outline and the card itself greys out. Point at it and the panel on the right says why;
press it and the same line appears under the board -- *Not a legal target — Taunt (Chomper)*.

The commonest cause is **Taunt**: while a Taunt card is a legal target for your attacker, it is
the *only* one, and two of them in different directions leave that attacker unable to strike at
all. Both halves of the explanation come from the engine, which is the point -- what a card could
otherwise reach is geometry, and the client is not allowed to work either out.

## Piles, cards and the inspector

** Click a **Drained** or **Decay** pile beside the board and it opens: the
cards in it, at a readable size, with the count in the title. Both players' are face up at a
table, so both open -- and hovering a card in there feeds the panel on the right like anything
else. Click anywhere outside, press the pile again, or hit Escape to close it. The **Sproutbag**
and the **Aedyn** do not open, and not because the client refuses: their contents are never sent,
so there is nothing to open.

**Using a card's own effect.** Click one of your cards and any effect the engine will let you use
appears as a chip above it -- `Exhaust: Gain 2 Root.` Press it and it happens. An effect names no
square, so there is nothing on the board to drag it onto; the chip is its place. A card with no
chip has nothing it may do right now, and that is the engine's answer rather than the client's.

**When a game ends** it says so across the middle -- *You win* or *You lose*, and which turn it
was. The board stays where it was underneath, since that is the thing worth looking at.

## The chain

** Down the left, whenever anything is waiting to resolve: one card per link, newest
at the top, because the last thing added is the first to happen. A blue rim is yours and a red one
is the opponent's.

* When something is added, you are asked **Respond?** if you have anything Quick to answer with.
  Feed a Quick Fruit exactly as you would on your own turn -- drag it onto the card that should
  eat it -- or press **Pass**. Nobody is asked when they have nothing that could answer, so a
  window you never see is a window you had no move in.
* Where an effect has to ask you something -- **choose a target**, **choose a tile**, **choose a
  number** -- the question is printed under the phase bar and the answers are lit on the board or
  offered as chips beside it. Clicking one answers. Nothing else on the board is legal until you
  have, which is the engine's doing rather than the client's.
* **Waiting triggers** are the second list. They fired while the chain was resolving and go on
  together afterwards; where two of yours fire at once you click them in the order you want them
  to happen.

**What a card is at, versus what it prints.** A card on the board shows its LIVE numbers: the
heart is how much HP is left, and a stat that is not what the card printed is ringed -- red below,
green above. So a damaged creature counts down on its own heart, and one standing under a buff
says so where you are already looking. The engine sends those numbers; the client never adds
anything up.

**Reading a card.** Hover anything face up -- a creature, a card in hand, a card in the market --
and it appears full size on the right after a moment. Point somewhere else and it goes, so what is
on the right is always what is under your pointer. It holds still while you are dragging.

The panel is always the card **as printed** -- it is what you check a rule against. For a card in
play, the line under it says what that copy is at: `HP 3/4 · Attack 2 (prints 0) · exhausted`.

**Nothing lights when the engine offered nothing.** A dark board and a hand of dimmed cards is the
correct picture for the seat that may not act -- see `client/board/targets.gd`, which reads tiles
out of `legal` and works nothing out for itself.

---

## Starting a game

**Play** on the main menu opens *A new game*. One row of chips picks the opponent -- the bots this
server has, or the three ways the other seat is a person (someone beside you on this screen, someone
on the network, or joining a game somebody else is hosting). Under it each seat has a column: the
Harvester as a row of chips, that Harvester's own line underneath, and the bags you could start
with. **the usual** is what the engine deals a seat that packs none; everything below it is a bag
you kept, and each row spells out what is in it (`3x Chomper · 7x Provisions`) and how many cards it
comes to, so a bag that has gone stale is visible before **Deal** rather than after.

Choosing a Harvester changes which bags are offered, because a bag belongs to a landscape. Choosing
a bag that was saved with a Harvester switches to that Harvester -- you saved the pair.

Their column disappears when the other seat is a stranger: somebody on the network packs their own
bag, and choosing one for them would be sending a bag for a seat this client does not hold.

**Manage bags** goes to the bag screen and comes straight back here, with anything you packed
already on the list.

---

## Packing your own Starter Bag

**Pack a bag** on the main menu, **Manage bags** on the play screen, or **B** inside a game before
anybody has acted. The screen is three columns: the card you are pointing at on the left with the
filters under it, the whole starter shelf in the middle, and the bag itself on the right.

Click a card on the shelf to pack one more; the `-` and `+` beside its line in the bag column take
them away again. Type in the search box to narrow the shelf by name or by what a card does, and use
the chips on the left to narrow it by type, keyword or landscape. There is no filter or sort by
**cost**, because no starter card has one.

**Every starter card is on the shelf, including the ones you may not pack.** A Harvester packs its
own landscape's cards and nothing else, so at any moment six of the eight belong to somebody else.
Those are drawn dimmed with a red rim -- *not yours*, which is different from *wrong*. Pack one
anyway and the tile turns fully red and says **NOT VIABLE**, the count line above the bag turns red,
and the line under it names the cards and the Harvester that cannot take them. **Deal with this
bag** stays locked until they are gone.

They are shown rather than hidden on purpose. Filtering the shelf down to your own two cards made
the restriction invisible: with nothing on screen that could break the rule, there was nothing to
learn, and "there are only two starter cards" is a different game from "these two are yours and
those six are somebody else's".

Name a bag and press **Save** to keep it. Kept bags are listed under the buttons -- press the name
to load one, **Delete** to throw it away -- and appear on the play screen for both seats. They are
stored per landscape in Godot's `user://` directory, one player's preference on one machine, which
is why they are not in the repo and never in a build handed to somebody else. A bag remembers the
Harvester it was packed for, and choosing it on the play screen brings that Harvester with it.

**What you are choosing today is a ratio.** The shelf is eight cards -- four landscapes x (one
creature, one Provisions) -- and a bag holds ten of your own landscape's two, so this is 7/3 against
9/1 against 5/5 with a picture on it. That is Q26's sweep in a player's hands. Whether a bag may
hold ANOTHER landscape's starters is Q27, a rules question, and `CLAUDE.md`'s balance order says the
pool widens after the Aedyn is tuned. The screen reads the shelf and the rule from the engine, so a
wider pool arrives without it being touched -- and the day a pool holds a card of another landscape,
that card simply stops being red.

Three things the engine decides and the client only relays: **ten cards** (a bag of another size
would change the opponent's shuffle, so one seed would stop meaning one game), **your own landscape's
cards**, and **before the first action** -- a bag is what you bring to the table. Each refusal
arrives as an ordinary ERROR.
