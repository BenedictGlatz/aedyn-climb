# Keywords

**Generated file — do not edit.** Produced by `engine/tools/gen_keyword_doc.py` from
`shared/protocol/keywords.json` and `shared/locales/en.json`. Edit those and regenerate.

This is the glossary. `rules.md` holds the game procedure — zones, turn structure, the
chain, Fruits — and no longer duplicates keyword definitions.

Registry version 1 · 51 entries.

| Status | Count | Meaning |
|---|---|---|
| `v1` | 38 | Implemented in v1 |
| `proposed` | 3 | Proposed definitions — awaiting sign-off |
| `reserved` | 7 | Reserved — slot exists, no handler |
| `deferred` | 3 | Deferred — documented, not shaped for |

---

## Implemented in v1

Defined in the rules and required by the engine. These are the keywords Phase 1c must express as `{trigger, effect, target, params}` with no special cases.

#### Absorb — `ABSORB`

Prevent up to X damage that would be dealt to the target. With no amount given, prevent all of it.

**Kind:** combat · **Params:** `amount: int` *(optional)* · **Source:** cards-only

**Used by (2):** Bulwark Shieldfruit, Granite Magora

> Ratified 1a. Prevention with an optional cap -- an omitted amount means unlimited, which is how Bulwark Shieldfruit and Granite Magora both read. Settled: absorbed damage does NOT count as damage taken, so it will not fire a HURT trigger if HURT is ever implemented.

#### Breakthrough — `BREAKTHROUGH`

If this creature deals more damage to an opponent's creature than that creature's maximum HP, deal the excess damage to the opponent's Harvester.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (3):** Mountain Imp, Granite Magora, Apex Ibex

> rules.md defines excess against the target's MAX HP, not its remaining HP. That is unusual and deliberate -- it means a pre-damaged creature does not leak more. Verify in 1c that this is intended.

#### Conqueror — `CONQUEROR`

If this creature drains an enemy creature during your turn, that creature decays instead. You must then move this creature onto the vacated tile. Counts as Moved by Effect.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (7):** Tharo, Mauler of Iron, Chomper, Buffo, Thunderhoove, Ice Golem, Doralu Twinhorn, Crowngourd

> Converts drain into decay and forces a move onto the vacated tile. The move counts as MOVED_BY_EFFECT, so it can trigger the opponent's LIE_IN_WAIT.

#### Damage — `DAMAGE`

Mark X damage on the target. Damage is marked, never subtracted from a current-HP counter.

**Kind:** activated · **Params:** `amount: int`, `target: target` · **Source:** cards-only

**Used by (1):** Nobb, the Forest's Apprentice

> Added in 1b. Damage dealt by an EFFECT rather than by combat. rules.md only ever describes damage as a strike outcome, which is why the 1a extraction never saw it. Marks damage, never reduces current HP -- Harvester transformation depends on the distinction.

#### Decay — `DECAY`

Put the target card into the Decay Zone. Decayed cards are out of the game and never return.

**Kind:** activated · **Params:** `target: target` · **Source:** cards-only

**Used by (11):** Mountain Imp, Buffo, Razorback Boar, Thunderhoove, Apex Ibex, Turtle Lion, Venomplum, Enigma Berries, Aquagem, Dreadcoil Leviathan, Bronn Houndmaster

> Ratified 1a. Move the target to the Decay Zone, permanently out of the game. The '(Decay):' prefix on several cards is a self-decay COST paid to activate -- a different shape from decaying a target, and 1c must model it as such. SACRIFICE was deleted as an exact synonym for decaying your own card, which is why Bronn Houndmaster is here. Still open: whether a Token decays or simply ceases to exist -- tracked with the Token card-type question.

#### Dive — `DIVE`

Deal X damage to your Harvester. This card becomes untargetable by attacks and effects this turn and cannot attack; if it had attacked, that attack is cancelled. This is a Quick Effect.

**Kind:** activated · **Params:** `self_damage: int` · **Source:** rules

**Used by (2):** Marco, Outer Ring Hunter, Timid Megalodon

