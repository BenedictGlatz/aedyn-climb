# Keywords

**Generated file — do not edit.** Produced by `engine/tools/gen_keyword_doc.py` from
`shared/protocol/keywords.json` and `shared/locales/en.json`. Edit those and regenerate.

This is the glossary. [`rules_overview.md`](rules_overview.md) holds the game procedure —
zones, turn structure, the chain, Fruits — and [`rules_in_depth.md`](rules_in_depth.md) the
edge cases. Neither duplicates a keyword definition.

Registry version 4 · 55 entries.

| Status | Count | Meaning |
|---|---|---|
| `v1` | 45 | Implemented in v1 |
| `proposed` | 0 | Proposed definitions — awaiting sign-off |
| `reserved` | 7 | Reserved — slot exists, no handler |
| `deferred` | 3 | Deferred — documented, not shaped for |

---

## Implemented in v1

Defined in the rules and required by the engine. These are the keywords Phase 1c must express as `{trigger, effect, target, params}` with no special cases.

#### Absorb — `ABSORB`

Prevent up to X damage that would be dealt to the target. With no amount given, prevent all of it.

**Kind:** combat · **Params:** `target: target`, `amount: int` *(optional)*, `duration: duration` *(optional)*, `times: int` *(optional)* · **Source:** cards-only

**Used by (2):** Bulwark Shieldfruit, Granite Magora

> Ratified 1a. Prevention with an optional cap -- an omitted amount means unlimited, which is how Bulwark Shieldfruit and Granite Magora both read. Settled: absorbed damage does NOT count as damage taken, so it will not fire a HURT trigger if HURT is ever implemented. 1d: `target` was missing from the params although the definition above names one; the arity test caught it the moment a real card used the atom. Q41 added `duration`: Granite Magora shields every creature you control for the whole turn, so the prevention has an extent in time and not only a cap. Left optional because Bulwark Shieldfruit prints something narrower -- 'the NEXT damage taken this turn', one event rather than all of them -- which the atom still cannot tell apart from Magora's. Q55 closed that gap with `times`: omitted means every instance for the duration, `1` is Bulwark's single hit. Two optional caps on different axes -- `amount` on the size of one prevention, `times` on how many of them -- both defaulting to unlimited.

#### Blind Spot — `BLIND_SPOT`

This card cannot attack at range 1. Because retaliation requires both creatures to be in range of each other, a card with Blind Spot struck from an adjacent tile cannot retaliate.

**Kind:** combat · **Params:** — · **Source:** claude-md

**Used by:** no card in the First Set

> Named in Q13, replacing the working name Longshot -- which suggested the card ALSO reaches far, when the whole content of the keyword is the hole up close. Standoff and Siege read the same way. Exists because the card frame cannot draw a range GAP unambiguously (CLAUDE.md frame-legibility principle), so 'cannot attack at range 1' must be a keyword rather than a pattern. Consequence, intended: a card with Blind Spot struck from an adjacent tile cannot retaliate, because retaliation needs both creatures in range of each other.

#### Breakthrough — `BREAKTHROUGH`

If this creature deals more damage to an opponent's creature than that creature's remaining HP, deal the excess damage to the opponent's Harvester.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (3):** Mountain Imp, Granite Magora, Apex Ibex

> Q37 REVERSED THE ORIGINAL READING: excess is measured against the target's REMAINING HP, not its maximum. So softening a wall makes it a worse wall, where the old rule made it a better one. The combo is bounded by the End Phase rather than by the arithmetic -- creature damage clears every turn, so the softening and the breakthrough must happen in the SAME turn and cost two attackers. Flagged for Phase 4 all the same. The keyword is modelled as ON_DAMAGE_DEALT plus a DAMAGE atom aimed at the enemy Harvester, which keeps it out of the combat routine as a hard-coded branch.

#### Conqueror — `CONQUEROR`

If this creature drains an enemy creature during your turn, that creature decays instead. You must then move this creature onto the vacated tile. Counts as Moved by Effect.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (7):** Tharo, Mauler of Iron, Chomper, Buffo, Thunderhoove, Ice Golem, Doralu Twinhorn, Crowngourd

> Converts drain into decay and forces a move onto the vacated tile. The move counts as MOVED_BY_EFFECT, so it can trigger the opponent's LIE_IN_WAIT.

