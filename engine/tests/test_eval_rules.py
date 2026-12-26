"""An evaluation is filed under the game it PLAYED, not the one its agent was trained on.

Q78 is what made the difference matter: the same old checkpoint plays several rules, and every one
of those runs used to carry the training run's fingerprint, so the report would have pooled them.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

pytest.importorskip("torch")

import eval_agent  # noqa: E402
import eval_match  # noqa: E402
from aedyn_climb import turn  # noqa: E402

TRAINED_ON = {"run_id": "old", "card_set_hash": "trained-cards", "rules_hash": "trained-rules"}


@pytest.fixture(autouse=True)
def _printed_rules_afterwards():
    before = (turn.FIRST_TURN_HAND, turn.SECOND_PLAYER_ROOT)
    yield
    eval_match.use_rules(*before)


def test_each_variant_is_recorded_as_a_different_game() -> None:
    seen = set()
    for rules in ((5, 0), (4, 0), (3, 0), (5, 1), (5, 2)):
        eval_match.use_rules(*rules)
        seen.add(eval_agent.played_manifest(TRAINED_ON)["rules_hash"])
    assert len(seen) == 5
    assert "trained-rules" not in seen


def test_the_training_side_of_the_manifest_survives() -> None:
    played = eval_agent.played_manifest(TRAINED_ON)
    assert played["run_id"] == "old"
    assert played["card_set_hash"] != "trained-cards"


def test_a_worker_plays_the_variant_it_was_given(monkeypatch) -> None:
    """Workers import the engine afresh, so the switch has to travel with them."""
    monkeypatch.setattr(eval_match.checkpoint, "single_threaded", lambda: None)
    monkeypatch.setattr(eval_match.checkpoint, "load_for_play", lambda *_: None)
    eval_match.init_worker("unused", "cpu", None, False, (4, 1))
    assert (turn.FIRST_TURN_HAND, turn.SECOND_PLAYER_ROOT) == (4, 1)
