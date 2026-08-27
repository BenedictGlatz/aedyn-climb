# Cards

**This is the source of truth for the card set.** It stopped being `Stat Analysis.xlsx` in Phase
1d: the sheet was imported once, and the spreadsheet is now a report generated back out of the
JSON rather than the place cards are written.

71 distinct cards, 145 printed copies. Cards are data, not code — see `CLAUDE.md` hard rule 2.
The shape of one card is `shared/protocol/card_schema.json`; the reasoning behind that shape is
`shared/docs/effect-model.md`.

## Layout

One folder per kind of card, so the set is navigable by hand. The folder is a function of
`source` and `type` and nothing else — a test asserts it, and `importer/build.py` holds the same
table.

```
harvesters/          12 pairs: a base form and its Root-Induced form, side by side
starter/creature/    the creatures in a starting bag
starter/fruit/       Provisions, in four faction variants of seven
tokens/              Shieldog
aedyn/creature/      the buyable creatures
aedyn/fruit/         the buyable Fruits
```

Harvesters and tokens sit at the top level rather than under `starter/` because neither is ever
in a bag: a Harvester is chosen before the game and a token is created during it. They still
carry `source: "starter"`, which on those cards means "not purchasable" — the same thing a `null`
cost says.

## Working on a card

- **Edit the JSON.** Nothing reads the spreadsheet any more.
- Run `python engine/tools/export_cards.py` to get a spreadsheet view for balance work. It is a
  build product and is gitignored. Two sheets: **Cards**, one row per card with its effects
  counted per frame row, and **Effects**, one row per printed effect with its glyph, its timing
  (`once_per_turn`, `quick`) and its price.
- `python engine/tools/import_cards.py --check` says whether the sheet has drifted from the JSON.
  It will not overwrite a card that exists; `--force` exists and would undo hand modelling, which
  is why a test pins the eight cards written by hand in Phase 1b.
- A `$todo` on a card is unfinished business, not a note. The ones beginning `UNPARSED` are cards
  the importer refused to guess at; each is also a numbered question in
  `project_management/open-questions.md`, group B.

### Writing a card's text

The frame prints **one row per effect**, so the text divides the same way.

- Every effect carries its own `text_key`, `card.<id>.effect.<n>.text`, where `<n>` is its place
  in `effects`. Adding, removing or reordering effects means renumbering the keys — a test fails
  if you forget.
- **Do not repeat a declared keyword in effect text.** `keywords: ["CONQUEROR", "TAUNT"]` already
  prints as *Conqueror, Taunt*, rendered from the registry so it translates once. An effect's
  text says only what that effect does.
- **Do not print what the glyph says.** No exhaust row writes "Exhaust:" — the turn arrow is
  already there. A `(Decay)` price is the exception for now, since its glyph is new.
- The card-level `text_key` is **transitional**: printed text no modelled effect carries yet.
  The schema allows it only on a card that also has a `$todo`. Finishing a card means moving that
  text onto the effect you modelled and deleting the key — a card that still has one is not
  print-ready.
- **A name is two strings.** `name_key` is the name and `subtitle_key` is the epithet, because
  the frame's name bar prints two lines. Only the twenty-four Harvesters carry a subtitle. Do
  not merge them and split at render time -- `Nobb, the Forest's Apprentice` and `Dalora the
  Tactician` are punctuated differently, and a translator cannot see a rule that lives inside
  the string.
- **A Harvester prints a fourth row**, `transformation.text_key`, beside the DNA glyph. It is a
  printed row that is not an effect, so it hangs off `transformation` rather than off `effects`
  -- and it is required wherever a transformation exists.
- A balance change is a commit of its own, `balance(cards): …`, with the reason in the body.
