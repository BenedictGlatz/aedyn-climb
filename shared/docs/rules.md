# Rules

Transcribed from `Rules V.5.pdf`. This is the last versioned PDF — going forward, rules
changes are tracked as commits to this file instead of new PDF versions (see CLAUDE.md,
Conventional commits). See CLAUDE.md → Game rules / Resolved decisions for changes that
deviate from and supersede what's written here.

---

## Requirements

- Starter Bag (10 cards)
- The Aedyn (80 cards)

## Zones

- **Playing Field Zone**
  - Here the battle is carried out.
  - 6×5 field
- **Deck Zone**
  - Here your Starter Bag is placed face down at the beginning.
- **Drained Zone**
  - Here your drained cards are placed face up.
- **Decay Zone**
  - Here your decayed cards are placed face up.
- **Aedyn Zone**
  - Here, the Aedyn Deck is placed face down and split in half.
- **Observation Zone**
  - Here, 5 cards from the Aedyn Deck are placed face up.

## Card layout (Kartenaufbau)

- **Border:** Attack pattern
- **Background:** Card picture
- **Upper right corner:** Root Cost
- **Middle:** Name, Attack, HP (Creatures regenerate, Harvesters don't), Movement
- **Bottom:** Effect

---

## Game current

### Winning conditions

- The opponent's Harvester reaches 0 HP.

### Turn

1. Shuffle all Decks.
2. Rock Paper Scissors. Winner gets to decide who starts.
3. **The beginning:** Both players place their Harvesters face down in the center of their
   first row. They then reveal their Harvesters at the same time.
4. The starting player reveals 3 cards of the Aedyn Deck, the other 2.
5. The players take turns making moves, which are explained below.

#### Preparation Phase

Every turn:

1. Reset your Root to 0.
2. Drain all cards in your hand (put all cards in the Drained Zone).
3. The player draws 5 cards.
   - If the player can't draw 5 cards, they shuffle their drained cards back into their
     deck.
4. The player may exhaust their cards and activate Exhaust effects.

#### Action Phase

The following steps can be performed in any order, but only once per turn.

- **Movement Step:** Move your cards (as much as your creatures allow to).
  - Movement is calculated directly and not continuously. You can only activate effects
    before or after the movement of a card.
  - **Cards move horizontally and vertically only — like a rook in chess.** Each tile entered
    costs 1 movement point. A card cannot move through an occupied tile.
  - A card with **Move Diagonally** may also step diagonally. A diagonal step costs **1**
    movement point, not 2, and may be taken **even when both tiles beside it are occupied** —
    the diagonal is a step in its own right, not a shortcut through the two orthogonal tiles.
- **Summon Step:**
  - Summon Sprouts in the green range of your Harvester.
  - Creatures enter the field exhausted (tapped), except stated otherwise.
- **Strike Step:**
  - You can fight with each of your creatures.
  - In order to strike, the target needs to be in range of your attacking creature.
  - If they are in range of each other, one creature **strikes** and the other one
    **retaliates** (strikes back).
  - Friendly Fire is always disabled.
  - If the card has a range of more than 1, it can only strike the nearest card, unless its
    effect says something different.

#### End Phase

- Untap each creature.
- Declare the end of your turn.

In addition, you may always buy cards from the Observation and put them in your Drained
Zone unless stated otherwise.

---

## Fruits

Fruits are only active until end of turn.

**The Consumer is the card the Fruit was set on.** If not stated otherwise, the Fruit refers
to the Consumer. Every card can eat multiple Fruits per turn. The Consumer may also be the
opponent's cards.

- **Normal effect:** Only activatable in your turn, at any time.
- **Quick effect:** Activatable in either player's turn, at any time as a response.

---

## Chain

### What starts a chain?

- Fruits
- Non-permanent Effects
- Summons
- Striking (Strike is cancelled if HP reaches 0 in the same chain)
- Moving
- Creature/Harvester Effects

### What can be chained?

- Quick Effects
- Non-permanent Effects

### Chain order

The chain is resolved from behind.

---

## Effects

### General information

- **The Harvester does not count as a creature!**
- If an effect says "until end of turn", it means the turn this effect is activated.
- Once-per-turn effects can only be activated if the card is not **exhausted**. You can
  however activate the once-per-turn effect in your Preparation Phase first and then
  exhaust the card afterwards.
- Permanent effects are always active.
- **+X/+Y/+Z** means:
  - +X Attack
  - +Y HP
  - +Z Movement

### Effect keywords

The keyword glossary lives in [`keywords.md`](keywords.md), generated from
`shared/protocol/keywords.json`. It is the single source for what each keyword means, which
cards use it, and whether it is implemented, proposed, reserved or deferred.

It is kept out of this file deliberately: the engine reads the registry, so a definition edited
here and not there would silently disagree with the game. This document holds the game
*procedure*; the glossary holds the *vocabulary*.
