"""The threat planes: what the policy could not see before, and can now.

The observation carried an enemy's attack and movement as numbers on the enemy's own tile. It did
not carry **reach** -- which is a per-card pattern turned by that card's `facing`, and neither the
pattern nor the facing was encoded at all. So the question a defender actually asks, *am I standing
somewhere that kills me*, was not answerable from the observation however long a network looked at
it, and a recorded game shows exactly that failure.

These tests are about the planes meaning what they say. The last one is the recorded position
itself, reduced: the tile the agent moved a 2 HP Harvester onto now reads a 2 in `incoming_attack`.
"""

from __future__ import annotations

import numpy as np

import boards
from aedyn_climb import game, state as st
from aedyn_climb.rl import observation as obs

KILLER = "chomper"   # 2 Attack, 2 HP, 0 Movement -- covers (x-1..x+1, y-1) facing S


def _planes(state: dict, seat: int) -> tuple[np.ndarray, dict[str, int]]:
    board = obs.board_planes(game.view(state, seat))
    return board, {name: n for n, name in enumerate(obs.plane_names())}


def _marked(board: np.ndarray, index: dict[str, int], plane: str) -> set[tuple[int, int]]:
    ys, xs = np.nonzero(board[index[plane]])
    return {(int(x), int(y)) for y, x in zip(ys, xs)}


def test_a_tile_is_covered_by_own_or_enemy_depending_on_who_is_looking() -> None:
    """The planes are agent-relative like the rest of the observation, so one policy plays both
    seats. The board is not mirrored -- tile (x, y) is the same tile for both -- so the only thing
    that swaps is which plane a card's range lands in."""
    state = boards.scenario(p1=[(KILLER, (2, 2))], harvester_tiles=((0, 5), (4, 5)))
    reach = {(1, 1), (2, 1), (3, 1)}

    seen_by_p0, index = _planes(state, 0)
    assert reach <= _marked(seen_by_p0, index, "covered_by_enemy")
    assert not reach & _marked(seen_by_p0, index, "covered_by_own")

    seen_by_p1, index = _planes(state, 1)
    assert reach <= _marked(seen_by_p1, index, "covered_by_own")
    assert not reach & _marked(seen_by_p1, index, "covered_by_enemy")


def test_an_exhausted_attacker_projects_nothing() -> None:
    """Q32, and the planes get it for free by asking `effective.covered_tiles` rather than reading
    attack patterns themselves. It is the case a policy most needs right: a tapped creature is
    exactly when walking next to one is safe."""
    state = boards.scenario(p1=[(KILLER, (2, 2))], harvester_tiles=((0, 5), (4, 5)))
    killer = boards.find(state, KILLER, owner=1)

    reach = {(1, 1), (2, 1), (3, 1)}

    board, index = _planes(state, 0)
    assert reach <= _marked(board, index, "covered_by_enemy")
    assert board[index["incoming_attack"]][1, 2] > 0.0

    st.instance(state, killer)["exhausted"] = True
    board, index = _planes(state, 0)
    assert not reach & _marked(board, index, "covered_by_enemy")
    assert board[index["incoming_attack"]][1, 2] == 0.0


def test_incoming_attack_is_the_hardest_single_hit_and_not_the_sum() -> None:
    """Two attackers that must both connect is a line the defender gets a response window to
    answer. Summing them would make the plane say "you die here" about a tile where one strike
    does not kill, which is a different and much weaker claim than the one being encoded."""
    state = boards.scenario(p1=[(KILLER, (1, 2)), (KILLER, (3, 2))],
                            harvester_tiles=((0, 5), (4, 5)))
    board, index = _planes(state, 0)

    both = board[index["incoming_attack"]][1, 2]  # (x=2, y=1) is covered by each Chomper
    one = board[index["incoming_attack"]][1, 0]   # (x=0, y=1) is covered by only the left one
    assert both == one, "two 2-attack creatures reaching one tile is still a 2-attack threat"


def test_the_planes_read_the_view_and_nothing_else() -> None:
    """Same rule as the rest of the encoder. Reach is computed from cards that are ON THE FIELD,
    which the view carries in full, so nothing here can leak a hidden hand."""
    state = game.new_game(11, ("ember", "doralu"), 0)
    view = game.view(state, 0)
    assert np.array_equal(obs.encode(view), obs.encode(view))
    assert "covered_by_enemy" in obs.plane_names()


def test_the_recorded_blunder_is_now_visible_in_the_observation() -> None:
    """`ember_vs_doralu_seed500364`, reduced to its shape: a Harvester on 2 HP standing on a tile
    a 2-attack Chomper covers, with the Chomper on 0 Movement so the tile behind was safe.

    The assertion is not that a policy avoids this -- that is a training question -- but that the
    numbers it would need are all present on the same tile: what reaches here, and what is
    standing here. Before these planes, the first of those did not exist.
    """
    state = boards.scenario(p1=[(KILLER, (2, 2))],
                            harvesters=("ember", "doralu"),
                            harvester_tiles=((2, 1), (4, 5)))
    ember = st.harvester(state, 0)
    st.instance(state, ember)["damage"] = 4  # 6 max HP, so 2 left, as in the recording

    board, index = _planes(state, 0)
    scale = 10.0
    doomed = board[index["incoming_attack"]][1, 2] * scale
    standing = board[index["remaining_hp"]][1, 2] * scale

    assert standing == 2.0, "the Harvester's remaining HP is on its tile"
    assert doomed >= standing, "and so is the fact that one strike reaching it is lethal"
    assert board[index["incoming_attack"]][0, 2] == 0.0, "the tile behind reads as safe"
