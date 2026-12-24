"""Atoms that move cards between zones, or make Root.

The economy and the piles. Nothing here touches the board's geometry -- what these atoms change
is which zone a card is in and how much Root a player holds, which is most of what the Aedyn
half of the game consists of.
"""

from __future__ import annotations

from typing import Any

from .. import board, cards, markers, queries, selectors, state as st, summoning, zones
from ..context import Context
from . import triggering

State = dict[str, Any]
Answers = list[dict[str, Any]]


def gain_root(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
              context: Context) -> list[str]:
    """The most common effect in the game.

    Root goes to the player *resolving*, which is what makes Coral Koi-Dragon firing an enemy
    card's effect pay you rather than them.

    **A Fruit is the exception (Q67): its effect pays the Consumer's controller.** A Fruit is fed
    to a card, and a table reads "fed to that card" as the card's side being fed -- so setting
    your Provisions on the enemy Harvester and collecting the Root yourself was a rule nobody
    would have played. It was also an unpriced choice: Provisions never mentions its Consumer, so
    the Consumer was a decision the game asked for and then ignored, and the agents picked
    whichever the mask happened to favour. Under this rule feeding the enemy is a gift, so the
    choice prices itself.

    Scoped to the Fruit and NOT to `GAIN_ROOT`, which is the whole point of the ruling: the
    resolver rule stays intact everywhere else, Koi-Dragon included, because that card is about
    firing another card's effect rather than about feeding.
    """
    amount = queries.number(atom["params"]["amount"], context)
    state["players"][_root_gains(state, atom, context)]["root"] += amount
    return []


def _root_gains(state: State, atom: dict[str, Any], context: Context) -> int:
    """Who the Root goes to. The resolver, unless a Fruit is being eaten off a Consumer.

    `to: resolver` is the "unless the Fruit says otherwise" half of Q67. No card in the First Set
    needs it; it exists so a later Fruit that genuinely pays its eater can say so on its own face
    rather than by an exception written out here.
    """
    if atom["params"].get("to") == "resolver" or context.source is None:
        return context.resolver
    source = st.find(state, context.source)
    if source is None or cards.card(source["card_id"])["type"] != "fruit":
        return context.resolver
    consumer = source.get("attached_to")
    if consumer is None:
        return context.resolver
    return st.instance(state, consumer)["controller"]


def draw(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
         context: Context) -> list[str]:
    count = queries.number(atom["params"]["count"], context)
    return zones.draw(state, context.resolver, count)


def drain(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
          context: Context) -> list[str]:
    """Soft removal. Fires the drainer's Conqueror if there is one -- the trigger is `ON_DRAIN`
    and it is what converts the drain into a decay plus a forced advance."""
    from . import triggering

    drained = []
    for iid in targets:
        victim_owner = st.instance(state, iid)["controller"]
        zones.drain(state, iid)
        drained.append(iid)
        triggering.fire(state, "ON_DRAIN", {"victim": iid, "by": context.source},
                        actor=context.source, victim_side=victim_owner)
    return drained


def decay(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
          context: Context) -> list[str]:
    for iid in targets:
        zones.decay(state, iid)
    return list(targets)


def scout(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
          context: Context) -> list[str]:
    """*Reveal X from the Aedyn. Choose one; the others decay. Let one card in your own
    Observation decay, and put the chosen card in your Observation.*

    The premium version of the refresh valve: choose from several instead of taking what comes.
    Always **your own** Observation, which `CLAUDE.md` settled against an earlier reading.

    The reveal is a peek at the top of the Aedyn rather than a pile of cards held aside -- the
    cards stay where they are until the choice is made, so a state snapshotted mid-Scout still
    says where every card is, and nothing has to be put back if the link fizzles.
    """
    count = queries.number(atom["params"]["count"], context)
    revealed = state["aedyn"][:count]
    if not revealed:
        return []

    kept = _first_target(answers, 0, revealed)
    for iid in revealed:
        if iid != kept:
            zones.decay(state, iid)

    row = st.pile(state, context.resolver, "observation")
    discarded = _first_target(answers, 1, [slot for slot in row if slot])
    if discarded is not None:
        # The hole this leaves is the one the chosen card goes into, so it must stay open until
        # then -- see the note on `zones.decay`.
        zones.decay(state, discarded, refill=False)
    if kept is not None:
        _place_in_observation(state, context.resolver, kept)
    zones.refill_observation(state, context.resolver)
    return [kept] if kept else []


