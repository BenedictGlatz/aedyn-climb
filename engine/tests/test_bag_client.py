"""The client's half of packing a bag: the message it builds, and the pool it offers.

The server side is `test_server_session.py` and the rule itself is `test_engine_setup.py`. What is
left is the join between them, and it is the join hard rule 1 is easiest to lose at: "the starter
cards of my faction" is `setup.starter_pool`, and a client that worked it out from `source` and
`faction` would have a second copy of that rule -- one that keeps answering the old way when Q27
widens the pool.

So the pool is **generated into the client's bundle by the engine**, and this runs the real client
to ask what it thinks. Two claims:

* the SET_LOADOUT frame the client builds validates against `message.json`, envelope and all;
* `Cards.starter_pool` and `Cards.bag_size()` are `setup.starter_pool` and `setup.BAG_SIZE`.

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
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIENT_DIR = REPO_ROOT / "client"
CHECK_SCRIPT = "res://tests/bag_check.gd"

sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import cards, setup  # noqa: E402

FACTIONS = ("forest", "mountain", "valley", "water")


@pytest.fixture(scope="module")
def answer() -> dict[str, Any]:
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        pytest.skip("godot not on PATH")

    result = subprocess.run(
        [godot, "--headless", "--path", str(CLIENT_DIR), "--script", CHECK_SCRIPT],
        capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    # Godot prints its banner first; the answer is the last line that parses as JSON.
    for line in reversed(result.stdout.splitlines()):
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            continue
    pytest.fail(f"no JSON answer from the client:\n{result.stdout}\n{result.stderr}")


def test_the_client_offers_the_engine_s_pool(answer) -> None:
    """Not "a pool that looks right" -- the same list, faction by faction."""
    for faction in FACTIONS:
        assert answer["pools"][faction] == setup.starter_pool(faction), faction


def test_the_client_shows_the_engine_s_default_bag(answer) -> None:
    """What a seat is dealt when it packs none. The bag screen opens on it and the Play screen
    prints it, so a copy of 7/3 in GDScript would be a second answer that keeps the old ratio the
    day Q26's is tuned -- the same trap the pool above is generated to avoid."""
    for faction in FACTIONS:
        assert answer["defaults"][faction] == setup.starter_bag(faction), faction


def test_the_default_bag_is_one_the_engine_accepts(answer) -> None:
    """It is what an unpacked seat is dealt, so a default the rules refuse would be a game that
    could not be started at all."""
    for faction in FACTIONS:
        assert setup.check_bag(faction, answer["defaults"][faction]) is None, faction


def test_the_client_knows_how_many_cards_a_bag_holds(answer) -> None:
    """Ten is a rule, not a preference: both bags shuffle off one generator, so a bag of another
    size would change the opponent's deal."""
    assert answer["bag_size"] == setup.BAG_SIZE


def test_the_frame_the_client_builds_is_a_valid_message(answer) -> None:
    schema = json.loads((REPO_ROOT / "shared" / "protocol" / "message.json").read_text(
        encoding="utf-8"))
    errors = [error.message
              for error in Draft202012Validator(schema).iter_errors(answer["frame"])]
    assert not errors, json.dumps(errors, indent=2)


def test_the_bag_the_client_builds_is_one_the_engine_accepts(answer) -> None:
    """The whole point of the screen. A client that built a bag the engine refuses would look
    broken to a player and correct to every other test here."""
    bag = answer["frame"]["message"]["bag"]
    assert setup.check_bag("valley", bag) is None, bag


def test_the_loadout_the_client_builds_pairs_the_bag_with_its_own_harvester(answer) -> None:
    """2.9's point: the bag is checked against the Harvester in the same message, so a frame whose
    two halves disagreed would be one the engine refuses however good the bag is on its own."""
    message = answer["frame"]["message"]
    harvester = message["harvester"]
    assert harvester in setup.playable_harvesters()
    assert setup.check_bag(cards.card(harvester)["faction"], message["bag"]) is None


def test_the_shelf_is_every_starter_card_the_engine_has(answer) -> None:
    """The bag screen draws the whole starter shelf rather than one landscape's corner of it.

    It has to be the union of the engine's own pools and nothing else: a shelf built by filtering
    on ``source == "starter"`` would be a second copy of the rule, and it would put a card the
    engine has stopped offering back on the screen."""
    union = sorted({card for faction in FACTIONS for card in setup.starter_pool(faction)})
    assert answer["shelf"] == union


def test_the_red_mark_is_exactly_the_biome_rule(answer) -> None:
    """**The claim the marking exists to make.** A starter card is drawn red when the chosen
    Harvester may not pack it, and "may not pack it" is membership of ``setup.starter_pool`` --
    not a comparison of the card's ``faction`` against the Harvester's.

    The two agree today, which is exactly why this is worth pinning: the day a pool holds a card
    of another landscape -- a neutral Provisions, a card Q27 shares between two biomes -- a client
    marking on ``faction`` would paint it red and refuse a bag the engine would have accepted."""
    for faction in FACTIONS:
        pool = setup.starter_pool(faction)
        assert answer["viable"][faction] == sorted(pool), faction
        assert answer["marked"][faction] == sorted(
            set(answer["shelf"]) - set(pool)), faction


def test_a_marked_bag_is_one_the_engine_refuses(answer) -> None:
    """The other half: the screen locks Deal on a bag holding a marked card, and it must be
    locking it on a bag the engine would really have refused. Ten copies of somebody else's
    starter card is the smallest bag that is the right SIZE and still illegal, which is the case
    the size counter alone cannot catch."""
    for faction in FACTIONS:
        stray = answer["marked"][faction][0]
        assert setup.check_bag(faction, [stray] * setup.BAG_SIZE) is not None, faction


def test_the_copy_ceiling_is_the_bag_size(answer) -> None:
    """The steppers clamp to it. No starter card has a tighter limit today -- a bag of ten
    Provisions is legal -- so the ceiling is the bag, and a smaller number in GDScript would be a
    limit the rules do not have."""
    assert answer["max_copies"] == setup.BAG_SIZE
