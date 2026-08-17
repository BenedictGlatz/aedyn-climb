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
- Explorations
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

### Effect keywords — general mechanics (phase- and turn-specific)

**Draw (X)**
Draw X cards from your Sproutbag.

**Enter: [Effect]**
When the card enters the field, [Effect] is triggered.

**Exhaust**
The exhausted card can't move, declare attacks, retaliate, or activate effects until the end
of its active turn (the turn it can enter the Action Phase).

**Frenzy: Effect**
Effect triggers if this card kills an opponent's creature.

**In Range**
This means the attack range (as well as the summoning range for Harvesters).

**Nearby**
A creature one tile away from the card (in every direction).

**Scout (X)**
Reveal X cards from the Aedyn Deck (on your side). Choose one. The other cards decay. Let 1
card in the Observation decay and put the chosen card in the Observation.

**Strike: Effect**
Whenever this card attacks, chain Effect.

**Swift**
Enter the field unexhausted.

### Other effects

**Breakthrough**
If your creature deals more damage to an opponent's creature than the opponent's creature
has max. HP, deal excessive damage to the opponent's Harvester.

**Conqueror**
If your creature drains an enemy creature in your turn: it decays instead. You must move
your creature to the position of the decayed creature. Counts as "Moved by effect".

**Dive (X)**
Deal X damage to your Harvester; the card becomes untargetable by attacks and effects this
turn. It can't attack (if it attacked and you chain this effect, the attack is cancelled).
This is a Quick Effect.

**Fly**
This card can move above other cards. Does not count as "Moved by effect".

**Jump**
This card can move onto another untapped card of yours and move into attack range of the
card jumped on (only free tiles; can move above other cards). Counts as "Moved by effect".

**Lie in Wait: X**
Whenever an opponent's creature moves/is moved into range of this card (by movement or
effect): X. Does not trigger if you are already in range.

**Mobilize**
Instead of draining this card after taking it from the Observation, put it on top of your
deck.

**Push (X) a creature**
If possible, a creature is moved X tiles in the direction relative to the user of this
effect.

**Shoot High**
This card can hit above other units.

**Swap [with another card]**
Swap tiles [with another card]. Can only be activated if there is no card in between,
unless the activator has Shoot High. Counts as "Moved by effect".

**Symbiosis: [Effect]**
This card is treated like a card with Symbiosis. [Effect] triggers if another card with
Symbiosis is nearby.

**Taunt**
If this card is in range of another card, that card has to attack this one.

**Teleport [a card] [to a location]**
[A card] is moved [to a location]. If the card is not defined, the card can teleport itself.
If the location is not defined, [a card] is moved to a free space nearby.

**Venomous**
Any combat damage to creatures is enough to kill it (must be > 0, otherwise it is no
damage).

**Whirl [a card]**
The attack range of [a card] becomes upside down (as if you would turn the card 180°) until
end of turn.
