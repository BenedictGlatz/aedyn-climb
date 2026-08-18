"""Contract tests for the hand-written Phase 1b example cards.

These eight cards were chosen to break the schema, not to be representative. The tests below are
the other half of that: they assert the card data actually honours the keyword registry, so a
card cannot quietly invent a keyword, a trigger or an effect atom that the engine has no handler
for. Per CLAUDE.md hard rule 5, changing the contract must break a test in the same commit.

This file lands the card -> keyword FOREIGN KEY check that Phase 1a deferred to 1c. It was
deferred because no cards existed; they exist now, so it belongs here.

STILL NOT COVERED -- lands in 1c with card_schema.json:
  * params match the registry's declared arity and types (needs the target grammar settled)
  * every `status: "v1"` keyword has a registered engine effect handler (needs an engine)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CARDS_DIR = REPO_ROOT / "shared" / "cards"
REGISTRY_PATH = REPO_ROOT / "shared" / "protocol" / "keywords.json"
LOCALE_PATH = REPO_ROOT / "shared" / "locales" / "en.json"

EXPECTED_IDS = {
    "provisions", "chomper", "nobb_apprentice", "nobb_root_induced",
    "adamant_pear", "inferno_phoenix", "thunderstorm_behemoth", "coral_koi_dragon",
}


@pytest.fixture(scope="module")
def registry() -> dict[str, Any]:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def locale() -> dict[str, str]:
    return json.loads(LOCALE_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cards() -> list[dict[str, Any]]:
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(CARDS_DIR.glob("*.json"))
    ]


def iter_atoms(card: dict[str, Any]):
    for effect in card["effects"]:
        for atom in effect["atoms"]:
            yield atom


def test_all_eight_example_cards_are_present(cards: list[dict[str, Any]]) -> None:
    assert {card["id"] for card in cards} == EXPECTED_IDS


def test_id_matches_filename(cards: list[dict[str, Any]]) -> None:
    on_disk = {path.stem for path in CARDS_DIR.glob("*.json")}
    assert {card["id"] for card in cards} == on_disk


def test_ids_are_unique(cards: list[dict[str, Any]]) -> None:
    ids = [card["id"] for card in cards]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("field,vocab", [
    ("source", "card_source"),
    ("type", "card_type"),
    ("faction", "faction"),
])
def test_enum_fields_use_declared_vocabulary(
    cards: list[dict[str, Any]], registry: dict[str, Any], field: str, vocab: str
) -> None:
    allowed = set(registry["vocabularies"][vocab])
    bad = {c["id"]: c[field] for c in cards if c[field] not in allowed}
    assert not bad, f"{field} outside the declared vocabulary: {bad}"


def test_every_keyword_exists_in_the_registry(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    """The foreign key. A card naming a keyword the registry does not carry is the exact drift
    the registry exists to prevent."""
    known = {entry["id"] for entry in registry["keywords"]}
    bad = {c["id"]: sorted(set(c["keywords"]) - known) for c in cards if set(c["keywords"]) - known}
    assert not bad, f"cards referencing unknown keywords: {bad}"


def test_every_effect_atom_names_a_registry_keyword(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    known = {entry["id"] for entry in registry["keywords"]}
    bad = {
        card["id"]: atom["effect"]
        for card in cards
        for atom in iter_atoms(card)
        if atom["effect"] not in known
    }
    assert not bad, f"effect atoms with no registry entry: {bad}"


def test_keyword_id_params_reference_real_keywords(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    """TRIGGER_EFFECT and MODIFY_EFFECT take a keyword id as a parameter -- a second foreign key,
    and the one most likely to rot, since it is buried inside params."""
    known = {entry["id"] for entry in registry["keywords"]}
    bad = []
    for card in cards:
        for atom in iter_atoms(card):
            named = atom.get("params", {}).get("keyword")
            if named is not None and named not in known:
                bad.append((card["id"], named))
            where = atom.get("target", {}).get("where", {})
            has = where.get("has_keyword")
            if has is not None and has not in known:
                bad.append((card["id"], has))
    assert not bad, f"params naming unknown keywords: {bad}"


def test_every_trigger_uses_the_declared_vocabulary(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    allowed = set(registry["vocabularies"]["trigger"])
    bad = {
        card["id"]: effect["trigger"]
        for card in cards
        for effect in card["effects"]
        if effect["trigger"] not in allowed
    }
    assert not bad, f"triggers outside the declared vocabulary: {bad}"


def test_every_key_resolves_in_the_locale(
    cards: list[dict[str, Any]], locale: dict[str, str]
) -> None:
    missing = [
        key
        for card in cards
        for key in (card["name_key"], card["text_key"])
        if key not in locale
    ]
    assert not missing, f"card keys absent from en.json: {missing}"


def test_no_card_hardcodes_a_display_name(cards: list[dict[str, Any]]) -> None:
    """The i18n constraint, enforced rather than trusted."""
    bad = [card["id"] for card in cards if "name" in card or "text" in card]
    assert not bad, f"cards carrying a literal name/text instead of a key: {bad}"


def test_attack_patterns_are_complete_and_non_negative(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    dirs = set(registry["vocabularies"]["direction"])
    for card in cards:
        for field in ("attack_pattern", "summon_pattern"):
            pattern = card[field]
            if pattern is None:
                continue
            assert set(pattern) == dirs, f"{card['id']}.{field}: keys {sorted(pattern)}"
            for key, value in pattern.items():
                assert isinstance(value, int) and value >= 0, f"{card['id']}.{field}.{key}"


def test_only_fruits_lack_combat_stats(cards: list[dict[str, Any]]) -> None:
    """Falls straight out of the source x type split: `type` decides whether stats exist,
    `source` decides whether a cost does. Conflating them would make this untestable."""
    for card in cards:
        if card["type"] == "fruit":
            assert card["stats"] is None, f"{card['id']}: a Fruit should have no stats"
            assert card["attack_pattern"] is None, f"{card['id']}: a Fruit should have no pattern"
        else:
            assert card["stats"] is not None, f"{card['id']}: non-Fruit needs stats"
            assert set(card["stats"]) == {"attack", "hp", "movement"}, card["id"]


def test_only_starters_have_a_null_cost(cards: list[dict[str, Any]]) -> None:
    """Decided in 1b: a starter's cost is null, not 0. The sheet writes 0, but it writes 0 for
    Harvesters too, which are certainly not purchasable -- so the 0 is filler for 'not
    applicable'. null keeps starters out of any effect reading 'cards costing 2 or less'."""
    for card in cards:
        if card["source"] == "starter":
            assert card["cost"] is None, f"{card['id']}: starter cost should be null"
        else:
            assert isinstance(card["cost"], int), f"{card['id']}: aedyn card needs an int cost"


