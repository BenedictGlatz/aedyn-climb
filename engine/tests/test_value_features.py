"""The scalars handed to the critic, and specifically the six a MOVE changes.

`value_features.py` exists because the critic could not find Harvester HP in 8,349 mostly-zero
planes. The reach block exists for the same reason one level down: the original eighteen scalars
are **blind to movement**, so two children of one position that differ only by where a creature
stands were identical in every one of them. `critic_probe.py` measured what that costs -- the
critic's spread between the children of one position is 0.125 of its spread across a whole run.

So these tests are about whether a move is visible at all, and about the redaction rule that
every evaluator input has to obey.
"""

from __future__ import annotations

from typing import Any

import boards
import pytest
from aedyn_climb import game, legal, state as st
from aedyn_climb.rl import value_features as vf

#: Diagonals only, range 1: it cannot strike the tile in front of it, so standing behind a
#: Harvester it threatens nothing until it steps aside.
DIAGONAL = "crimson_nightstalker"
#: 2 attack, 2 HP, 0 movement.
KILLER = "chomper"
#: 1 HP, so anything the Chomper reaches it kills.
PREY = "emberfox"


def _at(vector, name: str) -> float:
    return float(vector[vf.NAMES.index(name)])


def _scalars(state: dict[str, Any], seat: int = 0):
    return vf.encode(game.view(state, seat))


def test_every_name_has_a_scale_and_the_size_matches() -> None:
    """The order of `NAMES` is the checkpoint contract, so a column added without a divisor would
    train on a raw count beside a flag and be found much later."""
    assert set(vf.NAMES) == set(vf._SCALE)
    assert vf.size() == len(vf.NAMES)
    assert len(_scalars(game.new_game(3, ("ricon", "doralu")))) == vf.size()


def test_a_sidestep_onto_a_diagonal_becomes_visible() -> None:
    """**The whole reason the reach block exists.** Standing directly below the enemy Harvester a
    diagonal pattern threatens nothing; one step sideways threatens 2. Before this, both boards
    produced identical scalars."""
    state = boards.scenario(p0=[(DIAGONAL, (2, 4))], harvester_tiles=((0, 0), (2, 5)),
                            active=0, step="movement")
    assert _at(_scalars(state), "own_threat") == pytest.approx(0.0)

    move = boards.action(state, type="MOVE", iid=boards.find(state, DIAGONAL, owner=0),
                         path=[{"x": 1, "y": 4}])
    after = _scalars(game.apply(state, move, check=False))
    assert _at(after, "own_threat") > 0.0


def test_threat_is_read_from_both_sides_and_differenced() -> None:
    """`threat_diff` is the one a beam leaf is mostly ranking on, so it has to be the subtraction
    and not two numbers a network is left to combine."""
    # (1,0) is on the diagonal from (2,1); (2,0) would be directly in front of it, which a
    # diagonal pattern cannot reach -- the same fact the card exists to demonstrate.
    state = boards.scenario(p1=[(DIAGONAL, (2, 1))], harvester_tiles=((1, 0), (4, 5)), active=0)
    mine = _scalars(state)

    assert _at(mine, "enemy_threat") > 0.0, "their Nightstalker is on my Harvester's diagonal"
    assert _at(mine, "threat_diff") == pytest.approx(
        _at(mine, "own_threat") - _at(mine, "enemy_threat"))

    ahead = boards.scenario(p1=[(DIAGONAL, (2, 1))], harvester_tiles=((2, 0), (4, 5)), active=0)
    assert _at(_scalars(ahead), "enemy_threat") == pytest.approx(0.0),         "directly in front of a diagonal pattern is not threatened, and that has to show"


def test_an_exhausted_attacker_threatens_nothing() -> None:
    """Q32, for free, because this asks `effective.covered_tiles` rather than reading patterns
    off the card itself."""
    state = boards.scenario(p0=[(DIAGONAL, (1, 4))], harvester_tiles=((0, 0), (2, 5)), active=0)
    assert _at(_scalars(state), "own_threat") > 0.0

    st.instance(state, boards.find(state, DIAGONAL, owner=0))["exhausted"] = True
    assert _at(_scalars(state), "own_threat") == pytest.approx(0.0)


def test_a_body_standing_where_one_strike_kills_it_is_counted() -> None:
    """The same test `analysis/exposure.py` scores a policy on -- one attacker whose attack is at
    least the remaining HP -- so the feature and the metric cannot disagree."""
    safe = boards.scenario(p0=[(PREY, (0, 2))], p1=[(KILLER, (2, 2))],
                           harvester_tiles=((0, 5), (4, 5)), active=0)
    assert _at(_scalars(safe), "own_at_risk") == pytest.approx(0.0)

    doomed = boards.scenario(p0=[(PREY, (2, 1))], p1=[(KILLER, (2, 2))],
                             harvester_tiles=((0, 5), (4, 5)), active=0)
    assert _at(_scalars(doomed), "own_at_risk") > 0.0


def test_closing_measures_the_nearest_body_and_not_the_harvester() -> None:
    """Whether the fight is approaching or stalling. Harvesters are excluded because they are
    always on the board, so including them would make this a constant."""
    near = boards.scenario(p0=[(DIAGONAL, (2, 4))], harvester_tiles=((0, 0), (2, 5)), active=0)
    far = boards.scenario(p0=[(DIAGONAL, (2, 0))], harvester_tiles=((0, 0), (2, 5)), active=0)
    assert _at(_scalars(near), "closing") < _at(_scalars(far), "closing")

    empty = boards.scenario(harvester_tiles=((0, 0), (2, 5)), active=0)
    assert _at(_scalars(empty), "closing") == pytest.approx(1.0), "no body is as far as possible"


def test_the_scalars_refuse_the_god_state() -> None:
    """An evaluator that read a hidden zone would make an agent that cheats, and the balance table
    would then measure the cheat. The refusal is loud rather than quiet."""
    with pytest.raises(ValueError):
        vf.encode(game.new_game(3, ("ricon", "doralu")))
