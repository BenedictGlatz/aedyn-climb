"""`PREVENT_SUMMON` is player-level, and asked exactly once (Q71).

The engine used to ask it twice and mean two different things by the answers. `legal._summons`
closed the whole Summon Step when the **Harvester** carried it, which is what Dan's card says --
*"Teleport. Can't summon until end of turn after using this effect"*, player-scoped English.
`summoning.summon_tiles` also removed the arrows of any single card carrying it, which is the
card-level reading. Nothing said which was intended, and a Harvester-targeted prevention silently
deleted the tiles offered by that player's CREATURES -- the very thing `summoning.py`'s docstring
insists are not a Harvester privilege.

Q71 keeps the player-level reading and deletes the second check. **This changes no game today**:
no creature in the shipped set has a summon arrow at all, so the card-level branch was only ever
reachable in theory. It is a trap being removed before a card walks into it, which is why the
second test below has to invent the card.
"""

from __future__ import annotations

from typing import Any

import boards
from aedyn_climb import cards, legal, state as st, summoning

FREE_TILE_HOLDER = "chomper"


def _prevent(state: dict[str, Any], iid: str) -> None:
    """The modifier `lasting.prevent_summon` writes, put on by hand so the test is about the rule
    rather than about Dan's teleport."""
    st.instance(state, iid).setdefault("modifiers", []).append(
        {"source": iid, "duration": "END_OF_TURN", "prevent_summon": True})


def _summon_actions(state: dict[str, Any]) -> list[dict[str, Any]]:
    return [entry["action"] for entry in legal.legal_actions(state)
            if entry["action"]["type"] == "SUMMON"]


def test_no_creature_in_the_set_has_a_summon_arrow() -> None:
    """The premise of the whole ruling, asserted rather than assumed. If this ever fails, Q71 is
    live rather than theoretical and the second test below stops needing its invented card."""
    with_arrows = [card["id"] for card in cards.card_index()
                   if card["type"] == "creature" and any((card.get("summon_pattern") or {}).values())]
    assert with_arrows == [], (
        "a creature now carries a summon arrow, so the player-level reading of PREVENT_SUMMON "
        f"is observable rather than theoretical: {with_arrows}"
    )


def test_preventing_the_harvester_closes_the_whole_summon_step() -> None:
    """Dan's text, implemented. Not "this Harvester's arrows are gone" -- the player cannot
    summon."""
    # Ember rather than the default Nobb, whose summon pattern is all zeroes on purpose -- a
    # Step that reaches nowhere would make this test pass for the wrong reason.
    state = boards.scenario(p0_hand=[FREE_TILE_HOLDER], harvesters=("ember", "bronn"),
                            active=0, step="summon")
    harvester = st.harvester(state, 0)
    assert _summon_actions(state), "there is somewhere to summon to begin with"

    _prevent(state, harvester)

    assert summoning.summon_tiles(state, 0), (
        "the arrows themselves are untouched -- this is not a range effect"
    )
    assert _summon_actions(state) == [], "but the player cannot summon"


def test_preventing_one_card_does_not_take_that_card_s_arrows() -> None:
    """The branch Q71 deleted, asserted as deleted.

    A creature with a summon arrow has to be invented, because the set has none. If the card-level
    reading were still in force this creature's tiles would vanish while the player's Summon Step
    stayed open -- two readings of one atom, live at the same time.
    """
    record = cards.card(FREE_TILE_HOLDER)
    printed = record["summon_pattern"]
    record["summon_pattern"] = {"N": 1, "NE": 0, "E": 0, "SE": 0,
                                "S": 0, "SW": 0, "W": 0, "NW": 0}
    try:
        state = boards.scenario(p0=[(FREE_TILE_HOLDER, (2, 2))], p0_hand=[FREE_TILE_HOLDER],
                                harvesters=("ember", "bronn"),
                                harvester_tiles=((0, 5), (4, 5)), active=0, step="summon")
        arrow_bearer = boards.find(state, FREE_TILE_HOLDER, owner=0)
        assert {"x": 2, "y": 3} in summoning.summon_tiles(state, 0), "its arrow reaches (2,3)"

        _prevent(state, arrow_bearer)

        assert {"x": 2, "y": 3} in summoning.summon_tiles(state, 0), (
            "PREVENT_SUMMON on a single card is not a range effect any more"
        )
        assert _summon_actions(state), "and the player's Summon Step is still open"
    finally:
        record["summon_pattern"] = printed