> A Quick Effect: chainable in either player's turn. Timid Megalodon uses Dive (0), so the damage param genuinely reaches zero and must not be validated as positive.

#### Drain — `DRAIN`

Put the target card into its owner's Drained Zone. A card drained from the field leaves play but returns to the deck on the next reshuffle.

**Kind:** activated · **Params:** `target: target` · **Source:** cards-only

**Used by (6):** Dreadcoil Leviathan, Abyssal Tempora, Timid Megalodon, Apex Ibex, Ricon, Genius Unbound, Royal Sovereign

> Ratified 1a. rules.md defined the Drained Zone and the Preparation-Phase drain but never the verb applied to cards on the field; it now means the same thing in both places -- put the target into its owner's Drained Zone. A soft removal, since drained cards return on the next reshuffle. DISCARD was deleted as an exact synonym for draining from hand, so Ricon and Royal Sovereign are Drain now and the importer must rewrite their text in 1d.

#### Draw — `DRAW`

Draw X cards from your Sproutbag.

**Kind:** activated · **Params:** `count: int` · **Source:** rules

**Used by (8):** Beetle Matriarch, Razorback Boar, Crowngourd, Apex Ibex, Thunderhoove, Thunderstorm Behemoth, Coralwhipper, Dreadcoil Leviathan

> Apex Ibex uses Draw (X) with X bound by a later clause -- the param must accept a variable expression, not only a literal. Settle that in 1c.

#### Enter — `ENTER`

When this card enters the field, the given effect is triggered.

**Kind:** trigger · **Trigger:** `ENTER` · **Params:** — · **Source:** rules

**Used by:** no card in the First Set

> Defined in rules.md but used by NO card in the First Set sheet -- see ROADMAP open questions. Kept at v1 because Phase 1b's Nobb, Root-Induced requires it, and because CLAUDE.md rules Harvester transformation 'counts as entering the field'.

#### Exhaust — `EXHAUST`

An exhausted card cannot move, declare attacks, retaliate, or activate effects until the end of its active turn.

**Kind:** activated · **Params:** — · **Source:** rules

**Used by (3):** Coralwhipper, Inferno Phoenix, Crimson Nightstalker

> Overview sheet gives the physical synonym: Exhaust = Tap. Exhaust is both a state and an effect that applies that state; the registry treats it as one keyword.Extended in 1b: exhausting is also a TRIGGER SOURCE. Every starter creature carries an ON_EXHAUST effect, so exhausting is both a cost the player chooses to pay and an event other effects hang off. Modelled as the ON_EXHAUST trigger rather than as an activated ability with an exhaust cost, so that all effects keep one uniform shape.

#### Fly — `FLY`

This card can move over other cards. Does not count as Moved by Effect.

**Kind:** movement · **Params:** — · **Source:** rules

**Used by (2):** Inferno Phoenix, Coral Koi-Dragon

> Movement-only: it does not grant the ability to ATTACK over cards -- that is SHOOT_HIGH. Explicitly does not count as MOVED_BY_EFFECT.

#### Frenzy — `FRENZY`

The given effect triggers if this card kills an opponent's creature.

**Kind:** trigger · **Trigger:** `ON_KILL` · **Params:** `effect: effect` · **Source:** rules

**Used by (3):** Tharo, Mauler of Iron, Razorback Boar, Apex Ibex

> rules.md says 'kills an opponent's creature' -- explicitly not the Harvester. Interacts with CONQUEROR, which converts a drain into a decay.

#### Gain Root — `GAIN_ROOT`

Gain X Root. Root resets to 0 at the start of your turn.

**Kind:** activated · **Params:** `amount: int` · **Source:** cards-only

**Used by (16):** Provisions, Chomper, Supersonic Beetle, Emberfox, Craxolobster, Nobb, the Forest's Apprentice, Inferno Phoenix, Adamant Pear, Venomplum, Zenzon, Enigma Berries, Crowngourd, Elemental Nectapple, Vortex Bloom, Valorheart Berries, Abyssal Tempora

