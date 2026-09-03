"""The exposure probe: what counts as walking into a kill, and what is just the board being hard.

`lethal.py` counts the wins a policy walked past; this counts the losses it walked into. The value
of both depends entirely on the line they draw, so these tests are about the line rather than about
the arithmetic:

* a move onto a lethal tile is only a blunder when **somewhere safe was on offer** -- including
  staying put, which is the whole shape of the Chomper case that prompted the probe;
* a card that is already doomed wherever it stands is not a blunder, and counting it would make
  the metric worse the more the policy is losing;
* an **exhausted** attacker projects no range (Q32), so a tile it "covers" on paper is safe.

Hand-made boards throughout. A recording is a build product, and a test that needs one stops
running the day nobody regenerates it.
"""

from __future__ import annotations

from typing import Any

import boards
from aedyn_climb import legal, state as st
from aedyn_climb.analysis import exposure

#: 2 Attack, 2 HP, and **0 Movement** -- which is what made the case that prompted this probe so
#: clear. Standing one tile away was safe and stayed safe.
KILLER = "chomper"
#: 1 HP, Movement 2. Anything the Chomper reaches, it kills.
PREY = "emberfox"


def _watch(state: dict[str, Any], **body: Any) -> exposure.ExposureProbe:
    """Run the probe over the one legal action matching `body`, without applying it."""
    probe = exposure.ExposureProbe()
    offers = legal.legal_actions(state)
    probe.watch(state, offers, boards.action(state, **body))
    return probe


def test_coverage_ignores_an_exhausted_attacker() -> None:
    """Q32 again, and the probe gets it for free by asking `effective.covered_tiles` rather than
    reading attack patterns off the cards itself. A tile a tapped creature "covers" is safe."""
    state = boards.scenario(p1=[(KILLER, (2, 2))])
    killer = boards.find(state, KILLER, owner=1)

    threatened = {tile for tile, by in exposure.coverage(state, 1).items() if killer in by}
    assert threatened == {(1, 1), (2, 1), (3, 1)}, "an untapped Chomper threatens three tiles"

    st.instance(state, killer)["exhausted"] = True
    still = {tile for tile, by in exposure.coverage(state, 1).items() if killer in by}
    assert still == set(), "an exhausted card projects no range"


def test_walking_onto_a_lethal_tile_counts_when_staying_put_was_safe() -> None:
    """The recorded case, reduced: a 1 HP creature steps into a 2-attack Chomper's range with a
    Chomper that cannot follow. Standing still is one of the options the probe weighs."""
    state = boards.scenario(p0=[(PREY, (1, 2))], p1=[(KILLER, (2, 2))],
                            harvester_tiles=((0, 5), (4, 5)), active=0, step="movement")
    prey = boards.find(state, PREY, owner=0)
    killer = boards.find(state, KILLER, owner=1)
    assert exposure.kills_here(state, prey, (1, 1), exposure.coverage(state, 1))

    probe = _watch(state, type="MOVE", iid=prey, path=[{"x": 1, "y": 1}])

    assert probe.walked_in == 1
    assert probe.moves_with_a_safe_option == 1
    assert probe.first_walk_in is not None
    assert probe.first_walk_in["card"] == PREY
    assert probe.first_walk_in["killed_by"] == [st.card_id(state, killer)]


def test_a_move_that_stays_out_of_range_is_not_counted() -> None:
    """The denominator has to move for the same positions the numerator does, or "walked in" is
    just a count of how often the policy moved at all."""
    state = boards.scenario(p0=[(PREY, (1, 2))], p1=[(KILLER, (2, 2))],
                            harvester_tiles=((0, 5), (4, 5)), active=0, step="movement")
    prey = boards.find(state, PREY, owner=0)

    probe = _watch(state, type="MOVE", iid=prey, path=[{"x": 1, "y": 3}])

    assert probe.walked_in == 0
    assert probe.moves_with_a_safe_option == 1, "it had safe options and took one"


