# Docs

Reference material the engine and client are built against. Planning and decision records are
**not** here — they live in [`../../project_management/`](../../project_management/), so that
`shared/` holds only what the code consumes.

The rules live in two files, split in Phase 1d (Q53):

- **[`rules_overview.md`](rules_overview.md)** — everything needed to play a full game. Hand this
  to a playtester; they should not need anything else.
- **[`rules_in_depth.md`](rules_in_depth.md)** — the edge cases and precise rulings, for when a
  question comes up at the table that the overview does not settle.

These two replaced the versioned rules PDF, which is deleted: it said nothing the markdown does
not, and git history covers versioning now.

| File | What it is |
|---|---|
| [`effect-model.md`](effect-model.md) | How a card is **encoded**: schema shape, selectors, queries, attack patterns, what the frame can say. |
| [`keywords.md`](keywords.md) | The keyword glossary. **Generated** from `shared/protocol/keywords.json` by `engine/tools/gen_keyword_doc.py` — never hand-edited. |
