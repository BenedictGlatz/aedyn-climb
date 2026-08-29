"""Phase 1c contract tests: the card JSON Schema, and the effect model it encodes.

Three things are guarded here, in order of how much they cost if they rot:

  1. Every card in `shared/cards/` validates against `shared/protocol/card_schema.json`.
  2. Every canonical keyword expansion in `shared/protocol/effect_shapes.json` validates as an
     ordinary effect -- which IS the 1c exit criterion. Symbiosis, Lie in Wait, Conqueror,
     Breakthrough, Frenzy, Strike and Enter are plain `{trigger, condition, cost, atoms}`
     records, so a keyword that needs a bespoke field fails here rather than in the engine.
  3. The schema's enums and the keyword registry's `vocabularies` say the same words. The schema
     cannot `$ref` across files without a resolver, so the words are duplicated on purpose and
     this is the check that keeps the copy honest (CLAUDE.md hard rule 5).

The atom arity check that Phase 1a and 1b both deferred lands here too: it needed the target
grammar settled, and now it is.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
CARDS_DIR = REPO_ROOT / "shared" / "cards"
SCHEMA_PATH = REPO_ROOT / "shared" / "protocol" / "card_schema.json"
SHAPES_PATH = REPO_ROOT / "shared" / "protocol" / "effect_shapes.json"
REGISTRY_PATH = REPO_ROOT / "shared" / "protocol" / "keywords.json"

# The roadmap's 1c exit criterion names these seven by name.
EXIT_CRITERION_KEYWORDS = {
    "SYMBIOSIS", "LIE_IN_WAIT", "CONQUEROR", "BREAKTHROUGH", "FRENZY", "STRIKE", "ENTER",
}


@pytest.fixture(scope="module")
def schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def shapes() -> dict[str, Any]:
    return json.loads(SHAPES_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def registry() -> dict[str, Any]:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cards() -> list[dict[str, Any]]:
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(CARDS_DIR.rglob("*.json"))
    ]


def sub_validator(schema: dict[str, Any], pointer: str) -> Draft202012Validator:
    """A validator for one `$defs` entry, keeping the parent schema as the resolution base so
    the internal `$ref`s still work."""
    return Draft202012Validator({**schema["$defs"][pointer], "$defs": schema["$defs"]})


def iter_atoms(card: dict[str, Any]):
    for effect in card["effects"]:
        for atom in effect["atoms"]:
            yield atom


# --- the schema itself --------------------------------------------------------------------


def test_schema_is_a_valid_json_schema(schema: dict[str, Any]) -> None:
    Draft202012Validator.check_schema(schema)


def test_every_card_validates(schema: dict[str, Any], cards: list[dict[str, Any]]) -> None:
    validator = Draft202012Validator(schema)
    failures = {
        card["id"]: [f"{list(e.absolute_path)}: {e.message}" for e in validator.iter_errors(card)]
        for card in cards
    }
    failures = {cid: errs for cid, errs in failures.items() if errs}
    assert not failures, f"cards failing the schema: {json.dumps(failures, indent=2)}"


def test_the_schema_actually_rejects_things(schema: dict[str, Any], cards: list[dict[str, Any]]) -> None:
    """A schema that accepts everything passes the test above just as happily. These are the
    three mistakes most likely to be made by hand, so each must fail."""
    validator = Draft202012Validator(schema)
    base = next(card for card in cards if card["id"] == "chomper")

    starter_with_a_price = {**base, "cost": 3}
    assert not validator.is_valid(starter_with_a_price)

    unknown_field = {**base, "power_level": 9}
    assert not validator.is_valid(unknown_field)

    bad_selector = json.loads(json.dumps(base))
    bad_selector["effects"][0]["atoms"][0]["target"] = {"select": "all", "of": "creature"}
    assert not validator.is_valid(bad_selector), "a filtered selector must state a side"


def test_trigger_params_belong_to_the_one_trigger_that_takes_them(
    schema: dict[str, Any], cards: list[dict[str, Any]]
) -> None:
    """Q40 added the only parameterised trigger. It has to be genuinely tied to that trigger, or
    the field becomes a place to hang anything: an ON_KEYWORD_TRIGGERED effect without it says
    nothing about what it watches, and any other trigger carrying it is claiming a watch it
    cannot perform."""
    validator = sub_validator(schema, "effect")
    watcher = next(effect for card in cards for effect in card["effects"]
                   if effect["trigger"] == "ON_KEYWORD_TRIGGERED")
    assert validator.is_valid(watcher)

    assert not validator.is_valid({k: v for k, v in watcher.items() if k != "trigger_params"}), (
        "ON_KEYWORD_TRIGGERED must say which keyword it watches"
    )
    assert not validator.is_valid({**watcher, "trigger": "PERMANENT"}), (
        "only ON_KEYWORD_TRIGGERED may carry trigger_params"
    )
    assert not validator.is_valid(
        {**watcher, "trigger_params": {"keyword": watcher["trigger_params"]["keyword"]}}
    ), "whose keyword is not a detail a card may leave unstated"


# --- the effect model ---------------------------------------------------------------------


def test_the_seven_exit_criterion_keywords_all_have_a_shape(shapes: dict[str, Any]) -> None:
    missing = sorted(EXIT_CRITERION_KEYWORDS - set(shapes["shapes"]))
    assert not missing, f"1c exit criterion: keywords with no canonical expansion: {missing}"


def test_every_canonical_shape_is_an_ordinary_effect(
    schema: dict[str, Any], shapes: dict[str, Any]
) -> None:
    """The exit criterion, mechanised. No keyword may need a field an effect does not have."""
    # `effect_shape` rather than `effect`: a canonical shape is a TEMPLATE, not a printed row, so
    # it has no text of its own -- the card that uses the keyword prints the row. That is the same
    # distinction Q45 needed for a GRANTED effect, which is why the two defs exist.
    validator = sub_validator(schema, "effect_shape")
    failures = {
        kid: [f"{list(e.absolute_path)}: {e.message}"
              for e in validator.iter_errors(shape["effect"])]
        for kid, shape in shapes["shapes"].items()
    }
    failures = {kid: errs for kid, errs in failures.items() if errs}
    assert not failures, f"keyword shapes that are not plain effects: {json.dumps(failures, indent=2)}"


def test_every_transformation_condition_uses_the_shared_grammar(
    schema: dict[str, Any], shapes: dict[str, Any]
) -> None:
    """All four printed transformation conditions are one `compare` shape. If a fifth condition
    in 1d needs a new one, this is where that shows up."""
    validator = sub_validator(schema, "condition")
    entries = {k: v for k, v in shapes["transformation_conditions"].items() if not k.startswith("$")}
    assert len(entries) == 4, "the set prints four transformation conditions"
    for name, entry in entries.items():
        errors = [e.message for e in validator.iter_errors(entry["condition"])]
        assert not errors, f"{name}: {errors}"


def test_shapes_are_traceable_to_a_printed_card(shapes: dict[str, Any]) -> None:
    """Every shape cites the card it was transcribed from. An invented shape proves nothing."""
    for kid, shape in shapes["shapes"].items():
        assert shape.get("from", "").strip(), f"{kid}: shape with no source card"


def test_shape_keywords_and_atoms_exist_in_the_registry(
    shapes: dict[str, Any], registry: dict[str, Any]
) -> None:
    known = {entry["id"] for entry in registry["keywords"]}
    named = set(shapes["shapes"]) | {
        atom["effect"] for shape in shapes["shapes"].values() for atom in shape["effect"]["atoms"]
    }
    assert not named - known, f"shapes referencing unknown keywords: {sorted(named - known)}"


# --- the arity check 1a and 1b deferred ---------------------------------------------------


def declared_params(registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["id"]: {p["name"]: p for p in entry["params"]} for entry in registry["keywords"]}


def all_atoms(cards: list[dict[str, Any]], shapes: dict[str, Any]):
    """Cards and canonical shapes alike -- both are effect data and both must obey the contract."""
    for card in cards:
        for atom in iter_atoms(card):
            yield card["id"], atom
    for kid, shape in shapes["shapes"].items():
        for atom in shape["effect"]["atoms"]:
            yield f"shape:{kid}", atom


def test_atom_params_match_the_registry_contract(
    cards: list[dict[str, Any]], shapes: dict[str, Any], registry: dict[str, Any]
) -> None:
    """Deferred by 1a ("needs cards") and by 1b ("needs the target grammar settled"). Both are
    true now. `target` is excluded because the schema hoists it out of `params` into its own
    field -- see the next test, which checks that half."""
    declared = declared_params(registry)
    bad = []
    for owner, atom in all_atoms(cards, shapes):
        spec = declared[atom["effect"]]
        given = set(atom.get("params", {}))
        allowed = set(spec) - {"target"}
        required = {name for name, p in spec.items() if not p.get("optional") and name != "target"}
        if given - allowed:
            bad.append((owner, atom["effect"], "undeclared params", sorted(given - allowed)))
        if required - given:
            bad.append((owner, atom["effect"], "missing params", sorted(required - given)))
    assert not bad, f"atoms disagreeing with the registry's parameter contract: {bad}"


def test_an_atom_has_a_target_exactly_when_its_keyword_declares_one(
    cards: list[dict[str, Any]], shapes: dict[str, Any], registry: dict[str, Any]
) -> None:
    """The rule that makes `target` a fixed field rather than one param among many: a keyword
    declaring a `target` param names one, and a keyword without one writes `{select: none}`.
    Anything else and the resolver has to guess where the target lives."""
    declared = declared_params(registry)
    bad = []
    for owner, atom in all_atoms(cards, shapes):
        takes_target = "target" in declared[atom["effect"]]
        selects_nothing = atom["target"] == {"select": "none"}
        if takes_target == selects_nothing:
            bad.append((owner, atom["effect"], atom["target"]))
    assert not bad, f"atoms whose target disagrees with the registry: {bad}"


def test_int_params_that_are_queries_are_typed_int_in_the_registry(
    cards: list[dict[str, Any]], shapes: dict[str, Any], registry: dict[str, Any]
) -> None:
    """Q4 put queries on `int` params specifically. A query landing on a param the registry
    declares as something else means one of the two is wrong."""
    declared = declared_params(registry)
    for owner, atom in all_atoms(cards, shapes):
        for name, value in atom.get("params", {}).items():
            if isinstance(value, dict) and name in declared[atom["effect"]]:
                declared_type = declared[atom["effect"]][name]["type"]
                # Four param types hold an object rather than a scalar: `int` when it is a
                # query, plus `location`, `effect` (Q45) and `target` (Q47's `range_of`).
                assert declared_type in ("int", "location", "effect", "target"), (
                    f"{owner}: {atom['effect']}.{name} holds an object but is declared "
                    f"{declared_type!r}"
                )


def test_duration_params_use_the_declared_vocabulary(
    cards: list[dict[str, Any]], shapes: dict[str, Any], registry: dict[str, Any]
) -> None:
    """`duration` is a param type, so the schema sees only a string. The vocabulary check has to
    live here or `END_OF_COMBAT` would sail straight through."""
    allowed = set(registry["vocabularies"]["duration"])
    bad = [
        (owner, atom["effect"], atom["params"]["duration"])
        for owner, atom in all_atoms(cards, shapes)
        if "duration" in atom.get("params", {}) and atom["params"]["duration"] not in allowed
    ]
    assert not bad, f"durations outside the declared vocabulary: {bad}"


# --- schema vs registry vocabularies ------------------------------------------------------

# Where each vocabulary is spelled out inside the schema. Kept as data so adding a vocabulary
# without wiring it up is a one-line change rather than a new test.
ENUM_LOCATIONS = {
    "card_source": ["properties", "source", "enum"],
    "card_type": ["properties", "type", "enum"],
    "faction": ["properties", "faction", "enum"],
    "select": ["$defs", "selector", "properties", "select", "enum"],
    "event_role": ["$defs", "selector", "properties", "role", "enum"],
    "selector_of": ["$defs", "selector", "properties", "of", "enum"],
    "side": ["$defs", "selector", "properties", "side", "enum"],
    "chooser": ["$defs", "selector", "properties", "chooser", "enum"],
    "zone": ["$defs", "where", "properties", "zone", "enum"],
    "anchor": ["$defs", "anchor", "enum"],
    "location": ["$defs", "location", "properties", "select", "enum"],
    "compare_op": ["$defs", "condition", "properties", "compare", "properties", "op", "enum"],
    "event": ["$defs", "query", "properties", "count_of_events", "properties", "event", "enum"],
    "event_scope": ["$defs", "query", "properties", "count_of_events", "properties", "scope", "enum"],
    "value": ["$defs", "query", "properties", "value_of", "enum"],
    "stat": ["$defs", "query", "properties", "stat_of", "properties", "stat", "enum"],
    # `effect` is now `effect_shape` plus a required text_key, so the properties live one door
    # along. Q45 split them so a GRANTED effect -- which is not a printed row -- can reuse the
    # record without claiming text of its own.
    "trigger": ["$defs", "effect_shape", "properties", "trigger", "enum"],
    "direction": None,  # spelled as a regex in `pattern`; checked separately below
}

KEY_SET_LOCATIONS = {
    "predicate": ["$defs", "where", "properties"],
    "tile_predicate": ["$defs", "tile_where", "properties"],
    "condition": ["$defs", "condition", "properties"],
    "query": ["$defs", "query", "properties"],
}


def dig(schema: dict[str, Any], path: list[str]) -> Any:
    node: Any = schema
    for step in path:
        node = node[step]
    return node


@pytest.mark.parametrize("vocab", [v for v, path in ENUM_LOCATIONS.items() if path])
def test_schema_enums_match_the_registry_vocabulary(
    schema: dict[str, Any], registry: dict[str, Any], vocab: str
) -> None:
    declared = registry["vocabularies"][vocab]
    in_schema = dig(schema, ENUM_LOCATIONS[vocab])
    assert sorted(in_schema) == sorted(declared), (
        f"{vocab}: schema says {sorted(in_schema)}, registry says {sorted(declared)}"
    )


@pytest.mark.parametrize("vocab", sorted(KEY_SET_LOCATIONS))
def test_schema_object_keys_match_the_registry_vocabulary(
    schema: dict[str, Any], registry: dict[str, Any], vocab: str
) -> None:
    """`where`, `condition` and `query` are objects whose KEYS are the vocabulary. Same drift,
    different shape."""
    declared = sorted(registry["vocabularies"][vocab])
    in_schema = sorted(dig(schema, KEY_SET_LOCATIONS[vocab]))
    assert in_schema == declared, f"{vocab}: schema says {in_schema}, registry says {declared}"


def test_every_declared_vocabulary_is_accounted_for(registry: dict[str, Any]) -> None:
    """The reason the two maps above are data: a vocabulary nobody checks is a vocabulary that
    drifts. Anything the CARD schema legitimately does not use is listed here explicitly."""
    unused = {
        "kind", "status", "defined_in", "param_type", "tribe", "duration",
    }
    # Phase 2's words. A card never names the shared Aedyn, a phase, a turn step, a facing, an
    # action or a decision -- the STATE and the ACTION ENVELOPE do, and test_protocol.py checks
    # each of them against the registry the same way this file checks the card schema. Listed
    # here rather than dropped from the check, so a vocabulary that stops being used anywhere
    # still has to be accounted for by somebody.
    checked_by_test_protocol = {
        "state_zone", "phase", "turn_step", "facing", "action_type", "decision_kind",
        "frame_kind",
        # Phase 5's word. A card never names a wire message; `message.json` does, and
        # `test_protocol_message.py` checks its four `const`s against the registry.
        "message_type",
        # Protocol 2.9's word. A card has no opinion about who is sitting in a seat; the SEATS
        # message does, and `test_protocol_message.py` checks it against the registry too.
        "seat_occupant",
    }
    unused |= checked_by_test_protocol
    checked = set(ENUM_LOCATIONS) | set(KEY_SET_LOCATIONS) | unused
    missing = sorted(set(registry["vocabularies"]) - checked)
    assert not missing, f"vocabularies neither checked against the schema nor listed unused: {missing}"


def test_pattern_directions_match_the_registry(
    schema: dict[str, Any], registry: dict[str, Any]
) -> None:
    required = schema["$defs"]["pattern"]["required"]
    assert required == registry["vocabularies"]["direction"], (
        "attack/summon patterns must name exactly the eight declared directions, in order"
    )
