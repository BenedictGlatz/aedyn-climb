"""Marco's Strike exhaust: creatures only, and gone once he transforms.

Three rulings sit on one card, and each was measured before it was printed:

* **The exhaust is the card.** Removing it took Marco from 89.4% to 53.2% over 528 games; a whole
  point of max HP was worth about one point of win rate. Tuning his stat line was tuning the wrong
  number.
* **Two thirds of that was exhausting the enemy HARVESTER** -- 77.8% with only the Harvester
  exhaustable against 65.5% with only creatures. A tapped Harvester loses its move, its strike and
  its summon arrows for a whole turn (Q30), every turn, for free.
* **The Root-Induced form loses it entirely**, and that is counterplay rather than a drawback:
  Marco's transformation condition is *an enemy Harvester is transformed*, so the OPPONENT decides
  when he trades control for damage by transforming their own.

The negative test is the load-bearing one. `where` on a named selector is a Q43 relaxation, so
"creatures only" is a card-data edit rather than an engine rule -- and a schema that quietly
dropped the filter would leave the card reading right and playing wrong.
"""

from __future__ import annotations

import boards
import aedyn_climb as ac
from aedyn_climb import cards, state as st

CREATURE = "chomper"


def _strike(state: dict, attacker: str, target: str) -> dict:
    return boards.settle(ac.apply(state, boards.action(state, type="STRIKE",
                                                       attacker=attacker, target=target)))


def test_marco_exhausts_a_creature_he_strikes() -> None:
    state = boards.scenario(p1=[(CREATURE, (2, 2))], harvesters=("marco", "bronn"),
                            harvester_tiles=((2, 1), (4, 5)), active=0, step="strike")
    marco = st.harvester(state, 0)
    victim = boards.find(state, CREATURE, owner=1)

    after = _strike(state, marco, victim)

    assert st.instance(after, victim)["exhausted"] is True
    assert st.instance(after, victim)["damage"] == 1, "one attack, not two"


def test_marco_does_not_exhaust_an_enemy_harvester() -> None:
    """The two thirds of his win rate that the redesign removes. A Harvester that cannot untap
    loses its move, its strike and its summon arrows, which is a whole turn taken for free."""
    state = boards.scenario(harvesters=("marco", "bronn"), harvester_tiles=((2, 1), (2, 2)),
                            active=0, step="strike")
    marco, enemy = st.harvester(state, 0), st.harvester(state, 1)

    after = _strike(state, marco, enemy)

    assert st.instance(after, enemy)["damage"] == 1, "he still hits it"
    assert st.instance(after, enemy)["exhausted"] is False, "but it is not tapped"


def test_the_root_induced_form_has_no_exhaust_at_all() -> None:
    """Read off the card rather than played, because the transformation needs the enemy Harvester
    to transform first and this is a statement about the printed row."""
    root = cards.card("marco_root_induced")

    assert [effect["trigger"] for effect in root["effects"]] == ["PERMANENT"], (
        "Dive survives the transformation; the Strike exhaust does not"
    )
    assert root["stats"]["attack"] == 2, "it trades the lockout for a point of attack"
    assert cards.card("marco")["stats"]["attack"] == 1


def test_the_creature_filter_is_on_the_card_and_not_in_the_engine() -> None:
    """`where` applied to a named selector is Q43, so this is card data. Asserted because a schema
    change that dropped the filter would leave the card reading right and playing wrong -- and the
    behaviour tests above would still pass if EXHAUST itself learnt to skip Harvesters."""
    strike = [e for e in cards.card("marco")["effects"] if e["trigger"] == "ON_STRIKE"]
    assert len(strike) == 1
    target = strike[0]["atoms"][0]["target"]
    assert target["select"] == "event" and target["role"] == "defender"
    assert target["where"] == {"type": "creature"}