#### Damage — `DAMAGE`

Mark X damage on the target. Damage is marked, never subtracted from a current-HP counter.

**Kind:** activated · **Params:** `amount: int`, `target: target` · **Source:** cards-only

**Used by (2):** Nobb, the Forest's Apprentice, Turtle Lion

> Added in 1b. Damage dealt by an EFFECT rather than by combat. rules_overview.md only ever describes damage as a strike outcome, which is why the 1a extraction never saw it. Marks damage, never reduces current HP -- Harvester transformation depends on the distinction. Resolved 1b (Q10): CREATURE damage clears at the end of every turn; HARVESTER damage is permanent. So damage that does not kill a creature within the turn is undone, and chip damage only ever matters against a Harvester.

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

**Used by (7):** Dreadcoil Leviathan, Abyssal Tempora, Timid Megalodon, Apex Ibex, Ricon, Genius Unbound, Royal Sovereign, Inferno Phoenix

> Ratified 1a. rules_overview.md defined the Drained Zone and the Preparation-Phase drain but never the verb applied to cards on the field; it now means the same thing in both places -- put the target into its owner's Drained Zone. A soft removal, since drained cards return on the next reshuffle. DISCARD was deleted as an exact synonym for draining from hand, so Ricon and Royal Sovereign are Drain now and the importer must rewrite their text in 1d. Extended 1b: DRAIN is also a COST kind. Inferno Phoenix drains 3 nearby Symbiosis creatures to drain the enemy board, and unlike an exhaust cost it may be paid with EITHER side's creatures -- draining an enemy Symbiosis creature both pays the price and removes a card before the wipe resolves.

#### Draw — `DRAW`

Draw X cards from your Sproutbag.

**Kind:** activated · **Params:** `count: int` · **Source:** rules

**Used by (8):** Beetle Matriarch, Razorback Boar, Crowngourd, Apex Ibex, Thunderhoove, Thunderstorm Behemoth, Coralwhipper, Dreadcoil Leviathan

> Apex Ibex uses Draw (X) with X bound by a later clause -- the param accepts a query, not only a literal (Q4). Resolved 1b (Q29): the query is evaluated ONCE PER RESOLUTION and bound, so both mentions of X in 'Draw (X), then X cards in your hand decay' are the same number; drawing cannot change the number that then decays.

#### Enter — `ENTER`

When this card enters the field, the given effect is triggered.

**Kind:** trigger · **Trigger:** `ENTER` · **Params:** — · **Source:** rules

**Used by (1):** Nobb Root-Induced

> Q18 confirms the meaning: the effect triggers when the card ENTERS THE FIELD. Used by exactly one First Set row -- Nobb Root-Induced, 'Enter: Heal (2), Jump'. The word 'Enter' appears on 12 other rows as 'Enter Root-Induced State when ...', which is the TRANSFORMATION CONDITION in column P and NOT this trigger; the 1d importer must not conflate them. That the one real user is a Root-Induced form fits CLAUDE.md's rule that transformation counts as entering the field.

#### Exhaust — `EXHAUST`

An exhausted card cannot move, declare attacks, retaliate, or activate effects until the end of its active turn, and projects no range for any other card's effect. Becoming exhausted during a strike does not remove the retaliation from that exchange. Only its controller exhausting it triggers its own exhaust effect.

**Kind:** activated · **Params:** `target: target` · **Source:** rules

**Used by (3):** Coralwhipper, Marco, Outer Ring Hunter, Crimson Nightstalker

