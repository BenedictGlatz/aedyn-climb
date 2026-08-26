"""The two build products the Godot client reads: `card_data.json` and `strings.csv`.

Godot cannot import a file outside its own project folder, so the card set and the locale are
generated into `client/`. Both are TRACKED rather than gitignored, and both are pinned here the
way `protocol.gd` is pinned in `test_protocol_action.py`: regenerate, diff, restore. A card or a
string edited without regenerating fails a Python test instead of showing a stale face in a scene.

The content tests below are the ones worth having. The bundle is what Q54 called the generated
half of the frame -- the client is handed the row an effect prints in rather than deriving it a
second time -- so what is checked is that the row really did come from `frame_row`, that every key
in the bundle resolves in the CSV, and that nothing about live game state leaked into a file
describing a printed card.
"""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CARDS_DIR = REPO_ROOT / "shared" / "cards"
BUNDLE_PATH = REPO_ROOT / "client" / "cards" / "card_data.json"
CSV_PATH = REPO_ROOT / "client" / "locale" / "strings.csv"
CARD_GENERATOR = REPO_ROOT / "engine" / "tools" / "gen_card_data.py"
CSV_GENERATOR = REPO_ROOT / "engine" / "tools" / "gen_translations.py"


@pytest.fixture(scope="module")
def bundle() -> dict[str, Any]:
    return json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cards() -> list[dict[str, Any]]:
    return [json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(CARDS_DIR.rglob("*.json"))]


@pytest.fixture(scope="module")
def csv_keys() -> dict[str, str]:
    with CSV_PATH.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    assert header[0] == "keys" and header[1] == "en"
    return {row[0]: row[1] for row in rows[1:]}


# --- staleness ---------------------------------------------------------------------------------

