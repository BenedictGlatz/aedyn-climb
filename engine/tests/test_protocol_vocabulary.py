"""Phase 2 contract tests: the words, and whether a state can answer a card.

Two jobs, and the second is the phase's exit criterion.

  1. **The words.** `state.json` and `action.json` spell out enums that `keywords.json`
     `vocabularies` already declares. They are duplicated on purpose -- JSON Schema cannot `$ref`
     across files without a resolver -- so this is the check that keeps the copies honest. Same
     arrangement, same reasoning, as `test_card_schema.py`.

  2. **The coverage.** Phase 1c settled how a card names a target; Phase 2 has to be the document
     that can answer it. So every predicate, every query and every zone the card grammar can
     name is mapped, by hand, to the thing in the state that answers it -- and a predicate nobody
     mapped fails. A state schema that looks complete and cannot answer `in_range_of` is the
     failure this test exists to make impossible.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOL_DIR = REPO_ROOT / "shared" / "protocol"


@pytest.fixture(scope="module")
def registry() -> dict[str, Any]:
    return json.loads((PROTOCOL_DIR / "keywords.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def state() -> dict[str, Any]:
    return json.loads((PROTOCOL_DIR / "state.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def action() -> dict[str, Any]:
    return json.loads((PROTOCOL_DIR / "action.json").read_text(encoding="utf-8"))


def dig(schema: dict[str, Any], path: list[str]) -> Any:
    node: Any = schema
    for step in path:
        node = node[step]
    return node


# --- the words ------------------------------------------------------------------------------

# Where each Phase 2 vocabulary is spelled out inside `state.json`. Kept as data for the same
# reason `test_card_schema.py` keeps its own map that way: adding a vocabulary without wiring it
# up should be a one-line change, not a new test.
STATE_ENUMS = {
    "state_zone": ["$defs", "instance", "properties", "zone", "enum"],
    "phase": ["properties", "phase", "enum"],
    "facing": ["$defs", "instance", "properties", "facing", "enum"],
    "turn_step": None,          # the three steps are KEYS on `steps_used`; checked below
    "decision_kind": ["$defs", "pending", "properties", "decision", "oneOf", 0, "properties",
                      "kind", "enum"],
    "duration": ["$defs", "modifier", "properties", "duration", "enum"],
    "event": ["$defs", "event", "properties", "type", "enum"],
}


@pytest.mark.parametrize("vocab", [v for v, path in STATE_ENUMS.items() if path])
def test_state_enums_match_the_registry(
    state: dict[str, Any], registry: dict[str, Any], vocab: str
) -> None:
    declared = registry["vocabularies"][vocab]
    in_schema = dig(state, STATE_ENUMS[vocab])
    assert sorted(in_schema) == sorted(declared), (
        f"{vocab}: state.json says {sorted(in_schema)}, registry says {sorted(declared)}"
    )


def test_the_turn_steps_are_the_declared_ones(
    state: dict[str, Any], registry: dict[str, Any]
) -> None:
    """`steps_used` is an object whose KEYS are the vocabulary -- same drift, different shape."""
    in_schema = sorted(dig(state, ["$defs", "player", "properties", "steps_used", "properties"]))
    assert in_schema == sorted(registry["vocabularies"]["turn_step"])


def test_action_types_match_the_registry(
    action: dict[str, Any], registry: dict[str, Any]
) -> None:
    in_schema = {
        action["$defs"][ref["$ref"].rsplit("/", 1)[-1]]["properties"]["type"]["const"]
        for ref in action["$defs"]["action"]["oneOf"]
    }
    assert sorted(in_schema) == sorted(registry["vocabularies"]["action_type"])


def test_action_steps_match_the_registry(
    action: dict[str, Any], registry: dict[str, Any]
) -> None:
    in_schema = dig(action, ["$defs", "begin_step", "properties", "step", "enum"])
    assert sorted(in_schema) == sorted(registry["vocabularies"]["turn_step"])


def test_the_card_zones_are_a_subset_of_the_state_zones(registry: dict[str, Any]) -> None:
    """A card predicate never names the shared Aedyn; a state has to. So the two vocabularies are
    deliberately different sizes, and the relationship that must hold is containment -- a zone a
    card can ask about but a state cannot record would be a predicate that never answers."""
    card_zones = set(registry["vocabularies"]["zone"])
    state_zones = set(registry["vocabularies"]["state_zone"])
    assert card_zones <= state_zones, f"card zones the state cannot hold: {card_zones - state_zones}"
    assert state_zones - card_zones == {"aedyn"}, (
        "the only zone a state has and a card cannot name is the shared deck"
    )


# --- the coverage: can a state answer a card? ------------------------------------------------

# Every predicate in the card `where` grammar, and what answers it. `state:` names a path in
# state.json that must exist; `card:` means it is read off the card record via `instance.card_id`
# and needs nothing from the state; `shape:` means it is structural and asks the state nothing.
PREDICATE_ANSWERED_BY = {
    "nearby": "state:$defs.instance.properties.tile",
    "in_range_of": "state:$defs.instance.properties.tile",
    "has_keyword": "state:$defs.modifier.properties.keyword",
    "lacks_keyword": "state:$defs.modifier.properties.keyword",
    "type": "card:type",
    "type_not": "card:type",
    "faction": "card:faction",
    "tribe": "card:id",
    "zone": "state:$defs.instance.properties.zone",
    "cost_at_most": "card:cost",
    "cost_at_least": "card:cost",
    "exhausted": "state:$defs.instance.properties.exhausted",
    "transformed": "state:$defs.instance.properties.transformed",
    "is_self": "state:$defs.frame.properties.source",
    "any_of": "shape:a union of two predicate sets, asking the state nothing of its own",
}

# The same, for the query vocabulary -- the four board readings and the one player decision.
QUERY_ANSWERED_BY = {
    "count_of": "state:properties.instances",
    "count_of_events": "state:properties.event_log",
    "stat_of": "state:$defs.modifier.properties.stats",
    "value_of": "state:$defs.frame.properties.bindings",
    "choose": "state:$defs.pending.properties.decision",
}

# And the two contexts a selector is evaluated against (Q3), which are the whole reason a frame
# exists: the card that OWNS the effect anchors the geometry, the player RESOLVING it chooses.
SELECTOR_CONTEXT = {
    "owner": "state:$defs.frame.properties.source",
    "resolver": "state:$defs.frame.properties.resolver",
    "previous_target": "state:$defs.frame.properties.previous_target",
    "next_acquired": "state:properties.pending_grants",
}


def exists(state: dict[str, Any], dotted: str) -> bool:
    node: Any = state
    for step in dotted.split("."):
        if not isinstance(node, dict) or step not in node:
            return False
        node = node[step]
    return True


@pytest.mark.parametrize(
    "name,answer",
    sorted({**PREDICATE_ANSWERED_BY, **QUERY_ANSWERED_BY, **SELECTOR_CONTEXT}.items()),
)
def test_the_state_can_answer_what_a_card_asks(
    state: dict[str, Any], name: str, answer: str
) -> None:
    kind, _, where = answer.partition(":")
    if kind != "state":
        return
    assert exists(state, where), f"{name} is answered by {where}, which state.json does not have"


def test_every_predicate_and_query_is_accounted_for(registry: dict[str, Any]) -> None:
    """THE PHASE 2 EXIT CRITERION. Adding a predicate to the card grammar without saying what in
    a state answers it is how a schema ends up looking complete and being unimplementable. The
    mapping above is by hand on purpose: it is a claim somebody has checked, not one derived."""
    missing_predicates = set(registry["vocabularies"]["predicate"]) - set(PREDICATE_ANSWERED_BY)
    missing_queries = set(registry["vocabularies"]["query"]) - set(QUERY_ANSWERED_BY)
    assert not missing_predicates, (
        f"predicates with nothing in the state to answer them: {sorted(missing_predicates)}"
    )
    assert not missing_queries, (
        f"queries with nothing in the state to answer them: {sorted(missing_queries)}"
    )
