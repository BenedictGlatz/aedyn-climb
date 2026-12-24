# Protocol

**The contracts.** Everything the engine and the client both have to agree about lives here, as
JSON Schema and one registry. Per `CLAUDE.md` hard rule 5, a change to any of it should break a
Python test and a GDScript type check in the same commit — and every file below has a test that
does exactly that.

| File | What it is |
|---|---|
| `keywords.json` | The keyword registry, and the **vocabularies**: every closed word list the project uses, wherever it is spelled. Source of truth for the words. |
| `card_schema.json` | One card. Phase 1c. `$defs/selector` is its centre — how a card names a target. |
| `effect_shapes.json` | The canonical expansion of the keywords that are effects, each transcribed from a printed card. |
| `state.json` | One game at one moment, and a player's view of it. Phase 2, revised to **2.1** by Phase 3 (Q56). |
| `action.json` | One thing a player does. Phase 2. Unchanged by 2.1 apart from the version. |
| `examples/` | Worked examples of the two Phase 2 schemas, validated by the tests. |

Reasoning lives in the `$comment` fields rather than in a separate document: the schema is short
enough to read, and a rule and the reason for it drift apart the moment they are in two files.
The wider argument for how a *card* is encoded is `shared/docs/effect-model.md`; the rules a state
has to obey are `shared/docs/rules_in_depth.md`.

## The two halves of Phase 2

**`state.json` answers what `card_schema.json` asks.** A card's grammar can name a predicate
(`nearby`, `exhausted`, `zone`), a query (`count_of_events`, `choose`) or a context (the card that
owns an effect, the player resolving it). Every one of those is mapped, by hand, to the field in
the state that answers it — `engine/tests/test_protocol_vocabulary.py` holds the map, and a
predicate nobody mapped fails the suite. That test is the phase's exit criterion.

**One document is both the state and the view**, told apart by `perspective`. Two schemas would
let the view drift from the thing it redacts. What a view hides is what a physical table hides:
both deck orders, the Aedyn, and the opponent's hand. The redaction is *structural* — a leaking
view fails validation — because it is the one bug in the file that cannot be caught by reading it.

## The generated GDScript

`client/protocol/protocol.gd` is **generated** by `engine/tools/gen_protocol_gd.py` from
`keywords.json` and `state.json`, and never hand-edited. It carries the version, the board size
and the vocabularies the client needs, as enums paired with their wire strings. A schema edited
without regenerating it fails `test_protocol_action.py`.

## What 2.1 changed (Q56)

Phase 3 found three answers the state had nowhere to write down, and none of them was a rules
question — the rules were already settled, the schema simply could not record them.

- **`frame.kind`.** A chain link is one of four things, not always an effect. Moving, summoning
  and striking all start a chain, and a Strike *is* a link — which matters, because all three
  Quick Fruits in the set exist to answer one.
- **Four more `modifier` slots** — `absorb`, `extra_attacks`, `prevent_summon`, `modify_effect`.
  These are the atoms that carry a `duration` and are not `PERMANENT`. A `PERMANENT` effect is
  never stored: Q36 made a static effect continuously true, so it is derived on every read.
- **`moved_this_turn` and `attacks_used` on a field instance.** `steps_used` is per player and
  cannot say whether *this creature* has already swung.

## What 2.3 changed (Q59)

One field and one action, and both come from the same ruling: **a Step is entered rather than
merely finished.**

- **`player.open_step`.** Which of the three Steps a player is in, or null. It used to be derived
  off the board -- a card that had moved said the Movement Step was under way -- which cannot tell
  a Step somebody entered from an effect that pushed a card during Preparation, and left a client
  reading the fact out of the SHAPE of `legal` rather than out of the state.
- **`BEGIN_STEP` replaces `END_STEP`.** Entering a Step spends it and leaves whichever was open.
  Nothing ends a Step on its own, because doing so could only ever cost a player something. The
  count of action types is unchanged.

## What 2.4 changed (Q33 variant 1)

One field, and it exists because a rule moved: **the cross-buy surcharge no longer applies to a
card of the buyer's own faction.**

- **`prices`.** What the player whose view this is would pay for each Observation slot,
  `[row][slot]`. Absent from the god document, which has no viewer -- a price is a fact about a
  buyer and a slot, not about a card.

Derived data on the wire. That was the exception when it was added and 2.5 made it the rule.

## What 2.9 changed

Two messages, both about the moment a game is being **set up with somebody else**: **`SET_LOADOUT`**,
what a seat is bringing, and **`SEATS`**, who is sitting where.

They exist because "Someone on the network" was a menu entry with nothing behind it. A host could
start a game but not be reached, and whoever joined played the Harvester the host's own screen had
defaulted for them.

**`SET_LOADOUT` replaces `SET_BAG`.** A Harvester and a bag are one choice, not two: a bag is
packed against its Harvester's faction, and the starter creatures and Fruits a Harvester brings are
part of what packing for it means. Sending them apart made the ORDER matter -- a bag was checked
against whichever Harvester happened to be seated when it landed -- which is a race no player could
see. Together, the bag is checked against the Harvester in the same message and there is no window
in which the two disagree. The guard is unchanged: refused with `error.game_begun` once anybody has
acted.