> Overview sheet gives the physical synonym: Exhaust = Tap. Exhaust is both a state and an effect that applies that state; the registry treats it as one keyword.Extended in 1b: exhausting is also a TRIGGER SOURCE. Every starter creature carries an ON_EXHAUST effect, so exhausting is both a cost the player chooses to pay and an event other effects hang off. Modelled as the ON_EXHAUST trigger rather than as an activated ability with an exhaust cost, so that all effects keep one uniform shape. Resolved 1b (Q8): EXHAUST is also a COST kind, not only an effect atom -- Inferno Phoenix pays by exhausting 3 nearby Symbiosis creatures, and being unable to pay makes the whole effect unavailable. A cost is paid out of what you control, so an exhaust cost always selects your own cards. Resolved 1b: EXHAUST may target an OPPONENT's cards -- Coralwhipper and Marco both exhaust the card they strike -- and PARALYZE was deleted rather than kept as a separate enemy-facing lockout, because tapping already marks the state with no counter on the table. The End Phase untaps only the ACTIVE player's creatures, so exhausting an enemy card costs them their next turn with it, while exhausting your own costs you the rest of this one. That asymmetry is what makes 'cannot retaliate' in the definition load-bearing. Resolved 1b (Q31): the ON_EXHAUST staple fires ONLY when the controller exhausts the card as their own action -- the frame's exhaust glyph marks a move you make, not a state you are put in. An opponent exhausting your card inflicts the state and triggers nothing. Resolved with it: becoming exhausted mid-strike does not remove the retaliation from that exchange. Settled 1c: EXHAUST declares a `target` param. Coralwhipper's `Strike: Exhaust the attacked creature` targets the event's defender, so the atom needs a target like any other -- the rule that a keyword with no target param writes `{select: none}` would otherwise have made this one unexpressible.

#### Extend Range — `EXTEND_RANGE`

The targeted card may also attack anything inside the range projected by the named cards, in addition to its own pattern.

**Kind:** combat · **Params:** `target: target`, `range_of: target`, `duration: duration` · **Source:** cards-only

**Used by (1):** Rayguard Beetle

> Added by Q47. Rayguard Beetle 'may attack in range of your Beetles', and its own Range cell is blank on purpose (Q52) -- so its entire reach is BORROWED, and its geometry is a function of the board rather than a printed pattern. `range_of` is the selector whose cards lend their range; the union ADDS to the card's own pattern rather than replacing it, which is why a card with no pattern ends up with exactly the lent one. Q32 applies per lender: an exhausted Beetle projects no range and so lends none. `printed` is false -- the card-facing form is the sentence, never the atom's name.

#### Extra Attacks — `EXTRA_ATTACKS`

This card may attack X additional times this turn. The count may be read from the board rather than printed.

**Kind:** combat · **Params:** `target: target`, `count: int` · **Source:** cards-only

**Used by (3):** Inferno Phoenix, Doralu Twinhorn, Doralu Root-Induced

> PROPOSED. Inferno Phoenix attacks once per nearby Symbiosis card, so the count is read off the board at resolution rather than printed. Resolved 1b (Q4): dynamic values are GENERAL -- any param declared `int` accepts either a literal or one query object from the closed `query` vocabulary. That is why this param is plain `int` again and not a bespoke `int_or_dynamic`: the alternative reading, that the other 14 int params forbid queries, is false. RATIFIED 1c. The `target` param was missing and Inferno Phoenix wrote one anyway (`{select: self}`); the registry now declares it, which is what the 1c arity test checks. Grants N extra attacks this turn to the targeted card. Q40 added the second and third users: both Doralu forms grant ONE extra attack to the creature that just triggered Conqueror, which is the first time the target is an event participant rather than the card the effect is printed on.

#### Fly — `FLY`

This card can move over other cards. Does not count as Moved by Effect.

**Kind:** movement · **Params:** — · **Source:** rules

**Used by (2):** Inferno Phoenix, Coral Koi-Dragon

> Movement-only: it does not grant the ability to ATTACK over cards -- that is SHOOT_HIGH. Explicitly does not count as MOVED_BY_EFFECT.

#### Frenzy — `FRENZY`

The given effect triggers if this card kills an opponent's creature.

**Kind:** trigger · **Trigger:** `ON_KILL` · **Params:** `effect: effect` · **Source:** rules

**Used by (3):** Tharo, Mauler of Iron, Razorback Boar, Apex Ibex

> rules_overview.md says 'kills an opponent's creature' -- explicitly not the Harvester. Interacts with CONQUEROR, which converts a drain into a decay.

#### Gain Root — `GAIN_ROOT`

Gain X Root. Root resets to 0 at the start of your turn.

**Kind:** activated · **Params:** `amount: int` · **Source:** cards-only

**Used by (16):** Provisions, Chomper, Supersonic Beetle, Emberfox, Craxolobster, Nobb, the Forest's Apprentice, Inferno Phoenix, Adamant Pear, Venomplum, Zenzon, Enigma Berries, Crowngourd, Elemental Nectapple, Vortex Bloom, Valorheart Berries, Abyssal Tempora