> Added in 1b. The single most common effect in the game had no registry entry, because rules.md never names it -- the sheet writes it as a bare '(N Mana)'. Resolved 1b: a positive (N Mana) is always a GAIN. Costs, when needed, get their own notation and must gate the atoms after them.

#### Heal — `HEAL`

Remove X damage from the target card. Damage is removed, never added above the card's maximum HP.

**Kind:** activated · **Params:** `amount: int`, `target: target` *(optional)* · **Source:** cards-only

**Used by (2):** Tharo, Mauler of Iron, Aquagem

> Ratified 1a. Phrased as REMOVING DAMAGE, not raising current HP, because Harvester transformation tracks damage rather than current HP. rules.md states creatures regenerate and Harvesters do not, so Aquagem healing a Harvester is a deliberate exception.

#### In Range — `IN_RANGE`

Within this card's attack range; for a Harvester, within its summoning range.

**Kind:** term (not a card keyword) · **Params:** — · **Source:** rules

**Used by:** no card in the First Set

> Not a card keyword -- a targeting term the effect model needs a stable id for. Covers both attack range and, for Harvesters, summon range.

#### Jump — `JUMP`

This card can move onto one of your own unexhausted cards and then into that card's attack range, landing only on a free tile. It may move over other cards. Counts as Moved by Effect.

**Kind:** movement · **Params:** — · **Source:** rules

**Used by (4):** Nobb, the Forest's Apprentice, Dan, Chief of the North Tribe, Feastweaver, Temporal Shifter

> Counts as MOVED_BY_EFFECT. rules.md requires the jumped-on card to be untapped and the landing tile free. Interaction with occupied tiles is an open ROADMAP question.

#### Lie in Wait — `LIE_IN_WAIT`

Whenever an opponent's creature moves or is moved into this card's range, the given effect triggers. Does not trigger if that creature was already in range.

**Kind:** trigger · **Trigger:** `ON_ENEMY_ENTERS_RANGE` · **Params:** `effect: effect` · **Source:** rules

**Used by (4):** Craxolobster, Blinding Lumoth, Dreadcoil Leviathan, Timid Megalodon

> The most modified keyword in the set. Eery doubles it, Turtle Lion reacts to any trigger of it, Crimson Nightstalker suppresses it for a turn, Aquagem and Coral Koi-Dragon force it to fire. The effect model must therefore treat 'a trigger firing' as an observable event, not just an internal step.

#### Longshot — `TODO_LONGSHOT`

This card cannot attack at range 1. Because retaliation requires both creatures to be in range of each other, a card with Longshot struck from an adjacent tile cannot retaliate.

**Kind:** combat · **Params:** — · **Source:** claude-md

**Used by:** no card in the First Set

> NAME NOT DECIDED. Working name Longshot; alternatives Standoff, Siege. The id is deliberately marked TODO_ so it cannot be mistaken for settled. Exists because the card frame cannot draw a range GAP unambiguously (CLAUDE.md frame-legibility principle), so 'cannot attack at range 1' must be a keyword rather than a pattern. Consequence, intended: a Longshot creature struck from an adjacent tile cannot retaliate.

#### Mobilize — `MOBILIZE`

Instead of draining this card when you take it from the Observation, put it on top of your deck.

**Kind:** static · **Params:** — · **Source:** rules

**Used by (3):** Feastweaver, Temporal Shifter, Crimson Nightstalker

> Modifies where a bought card goes (top of deck instead of the Drained Zone). Same shape as Rayguard Beetle's and Valorheart Berries' 'put it on top of your deck' clauses, which are written out longhand rather than as MOBILIZE.

#### Move Diagonally — `MOVE_DIAGONALLY`

This card may also move diagonally. A diagonal step costs 1 movement point, and may be taken even if the two tiles beside it are occupied.

**Kind:** movement · **Params:** — · **Source:** cards-only

**Used by (1):** Royal Sovereign