def test_transformation_targets_an_existing_card(cards: list[dict[str, Any]]) -> None:
    ids = {card["id"] for card in cards}
    for card in cards:
        transformation = card.get("transformation")
        if transformation is None:
            continue
        assert transformation["into"] in ids, f"{card['id']} transforms into an unknown card"


def test_transformed_cards_do_not_transform_again(cards: list[dict[str, Any]]) -> None:
    """Transformation is one-way per CLAUDE.md. A cycle would loop the state-based check."""
    by_id = {card["id"]: card for card in cards}
    for card in cards:
        transformation = card.get("transformation")
        if transformation is None:
            continue
        assert by_id[transformation["into"]].get("transformation") is None, (
            f"{card['id']} transforms into a card that transforms again"
        )


def test_every_effect_declares_a_cost(cards: list[dict[str, Any]]) -> None:
    """`cost` is explicit even when free. An optional field that means something by its absence
    is how a schema rots -- and activation costs are real: Nobb's Teleport costs 1 Root, which is
    a different number from the buy cost in the card's top-right corner."""
    for card in cards:
        for effect in card["effects"]:
            assert "cost" in effect, f"{card['id']}: effect without an explicit cost"
            cost = effect["cost"]
            if cost is None:
                continue
            assert set(cost) <= {"root"}, f"{card['id']}: unknown cost kind {sorted(cost)}"
            assert isinstance(cost["root"], int) and cost["root"] > 0, card["id"]


def test_only_activated_effects_cost_anything(cards: list[dict[str, Any]]) -> None:
    """A permanent or triggered effect with a price has no window in which to pay it."""
    bad = [
        card["id"]
        for card in cards
        for effect in card["effects"]
        if effect["cost"] is not None and effect["trigger"] != "ACTIVATED"
    ]
    assert not bad, f"non-activated effects carrying a cost: {bad}"
