"""Contract tests for the keyword registry.

Per CLAUDE.md hard rule 5, the protocol schema is the contract: a change to it should break a
Python test in the same commit. These tests are that break for the keyword registry.

Two of the three gaps this file listed are now closed elsewhere: the card -> keyword foreign key
in test_cards.py (1b), and the param arity/type check in test_card_schema.py (1c). The third --
every `status: "v1"` keyword has a registered engine effect handler -- needs an engine and lands
in Phase 3. Without it the registry can still drift from the engine. Do not skip it.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO_ROOT / "shared" / "protocol" / "keywords.json"
LOCALE_PATH = REPO_ROOT / "shared" / "locales" / "en.json"
GENERATOR_PATH = REPO_ROOT / "engine" / "tools" / "gen_keyword_doc.py"
DOC_PATH = REPO_ROOT / "shared" / "docs" / "keywords.md"

ID_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")


@pytest.fixture(scope="module")
def registry() -> dict[str, Any]:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def keywords(registry: dict[str, Any]) -> list[dict[str, Any]]:
    return registry["keywords"]


@pytest.fixture(scope="module")
def locale() -> dict[str, str]:
    return json.loads(LOCALE_PATH.read_text(encoding="utf-8"))


def test_ids_are_unique(keywords: list[dict[str, Any]]) -> None:
    ids = [entry["id"] for entry in keywords]
    duplicates = {kid for kid in ids if ids.count(kid) > 1}
    assert not duplicates, f"duplicate keyword ids: {sorted(duplicates)}"


def test_ids_are_screaming_snake_case(keywords: list[dict[str, Any]]) -> None:
    bad = [entry["id"] for entry in keywords if not ID_PATTERN.match(entry["id"])]
    assert not bad, f"ids must be SCREAMING_SNAKE_CASE: {bad}"


@pytest.mark.parametrize("field", ["kind", "status", "defined_in"])
def test_enum_fields_use_declared_vocabulary(
    registry: dict[str, Any], keywords: list[dict[str, Any]], field: str
) -> None:
    allowed = set(registry["vocabularies"][field])
    bad = {entry["id"]: entry[field] for entry in keywords if entry[field] not in allowed}
    assert not bad, f"{field} values outside the declared vocabulary: {bad}"


def test_trigger_uses_declared_vocabulary_or_null(
    registry: dict[str, Any], keywords: list[dict[str, Any]]
) -> None:
    allowed = set(registry["vocabularies"]["trigger"]) | {None}
    bad = {entry["id"]: entry["trigger"] for entry in keywords if entry["trigger"] not in allowed}
    assert not bad, f"trigger values outside the declared vocabulary: {bad}"


def test_trigger_kind_keywords_are_the_only_ones_with_a_trigger(
    keywords: list[dict[str, Any]],
) -> None:
    """A trigger on a non-trigger kind would mean the effect model has two ways to say the
    same thing, which is exactly the special-casing CLAUDE.md hard rule 2 forbids."""
    bad = [
        entry["id"]
        for entry in keywords
        if entry["trigger"] is not None and entry["kind"] != "trigger"
    ]
    assert not bad, f"non-trigger keywords carrying a trigger: {bad}"


def test_entries_all_carry_the_same_fields(keywords: list[dict[str, Any]]) -> None:
    """51 entries with one shape. A field added to some and not others is how a registry starts
    meaning different things in different rows."""
    shapes = {frozenset(entry) for entry in keywords}
    assert len(shapes) == 1, f"registry entries have {len(shapes)} different field sets"


def test_printed_is_a_bool(keywords: list[dict[str, Any]]) -> None:
    """`printed` decides whether Q7's text-vs-data drift test applies to a keyword, so a missing
    or stringly-typed value would silently exempt it from checking."""
    bad = [entry["id"] for entry in keywords if not isinstance(entry.get("printed"), bool)]
    assert not bad, f"entries without a boolean `printed`: {bad}"


def test_params_are_well_formed(keywords: list[dict[str, Any]]) -> None:
    for entry in keywords:
        for param in entry["params"]:
            assert "name" in param, f"{entry['id']}: param without a name"
            assert "type" in param, f"{entry['id']}: param {param['name']} without a type"
            unknown = set(param) - {"name", "type", "optional"}
            assert not unknown, f"{entry['id']}: param {param['name']} has unknown keys {unknown}"


def test_param_types_use_the_declared_vocabulary(
    keywords: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    """A param type invented in one entry is a handler the engine will never write. Note there is
    deliberately no `int_or_dynamic`: Q4 made dynamic values general, so a plain `int` param
    accepts either a literal or one query object from the `query` vocabulary."""
    allowed = set(registry["vocabularies"]["param_type"])
    bad = {
        f"{entry['id']}.{param['name']}": param["type"]
        for entry in keywords
        for param in entry["params"]
        if param["type"] not in allowed
    }
    assert not bad, f"params with an undeclared type: {bad}"


def test_optional_params_come_last(keywords: list[dict[str, Any]]) -> None:
    """Keeps the params list usable positionally, which the RL feature encoding will want."""
    for entry in keywords:
        seen_optional = False
        for param in entry["params"]:
            if param.get("optional"):
                seen_optional = True
            else:
                assert not seen_optional, (
                    f"{entry['id']}: required param {param['name']} follows an optional one"
                )


def test_every_key_resolves_in_the_locale(
    keywords: list[dict[str, Any]], locale: dict[str, str]
) -> None:
    missing = [
        key
        for entry in keywords
        for key in (entry["name_key"], entry["text_key"])
        if key not in locale
    ]
    assert not missing, f"keys referenced by the registry but absent from en.json: {missing}"


def test_locale_has_no_orphan_keyword_keys(
    keywords: list[dict[str, Any]], locale: dict[str, str]
) -> None:
    referenced = {key for entry in keywords for key in (entry["name_key"], entry["text_key"])}
    orphans = [
        key for key in locale if key.startswith("keyword.") and key not in referenced
    ]
    assert not orphans, f"en.json keyword keys no registry entry references: {orphans}"


def test_no_locale_string_is_empty(locale: dict[str, str]) -> None:
    empty = [key for key, value in locale.items() if not value.strip()]
    assert not empty, f"empty locale strings: {empty}"


def test_used_by_entries_are_deduplicated(keywords: list[dict[str, Any]]) -> None:
    for entry in keywords:
        used_by = entry.get("used_by", [])
        assert len(used_by) == len(set(used_by)), f"{entry['id']}: duplicate names in used_by"


def test_proposed_keywords_come_from_cards(keywords: list[dict[str, Any]]) -> None:
    """One direction only. A `proposed` keyword must be `cards-only` -- unratified wording can
    only arise where the rules never said anything. The converse does not hold: `defined_in` is
    permanent provenance, so a cards-only keyword stays cards-only after being ratified to v1."""
    bad = [
        entry["id"]
        for entry in keywords
        if entry["status"] == "proposed" and entry["defined_in"] != "cards-only"
    ]
    assert not bad, f"proposed keywords must be cards-only: {bad}"


def test_generated_doc_is_up_to_date() -> None:
    """The committed keywords.md must match what the generator produces. Guards the rule that
    the markdown is a build product and never hand-edited."""
    before = DOC_PATH.read_text(encoding="utf-8")
    subprocess.run([sys.executable, str(GENERATOR_PATH)], check=True, capture_output=True)
    after = DOC_PATH.read_text(encoding="utf-8")
    assert before == after, "shared/docs/keywords.md is stale — run engine/tools/gen_keyword_doc.py"


# --- question tracker ---------------------------------------------------------------------
# open-questions.md is a working document, not generated, so these guard the two mistakes that
# actually cost something: a duplicate number (two people answer different questions with the
# same reference) and a question that is open and closed at the same time.

# Project management lives outside shared/, which holds only what the code consumes.
OPEN_QUESTIONS_PATH = REPO_ROOT / "project_management" / "open-questions.md"
CLOSED_QUESTIONS_PATH = REPO_ROOT / "project_management" / "closed-questions.md"
QUESTION_PATTERN = re.compile(r"^- \[( |x)\] \*\*(Q\d+) — ", re.MULTILINE)


def test_open_question_numbers_are_unique_and_contiguous() -> None:
    """A question number is a permanent identifier, so closing one leaves a hole in the open list
    rather than renumbering the rest -- renumbering would silently repoint every reference written
    down elsewhere. Two consequences for what can be checked: contiguity holds across open AND
    closed together, and ordering holds only WITHIN a group, since a question raised later takes
    the next free number but belongs to whichever group it is about."""
    text = OPEN_QUESTIONS_PATH.read_text(encoding="utf-8")
    numbers = [int(qid[1:]) for _, qid in QUESTION_PATTERN.findall(text)]
    assert numbers, "no questions found -- has the heading format changed?"
    assert len(numbers) == len(set(numbers)), "duplicate question numbers"

    for section in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        in_section = [int(qid[1:]) for _, qid in QUESTION_PATTERN.findall(section)]
        assert in_section == sorted(in_section), (
            f"question numbers out of order in section {section.splitlines()[0]!r}"
        )

    closed = [
        int(qid[1:])
        for _, qid in QUESTION_PATTERN.findall(
            CLOSED_QUESTIONS_PATH.read_text(encoding="utf-8")
        )
    ]
    assert len(closed) == len(set(closed)), "duplicate question numbers in closed-questions.md"
    everything = sorted(numbers + closed)
    assert everything == list(range(1, len(everything) + 1)), f"gap in numbering: {everything}"


def test_open_questions_are_unticked_and_closed_ones_are_ticked() -> None:
    """The checkbox is the signal. An open question with a tick reads as done at a glance."""
    for path, expected in ((OPEN_QUESTIONS_PATH, " "), (CLOSED_QUESTIONS_PATH, "x")):
        marks = {mark for mark, _ in QUESTION_PATTERN.findall(path.read_text(encoding="utf-8"))}
        assert marks <= {expected}, f"{path.name}: unexpected checkbox states {marks}"


def test_no_question_is_both_open_and_closed() -> None:
    open_text = OPEN_QUESTIONS_PATH.read_text(encoding="utf-8")
    open_ids = {qid for _, qid in QUESTION_PATTERN.findall(open_text)}
    closed_headings = re.findall(r"^- \[x\] \*\*(.+?)\*\*", CLOSED_QUESTIONS_PATH.read_text(
        encoding="utf-8"), re.MULTILINE)
    clashes = [h for h in closed_headings if h.split(" — ")[0] in open_ids]
    assert not clashes, f"questions listed as both open and closed: {clashes}"
