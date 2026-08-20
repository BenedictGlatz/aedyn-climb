"""Nothing in the card set is silently ignored.

The failure this file exists to prevent is the quiet one: a card whose atom has no handler, or a
keyword the registry calls `v1` that no line of the engine has ever heard of. Both look exactly
like a working game until the one card that needed them is drawn, which in a 145-card set can be
a very long time.

So the checks are mechanical and read the data rather than a list somebody maintains:

* every atom any card prints has a handler;
* every `v1` keyword is *reached* somehow -- as an atom, as a canonical shape, or by name in the
  engine's own source, which is where the flags live;
* every `reserved` keyword is reached by nothing, which is what `reserved` means.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aedyn_climb import cards, effects, registry, shapes

REPO_ROOT = Path(__file__).resolve().parents[2]
ENGINE_SRC = REPO_ROOT / "engine" / "src" / "aedyn_climb"


def _engine_source() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(ENGINE_SRC.rglob("*.py")))


def _printed_atoms() -> set[str]:
    return {
        atom["effect"]
        for card in cards.card_index()
        for effect in card["effects"]
        for atom in effect["atoms"]
    }


def _shape_atoms() -> set[str]:
    return {
        atom["effect"]
        for keyword in shapes.keywords_with_shapes()
        for atom in shapes.shape_of(keyword)["atoms"]
    }


def test_every_atom_a_card_prints_has_a_handler() -> None:
    """Including the ones only reachable through a bare keyword's canonical shape -- Conqueror's
    `MOVE` is printed on no card's `effects` and is exactly the atom that has to run when Chomper
    kills something."""
    missing = sorted((_printed_atoms() | _shape_atoms()) - set(effects.HANDLERS))
    assert not missing, f"atoms the engine would silently skip: {missing}"


def test_no_handler_exists_for_an_atom_nothing_uses() -> None:
    """The other direction, and it is about honesty rather than dead code: a handler for an atom
    no card prints is a rule nobody asked for, and it will be written against a guess."""
    unused = sorted(set(effects.HANDLERS) - _printed_atoms() - _shape_atoms())
    assert not unused, f"handlers for atoms no card uses: {unused}"


def test_every_v1_keyword_is_reached_by_something() -> None:
    """A keyword the registry calls `v1` and the engine has never heard of is the quiet failure
    this file exists for. Three ways of being reached, and a keyword needs any one of them:

    * it is an **atom** with a handler;
    * it has a **canonical shape**, so a card printing the bare word gains an effect;
    * it is named in the engine's own source, which is where the **flags** are read -- Taunt
      removes attack targets, Swift changes how a creature arrives, Fly changes what a move may
      cross. Forcing those into a trigger would be a lie about when they happen.

    `kind: term` is excluded, and that is not a loophole. `IN_RANGE` and `NEARBY` are the words
    for the two geometric predicates, which the card grammar spells `in_range_of` and `nearby`;
    `MOVED_BY_EFFECT` is a rules term that appears on no card and is the instance field Lie in
    Wait reads. All three are implemented under the name the *data* uses, so looking for the
    registry's spelling would only ever find a coincidence.
    """
    source = _engine_source()
    unreached = []
    for entry in registry.registry()["keywords"]:
        if entry["status"] != "v1" or entry["kind"] == "term":
            continue
        keyword = entry["id"]
        if keyword in effects.HANDLERS or shapes.shape_of(keyword) is not None:
            continue
        if f'"{keyword}"' in source:
            continue
        unreached.append(keyword)
    assert not unreached, f"v1 keywords the engine never mentions: {unreached}"


@pytest.mark.parametrize("status", ["reserved", "deferred"])
def test_a_reserved_keyword_has_no_handler(status: str) -> None:
    """`reserved` means a slot in the vocabulary and **no engine handler until a card needs one**
    (Phase 1a). A handler appearing before a card does is a rule invented against a guess."""
    for entry in registry.registry()["keywords"]:
        if entry["status"] != status:
            continue
        assert entry["id"] not in effects.HANDLERS, f"{entry['id']} is {status}"


def test_every_card_in_the_set_can_be_read_by_the_engine() -> None:
    """Every card resolves to a real effect list with real triggers. Cheap, and it catches a card
    edited into a shape the engine cannot number."""
    triggers = set(registry.vocabulary("trigger"))
    for card in cards.card_index():
        for effect in card["effects"]:
            assert effect["trigger"] in triggers, card["id"]
            assert effect["atoms"], f"{card['id']} has an effect that does nothing"


def test_the_engine_and_the_protocol_agree_on_the_version() -> None:
    """Hard rule 5, from the engine's side: the version the engine stamps on a state has to be
    the one the schema demands."""
    from aedyn_climb import legal, setup

    schema = json.loads(
        (REPO_ROOT / "shared" / "protocol" / "state.json").read_text(encoding="utf-8")
    )
    expected = schema["properties"]["protocol_version"]["const"]
    assert setup.PROTOCOL_VERSION == expected
    assert legal.PROTOCOL_VERSION == expected