> Added in 1b. The single most common effect in the game had no registry entry, because rules_overview.md never names it -- the sheet writes it as a bare '(N Mana)'. Resolved 1b: a positive (N Mana) is always a GAIN. Costs, when needed, get their own notation and must gate the atoms after them.

#### Grant Effect — `GRANT_EFFECT`

The targeted cards gain the given effect for the stated duration, trigger and all.

**Kind:** modifier · **Params:** `effect: effect`, `duration: duration`, `target: target` · **Source:** cards-only

**Used by (1):** Dan Root-Induced

> Added by Q45, one level up from GRANT_KEYWORD: that hands out a flag, this hands out a whole triggered effect with a trigger, a target and params of its own. Dan Root-Induced gives his Forest creatures `Strike: +1/0/0`, and it is his entire payload -- a Harvester that does nothing after transforming cannot be balanced in Phase 4. The granted record is an `effect_shape`, the effect record WITHOUT a text_key: it is not a printed row of its own, it is part of the granting card's row. 1c made effects addressable operands for MODIFY_EFFECT and TRIGGER_EFFECT, so the pieces were already there.

#### Heal — `HEAL`

Remove X damage from the target card. Damage is removed, never added above the card's maximum HP.

**Kind:** activated · **Params:** `amount: int`, `target: target` *(optional)* · **Source:** cards-only

**Used by (2):** Tharo, Mauler of Iron, Aquagem

> Ratified 1a. Phrased as REMOVING DAMAGE, not raising current HP, because Harvester transformation tracks damage rather than current HP. rules_overview.md states creatures regenerate and Harvesters do not, so Aquagem healing a Harvester is a deliberate exception.

#### In Range — `IN_RANGE`

Within this card's attack range; for a Harvester, within its summoning range. An exhausted card has no range: it is out of range of everything, and projects none for other cards' effects.

**Kind:** term (not a card keyword) · **Params:** — · **Source:** rules

**Used by:** no card in the First Set

> Not a card keyword -- a targeting term the effect model needs a stable id for. Covers both attack range and, for Harvesters, summon range. Resolved 1b (Q32): an EXHAUSTED card projects no range at all, so it cannot serve as the reference point for another card's effect either -- Rayguard Beetle's 'may attack in range of your Beetles' ignores an exhausted Beetle. This is what keeps tapping legible as a physical marker: a tapped card's rotated arrows never have to be read by anyone.

#### Jump — `JUMP`

This card can move onto one of your own unexhausted cards and then into that card's attack range, landing only on a free tile. It may move over other cards. Counts as Moved by Effect.

**Kind:** movement · **Params:** — · **Source:** rules

**Used by (4):** Nobb, the Forest's Apprentice, Dan, Chief of the North Tribe, Feastweaver, Temporal Shifter

> Counts as MOVED_BY_EFFECT. rules_overview.md requires the jumped-on card to be untapped and the landing tile free. Q57 settled the occupied-tile half: moving ONTO the friendly card is the whole permission -- an occupied tile is otherwise closed -- and the hop into that card's range is FREE. One move in the Movement Step, never two, so a jump the board cannot complete is never offered rather than taken back. Jump's explicit 'one of your own UNEXHAUSTED cards' was the precedent Q32 generalised: an exhausted card projects no range for any effect, so Jump's wording is now an instance of the general rule rather than a special case.

#### Keyword Grant — `GRANT_KEYWORD`

The target card gains the named keyword for the given duration.

**Kind:** modifier · **Params:** `keyword: keyword_id`, `duration: duration`, `target: target` · **Source:** cards-only

**Used by (8):** Venomplum, Elemental Nectapple, Ice Golem, Beetle Matriarch, Apex Ibex, Trunkswinging Prowler, Valorheart Berries, Rayguard Beetle

