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

## Changing something here

1. Change the **word** in `keywords.json` `vocabularies` first — it owns them.
2. Change the schema that spells it out. The tests will tell you which ones do.
3. Run `python engine/tools/gen_protocol_gd.py` and `python engine/tools/gen_keyword_doc.py`.
4. Run the suite. A vocabulary that drifted, a fixture that stopped validating and a stale
   `protocol.gd` all fail there rather than at runtime.