def test_a_move_with_no_safe_destination_is_not_a_blunder() -> None:
    """A card that dies wherever it stands did not choose badly. Counting these would make the
    metric improve when the policy is winning and worsen when it is losing, which is the exact
    failure mode a diagnostic must not have."""
    state = boards.scenario(p0=[("craxolobster", (2, 1))],
                            p1=[(KILLER, (0, 2)), (KILLER, (2, 2)), (KILLER, (4, 2)),
                                (KILLER, (1, 1)), (KILLER, (3, 1)), (KILLER, (2, 3))],
                            harvester_tiles=((0, 5), (4, 5)), active=0, step="movement")
    prey = boards.find(state, "craxolobster", owner=0)
    enemy_cover = exposure.coverage(state, 1)
    moves = [entry["action"] for entry in legal.legal_actions(state)
             if entry["action"].get("type") == "MOVE" and entry["action"]["iid"] == prey]
    assert moves, "the prey can move somewhere"
    assert all(exposure.kills_here(state, prey, (m["path"][-1]["x"], m["path"][-1]["y"]),
                                   enemy_cover) for m in moves), "and every tile kills it"

    probe = _watch(state, type="MOVE", iid=prey, path=moves[0]["path"])

    assert probe.moves_with_a_safe_option == 0, "no safe option, so the position is not counted"
    assert probe.walked_in == 0


def test_ending_the_turn_under_threat_records_whether_the_card_still_had_its_move() -> None:
    """Several moves fit in one Movement Step, so a card that never moved still had its move to
    give even on a turn that entered the Step and spent it elsewhere. That distinction is the
    difference between "it could not retreat" and "it did not"."""
    state = boards.scenario(p0=[(PREY, (2, 1))], p1=[(KILLER, (2, 2))],
                            harvester_tiles=((0, 5), (4, 5)), active=0)
    prey = boards.find(state, PREY, owner=0)
    assert exposure.kills_here(state, prey, (2, 1), exposure.coverage(state, 1))

    probe = _watch(state, type="END_TURN")

    assert probe.ended_under_threat == 1
    assert probe.ended_under_threat_unmoved == 1, "it had not moved"
    assert probe.movement_step_skipped == 1
    assert probe.escape_verified == 1, "the engine was asked and offered somewhere safe"


def test_a_quiet_end_of_turn_counts_the_turn_and_nothing_else() -> None:
    state = boards.scenario(p0=[(PREY, (0, 0))], p1=[(KILLER, (4, 4))],
                            harvester_tiles=((0, 5), (4, 5)), active=0)

    probe = _watch(state, type="END_TURN")

    assert probe.turns_ended == 1
    assert probe.ended_under_threat == 0
    assert probe.movement_step_skipped == 1, "the Step was still never opened"


def test_summaries_merge_and_keep_the_first_example() -> None:
    """One probe per match, summed at the end -- so `merge` has to survive the round trip through
    the plain dicts that cross the process boundary."""
    def example(turn: int) -> dict[str, Any]:
        return {"turn": turn, "player": 0, "card": PREY, "hp": 1,
                "onto": {"x": 1, "y": 1}, "killed_by": [KILLER], "safe_tiles": [(1, 3)]}

    first = exposure.ExposureProbe(moves_with_a_safe_option=4, walked_in=1,
                                   first_walk_in=example(3))
    second = exposure.ExposureProbe(moves_with_a_safe_option=6, walked_in=2,
                                    turns_ended=5, movement_step_skipped=2,
                                    first_walk_in=example(9))

    total = exposure.merge([first.summary(), second.summary(), None])

    assert total.moves_with_a_safe_option == 10
    assert total.walked_in == 3
    assert total.movement_step_skipped == 2
    assert total.first_walk_in["turn"] == 3, "the earliest example is the one worth opening"
    assert "walked into range" in exposure.report(total)


def test_kills_here_skips_an_attacker_that_has_left_the_board() -> None:
    """A caller may build one coverage map and ask it about several tiles, and a chain can resolve
    in between. A card that is gone threatens nothing.

    This is the shape of a crash that killed a fifteen-hour training run: `GreedyBot` memoised
    coverage on `id(state)`, CPython recycled the id of a freed state, and a stale map sent
    `KeyError` up through a worker and took the whole process pool with it. The memo is gone --
    that was the bug -- and this is the second line of defence, because neither a diagnostic nor a
    bot heuristic should be able to end a game.
    """
    state = boards.scenario(p0=[(PREY, (2, 1))], p1=[(KILLER, (2, 2))],
                            harvester_tiles=((0, 5), (4, 5)))
    prey = boards.find(state, PREY, owner=0)
    killer = boards.find(state, KILLER, owner=1)
    cover = exposure.coverage(state, 1)
    assert exposure.kills_here(state, prey, (2, 1), cover), "lethal while the Chomper is there"

    st.instance(state, killer)["zone"] = "drained"

    assert exposure.kills_here(state, prey, (2, 1), cover) is False
    stale = dict(cover)
    stale[(2, 1)] = list(stale.get((2, 1), [])) + ["a_card_that_never_existed"]
    assert exposure.kills_here(state, prey, (2, 1), stale) is False, "and an unknown id is skipped"