> Added in 1d. The exact twin of MODIFY_STATS for the other thing a card can hand out: five cards print 'gains <Keyword>' where nine print 'gains +X/+Y/+Z', and before this there was no atom for the first half of that pair. `printed` is false for the same reason MODIFY_STATS' is -- the card-facing form is the granted keyword's own name inside a sentence, never the words 'grant keyword', so requiring them in the text would only teach people to disable the drift test. Deliberately NOT extended to granting an EFFECT: Dan Root-Induced's 'your Forest-creatures gain: Strike: +1/0/0' hands out a whole triggered effect rather than a flag, which is a different shape and is left as a stub.

#### Lie in Wait — `LIE_IN_WAIT`

Whenever an opponent's creature moves or is moved into this card's range, the given effect triggers. Does not trigger if that creature was already in range.

**Kind:** trigger · **Trigger:** `ON_ENEMY_ENTERS_RANGE` · **Params:** `effect: effect` · **Source:** rules

**Used by (4):** Craxolobster, Blinding Lumoth, Dreadcoil Leviathan, Timid Megalodon

> The most modified keyword in the set. Eery doubles it, Turtle Lion reacts to any trigger of it, Crimson Nightstalker suppresses it for a turn, Aquagem and Coral Koi-Dragon force it to fire. The effect model must therefore treat 'a trigger firing' as an observable event, not just an internal step.

#### Mobilize — `MOBILIZE`

Instead of draining this card when you take it from the Observation, put it on top of your deck.

**Kind:** static · **Params:** — · **Source:** rules

**Used by (6):** Feastweaver, Temporal Shifter, Crimson Nightstalker, Trunkswinging Prowler, Valorheart Berries, Rayguard Beetle

> Modifies where a bought card goes (top of deck instead of the Drained Zone). Q42 made the last three users real: Trunkswinging Prowler, Valorheart Berries and Rayguard Beetle all print 'put it on top of your deck' longhand, and all three are now GRANT_KEYWORD of this keyword onto `{select: next_acquired}`. No PUT_ON_TOP atom was added -- the keyword already said it, and two ways to say one thing is what the registry exists to prevent.

#### Modify Effect — `MODIFY_EFFECT`

Change how the target's effects resolve, rather than changing the board directly.

**Kind:** modifier · **Params:** `target: target`, `keyword: keyword_id`, `repeat: int`, `duration: duration` · **Source:** cards-only

**Used by (1):** Thunderstorm Behemoth

> PROPOSED. Takes effects as OPERANDS. Resolved 1b (Q2): to modify an effect is to RESOLVE IT N TIMES, never to multiply the numbers inside it -- so a doubled Scout (2) is two separate Scout (2) resolutions, not Scout (4), and a doubled static grant resolves twice and is simply still the grant. That is why the param is `repeat` and not `multiplier`. RATIFIED 1c. Whose effects is per card and not a property of the keyword -- the `target` selector says so, and Q3 pointed the other way on Coral Koi-Dragon, so no default may be inferred. OVERRULED, and this is the correction: `repeat` is a STATE the effect asserts, not a multiplier that composes. Thunderstorm Behemoth says Symbiosis effects trigger twice, so with two Behemoths on the field they still trigger twice -- doubling is idempotent. The earlier note here claimed two doublers make four resolutions; the owner ruled otherwise, and it is the reading the card's own sentence supports. Undecided because no card needs it: what happens when a SUPPRESSOR and a doubler name the same keyword. Nothing in the set does -- Crimson Nightstalker suppresses Lie in Wait, Behemoth doubles Symbiosis -- so no rule is invented for it. `duration` was added late, and the gap it closed was a card that did not work: Crimson Nightstalker's `repeat: 0` said Lie in Wait resolves zero times and said nothing about when that stops, so as modelled one exhaust turned the keyword off for the rest of the game, for both players. It went unnoticed because the only other user is a PERMANENT aura, where the effect's own permanence carries the duration. Required rather than optional, exactly as on MODIFY_STATS and GRANT_KEYWORD: a change with an unstated end is the bug, not the default.

#### Move — `MOVE`

Move the target card to the given tile. Counts as Moved by Effect.

**Kind:** movement · **Params:** `target: target`, `destination: location` · **Source:** cards-only

**Used by:** no card in the First Set

> Added 1c. The bare relocation atom, extracted while writing CONQUEROR's canonical shape: 'you must then move this creature onto the vacated tile' is a move with a named destination and no distance, which none of JUMP / FLY / TELEPORT / PUSH / SWAP expresses. `used_by` is empty on purpose -- no card prints the word, it is what a keyword expansion resolves to. Counts as MOVED_BY_EFFECT, so it can trip the opponent's LIE_IN_WAIT.