Two things about the shape:

- **A seat's own bag survives its opponent changing Harvester**, unlike `NEW_GAME`, which forgets
  both. `NEW_GAME` re-deals the whole table; a loadout speaks for one seat, and forgetting the
  other's work because this one changed its mind would be losing something nobody asked to lose.
- **`seat` is optional and grants nothing.** The server reads the speaking seat off the
  connection's claims and only falls back to the body for a connection that already holds the seat
  named -- which is the hotseat case, one socket with two players behind it. Without the field a
  hotseat client could not send a second loadout at all: the fallback is "whoever is to act", and
  before anybody has acted that is the same seat both times, so the second message silently
  overwrote the first. That is what `SET_BAG` did.

**`SEATS` is the second unprompted message**, sent on connect and again whenever the answer
changes -- a seat claimed, a seat freed by a client going away, a seat taken over by a policy. A
board looks identical whether the other seat is empty or merely thinking, so a host had no way to
know anybody had arrived. Three words rather than a flag (`empty`, `player`, `bot`): "nobody is
there yet" and "the server is playing that seat" are different sentences to a player who is
waiting, and a `NEW_GAME` can turn the second into the first.

It is owned by the **table**, not the session. A session has no sockets and cannot know a client
vanished -- `session.joined` is never cleared, so it is not presence -- and that is the same split
that keeps every rule out of `app.py`.

## What 2.8 changed (Phase 5, step 18)

Two messages, both about the moment **before** a game rather than during one: **`NEW_GAME`**, a
setup the client chose, and **`SERVER_INFO`**, what this server can be asked for.

They exist because the client grew a menu. Until now every fact about a game -- the Harvesters, who
started, the seed, whether anybody was playing the other seat -- was a server command line, so
changing one meant restarting a process, and facing the greedy bot was not possible at all.

**`NEW_GAME` is guarded exactly as `SET_LOADOUT` is**, and for the same reason: refused with
`error.game_begun` once anybody has acted, so one seat cannot pull a game out from under the other
mid-play. Inside that window rebuilding is exact and free, because nothing has happened yet.

Three things about the shape:

- **`opponent` is a property of the TABLE, not of the game.** The session never reads it. Whether
  the other seat holds a person or a policy is `app.py`'s business, because the engine cannot tell
  the difference and must not be made to -- a bot reaches `Session.handle` down the same path a
  socket does (`bot_seat.py`), which is what makes "play the greedy bot" cost no rule at all.
- **An omitted seed means "you pick one", and the server writes it down.** A client that invented
  a random number would be inventing part of the game; a client that had to supply one would be
  asking a player to care about something they cannot reason about. `reproduction()` still carries
  whichever seed was used, so hard rule 3 holds either way.
- **The Harvesters are checked against `setup.playable_harvesters`, not against "is a Harvester
  card".** The four `*_root_induced` forms are Harvesters -- they are what a Harvester transforms
  INTO mid-game -- so dealing one would start a game from the middle of a transformation. The
  engine decides which is which by reading the transformations, never by the spelling of an id.

**`SERVER_INFO` is sent unprompted** the moment a connection opens, before anything is asked for.
(Since 2.9 it is not alone: `SEATS` follows it.) It carries the policy names from `bots.POLICIES`,
which is what lets the client's menu offer the opponents that EXIST rather than a list typed into
GDScript -- so the Phase 6 agent becomes an opponent by being registered and nothing else changing.
It deliberately carries no Harvester list: the client already has every card in its generated
bundle, and sending them twice is the drift this project keeps paying for.

## What 2.7 changed (Phase 5, step 15)

One message: **`SET_BAG`**, a seat's Starter Bag, sent before the game begins.

The bag has been an input to `new_game` since Q26; this is the wire finally saying so, and it is
the fifth message type rather than a field on JOIN because it is a different act -- a seat may
join without packing, and a seat that packs may do it again before the first action.

Three things about the shape:

- **The game is rebuilt, not edited.** A bag is shuffled during setup, so changing one afterwards
  would mean reaching into a shuffled pile and putting cards back, and the seed would stop
  describing the game. `new_game` from the same seed is exact, and it is free precisely because
  nothing has happened yet -- which is the condition `error.game_begun` enforces.
- **Both seats are told.** The two bags are shuffled off one generator in player order, so a seat
  repacking changes what the OTHER seat was dealt too. A reply to the sender alone would leave the
  opponent looking at a board that no longer exists.
- **Ten cards is a rule, not a convention.** A bag of another size would consume a different
  number of draws and move the opponent's shuffle, so one seed would stop meaning one game
  (hard rule 3). `setup.check_bag` says so, and the server only relays the refusal -- it does not
  know what a bag may hold, because a second copy of that rule beside the socket is how a client
  and an engine come to disagree about a legal deck.

