"""The fast state copy must be as good as the slow one it replaced: equal, and fully separate."""

from __future__ import annotations

import copy
import json
import random

import pytest

import aedyn_climb as ac
from aedyn_climb.copying import copy_state


def _containers(value: object) -> list[int]:
    """The identity of every dict and list inside a document."""
    if isinstance(value, dict):
        return [id(value)] + [i for item in value.values() for i in _containers(item)]
    if isinstance(value, list):
        return [id(value)] + [i for item in value for i in _containers(item)]
    return []


def test_a_copied_state_is_equal_and_shares_nothing_that_can_change() -> None:
    """Checked along a whole game, so chains, modifiers and set Fruits all get copied."""
    chooser = random.Random(3)
    state = ac.new_game(20260820, ("ember", "tharo"), 0)
    for _ in range(150):
        copied = copy_state(state)
        # As text, because key ORDER matters too: the engine walks instances in document order.
        assert json.dumps(copied) == json.dumps(copy.deepcopy(state))
        assert not set(_containers(copied)) & set(_containers(state))
        options = ac.legal_actions(state)
        if not options:
            break
        state = ac.apply(state, chooser.choice(options))


def test_apply_leaves_the_state_it_was_given_alone() -> None:
    chooser = random.Random(5)
    state = ac.new_game(161803, ("nobb_apprentice", "bronn"), 1)
    for _ in range(100):
        options = ac.legal_actions(state)
        if not options:
            break
        before = json.dumps(state)
        after = ac.apply(state, chooser.choice(options))
        assert json.dumps(state) == before
        state = after


def test_a_value_that_is_not_json_is_refused() -> None:
    with pytest.raises(TypeError):
        copy_state({"tiles": {1, 2}})