#### Move Diagonally — `MOVE_DIAGONALLY`

This card may also move diagonally. A diagonal step costs 1 movement point, and may be taken even if the two tiles beside it are occupied.

**Kind:** movement · **Params:** — · **Source:** cards-only

**Used by (1):** Royal Sovereign

> Ratified 1a, and it closed the movement-geometry hole it exposed. DEFAULT movement is orthogonal only, like a rook. This keyword adds diagonal steps at a cost of 1 movement point each, NOT 2 -- so a diagonal is one step, not a decomposed pair. It also ignores occupancy of the two orthogonal tiles that share the corner: the card may step diagonally even when both are blocked. That second clause is the load-bearing one for pathfinding -- a naive 'orthogonal moves with diagonal shortcuts' implementation gets it wrong, because the diagonal is not a shortcut through those tiles. Default movement geometry now lives in rules_overview.md under Movement.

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

> Ratified 1a: take X cards from the Observation without paying their Root cost. Kept as a keyword rather than deleted like DISCARD and SACRIFICE, because buying is a core ACTION and there is no existing keyword to fold it into -- OBSERVE names the effect atom that grants a free buy. Rayguard Beetle's top-of-deck clause is MOBILIZE, written as such since Q42: the grant is placed BEFORE the Observe in the atom list, so it lands on the card the Observe acquires without any atom having to read what the atom before it did.

#### Prevent Summon — `PREVENT_SUMMON`

The targeted Harvester cannot use its summon step for the stated duration.

**Kind:** modifier · **Params:** `target: target`, `duration: duration` · **Source:** cards-only

**Used by (1):** Dan, Chief of the North Tribe

> Added by Q41, the only one of that question's three prohibitions that needed anything new. Dan's Teleport costs him the rest of his summon step: 'Can't summon until end of turn after using this effect.' Deliberately NOT a general RESTRICT atom -- the other two prohibitions turned out to be ABSORB and a legality rule, and Crimson Nightstalker's was MODIFY_EFFECT at `repeat: 0`, so there is no evidence a catch-all is wanted. Targets a card rather than a player because the summon step belongs to the Harvester: `{select: self}` says THIS Harvester cannot summon, which is what the card means. Generalise when a second card prohibits a second thing, not before.

#### Push — `PUSH`

If possible, move the target creature X tiles directly away from the card using this effect.

**Kind:** movement · **Params:** `distance: int`, `target: target` · **Source:** rules

**Used by (1):** Thunderhoove

> Direction is relative to the effect's user, so the engine needs the source tile, not just the target. 'If possible' means a blocked push is a legal no-op, not an illegal action. 1d: `target` was missing from the params although the definition above names one; the arity test caught it the moment a real card used the atom.

#### Scout — `SCOUT`

Reveal X cards from the Aedyn. Choose one; the others decay. Let one card in your own Observation decay, and put the chosen card in your Observation.

**Kind:** activated · **Params:** `count: int` · **Source:** rules

**Used by (6):** Emberfox, Root Bat, Warperry, Chronowraith, Trunkswinging Prowler, Blinding Lumoth

> CLAUDE.md supersedes rules_overview.md: Scout is unambiguously about YOUR OWN Observation, and is the premium version of the refresh valve. Costing of Scout(4)/Scout(5) is flagged for review under the shared Aedyn deck.

#### Shoot High — `SHOOT_HIGH`

This card can attack over other units.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (2):** Rayguard Beetle, Coral Koi-Dragon

> Attack-only counterpart to FLY. Also lifts the SWAP restriction on cards in between.

#### Stat Modifier — `MODIFY_STATS`

Change the target's Attack, HP and Movement by the given amounts, for the given duration. Written on cards as +X/+Y/+Z.

**Kind:** modifier · **Params:** `attack: int`, `hp: int`, `movement: int`, `duration: duration`, `target: target` · **Source:** cards-only

**Used by (9):** Fire Berries, Adamant Pear, Verdant Scalehunter, Buffo, Ice Golem, Royal Sovereign, Granite Magora, Craxolobster, Frost, Royal Guardian