> Ratified 1a, and it closed the movement-geometry hole it exposed. DEFAULT movement is orthogonal only, like a rook. This keyword adds diagonal steps at a cost of 1 movement point each, NOT 2 -- so a diagonal is one step, not a decomposed pair. It also ignores occupancy of the two orthogonal tiles that share the corner: the card may step diagonally even when both are blocked. That second clause is the load-bearing one for pathfinding -- a naive 'orthogonal moves with diagonal shortcuts' implementation gets it wrong, because the diagonal is not a shortcut through those tiles. Default movement geometry now lives in rules.md under Movement.

#### Moved by Effect — `MOVED_BY_EFFECT`

Movement caused by an effect rather than by the Movement Step. It does not consume the Movement Step, and it is what Lie in Wait means by a creature being moved into range.

**Kind:** term (not a card keyword) · **Params:** — · **Source:** cards-only

**Used by:** no card in the First Set

> Ratified 1a. It distinguishes movement that did not consume the Movement Step, and it is what LIE_IN_WAIT means by 'moves/is moved'. Before this the label appeared on four keywords with no stated consequence.

#### Nearby — `NEARBY`

One tile away from this card in any of the eight directions, diagonals included.

**Kind:** term (not a card keyword) · **Params:** — · **Source:** rules

**Used by (6):** Ember, the bold Hare of Lowica, Frost, Royal Guardian, Root Bat, Verdant Scalehunter, Inferno Phoenix, Thunderhoove

> Resolved 1a: Nearby is all 8 adjacent tiles. Note that MOVEMENT is only 4-directional -- the game deliberately uses two different adjacency rules, one for targeting and one for movement. The engine must not share a single neighbours() helper between them. Symbiosis depends on this reading.

#### Observe — `OBSERVE`

Take X cards from the Observation without paying their Root cost.

**Kind:** activated · **Params:** `count: int` · **Source:** cards-only

**Used by (1):** Rayguard Beetle

> Ratified 1a: take X cards from the Observation without paying their Root cost. Kept as a keyword rather than deleted like DISCARD and SACRIFICE, because buying is a core ACTION and there is no existing keyword to fold it into -- OBSERVE names the effect atom that grants a free buy. Rayguard Beetle's top-of-deck clause is MOBILIZE and should be written as such in 1d.

#### Paralyze — `PARALYZE`

The target card cannot move, declare attacks, retaliate, or activate effects for X of its turns.

**Kind:** activated · **Params:** `duration_turns: int`, `target: target` · **Source:** cards-only

**Used by (1):** Marco, Outer Ring Hunter

> Ratified 1a: the param is a DURATION in the target's own turns, not an amount. Marco's 'Strike: Paralyze (2)' is therefore a two-turn lockout off a Harvester's permanent effect, which is severe -- flagged as a Phase 4 balance question, not a definition question.

#### Push — `PUSH`

If possible, move the target creature X tiles directly away from the card using this effect.

**Kind:** movement · **Params:** `distance: int` · **Source:** rules

**Used by (1):** Thunderhoove

> Direction is relative to the effect's user, so the engine needs the source tile, not just the target. 'If possible' means a blocked push is a legal no-op, not an illegal action.

#### Scout — `SCOUT`

Reveal X cards from the Aedyn. Choose one; the others decay. Let one card in your own Observation decay, and put the chosen card in your Observation.

**Kind:** activated · **Params:** `count: int` · **Source:** rules

**Used by (6):** Emberfox, Root Bat, Warperry, Chronowraith, Trunkswinging Prowler, Blinding Lumoth

> CLAUDE.md supersedes rules.md: Scout is unambiguously about YOUR OWN Observation, and is the premium version of the refresh valve. Costing of Scout(4)/Scout(5) is flagged for review under the shared Aedyn deck.

#### Shoot High — `SHOOT_HIGH`

This card can attack over other units.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (2):** Rayguard Beetle, Coral Koi-Dragon

> Attack-only counterpart to FLY. Also lifts the SWAP restriction on cards in between.

#### Stat Modifier — `MODIFY_STATS`

Change the target's Attack, HP and Movement by the given amounts, for the given duration. Written on cards as +X/+Y/+Z.

**Kind:** modifier · **Params:** `attack: int`, `hp: int`, `movement: int`, `duration: duration`, `target: target` · **Source:** cards-only

