# Project management

Planning and decision records. **Nothing here is read by the engine, the client or any test** —
that is the whole reason it is not under `shared/`, which holds only what the code consumes.

| File | What it is |
|---|---|
| [`ROADMAP.md`](ROADMAP.md) | Build order and phase status. **Work only** — design questions are not tracked here. |
| [`open-questions.md`](open-questions.md) | Every unresolved design and rules decision, numbered Q1–Q55 so it can be answered by reference. Each states what it blocks and carries a recommendation, so "yes" is a complete answer. |
| [`closed-questions.md`](closed-questions.md) | The archive. Every answered question with its reasoning — **the only place a ruling is argued.** |
| `Stat Analysis.xlsx` | The original card spreadsheet. Imported once in Phase 1d and **no longer authoritative**; `shared/cards/` is. Kept as the historical record of what was imported, and still the input to `import_cards.py --check`. |
| `card_export.xlsx` | Generated from `shared/cards/` by `engine/tools/export_cards.py` for balance work. A `Cards` sheet and an `Effects` sheet. Gitignored — regenerate it when you want it. |

## How a decision moves

1. It starts as a numbered question in `open-questions.md`, with a recommendation.
2. Answered, it moves to `closed-questions.md` with the reasoning, keeping its number. **Numbers
   are permanent** — closing one leaves a hole rather than renumbering the rest.
3. If the engine or an agent needs to know the outcome, the *ruling* graduates to the document
   that owns the subject — `shared/docs/rules_in_depth.md`, `shared/docs/effect-model.md`, or
   `CLAUDE.md` for architecture. The *reasoning* stays here, and is never restated there.

The rules themselves are in [`../shared/docs/`](../shared/docs/): `rules_overview.md` to play,
`rules_in_depth.md` for edge cases.