> Ratified 1a. rules_overview.md defines the +X/+Y/+Z notation but not the effect that applies it. Cards use four distinct durations -- 'until end of turn', 'until your next turn' (Royal Sovereign), 'permanently' (Granite Magora, Craxolobster), and an untimed continuous aura (Ice Golem, Frost) -- so `duration` is an ENUM, not a turn count. Values are SIGNED: Craxolobster applies a negative permanent modifier. Resolved 1b (Q9): losing a temporary +HP never kills. If the loss would leave damage at or above the new maximum, marked damage is reduced to leave the card at 1 HP. Applies to any loss of a bonus, including moving out of an aura mid-turn, not only to expiry in the End Phase.

#### Strike — `STRIKE`

Whenever this card attacks, chain the given effect.

**Kind:** trigger · **Trigger:** `ON_STRIKE` · **Params:** `effect: effect` · **Source:** rules

**Used by (2):** Marco, Outer Ring Hunter, Coralwhipper

> rules_overview.md: 'Whenever this card attacks, chain Effect.' Fires on declaring the attack, so it resolves before damage -- and rules_overview.md's chain section notes a Strike is cancelled if HP reaches 0 in the same chain.

#### Summon — `SUMMON`

Put the named card onto the field at the given location. With no location given, it enters within your Harvester's summoning range.

**Kind:** activated · **Params:** `card: card_ref`, `destination: location` *(optional)*, `duration: duration` *(optional)* · **Source:** cards-only

**Used by (2):** Bronn Houndmaster, Bronn Root-Induced

> Ratified 1a as an EFFECT, distinct from the Summon Step. Q51 settled the rest. `duration` was added there for a TEMPORARY summon: Bronn's Shieldog lasts the opponent's turn and no longer, which is 'sacrifice it at the end of this turn' written as the summon's lifetime rather than as a second, delayed effect -- so no end-of-turn trigger was needed. `destination` is the effect's own, and it does NOT consult the summoning card's summon pattern: an effect that names where a card goes defines its own legality, and only the tile being occupied can stop it. Bronn's printed summon arrow points west while the effect summons in front, and both are true -- the arrow governs his ordinary Summon Step. Still open: whether a card summoned this way enters exhausted (the default for the Summon Step). Bronn's Shieldog has 0 attack and lasts one turn, so it may not matter for this card, but it will for the next one.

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

> Dual-purpose: a TAG (this card counts as a Symbiosis card) and, when given an effect, a CONDITIONAL (fires while another Symbiosis card is nearby). The effect param is therefore optional -- Ember and Elemental Nectapple use the bare tag. Trigger is null because it is a continuous condition, not an event; 1c modelled both halves without a special case -- the TAG is the keyword on the card, the CONDITIONAL is an ordinary effect carrying `condition: count_of(nearby Symbiosis) at_least 1`, which is also how `nearby` excluding the anchor makes `another` fall out of the geometry. WHEN that condition is re-evaluated is a rules question, not a modelling one, and is now Q36.

#### Taunt — `TAUNT`

While this card is a legal target for another card's attack, that card must attack this one. A card facing two of them cannot attack at all.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (2):** Chomper, Shieldog

> A legality constraint, not an effect: it removes attack targets from legal_actions. Q38: it is computed over the attacker's LEGAL targets, not over raw geometry -- so a Taunt card standing behind another card constrains nobody, and two legal Taunt targets at once leave the attacker unable to strike at all rather than free to pick. Deliberately has no shape in effect_shapes.json: it never happens at a moment, so a trigger would be a lie about when it applies.

#### Teleport — `TELEPORT`

Move the target card to the given location. With no target, this card teleports itself; with no location, the card moves to a free tile nearby.

**Kind:** movement · **Params:** `target: target` *(optional)*, `destination: location` *(optional)* · **Source:** rules

**Used by (4):** Dan, Chief of the North Tribe, Warperry, Temporal Shifter, Chronowraith

