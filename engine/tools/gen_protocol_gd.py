"""Generate client/protocol/protocol.gd from the protocol contract.

CLAUDE.md hard rule 5 says a change to the protocol should break a Python test AND a GDScript
type check in the same commit. The client is a Godot scaffold today, so the GDScript half is
GENERATED rather than hand-written: the vocabularies live in shared/protocol/keywords.json, this
script renders them as typed GDScript constants, and engine/tests/test_protocol.py regenerates
and diffs. Editing a schema without regenerating therefore fails a Python test, and the client
gets the words as enums rather than as string literals scattered through scenes.

Same arrangement as gen_keyword_doc.py, and for the same reason: a build product cannot drift
from the data it was built from.

Run from anywhere:  python engine/tools/gen_protocol_gd.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO_ROOT / "shared" / "protocol" / "keywords.json"
STATE_PATH = REPO_ROOT / "shared" / "protocol" / "state.json"
OUTPUT_PATH = REPO_ROOT / "client" / "protocol" / "protocol.gd"

# Which vocabularies the CLIENT needs, and what to call each one in GDScript. Deliberately not
# every vocabulary in the registry: the client renders state and emits actions, so it needs the
# words that appear in those two documents and none of the card-modelling ones, which it never
# sees. `enum` is the GDScript enum name, `names` the constant holding the wire strings.
VOCABULARIES: list[tuple[str, str, str]] = [
    # (registry vocabulary, GDScript enum name, wire-string constant name)
    ("phase", "Phase", "PHASE_NAMES"),
    ("turn_step", "TurnStep", "TURN_STEP_NAMES"),
    ("state_zone", "Zone", "ZONE_NAMES"),
    ("facing", "Facing", "FACING_NAMES"),
    ("action_type", "ActionType", "ACTION_TYPE_NAMES"),
    ("decision_kind", "DecisionKind", "DECISION_KIND_NAMES"),
    # Added with protocol 2.1 (Q56). The client draws the chain, and a link is now one of four
    # things rather than always an effect -- so it needs the word to know what it is drawing.
    ("frame_kind", "FrameKind", "FRAME_KIND_NAMES"),
    # Added with Phase 5. The client speaks the wire protocol, so it needs the four words that
    # can appear on a frame -- and needs them from the registry rather than typed out twice.
    ("message_type", "MessageType", "MESSAGE_TYPE_NAMES"),
    # Added with protocol 2.9. The client draws a lobby now, so "who is sitting there" is a word on
    # the wire -- and "empty" has to be tellable from "a bot took that seat", which a boolean could
    # not have said.
    ("seat_occupant", "SeatOccupant", "SEAT_OCCUPANT_NAMES"),
]

HEADER = '''## Protocol constants for Aedyn Climb.
##
## GENERATED FILE -- DO NOT EDIT. Produced by engine/tools/gen_protocol_gd.py from
## shared/protocol/keywords.json and shared/protocol/state.json. Edit those and regenerate;
## engine/tests/test_protocol.py fails if this file is out of date.
##
## Every enum here is paired with a *_NAMES constant holding the wire strings in the same order,
## so ZONE_NAMES[Zone.FIELD] is the string the engine actually sends. The client should never
## write one of these strings as a literal -- that is the drift this file exists to prevent.
##
## This is vocabulary, not behaviour. No rule, legality check or resolution lives in the client
## (CLAUDE.md hard rule 1); the words below are what it needs to render a state and name an
## action, and nothing more.
class_name Protocol
extends RefCounted

## The contract version. The engine sends it on every state and expects it on every action; a
## mismatch must fail loudly rather than half-decode.
const PROTOCOL_VERSION := "{version}"

## The playing field, from rules_overview.md. Written here so the client never invents its own.
const BOARD_WIDTH := {width}
const BOARD_HEIGHT := {height}
'''


def enum_member(value: str) -> str:
    """`observation_decay` -> `OBSERVATION_DECAY`. The wire string keeps its own case; only the
    GDScript identifier is normalised."""
    return value.upper()


def render_vocabulary(values: list[str], enum_name: str, names_const: str) -> list[str]:
    members = ", ".join(enum_member(v) for v in values)
    strings = ", ".join(f'"{v}"' for v in values)
    return [
        "",
        f"enum {enum_name} {{ {members} }}",
        f"const {names_const}: PackedStringArray = [{strings}]",
    ]


def board_size(state_schema: dict[str, Any]) -> tuple[int, int]:
    """Read the board dimensions off the tile bounds rather than restating them, so the client
    and the schema cannot disagree about how big the field is."""
    tile = state_schema["$defs"]["tile"]["properties"]
    return tile["x"]["maximum"] + 1, tile["y"]["maximum"] + 1


def render(registry: dict[str, Any], state_schema: dict[str, Any]) -> str:
    width, height = board_size(state_schema)
    version = state_schema["properties"]["protocol_version"]["const"]
    lines = HEADER.format(version=version, width=width, height=height).splitlines()

    for vocab, enum_name, names_const in VOCABULARIES:
        lines.extend(render_vocabulary(registry["vocabularies"][vocab], enum_name, names_const))

    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    state_schema = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(render(registry, state_schema), encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT_PATH.relative_to(REPO_ROOT)} ({len(VOCABULARIES)} vocabularies)")


if __name__ == "__main__":
    main()
