"""Lie in Wait, and the half of it that was never wired up.

`ON_ENEMY_ENTERS_RANGE` is a **diff, not an event**: `range_snapshot` records who each watcher can
see, something moves, and `enemies_entering_range` fires for whoever is newly visible. That is what
*does not trigger if that creature was already in range* means, and it is why the check has to
bracket the thing that moves rather than hang off a single call site.

The Movement and Summon Steps bracketed it from the start. **Effects never did** -- so a Teleport,
a Swap, a Push, a Conqueror advance and an effect-summon all walked a card into range in silence,
against `keywords.json`, which says on SWAP that *one Swap can trigger two LIE_IN_WAIT effects*,
and on CONQUEROR and the bare MOVE atom that each *can trigger the opponent's LIE_IN_WAIT*.

Two negatives carry as much weight as the positives here:

* **A Harvester entering range triggers nothing.** The printed text says *an opponent's CREATURE*,
  and the filter is on the intruder only -- a Harvester can still be the watcher.
* **An UNTAP triggers nothing.** An exhausted card projects no range (Q32), so an untap makes the
  "before" set empty and the "after" set full. Without the relocation gate in `effects.resolve`
  that reads as every enemy in range having just arrived, and Zenzon fires the opponent's
  Craxolobster for free.
"""

from __future__ import annotations

from typing import Any

import boards
import aedyn_climb as ac
from aedyn_climb import effective, registry, state as st, summoning
from aedyn_climb.effects import triggering

WATCHER = "craxolobster"
INTRUDER = "chomper"
#: Chomper has 0 Movement, which is the point of it elsewhere and useless here.
MOVER = "emberfox"


