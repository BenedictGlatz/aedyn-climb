"""What an activation chip says, checked against the card it came off.

An ACTIVATE names no square (`action.json`), so it is the one action with no tile for the client to
light and none for a test to compare -- and step 11's chips are the only way a player can spend a
card for Root at all. What can go wrong is the label, silently: `effect_index` numbers the card's
effects, the client bundle's `rows` are written in that order, and a chip quoting the wrong row is
a player exhausting a creature for something it does not do.

So this reads the label out of the client and the expected text out of `shared/cards/` and
`shared/locales/`, which is the same second-opinion arrangement `test_targeting.py` uses: the
client's own bundle is not consulted, because a bundle that had the rows in the wrong order would
agree with itself.

Skipped where Godot is not on PATH, the same as the other GDScript-side checks.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIENT_DIR = REPO_ROOT / "client"
CHECK_SCRIPT = "res://tests/activate_check.gd"

sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))

import boards  # noqa: E402
from aedyn_climb import cards, legal_actions, locale, state as st  # noqa: E402
from make_fixture import fixture  # noqa: E402

#: The two cards the scenario puts on the field. A Harvester with an activated effect and a starter
#: creature with two rows, one of which is the exhaust-for-Root the whole economy runs on.
BEETLE = "supersonic_beetle"


@pytest.fixture(scope="module")
def case() -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """A contrived board rather than an opening: an opening has no creature on the field, and the
    row that matters is a creature's."""
    state = boards.scenario(p0=[(BEETLE, (2, 2))], p1=[("chomper", (2, 4))])
    built = fixture(state, 0)
    on_field = [iid for iid, inst in built["state"]["instances"].items()
                if inst["zone"] == "field"]
    return built["state"], built["legal"], on_field


def _run(tmp_path: Path, case: tuple[dict[str, Any], list[dict[str, Any]], list[str]]
         ) -> dict[str, Any]:
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        pytest.skip("godot not on PATH")

    state, legal, on_field = case
    written = tmp_path / "case.json"
    written.write_text(json.dumps({"state": state, "legal": legal, "cards": on_field}),
                       encoding="utf-8")
    result = subprocess.run(
        [godot, "--headless", "--path", str(CLIENT_DIR), "--script", CHECK_SCRIPT,
         "--", str(written)],
        capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    for line in reversed(result.stdout.splitlines()):
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            continue
    pytest.fail(f"no JSON answer from the client:\n{result.stdout}\n{result.stderr}")


def _printed(card_id: str, effect_index: int) -> str:
    """The row's own words, as the locale file has them and with the Root token spelled out --
    which is what a chip has to do, having nowhere to draw the green symbol."""
    effect = cards.card(card_id)["effects"][effect_index]
    text = locale.strings("en")[effect["text_key"]]
    return text.replace("[root]", "").replace("[/root]", " " + locale.strings("en")["ui.label.root"])


def test_a_chip_offers_exactly_the_activations_the_engine_did(
    tmp_path: Path, case: tuple[dict[str, Any], list[dict[str, Any]], list[str]]
) -> None:
    state, legal, _ = case
    answer = _run(tmp_path, case)

    expected: dict[str, list[int]] = {}
    for entry in legal:
        action = entry["action"]
        if action["type"] == "ACTIVATE":
            expected.setdefault(action["iid"], []).append(action["effect_index"])
    assert expected, "the fixture offers no activation at all -- it is not testing anything"

    for iid, chips in answer.items():
        assert [chip["effect_index"] for chip in chips] == expected.get(iid, []), iid


def test_a_chip_quotes_the_row_its_effect_index_names(
    tmp_path: Path, case: tuple[dict[str, Any], list[dict[str, Any]], list[str]]
) -> None:
    """The assumption the chips rest on: the bundle's rows are in the card's own effect order, so
    `effect_index` indexes both. Checked against the card JSON rather than against the bundle."""
    state, _, _ = case
    answer = _run(tmp_path, case)
    checked = 0
    for iid, chips in answer.items():
        card_id = st.card_id(state, iid)
        for chip in chips:
            printed = _printed(card_id, chip["effect_index"])
            assert printed in chip["label"], (
                f"{card_id} effect {chip['effect_index']} is printed as {printed!r} "
                f"and its chip says {chip['label']!r}")
            checked += 1
    assert checked, "no chip was checked"


def test_a_spending_row_says_what_it_spends(
    tmp_path: Path, case: tuple[dict[str, Any], list[dict[str, Any]], list[str]]
) -> None:
    """The frame prints the cost as a glyph and a chip has no room for one, so it is spelled out.
    Pressing a chip exhausts the card, and that has to be legible BEFORE the press."""
    state, _, _ = case
    answer = _run(tmp_path, case)
    exhaust = locale.strings("en")["keyword.exhaust.name"]
    found = False
    for iid, chips in answer.items():
        card_id = st.card_id(state, iid)
        for chip in chips:
            effect = cards.card(card_id)["effects"][chip["effect_index"]]
            if effect["trigger"] == "ON_EXHAUST":
                assert chip["label"].startswith(exhaust), chip["label"]
                found = True
    assert found, "the fixture has no exhaust effect on it -- it is not testing this"
