"""The lobby, and the address it hands somebody.

Protocol 2.9 gave a host a screen that waits. Two things can go wrong with it and neither is
visible from the engine side: it can offer an address nobody could ever have reached, and it can
fail to stop waiting when somebody arrives. Both are checked by running the real client, the same
shape of check as `test_menu_client.py` and `test_bag_client.py`.

The addresses are FED to `LanAddress.shareable` rather than read off the machine, so this answers
the same on a build box with no network as on a laptop on a LAN.

Skipped where Godot is not on PATH, the same as the other GDScript-side checks.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIENT_DIR = REPO_ROOT / "client"
CHECK_SCRIPT = "res://tests/lobby_check.gd"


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
    for line in reversed(result.stdout.splitlines()):
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            continue
    pytest.fail(f"no JSON answer from the client:\n{result.stdout}\n{result.stderr}")


def test_the_addresses_offered_are_ones_somebody_could_reach(answer) -> None:
    """Loopback is the one address guaranteed NOT to reach this machine from anywhere else, and
    link-local is what a machine gives itself when DHCP failed -- routable nowhere, and impossible
    to tell from a working address by reading it off a screen."""
    assert answer["shareable"] == ["192.168.1.20", "2001:db8::42"]


def test_ipv4_is_offered_before_ipv6(answer) -> None:
    """A bracketed IPv6 URL is a paper cut nobody needs on a LAN, so it comes second -- but it is
    still offered, because an address somebody can try beats an empty screen."""
    assert answer["shareable"][0] == "192.168.1.20"


def test_a_machine_with_only_loopback_offers_nothing_rather_than_something_useless(answer) -> None:
    """The lobby says so out loud. Handing over 127.0.0.1 is the exact failure the screen exists
    to prevent."""
    assert answer["nothing_but_loopback"] == []


def test_the_lobby_stops_waiting_when_the_other_seat_fills(answer) -> None:
    """Driven through the handler `Net.seats_changed` calls, so this is the real path rather than
    a second wiring no player uses."""
    assert answer["resolves_on"] is True


def test_the_lobby_keeps_waiting_while_the_other_seat_is_empty(answer) -> None:
    assert answer["waits_on"] is False


def test_a_seat_the_server_took_over_also_ends_the_wait(answer) -> None:
    """"Nobody is there yet" and "the server is playing that seat" are different sentences, and
    only the first is worth waiting through."""
    assert answer["resolves_on_bot"] is True


def test_a_short_occupancy_is_not_read_past_its_end(answer) -> None:
    """A malformed SEATS must leave the lobby waiting rather than crash the screen a host is
    sitting on."""
    assert answer["waits_on_short"] is False