def regenerates_unchanged(generator: Path, output: Path, tmp_path: Path) -> None:
    """Run a generator over the live sources and assert it produced what is already checked in.

    Restores the file before asserting, so a failing run leaves the tree exactly as it found it --
    a test that half-regenerates a build product on its way to failing is worse than no test.
    """
    before = output.read_text(encoding="utf-8")
    (tmp_path / output.name).write_text(before, encoding="utf-8", newline="\n")

    result = subprocess.run([sys.executable, str(generator)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr

    after = output.read_text(encoding="utf-8")
    if after != before:
        output.write_text(before, encoding="utf-8", newline="\n")
    assert after == before, (
        f"{output.relative_to(REPO_ROOT)} is out of date -- run python "
        f"{generator.relative_to(REPO_ROOT)}"
    )


def test_the_card_bundle_is_up_to_date(tmp_path: Path) -> None:
    regenerates_unchanged(CARD_GENERATOR, BUNDLE_PATH, tmp_path)


def test_the_translation_csv_is_up_to_date(tmp_path: Path) -> None:
    regenerates_unchanged(CSV_GENERATOR, CSV_PATH, tmp_path)


# --- the bundle describes the card set ----------------------------------------------------------

def test_every_card_is_in_the_bundle(bundle: dict[str, Any],
                                     cards: list[dict[str, Any]]) -> None:
    assert set(bundle["cards"]) == {card["id"] for card in cards}


def test_the_row_comes_from_the_one_derivation(bundle: dict[str, Any],
                                               cards: list[dict[str, Any]]) -> None:
    """Q54, mechanised. The client is handed a row rather than deriving one, so what must hold is
    that the row it is handed is the row `frame_row` produces -- and that the glyph travels as a
    NAME, because the scene draws the symbol rather than typing a character no font has."""
    from aedyn_climb.frame import frame_glyph

    for card in cards:
        printed = bundle["cards"][card["id"]]["rows"]
        assert len(printed) == len(card["effects"]), card["id"]
        for record, effect in zip(printed, card["effects"]):
            assert (record["row"], record["glyph"]) == frame_glyph(card, effect), card["id"]


def test_only_a_transforming_harvester_carries_a_dna_row(bundle: dict[str, Any],
                                                         cards: list[dict[str, Any]]) -> None:
    with_row = {card_id for card_id, entry in bundle["cards"].items()
                if "transformation_row" in entry}
    assert with_row == {card["id"] for card in cards if card.get("transformation")}
    for card_id in with_row:
        row = bundle["cards"][card_id]["transformation_row"]
        assert row["glyph"] == "transformation"
        assert row["into"] in bundle["cards"]


def test_the_bundle_carries_no_game_state(bundle: dict[str, Any]) -> None:
    """A printed card and a card in play are different things (hard rule 1).

    Damage, exhaustion and modifiers arrive on the wire and are drawn over the top of this. If one
    of those words ever appears in the bundle, the client has been handed something it would have
    to reason about, and reasoning is the engine's job.
    """
    forbidden = {"damage", "exhausted", "modifiers", "controller", "owner", "zone", "tile"}
    for card_id, entry in bundle["cards"].items():
        assert not forbidden & set(entry), card_id


def test_every_key_in_the_bundle_resolves(bundle: dict[str, Any],
                                          csv_keys: dict[str, str]) -> None:
    """The two generators are separate but the client reads them together: a key in the bundle
    with no row in the CSV prints as the key itself, which is the failure the i18n rule exists to
    prevent. Cheap to check, and it covers the keyword names too."""
    missing = []
    for card_id, entry in bundle["cards"].items():
        keys = [entry["name_key"]] + [row["text_key"] for row in entry["rows"]]
        if "subtitle_key" in entry:
            keys.append(entry["subtitle_key"])
        if "transformation_row" in entry:
            keys.append(entry["transformation_row"]["text_key"])
        missing += [(card_id, key) for key in keys if key not in csv_keys]
    missing += [("keywords", record["name_key"]) for record in bundle["keywords"].values()
                if record["name_key"] not in csv_keys]
    assert not missing, f"keys the client cannot resolve: {missing}"


def test_every_declared_keyword_has_a_name_to_print(bundle: dict[str, Any]) -> None:
    """The frame prints declared keywords in the permanent row, resolved through the registry so
    the glossary and the card cannot drift. A card naming a keyword the bundle cannot name would
    print a gap."""
    unnamed = {keyword for entry in bundle["cards"].values() for keyword in entry["keywords"]
               if keyword not in bundle["keywords"]}
    assert not unnamed, f"declared keywords with no display name: {sorted(unnamed)}"


def test_every_keyword_carries_its_kind(bundle: dict[str, Any]) -> None:
    """`kind` is in the bundle for one reason: the frame sets a NAMED ABILITY in caps and leaves a
    plain action verb as authored, and that split is exactly this field.

    Checked against the registry's own vocabulary rather than a list written here, so a new kind
    cannot arrive without the client being told about it -- the same arrangement `protocol.gd` has
    for every other word the client reads.
    """
    registry = json.loads(
        (REPO_ROOT / "shared" / "protocol" / "keywords.json").read_text(encoding="utf-8"))
    allowed = set(registry["vocabularies"]["kind"])
    expected = {e["id"]: e["kind"] for e in registry["keywords"]}

    assert set(bundle["keywords"]) == set(expected)
    bad = {keyword: record.get("kind") for keyword, record in bundle["keywords"].items()
           if record.get("kind") != expected[keyword] or record.get("kind") not in allowed}
    assert not bad, f"keyword kinds that disagree with the registry: {bad}"


# --- the CSV is a locale ------------------------------------------------------------------------

def test_the_csv_holds_every_string_and_no_metadata(csv_keys: dict[str, str]) -> None:
    source = json.loads(
        (REPO_ROOT / "shared" / "locales" / "en.json").read_text(encoding="utf-8"))
    expected = {key for key in source if not key.startswith("$")}
    assert set(csv_keys) == expected
    assert not [key for key in csv_keys if key.startswith("$")]


def test_placeholders_survive_the_conversion(csv_keys: dict[str, str]) -> None:
    """`{named}` is what Godot's `String.format` takes, so the strings cross unchanged. Word order
    is exactly what differs between English and German, which is why the placeholders exist at all
    rather than the renderer concatenating."""
    source = json.loads(
        (REPO_ROOT / "shared" / "locales" / "en.json").read_text(encoding="utf-8"))
    assert csv_keys["ui.label.hits"] == source["ui.label.hits"]
    assert "{directions}" in csv_keys["ui.label.hits"]


# --- the client actually compiles against them --------------------------------------------------

def test_godot_compiles_the_card_scene() -> None:
    """The GDScript half of the same contract, for the scene that reads these two files.

    An import pass rather than `--check-only --script`: the card scene reads the `Cards` autoload,
    and `--check-only` loads one script without the project's autoloads, so it would fail on every
    file that touches one. Importing compiles the whole project with the autoloads registered,
    which is the state the game actually runs in.

    Godot reports a bad script by PRINTING, not by exiting non-zero, so the output is what is
    asserted on. Skipped where Godot is not installed, which is most CI -- the Python tests above
    are what enforce the contract there.
    """
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        pytest.skip("godot not on PATH")

    result = subprocess.run(
        [godot, "--headless", "--path", str(REPO_ROOT / "client"), "--import"],
        capture_output=True, text=True, timeout=300,
    )
    output = result.stdout + result.stderr
    complaints = [line for line in output.splitlines()
                  if "SCRIPT ERROR" in line or "Parse Error" in line or "Compile Error" in line]
    assert not complaints, "godot could not compile the client:\n" + "\n".join(complaints)
