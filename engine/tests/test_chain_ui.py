"""Step 10's transcription, checked against the engine that produced it.

`client/ui/chain.gd` is the chain UI's version of `targets.gd`: the one part of step 10 that is
data rather than a picture. Everything it can get wrong is either a link drawn that is not on the
chain, or an answer offered that the engine did not enumerate -- and the second is the one that
matters, because an answer the client invents is a rule the client is holding (hard rule 1).

Two kinds of position are used, deliberately:

* **the two Phase 2 fixtures**, because the roadmap's done-condition for this step is that both
  windows in them are reachable by hand. They are hand-built god states, so `make_fixture` is what
  turns each into the `{state, legal}` a client is actually handed;
* **real positions out of a greedy self-play game**, because the other decision kinds have no
  fixture and a question nobody has ever played into is a question nobody has tested.

Skipped where Godot is not on PATH, the same as the other GDScript-side checks.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from itertools import permutations
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIENT_DIR = REPO_ROOT / "client"
EXAMPLES = REPO_ROOT / "shared" / "protocol" / "examples"
CHECK_SCRIPT = "res://tests/chain_check.gd"

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "engine" / "tools"))

from aedyn_climb import apply, legal_actions, new_game, view  # noqa: E402
from aedyn_climb.bots.greedy_bot import GreedyBot  # noqa: E402
from make_fixture import fixture  # noqa: E402

State = dict[str, Any]
Case = tuple[State, list[dict[str, Any]]]

#: How far to look for a live position of each decision kind. Twelve greedy games reach RESPOND,
#: CHOOSE_TILE and CHOOSE_TARGETS; the rest of the kinds belong to cards a one-ply bot never
#: reaches, and the two fixtures cover the one that matters.
SEEDS = range(12)


def _read(path: Path) -> Case:
    built = fixture(json.loads(path.read_text(encoding="utf-8")))
    return built["state"], built["legal"]


@pytest.fixture(scope="module")
def strike_response() -> Case:
    return _read(EXAMPLES / "state_strike_response.json")


@pytest.fixture(scope="module")
def order_triggers() -> Case:
    return _read(EXAMPLES / "state_order_triggers.json")


@pytest.fixture(scope="module")
def live() -> dict[str, Case]:
    """The first position of each decision kind a greedy self-play game walks into."""
    found: dict[str, Case] = {}
    bots = [GreedyBot(1), GreedyBot(2)]
    for seed in SEEDS:
        state = new_game(seed=seed)
        for _ in range(4000):
            if state["winner"] is not None:
                break
            actions = legal_actions(state)
            if not actions:
                break
            decision = state["pending"]["decision"]
            player = decision["player"] if decision else state["active_player"]
            seat_view = view(state, player)
            if decision and decision["kind"] not in found:
                found[decision["kind"]] = (seat_view, actions)
            state = apply(state, bots[player](seat_view, actions, player))
    return found


def _run(tmp_path: Path, case: Case) -> dict[str, Any]:
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        pytest.skip("godot not on PATH")

    written = tmp_path / "case.json"
    written.write_text(json.dumps({"state": case[0], "legal": case[1]}), encoding="utf-8")
    result = subprocess.run(
        [godot, "--headless", "--path", str(CLIENT_DIR), "--script", CHECK_SCRIPT,
         "--", str(written)],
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


def _chosen(legal: list[dict[str, Any]], field: str) -> list[Any]:
    """What the engine's own CHOOSE actions carry in one field. The second opinion: this file
    derives the expected answer from the wire format rather than importing the client's table."""
    return [entry["action"][field] for entry in legal
            if entry["action"]["type"] == "CHOOSE" and field in entry["action"]]


def test_a_respond_window_offers_the_pass_and_draws_the_link(
    tmp_path: Path, strike_response: Case
) -> None:
    """The window the set's three Quick Fruits exist to answer, from the seat being asked.

    The Strike is on the chain as a link of its own (Q56) and it is the OPPONENT's, so the two
    things the bar has to say are both here: what is waiting, and that passing is an option.
    """
    answer = _run(tmp_path, strike_response)
    assert answer["kind"] == "RESPOND"
    assert answer["asked"] is True
    assert answer["pass"] is True
    assert answer["links"] == [
        {"card_id": "supersonic_beetle", "kind": "STRIKE", "mine": False}]
    # The responses themselves are ordinary EAT_FRUIT entries with an actor, so they are the hand's
    # business and not the bar's. A bar that offered them too would be drawing them twice.
    assert answer["sets"] == []
    assert answer["resolving"] is False


def test_ordering_triggers_offers_every_permutation_the_engine_did(
    tmp_path: Path, order_triggers: Case
) -> None:
    state, legal = order_triggers
    answer = _run(tmp_path, order_triggers)
    assert answer["kind"] == "ORDER_TRIGGERS"
    assert answer["asked"] is True
    # Both triggers are the asked seat's own, which is what makes them clickable at all.
    assert [frame["mine"] for frame in answer["triggers"]] == [True, True]
    assert answer["links"] == [], "a trigger pool is not the chain"

    mine = [index for index, frame in enumerate(state["pending"]["triggers"])
            if frame["resolver"] == state["perspective"]]
    assert [tuple(order) for order in answer["orders"]] == list(permutations(mine))
    assert [order for order in answer["orders"]] == _chosen(legal, "order")


def test_the_client_offers_exactly_the_answers_the_engine_enumerated(
    tmp_path: Path, live: dict[str, Case]
) -> None:
    """Every decision kind a real game walks into, both directions: nothing enumerated goes
    unoffered, and nothing unenumerated is offered."""
    assert "CHOOSE_TILE" in live and "CHOOSE_TARGETS" in live, (
        "twelve greedy games used to reach both -- the fixture, not the client, is what changed")
    for kind, case in live.items():
        answer = _run(tmp_path, case)
        assert answer["kind"] == kind
        assert answer["asked"] is True
        tiles = [{"x": tile["x"], "y": tile["y"]} for tile in _chosen(case[1], "tile")]
        assert answer["tiles"] == tiles
        picks = [list(targets) for targets in _chosen(case[1], "targets") if targets]
        assert sorted(answer["sets"]) == sorted(picks)
        assert answer["numbers"] == _chosen(case[1], "number")


def test_a_pick_waits_only_while_a_bigger_answer_could_still_extend_it(
    tmp_path: Path, strike_response: Case
) -> None:
    """`up_to 2` is expressible and unwritten, so the rule that serves it is probed rather than
    played into: one card is a complete answer AND extendable, so the click waits; the pair is
    complete and extends no further, so the click sends."""
    probe = _run(tmp_path, strike_response)["probe"]
    assert probe == {"single_matches": True, "single_extendable": True,
                     "pair_matches": True, "pair_extendable": False}