**Used by (9):** Fire Berries, Adamant Pear, Verdant Scalehunter, Buffo, Ice Golem, Royal Sovereign, Granite Magora, Craxolobster, Frost, Royal Guardian

> Ratified 1a. rules.md defines the +X/+Y/+Z notation but not the effect that applies it. Cards use four distinct durations -- 'until end of turn', 'until your next turn' (Royal Sovereign), 'permanently' (Granite Magora, Craxolobster), and an untimed continuous aura (Ice Golem, Frost) -- so `duration` is an ENUM, not a turn count. Values are SIGNED: Craxolobster applies a negative permanent modifier.

#### Strike — `STRIKE`

Whenever this card attacks, chain the given effect.

**Kind:** trigger · **Trigger:** `ON_STRIKE` · **Params:** `effect: effect` · **Source:** rules

**Used by (2):** Marco, Outer Ring Hunter, Coralwhipper

> rules.md: 'Whenever this card attacks, chain Effect.' Fires on declaring the attack, so it resolves before damage -- and rules.md's chain section notes a Strike is cancelled if HP reaches 0 in the same chain.

#### Summon — `SUMMON`

Put the named card onto the field at the given location. With no location given, it enters within your Harvester's summoning range.

**Kind:** activated · **Params:** `card: card_ref`, `destination: location` *(optional)* · **Source:** cards-only

**Used by (1):** Bronn Houndmaster

> Ratified 1a as an EFFECT, distinct from the Summon Step. Bronn summons a Shieldog IN THE OPPONENT'S TURN, which the Action Phase does not otherwise allow -- so this creates a card outside the normal step. Still open: whether a card summoned this way enters exhausted (the default for the Summon Step). Bronn's Shieldog has 0 attack and is sacrificed at end of turn, so it may not matter for this card, but it will for the next one.

#### Swap — `SWAP`

Exchange tiles with the target card. Only usable if no card stands between them, unless this card has Shoot High. Counts as Moved by Effect for both cards.

**Kind:** movement · **Params:** `target: target` *(optional)* · **Source:** rules

**Used by (3):** Dalora the Tactician, Supersonic Beetle, Nobb, the Forest's Apprentice

> Counts as MOVED_BY_EFFECT for both cards -- which means one Swap can trigger two LIE_IN_WAIT effects. Nobb counts Swaps performed this turn, so the engine must keep a per-turn Swap counter.

#### Swift — `SWIFT`

This card enters the field unexhausted.

**Kind:** static · **Params:** — · **Source:** rules

**Used by (4):** Feastweaver, Crimson Nightstalker, Beetle Matriarch, Timid Megalodon

> The inverse of the default summon rule ('Creatures enter the field exhausted, except stated otherwise'). Beetle Matriarch grants it to all your creatures.

#### Symbiosis — `SYMBIOSIS`

This card counts as a card with Symbiosis. If an effect is given, it triggers while another card with Symbiosis is nearby.

**Kind:** trigger · **Params:** `effect: effect` *(optional)* · **Source:** rules

**Used by (11):** Ember, the bold Hare of Lowica, Emberfox, Root Bat, Verdant Scalehunter, Chronowraith, Trunkswinging Prowler, Elemental Nectapple, Ricon, Genius Unbound, Frost, Royal Guardian, Inferno Phoenix, Thunderstorm Behemoth

> Dual-purpose: a TAG (this card counts as a Symbiosis card) and, when given an effect, a CONDITIONAL (fires while another Symbiosis card is nearby). The effect param is therefore optional -- Ember and Elemental Nectapple use the bare tag. Trigger is null because it is a continuous condition, not an event; 1c must decide whether it re-evaluates on every state change or only at defined checkpoints.

#### Taunt — `TAUNT`

While this card is in another card's range, that card must attack this one.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (2):** Chomper, Shieldog

> A legality constraint, not an effect: it removes attack targets from legal_actions. Two opposing Taunts in range of each other is an unresolved edge case.

#### Teleport — `TELEPORT`