> Both params default when omitted: no target means self, no destination means a free tile nearby. Chronowraith supplies a destination as a relation ('in front of an opponent's creature'), so `location` must express relative positions, not just absolute tiles.

#### Trigger — `TRIGGER_EFFECT`

Resolve the named effect on the target card as though its own condition had been met.

**Kind:** activated · **Params:** `target: target`, `keyword: keyword_id` *(optional)* · **Source:** cards-only

**Used by (2):** Coral Koi-Dragon, Aquagem

> Firing another card's effect on demand means a trigger cannot be an internal step of the code that owns it; it has to be an addressable object that something else can invoke. This is the single constraint that shapes the whole effect model. Resolved 1b (Q3): the fired effect may belong to EITHER side, and the player who triggered it chooses its targets -- but those targets are measured from the range of the card that OWNS the effect, not from the triggering card. Ownership and control therefore separate: an effect resolves with its owner's geometry under someone else's choice. RATIFIED 1c: modelled without a bespoke field. A trigger is addressable because every effect is a `{trigger, condition, cost, atoms}` record hanging off its owning card, so `TRIGGER_EFFECT` names one by (target card, keyword) and resolves it in place -- with the owner's card as the selector anchor and the triggering player as the chooser, which is the two-context rule card_schema.json calls out.

#### Untap — `UNTAP`

The target card is no longer exhausted.

**Kind:** activated · **Params:** `target: target` · **Source:** cards-only

**Used by (1):** Zenzon

> Ratified 1a. The inverse of EXHAUST. Naming settled as the pair EXHAUST / UNTAP, since both words already appear in rules_overview.md (the End Phase untaps each creature). 'Tap' stays a physical-play synonym for Exhaust and is not used in the schema.

#### Venomous — `VENOMOUS`

Any combat damage this card deals to a creature is enough to kill it. The damage must be greater than zero.

**Kind:** combat · **Params:** — · **Source:** rules

**Used by (1):** Venomplum

> Creatures only -- rules_overview.md says 'combat damage to creatures', and the Harvester is not a creature. Only granted, never printed on a creature.

#### Whirl — `WHIRL`

Turn the target card's attack pattern upside down, as though the card were rotated 180 degrees, until end of turn.

**Kind:** activated · **Params:** `target: target` *(optional)* · **Source:** rules

**Used by (2):** Butch, Executive of the Sunken, Vortex Bloom

> CLAUDE.md: implemented as rotated[i] = pattern[(i+4) % 8] over the array form of the attack pattern. This keyword is the main reason the pattern encoding is radial rather than a grid.

---

## Reserved — slot exists, no handler

No current card uses these. The effect model reserves a trigger or flag slot so they cost nothing to add later, but the engine implements nothing until a card needs one.

#### Ambush — `AMBUSH`

If this card kills its target, it takes no damage in return. If both cards have Ambush, damage is calculated normally.

**Kind:** combat · **Params:** — · **Source:** ideas-sheet

**Used by:** no card in the First Set

> RESERVED. Conditional retaliation suppression: no damage back if this card kills. The Ideas sheet already resolves the mirror case -- two Ambush cards fight normally. Listed on the Overview sheet as a mechanic of Tenagu, the Forest place.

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

> DEFERRED. Named on the Overview sheet as a mechanic of Lowica, the Valley place, beside Symbiosis and Formation. No definition and no card anywhere. Recorded so the name is not silently reused for something else.

#### Formation — `FORMATION`

Undefined. Named as a faction mechanic but never described, and used by no card.

**Kind:** static · **Params:** — · **Source:** overview-sheet

**Used by:** no card in the First Set

> DEFERRED. Named on the Overview sheet as a mechanic of Lowica, the Valley place. No definition and no card. Likely a positional adjacency mechanic given the name, but that is a guess -- recorded, not designed.

#### Hide — `HIDE`

This creature stays face down until a creature moves into its range or nearby.

**Kind:** static · **Params:** — · **Source:** ideas-sheet

**Used by:** no card in the First Set

> DEFERRED, deliberately, and not merely unbuilt. Face-down creatures put hidden information ON THE FIELD. REVISITED AT PHASE 2, as 1a asked: the protocol is no longer the obstacle. state.json redacts per ENTRY rather than per zone, so a face-down card on the field is expressible today -- an instance with a null card_id and a tile. What remains is a rules and RL cost, not a schema one: Hide would add a hidden-information plane to the Phase 6 observation and a second kind of unknown for a player to track at the table. No card in the First Set uses it, so it stays deferred on those merits.