Two consequences worth naming. A session's `reproduction()` now carries the bags: the seed alone
stopped describing the deal the moment a bag became a choice. And **the starter pool travels to
the client in the generated card bundle**, because "the starter cards of my faction" is
`setup.starter_pool` -- a rule, which a client is not allowed to re-derive from `source` and
`faction`.

## What 2.6 changed (Phase 5, from a playtest)

One field, on the STATE **message** rather than in the state: **`blocked`**, the actions this seat
could otherwise take that a rule is withholding, each carrying the rule that withholds it.

It exists because a board that quietly stops offering a move is indistinguishable from a broken
one. A Taunt card beside an attacker removes every other target it had; the squares simply stopped
lighting, and the first person to meet that reported it as broken attack range. The engine knew
why and had no way to say so.

Three things about the shape:

- **The counterpart of `legal`, not a second `legal`.** Nothing consumes it -- `apply` refuses
  every entry, Phase 6 masks `legal` alone -- and it is deliberately NOT "every illegal action",
  which is an enormous list that says nothing. It is the narrow case where geometry offered
  something and a rule took it back, which is the only kind a player is surprised by.
- **A whole action envelope plus a `reason`**, so a client reads a withheld action exactly as it
  reads an offered one: same shape, same code path, one field apart.
- **`reason.sources` is a list**, because the two Taunt rulings differ and one has no single
  culprit. One Taunt in range names itself; two in different directions lock the attacker entirely
  (Q38), and blaming either alone would be a sentence that is not true. `reason.keyword` is an id
  from `keywords.json`, never prose -- the client resolves the word through `keyword.*.name`, the
  same rule `ERROR.reason` follows.

Both halves are things a client may not compute: what a card could otherwise reach is geometry, and
why it may not is `combat.py`'s two-stage narrowing. Sending the answer is what keeps hard rule 1
true of a client that has to explain itself.

## What 2.5 changed (Phase 5 step 11)

One field, and it **reverses a decision** rather than following one: **`instance.effective`**, what
a card on the field is actually at -- `attack`, `movement`, `max_hp` and `remaining_hp`, with every
modifier and every aura in and damage taken off.

Phase 5 step 6 decided the other way: a card prints its printed stats and the client draws `damage`
over the top, because summing base stats, modifiers and auras in GDScript would be rules in the
client. That reasoning still holds -- which is exactly why the sum has to arrive already done. It
took a board to see the cost: remaining HP, the number a player most wants, was the one number
nobody could show, and a creature under a +2/+0 aura printed 3, hit for 5, and said so nowhere.

Two things about the shape, both deliberate:

- **View-only, like `prices`.** It is derived, and a view is rebuilt from the god document every
  time one is sent, so it cannot drift from what it is derived from. In the state the engine
  mutates it would be a second copy of the truth for every `apply` to remember.
- **`damage` stays.** Q10's rule is that damage is MARKED rather than subtracted, which is what
  makes a changing maximum harmless. `effective` is the reading; `damage` is the record.

## `action_index.json` -- the space a POLICY emits into

Phase 6, and it is a separate file from `action.json` for the reason `action.json` gives itself:
that one is the contract between the engine and the **client**, and nothing on the wire ever
carries an index. This is the contract between the engine and a **policy**.

The problem it solves is that an action names instances by `iid`, a per-game string, and
`legal_actions` returns a variable-length list whose order is an implementation detail. Neither can
be a stable index. So the space is:

- **positional** -- a card is named by where it stands, not by its id;
- **agent-relative** -- `own` is always the player to act, so one policy plays both seats. The same
  decision the 3D board made when it gave the seat to the camera and left the grid alone.

**7,133 indices, about 13 legal per step.** `MOVE` is keyed on `(source, destination, jumped)`,
which is `movement.offered_paths`' own dedup key -- so the offer key IS the index key and the
route redundancy that would bias a uniform policy cannot reappear.

Two honest imperfections, both written into the schema rather than hidden:

- **`ACTIVATE` drops `cost_choices`.** Safe only because no card offers two ways to pay for one
  effect. A test asserts that, so a future card that changes it fails loudly.
- **`CHOOSE_TARGETS_MULTI` is an ordinal, not a position.** Apex Ibex names X and then picks X
  cards, which is combinatorial. One such answer occurred in 545,465 offers.

**The bounds are not rules.** Nothing in the game limits a hand or a Drained pile, so they are a
policy-head size trade-off. They were first set from a 50-game probe -- and a four-million-step
training run then met a hand one card past the bound and died on the raise, which is how they came
to carry deck-scale headroom instead. A value past a bound RAISES rather than clamping: a silently
truncated action is an agent trained on a lie.

There is no generated GDScript half, and there should not be. The client never sees an index.

## Changing something here

1. Change the **word** in `keywords.json` `vocabularies` first — it owns them.
2. Change the schema that spells it out. The tests will tell you which ones do.
3. Run `python engine/tools/gen_protocol_gd.py` and `python engine/tools/gen_keyword_doc.py`.
4. Run the suite. A vocabulary that drifted, a fixture that stopped validating and a stale
   `protocol.gd` all fail there rather than at runtime.