Move the target card to the given location. With no target, this card teleports itself; with no location, the card moves to a free tile nearby.

**Kind:** movement · **Params:** `target: target` *(optional)*, `destination: location` *(optional)* · **Source:** rules

**Used by (4):** Dan, Chief of the North Tribe, Warperry, Temporal Shifter, Chronowraith

> Both params default when omitted: no target means self, no destination means a free tile nearby. Chronowraith supplies a destination as a relation ('in front of an opponent's creature'), so `location` must express relative positions, not just absolute tiles.

#### Untap — `UNTAP`

The target card is no longer exhausted.

**Kind:** activated · **Params:** `target: target` · **Source:** cards-only

**Used by (1):** Zenzon

> Ratified 1a. The inverse of EXHAUST. Naming settled as the pair EXHAUST / UNTAP, since both words already appear in rules.md (the End Phase untaps each creature). 'Tap' stays a physical-play synonym for Exhaust and is not used in the schema.

#### Venomous — `VENOMOUS`

Any combat damage this card deals to a creature is enough to kill it. The damage must be greater than zero.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (1):** Venomplum

> Creatures only -- rules.md says 'combat damage to creatures', and the Harvester is not a creature. Only granted, never printed on a creature.

#### Whirl — `WHIRL`

Turn the target card's attack pattern upside down, as though the card were rotated 180 degrees, until end of turn.

**Kind:** activated · **Params:** `target: target` *(optional)* · **Source:** rules

**Used by (2):** Butch, Executive of the Sunken, Vortex Bloom

> CLAUDE.md: implemented as rotated[i] = pattern[(i+4) % 8] over the array form of the attack pattern. This keyword is the main reason the pattern encoding is radial rather than a grid.

---

## Proposed definitions — awaiting sign-off

Used by real cards but **never defined in the rules**. The wording below was authored during Phase 1a and is a rules decision to accept or reject, not settled rules.

#### Extra Attacks — `EXTRA_ATTACKS`

This card may attack X additional times this turn. The count may be read from the board rather than printed.

**Kind:** combat · **Params:** `count: int_or_dynamic` · **Source:** cards-only

**Used by (1):** Inferno Phoenix

> PROPOSED. Inferno Phoenix attacks once per nearby Symbiosis card, so the count is read off the board at resolution rather than printed. First card needing a param that is a QUERY, not a number -- 1c must decide whether dynamic values are a general param type or a special case here.

#### Modify Effect — `MODIFY_EFFECT`

Change how the target's effects resolve, rather than changing the board directly.

**Kind:** modifier · **Params:** `target: target`, `keyword: keyword_id`, `multiplier: int` · **Source:** cards-only

**Used by (1):** Thunderstorm Behemoth

> PROPOSED -- the hardest entry in the set. 'Double all Symbiosis effects' takes effects as OPERANDS, so the model needs a defined meaning for doubling one. Resolving twice works for an effect that does something (gain Root, deal damage); it is undefined for one that grants a static condition. Two open questions: whose effects, and what doubling a non-repeatable effect means.

#### Trigger — `TRIGGER_EFFECT`

Resolve the named effect on the target card as though its own condition had been met.

**Kind:** activated · **Params:** `target: target`, `keyword: keyword_id` *(optional)* · **Source:** cards-only

**Used by (2):** Coral Koi-Dragon, Aquagem

> PROPOSED -- 1c must settle this. Firing another card's effect on demand means a trigger cannot be an internal step of the code that owns it; it has to be an addressable object that something else can invoke. This is the single constraint that shapes the whole effect model.

---

## Reserved — slot exists, no handler

No current card uses these. The effect model reserves a trigger or flag slot so they cost nothing to add later, but the engine implements nothing until a card needs one.

#### Ambush — `AMBUSH`

If this card kills its target, it takes no damage in return. If both cards have Ambush, damage is calculated normally.

**Kind:** combat · **Params:** — · **Source:** ideas-sheet

**Used by:** no card in the First Set

> RESERVED. Conditional retaliation suppression: no damage back if this card kills. The Ideas sheet already resolves the mirror case -- two Ambush cards fight normally. Listed as a Tenagu/Green mechanic on the Overview sheet.

#### Charm — `CHARM`

This card can attack without being struck back, even when both cards are in range of each other.

**Kind:** combat · **Params:** — · **Source:** ideas-sheet

**Used by:** no card in the First Set

> RESERVED. Unconditional retaliation suppression -- the strictly stronger sibling of AMBUSH. Same combat hook; if AMBUSH is implemented this is nearly free.

#### Double Strike — `DOUBLE_STRIKE`

This card attacks twice, if possible.

**Kind:** combat · **Params:** — · **Source:** ideas-sheet

**Used by:** no card in the First Set

> RESERVED. A repeat count on strike resolution. Open when implemented: does the defender retaliate against both strikes? Inferno Phoenix already needs a variable strike count ('may attack once for each nearby Symbiosis card'), so the mechanism largely exists.

#### Hurt — `HURT`

If this card takes damage, the given effect triggers. This includes damage that kills it.

**Kind:** trigger · **Trigger:** `ON_DAMAGED` · **Params:** `effect: effect` · **Source:** ideas-sheet

**Used by:** no card in the First Set

> RESERVED. One more value in the trigger enum. The Ideas sheet is explicit that it fires even when the damage is lethal, which matters for ordering against death state-based checks. Interacts with ABSORB -- see that entry's open question.

#### Immovable — `IMMOVABLE`

This card cannot be moved by effects.

**Kind:** static · **Params:** — · **Source:** ideas-sheet

**Used by:** no card in the First Set

> RESERVED: slot exists, no engine handler until a card needs it. A boolean flag that PUSH, SWAP and TELEPORT check. Cheapest of the idea keywords.

#### Leap — `LEAP`

This card can move over an opponent's card and land on the tile directly behind it, if that tile is unoccupied.

**Kind:** movement · **Params:** — · **Source:** ideas-sheet

**Used by:** no card in the First Set

> RESERVED. A movement-geometry variant beside JUMP and FLY: over an OPPONENT's card onto the tile behind. Presumably counts as MOVED_BY_EFFECT, like JUMP -- unstated on the Ideas sheet.

#### Sweeping Blow — `SWEEPING_BLOW`

This card attacks in all directions at once, and takes retaliation damage from every card it hits.

**Kind:** combat · **Params:** — · **Source:** ideas-sheet

**Used by:** no card in the First Set

> RESERVED. Multi-target strike plus retaliation from every target. The most structurally demanding of the seven -- combat stops being one attacker against one defender. Reserved rather than deferred because that generalisation is worth knowing about while 1c designs strike resolution.

---

## Deferred — documented, not shaped for

Recorded so the names are not silently reused. Adding any of these is a deliberate decision with a real cost, not an incremental one.

#### Bond — `BOND`

Undefined. Named as a faction mechanic but never described, and used by no card.

**Kind:** static · **Params:** — · **Source:** overview-sheet

**Used by:** no card in the First Set

> DEFERRED. Named on the Overview sheet as a Lowica/White faction mechanic beside Symbiosis and Formation. No definition and no card anywhere. Recorded so the name is not silently reused for something else.

#### Formation — `FORMATION`

Undefined. Named as a faction mechanic but never described, and used by no card.

**Kind:** static · **Params:** — · **Source:** overview-sheet

**Used by:** no card in the First Set

> DEFERRED. Named on the Overview sheet as a Lowica/White faction mechanic. No definition and no card. Likely a positional adjacency mechanic given the name, but that is a guess -- recorded, not designed.

#### Hide — `HIDE`

This creature stays face down until a creature moves into its range or nearby.

**Kind:** static · **Params:** — · **Source:** ideas-sheet

**Used by:** no card in the First Set

> DEFERRED, deliberately, and not merely unbuilt. Face-down creatures put hidden information ON THE FIELD. Phase 2's per-player view hides hands and decks only; Hide would extend that to board state, and would add a hidden-info plane to the Phase 6 RL observation. Revisit at Phase 2 as an explicit decision, not as an afterthought.
