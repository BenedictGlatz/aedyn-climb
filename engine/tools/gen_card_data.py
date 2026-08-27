"""Generate client/cards/card_data.json -- the printed card, as the Godot client reads it.

    python engine/tools/gen_card_data.py

**Why a bundle and not the card files themselves.** Godot cannot import a file outside its own
project folder, and `shared/cards/` is deliberately outside `client/`. `sync_assets.py` solves the
same problem for art by copying, but a copy is a build product nothing can pin: this one is
TRACKED and `engine/tests/test_card_data.py` regenerates and diffs it, exactly as
`gen_protocol_gd.py` and `protocol.gd` do. Editing a card without regenerating therefore fails a
Python test rather than showing a stale face in a scene.

**The frame row is derived HERE, in Python, and only here.** Q54 allows either generating the row
or pinning two derivations against each other; generating is the stronger half, because there is
then no second implementation to disagree with the first. `aedyn_climb.frame.frame_row` is that
one implementation, shared with `export_cards.py`. The client is handed a row and a glyph NAME --
`"exhaust"`, not `↻` -- because Godot's default font has nothing dependable for that character
and nothing at all for the DNA symbol, so the scene draws the glyph itself.

**This is presentation data, not state.** Everything here comes off the card definition and never
changes during a game: name, cost, printed stats, the two patterns, the rows. What a card is doing
right now -- damage, exhaustion, modifiers -- travels on the wire and is drawn over the top. That
split is what keeps hard rule 1 intact while the client still draws a whole card.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import setup  # noqa: E402
from aedyn_climb.frame import ROWS, frame_glyph  # noqa: E402

CARDS_DIR = REPO_ROOT / "shared" / "cards"
REGISTRY_PATH = REPO_ROOT / "shared" / "protocol" / "keywords.json"
OUTPUT_PATH = REPO_ROOT / "client" / "cards" / "card_data.json"

#: Bumped when the SHAPE below changes, so a client built against an older bundle says so instead
#: of silently missing a field. Not the protocol version: nothing here travels on the wire.
BUNDLE_VERSION = 5

HEADER = (
    "GENERATED FILE -- DO NOT EDIT. Produced by engine/tools/gen_card_data.py from "
    "shared/cards/ and shared/protocol/keywords.json; engine/tests/test_card_data.py fails if it "
    "is out of date. Holds the PRINTED card only -- what never changes during a game. Live state "
    "arrives on the wire and is drawn over the top. The `row` and `glyph` on each effect are "
    "DERIVED by aedyn_climb.frame.frame_row, the single implementation of Q30's row rule; the "
    "client is handed the answer rather than deriving it a second time (Q54)."
)


def rows(card: dict[str, Any]) -> list[dict[str, Any]]:
    """One record per printed effect row, in the order the card lists its effects.

    `quick` rides along because the frame prints `(Quick)` in front of the clause on the three
    Fruits that carry it, and that is a property of the row rather than of the text.
    """
    printed = []
    for effect in card["effects"]:
        row, glyph = frame_glyph(card, effect)
        printed.append({
            "row": row,
            "glyph": glyph,
            "text_key": effect["text_key"],
            "quick": effect["quick"],
        })
    return printed


def transformation_row(card: dict[str, Any]) -> dict[str, Any] | None:
    """The Harvester DNA row, or None. A printed row that is not an effect, so `frame_row` can
    never produce it and it is assembled separately."""
    transformation = card.get("transformation")
    if not transformation:
        return None
    return {"glyph": "transformation", "text_key": transformation["text_key"],
            "into": transformation["into"]}


def entry(card: dict[str, Any]) -> dict[str, Any]:
    return {
        "name_key": card["name_key"],
        # Absent rather than null on the cards with no epithet: the scene asks whether the key is
        # there, and a null would make "no subtitle" and "a subtitle that failed to resolve" the
        # same shape.
        **({"subtitle_key": card["subtitle_key"]} if "subtitle_key" in card else {}),
        "type": card["type"],
        "source": card["source"],
        "faction": card["faction"],
        "cost": card["cost"],
        "stats": card["stats"],
        "attack_pattern": card["attack_pattern"],
        "summon_pattern": card["summon_pattern"],
        "keywords": card["keywords"],
        "art": card["art"],
        "rows": rows(card),
        **({"transformation_row": transformation_row(card)} if card.get("transformation") else {}),
        # Q54: a card still carrying a card-level `text_key` has printed text no effect models, so
        # its frame would be missing a clause. The renderer gets that filter for free.
        "print_ready": "text_key" not in card,
    }


def keyword_records(registry: dict[str, Any]) -> dict[str, dict[str, str]]:
    """`{"TAUNT": {"name_key": "keyword.taunt.name", "kind": "combat"}}`.

    The frame prints a card's declared keywords in the permanent row, and resolves them through the
    registry's own key so the glossary and the card cannot drift -- the same reason effect text
    never repeats a declared keyword.

    **`kind` rides along because it decides typography.** The printed card sets a NAMED ABILITY in
    caps -- `LIE IN WAIT`, `BREAKTHROUGH`, `SWIFT`, `FRENZY` -- and leaves a plain action verb as
    written: `decay`, `drain`, `Trigger`. Those two groups are exactly `kind`, so sending it saves
    the client from carrying a hand-kept list of which words are which.
    """
    return {e["id"]: {"name_key": e["name_key"], "kind": e["kind"]}
            for e in registry["keywords"]}


def build() -> dict[str, Any]:
    cards = [json.loads(path.read_text(encoding="utf-8"))
             for path in sorted(CARDS_DIR.rglob("*.json"))]
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    return {
        "$comment": HEADER,
        "version": BUNDLE_VERSION,
        # The order the frame prints its rows in, top to bottom. Carried rather than restated in
        # GDScript for the same reason the row itself is: it is Q30's table, and there should be
        # one copy of it. A card's effects are NOT in this order -- Coralwhipper lists Strike,
        # activated and exhaust, and the frame happens to agree; Nobb lists only his activated
        # effect and his Jump prints above it.
        "row_order": list(ROWS),
        # What a Starter Bag of each faction may hold, and how many cards it holds. **A RULE, and
        # the reason it is carried rather than derived in GDScript**: "the starter cards of my
        # faction" is `setup.starter_pool`, and a client working it out from `source` and
        # `faction` would be a second copy of that rule -- one that keeps its own answer when Q27
        # widens the pool. The engine computes it; the client looks it up (hard rule 1).
        "starter_pools": {faction: setup.starter_pool(faction)
                          for faction in sorted(registry["vocabularies"]["faction"])},
        "bag_size": setup.BAG_SIZE,
        # The bag a seat is dealt when it packs none -- 7/3 today (Q26). Carried for the same
        # reason the pool and the size are: it is `setup.starter_bag`, a rule, and the client shows
        # it as "what you get if you choose nothing". A copy of `DEFAULT_BAG` in GDScript would be
        # a second answer that keeps the old ratio the day this one is tuned.
        "default_bags": {faction: setup.starter_bag(faction)
                         for faction in sorted(registry["vocabularies"]["faction"])},
        # Which Harvesters a game may be dealt with. Carried for the same reason the starter pool
        # is: "a Harvester you can start as" is `setup.playable_harvesters`, and a client filtering
        # the card list by `type` would offer the four `*_root_induced` forms as opponents -- a
        # second, wrong copy of a rule the engine already answers. Added with the client's menu,
        # which is the first thing that ever had to ask the question.
        "harvesters": setup.playable_harvesters(),
        "keywords": keyword_records(registry),
        "cards": {card["id"]: entry(card) for card in sorted(cards, key=lambda c: c["id"])},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()

    bundle = build()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    # Newline pinned to "\n" so the staleness test compares content and not the checkout's line
    # endings, the same as gen_protocol_gd.py.
    args.out.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8", newline="\n")
    print(f"wrote {args.out.relative_to(REPO_ROOT)} ({len(bundle['cards'])} cards)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