def _place_in_observation(state: State, player: int, iid: str) -> None:
    row = st.pile(state, player, "observation")
    if iid in state["aedyn"]:
        state["aedyn"].remove(iid)
    inst = st.instance(state, iid)
    inst["zone"] = "observation"
    inst["owner"] = player
    inst["controller"] = player
    if iid in row:
        return  # already in the row: nothing to place, and inserting would duplicate it
    for slot, occupant in enumerate(row):
        if occupant is None:
            row[slot] = iid
            return
    # No free slot: the Observation decay was skipped because the row was empty of choices, so
    # the card has nowhere to sit and stays in the Aedyn rather than making a fourth slot.
    inst["zone"] = "aedyn"
    state["aedyn"].insert(0, iid)


def observe(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
            context: Context) -> list[str]:
    """*Take X cards from the Observation without paying their Root cost.* The free buy, and it
    is an **acquisition** -- so a pending Mobilize grant lands on it exactly as it would on a
    purchase (Q42), which is what makes Rayguard Beetle's own two atoms work in the order they
    are written."""
    from .. import market

    count = queries.number(atom["params"]["count"], context)
    taken = []
    for answer in answers[:1]:
        for iid in answer.get("targets", [])[:count]:
            market.acquire(state, context.resolver, iid)
            taken.append(iid)
    return taken


def summon(state: State, atom: dict[str, Any], targets: list[str], answers: Answers,
           context: Context) -> list[str]:
    """An effect placing a card on the field. Not the Summon Step, and it does not consume it
    (Q51) -- Bronn's fires in the opponent's turn, where there is no Step at all.

    `card` names a card type rather than an instance, so a new instance is minted. Its `duration`
    is the summon's *lifetime*: `END_OF_TURN` is "sacrifice it at the end of this turn" written
    as how long it lives, not as a second effect waiting to fire.
    """
    params = atom["params"]
    tile = _summon_tile(state, atom, answers, context)
    if tile is None:
        return []

    card_id = params["card"]
    iid = _mint(state, card_id, context.resolver)
    zones.enter_field(state, iid, tile, _summon_facing(state, context), context.resolver,
                      exhausted=summoning.enters_exhausted(state, iid))
    # A card arriving on the field is a card arriving on the field, however it got there --
    # `movement.resolve_summon` has always fired this and the effect path never did. NOT
    # `ON_SUMMON`, which is the Harvester's "each time you PLAY a creature" and is a cost
    # attached to the Summon Step (Ricon's drain); Q51 already says an effect-summon is not
    # that Step.
    triggering.fire_on(state, iid, "ENTER")
    if params.get("duration") == "END_OF_TURN":
        st.instance(state, iid)["modifiers"] = [
            {"source": context.source or iid, "duration": "END_OF_TURN",
             "keyword": markers.TEMPORARY}
        ]
    return [iid]


def _summon_facing(state: State, context: Context) -> str:
    return board.facing_for(context.resolver)


def _summon_tile(state: State, atom: dict[str, Any], answers: Answers,
                 context: Context) -> board.Tile | None:
    destination = atom["params"].get("destination")
    if destination is None or destination["select"] == "chosen_tile":
        for answer in answers:
            if "tile" in answer:
                tile = answer["tile"]
                return tile if st.is_free(state, tile) else None
        return None
    if destination["select"] == "in_front_of":
        anchors = selectors.candidates(destination["of"], context)
        if not anchors:
            return None
        tile = summoning.in_front_of(state, anchors[0])
        return tile if tile and st.is_free(state, tile) else None
    return None


def _mint(state: State, card_id: str, owner: int) -> str:
    """A new instance id for a card that was created rather than drawn. Numbered rather than
    random so a replay produces the same ids -- a bug report quoting one means the same card."""
    index = 1
    while f"made_{card_id}_{index}" in state["instances"]:
        index += 1
    iid = f"made_{card_id}_{index}"
    state["instances"][iid] = {
        "card_id": card_id,
        "owner": owner,
        "controller": owner,
        "zone": "field",
    }
    if cards.card(card_id)["type"] == "harvester":
        state["instances"][iid]["transformed"] = False
    return iid


def _first_target(answers: Answers, index: int, allowed: list[str]) -> str | None:
    if index >= len(answers):
        return None
    for iid in answers[index].get("targets", []):
        if iid in allowed:
            return iid
    return None