def _lie_in_waits(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Every Lie in Wait frame that fired, wherever it has got to.

    A trigger is pooled first and promoted onto the chain once the chain empties (Q23 ruling 7),
    so a test that drives `ac.apply` finds it in one place and a test that resolves a link by hand
    finds it in the other. Keyed on the event rather than the source, so a board with a watcher on
    each side does not have to know which one it is looking at.
    """
    pending = state["pending"]
    return [frame for frame in list(pending["triggers"]) + list(pending["chain"])
            if (frame.get("event") or {}).get("intruder") is not None]


def _resolve(state: dict[str, Any], source: str, index: int, *, resolver: int = 0,
             choices: list[dict[str, Any]] | None = None) -> None:
    """Run one link by hand, with its questions pre-answered on the frame. The idiom is
    `test_engine_effects`'s, and it keeps a test about a trigger from also being a test about
    prompting."""
    from aedyn_climb import effects

    frame: dict[str, Any] = {"kind": "EFFECT", "source": source,
                             "effect_index": index, "resolver": resolver}
    if choices is not None:
        frame["choices"] = choices
    effects.resolve(state, frame)


def _effect_index(state: dict[str, Any], iid: str, atom: str) -> int:
    for index, effect in effective.all_effects(state, iid):
        if any(a["effect"] == atom for a in effect["atoms"]):
            return index
    raise AssertionError(f"{iid} has no {atom} atom")


# --- the baseline, so everything below leans on a harness that is known to work ---------------


def test_walking_into_range_triggers_lie_in_wait() -> None:
    """The Movement Step case. It has always worked and has never had a test, which is most of
    why the effect-driven half went unnoticed for so long."""
    state = boards.scenario(p0=[(WATCHER, (2, 2))], p1=[(MOVER, (2, 4))],
                            active=1, step="movement")
    watcher = boards.find(state, WATCHER, owner=0)
    intruder = boards.find(state, MOVER, owner=1)

    state = ac.apply(state, boards.action(state, type="MOVE", iid=intruder,
                                          path=[{"x": 2, "y": 3}]))

    fired = _lie_in_waits(state)
    assert len(fired) == 1
    assert fired[0]["source"] == watcher
    assert fired[0]["event"]["intruder"] == intruder


# --- the gap: every way an EFFECT can put a card somewhere ------------------------------------


def test_a_teleport_into_range_triggers_lie_in_wait() -> None:
    """Teleport is *Moved by Effect* (Q21), and the atom whose whole point is arriving somewhere
    unexpected was the one Lie in Wait could not see."""
    state = boards.scenario(p0=[(WATCHER, (2, 2))],
                            p1=[("chronowraith", (2, 5)), ("emberfox", (2, 4))])
    watcher = boards.find(state, WATCHER, owner=0)
    traveller = boards.find(state, "chronowraith", owner=1)
    index = _effect_index(state, traveller, "TELEPORT")

    # Chronowraith lands *in front of* the enemy creature you name, in that creature's facing --
    # so naming the watcher puts the traveller on (2,3), which is a tile the watcher covers.
    _resolve(state, traveller, index, resolver=1, choices=[{"targets": [watcher]}])

    assert st.instance(state, traveller)["tile"] == {"x": 2, "y": 3}, "the teleport happened"
    fired = _lie_in_waits(state)
    assert len(fired) == 1
    assert fired[0]["source"] == watcher
    assert fired[0]["event"]["intruder"] == traveller


def test_one_swap_can_trigger_two_lie_in_waits() -> None:
    """`keywords.json` on SWAP, verbatim: *one Swap can trigger two LIE_IN_WAIT effects*, because
    both cards moved. One watcher per side, so the pool has to split by resolver -- which is Q3's
    *either side's Lie in Wait, and the triggering player chooses*."""
    state = boards.scenario(
        p0=[(WATCHER, (2, 1)), ("supersonic_beetle", (2, 2))],
        p1=[(WATCHER, (2, 5)), (INTRUDER, (2, 4))],
    )
    beetle = boards.find(state, "supersonic_beetle", owner=0)
    partner = boards.find(state, INTRUDER, owner=1)

    _resolve(state, beetle, 0, resolver=0, choices=[{"targets": [partner]}])

    assert st.instance(state, beetle)["tile"] == {"x": 2, "y": 4}
    assert st.instance(state, partner)["tile"] == {"x": 2, "y": 2}

    fired = _lie_in_waits(state)
    assert len(fired) == 2, "both cards moved, so both watchers saw somebody arrive"
    assert {frame["resolver"] for frame in fired} == {0, 1}


def test_a_push_into_range_triggers_lie_in_wait() -> None:
    """Pushing an enemy INTO a friendly Craxolobster is the rule read from the other side: the
    intruder did not decide to move, and Lie in Wait says *moves or is moved*."""
    state = boards.scenario(p0=[(WATCHER, (2, 2)), ("thunderhoove", (2, 5))],
                            p1=[(INTRUDER, (2, 4))])
    watcher = boards.find(state, WATCHER, owner=0)
    victim = boards.find(state, INTRUDER, owner=1)
    pusher = boards.find(state, "thunderhoove", owner=0)

    _resolve(state, pusher, _effect_index(state, pusher, "PUSH"), resolver=0,
             choices=[{"targets": [victim]}])

    assert st.instance(state, victim)["tile"] == {"x": 2, "y": 3}, "the push happened"
    fired = _lie_in_waits(state)
    assert len(fired) == 1
    assert fired[0]["source"] == watcher
    assert fired[0]["event"]["intruder"] == victim


def test_a_conqueror_advance_triggers_the_opponents_lie_in_wait() -> None:
    """`keywords.json` on CONQUEROR: *the move counts as MOVED_BY_EFFECT, so it can trigger the
    opponent's LIE_IN_WAIT*. Driven through combat, because the advance is the tail of a kill
    rather than something a player declares -- which is exactly why it never met a snapshot."""
    state = boards.scenario(p0=[("thunderhoove", (2, 2))],
                            p1=[(INTRUDER, (2, 3)), (WATCHER, (2, 4))],
                            active=0, step="strike")
    conqueror = boards.find(state, "thunderhoove", owner=0)
    victim = boards.find(state, INTRUDER, owner=1)
    watcher = boards.find(state, WATCHER, owner=1)

    state = ac.apply(state, boards.action(state, type="STRIKE",
                                          attacker=conqueror, target=victim))

    assert st.instance(state, conqueror)["tile"] == {"x": 2, "y": 3}, "it took the vacated tile"
    fired = _lie_in_waits(state)
    assert len(fired) == 1
    assert fired[0]["source"] == watcher
    assert fired[0]["event"]["intruder"] == conqueror


def test_a_summon_into_range_does_not_trigger_lie_in_wait() -> None:
    """Summoning is placement, not movement, and the keyword says *moves or is moved*.

    Ruled deliberately, against the reading the name suggests -- a trap that snaps at whatever
    appears in it is perfectly good lore. The card that decides it is **Bronn's Shieldog**, a
    CONTINUOUS summon that re-appears every other turn forever with nobody acting: an enemy
    watcher covering the tile in front of Bronn would collect a permanent effect every two turns
    for the rest of the game, off nobody's decision. Summoning is also the one action a developing
    player cannot decline, so punishing it is a lockout with no counterplay.
    """
    state = boards.scenario(p1=[(WATCHER, (2, 5))],
                            harvesters=("bronn", "eery"),
                            harvester_tiles=((2, 3), (4, 0)))
    watcher = boards.find(state, WATCHER, owner=1)
    bronn = state["players"][0]["harvester"]

    _resolve(state, bronn, _effect_index(state, bronn, "SUMMON"), resolver=0)

    arrival = st.occupant(state, {"x": 2, "y": 4})
    assert arrival is not None, "the Shieldog did arrive, inside the watcher's range"
    assert effective.in_range_of(state, watcher, arrival)
    assert _lie_in_waits(state) == [], "but it appeared there rather than walking in"


# --- the negatives, which is where the rule actually lives ------------------------------------


def test_a_harvester_walking_into_range_does_not_trigger_lie_in_wait() -> None:
    """*Whenever an opponent's CREATURE moves or is moved into this card's range.* A Harvester is
    not a creature, and the filter is on the intruder only -- a Harvester may still carry Lie in
    Wait and watch."""
    state = boards.scenario(p0=[(WATCHER, (2, 2))],
                            harvester_tiles=((0, 0), (2, 0)),
                            active=1, step="movement")
    harvester = state["players"][1]["harvester"]

    state = ac.apply(state, boards.action(state, type="MOVE", iid=harvester,
                                          path=[{"x": 2, "y": 1}]))

    assert st.instance(state, harvester)["tile"] == {"x": 2, "y": 1}
    assert _lie_in_waits(state) == [], "a Harvester is not a creature"


def test_an_untap_does_not_trigger_lie_in_wait() -> None:
    """The reason `effects.resolve` gates its snapshot on a relocating atom.

    An exhausted card projects no range (Q32), so untapping a watcher takes its visible set from
    empty to full. An ungated diff reads that as everyone having just walked in, and Zenzon --
    `Gain 1 Root` plus `Untap` -- fires its own controller's Craxolobster for nothing. Nobody
    moved.
    """
    state = boards.scenario(p0=[(WATCHER, (2, 1))], p1=[(INTRUDER, (2, 2))])
    watcher = boards.find(state, WATCHER, owner=0)
    st.instance(state, watcher)["exhausted"] = True

    fruit = boards.put_in_hand(state, 0, "zenzon")[0]
    state = ac.apply(state, boards.action(state, type="EAT_FRUIT",
                                          fruit=fruit, consumer=watcher))
    state = boards.settle(state)

    assert st.instance(state, watcher)["exhausted"] is False, "the untap did happen"
    assert _lie_in_waits(state) == [], "nobody moved, so nobody entered anything"


# --- a guard, so the constant cannot drift away from the handlers -----------------------------


def test_every_relocating_atom_is_listed() -> None:
    """`_RELOCATING_ATOMS` is a hand-kept list sitting next to a hand-kept `HANDLERS`, which is
    exactly the pair that drifts. Every movement keyword the engine actually runs has to be in
    it, or the next Teleport-shaped atom goes silent the same way this one did."""
    from aedyn_climb import effects

    movement = {entry["id"] for entry in registry.registry()["keywords"]
                if entry.get("kind") == "movement"}
    runnable = {name for name in movement if name in effects.HANDLERS}

    assert runnable, "the registry should still describe movement keywords the engine runs"
    assert runnable <= effects._RELOCATING_ATOMS, (
        "movement atoms with a handler but no Lie in Wait check: "
        f"{sorted(runnable - effects._RELOCATING_ATOMS)}"
    )
    assert "SUMMON" not in effects._RELOCATING_ATOMS, (
        "a summoned card appeared rather than moved, and Lie in Wait watches for movement"
    )
    assert "WHIRL" not in effects._RELOCATING_ATOMS, (
        "Whirl turns a card around. It changes the WATCHER's range rather than moving anybody, "
        "which is the false positive the gate exists to keep out."
    )


def test_a_watcher_that_walks_up_to_a_stationary_enemy_triggers_nothing() -> None:
    """Q70. The intruder has to be the one that moved.

    Comparing only who a watcher can see now against who it could see before answers a wronger
    question, because that set also changes when the WATCHER moves. Under that reading a
    Craxolobster could stroll up to a motionless enemy and collect a free -1/0/0 off a card that
    never went anywhere -- and the keyword is called Lie in *Wait*.
    """
    state = boards.scenario(p0=[(WATCHER, (2, 3))], p1=[(INTRUDER, (2, 1))],
                            harvester_tiles=((0, 5), (4, 5)), active=0, step="movement")
    watcher = boards.find(state, WATCHER, owner=0)
    sitting = boards.find(state, INTRUDER, owner=1)
    assert not effective.in_range_of(state, watcher, sitting), "out of range to start with"

    state = ac.apply(state, boards.action(state, type="MOVE", iid=watcher,
                                          path=[{"x": 2, "y": 2}]))

    assert effective.in_range_of(state, watcher, sitting), "and in range afterwards"
    assert _lie_in_waits(state) == [], "but the enemy never moved, so nothing was entered"


def test_a_swap_that_moves_only_the_watcher_triggers_nothing() -> None:
    """The same rule where it is easiest to get wrong. A Swap moves two cards, and Q70 asks about
    each of them separately -- an enemy that was carried into a watcher's range fires it, and an
    enemy the watcher was carried TO does not."""
    state = boards.scenario(
        p0=[(WATCHER, (2, 4)), ("supersonic_beetle", (0, 0))],
        p1=[(INTRUDER, (2, 1))],
        harvester_tiles=((4, 0), (4, 5)),
    )
    watcher = boards.find(state, WATCHER, owner=0)
    sitting = boards.find(state, INTRUDER, owner=1)
    beetle = boards.find(state, "supersonic_beetle", owner=0)
    st.instance(state, beetle)["tile"] = {"x": 2, "y": 2}
    assert not effective.in_range_of(state, watcher, sitting)

    _resolve(state, beetle, 0, resolver=0, choices=[{"targets": [watcher]}])

    assert st.instance(state, watcher)["tile"] == {"x": 2, "y": 2}, "the watcher was swapped"
    assert st.instance(state, sitting)["tile"] == {"x": 2, "y": 1}, "the enemy did not move"
    assert effective.in_range_of(state, watcher, sitting)
    assert _lie_in_waits(state) == [], "the watcher arrived, not the intruder"


def test_the_summon_step_does_not_trigger_lie_in_wait_either() -> None:
    """The same ruling on the other summon path. There are three -- the Summon Step, an effect
    inside a chain, and the continuous check that maintains Bronn's Shieldog -- and before this
    they disagreed with each other, which is most of the argument for the ruling."""
    state = boards.scenario(p1=[(WATCHER, (2, 2))], p0_hand=[INTRUDER],
                            harvesters=("ember", "eery"),
                            harvester_tiles=((2, 0), (4, 5)), active=0, step="summon")
    watcher = boards.find(state, WATCHER, owner=1)
    assert {"x": 2, "y": 1} in summoning.summon_tiles(state, 0), "Ember's arrow reaches (2,1)"

    state = ac.apply(state, boards.action(state, type="SUMMON",
                                          tile={"x": 2, "y": 1}))

    arrival = st.occupant(state, {"x": 2, "y": 1})
    assert arrival is not None and effective.in_range_of(state, watcher, arrival)
    assert _lie_in_waits(state) == [], "summoned into range, and nothing fired"


def test_a_continuous_summon_cannot_farm_a_lie_in_wait() -> None:
    """The case the ruling is really about, and the reason lore lost to the table.

    Bronn's Shieldog is maintained by a state-based check (Q36): it appears the instant the tile
    in front of him is free and leaves when the condition lapses, so over a game it arrives again
    and again with nobody choosing anything. If arriving fired Lie in Wait, an enemy watcher
    parked on that tile would collect a PERMANENT `-1/0/0` every other turn, for ever, for free.
    """
    state = boards.scenario(p1=[(WATCHER, (2, 5))], harvesters=("bronn", "eery"),
                            harvester_tiles=((2, 3), (4, 0)), active=0)
    fires: list[str] = []
    original = triggering.fire_on

    def spy(inner, iid, trigger, event=None):
        if trigger == "ON_ENEMY_ENTERS_RANGE":
            fires.append(iid)
        return original(inner, iid, trigger, event)

    triggering.fire_on = spy
    try:
        arrivals = 0
        for _ in range(6):
            if state["winner"] is not None:
                break
            state = boards.settle(ac.apply(state, boards.action(state, type="BEGIN_STEP",
                                                                step="movement")))
            arrivals += int(st.occupant(state, {"x": 2, "y": 4}) is not None)
            state = boards.settle(ac.apply(state, boards.action(state, type="END_TURN")))
    finally:
        triggering.fire_on = original

    assert arrivals >= 2, "the Shieldog really does come back, which is the whole worry"
    assert fires == [], "and no amount of coming back feeds the watcher"
