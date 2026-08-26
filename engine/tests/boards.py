"""Building a board by hand, so a rules test reads like the rule it is testing.

`new_game` deals ten random cards to each player, which is the right thing for a replay test and
the wrong thing for "two Taunt creatures in different directions lock the attacker". `scenario`
below places exactly the cards a test names and nothing else, and the result is a state the
protocol schema accepts -- the tests assert that, so a fixture that drifts from the contract
fails here rather than misleading every test built on it.
"""

from __future__ import annotations

from typing import Any, Iterable

from aedyn_climb import board, cards, legal, rng, setup, state as st, zones

State = dict[str, Any]

Placement = tuple[str, tuple[int, int]]


def scenario(*, p0: Iterable[Placement] = (), p1: Iterable[Placement] = (),
             p0_hand: Iterable[str] = (), p1_hand: Iterable[str] = (),
             harvesters: tuple[str, str] = ("nobb_apprentice", "bronn"),
             harvester_tiles: tuple[tuple[int, int], tuple[int, int]] = ((0, 0), (4, 5)),
             active: int = 0, root: tuple[int, int] = (9, 9),
             observation: tuple[tuple[str, ...], tuple[str, ...]] = ((), ()),
             aedyn: Iterable[str] = (),
             observation_decay: tuple[tuple[str, ...], tuple[str, ...]] = ((), ()),
             step: str | None = None, seed: int = 1) -> State:
    """A board with exactly the named cards on it.

    Root defaults high so a test about combat is not accidentally a test about the economy, and
    the two Harvesters start in opposite corners so they are out of the way unless a test puts
    them somewhere on purpose.

    `step` is which Step the active player is IN. Nothing on the board is legal for a Step until
    it has been entered, so a test about striking says `step="strike"` -- the same way it says
    where the creatures are, rather than driving a BEGIN_STEP first and making every combat test
    partly a test of the turn structure.
    """
    state: State = {
        "protocol_version": setup.PROTOCOL_VERSION,
        "perspective": "god",
        "turn": 1,
        "active_player": active,
        "phase": "ACTION",
        "rng": rng.new_rng(seed),
        "winner": None,
        "instances": {},
        "players": [],
        "aedyn": [],
        "pending": {"chain": [], "triggers": [], "decision": None, "priority": None},
        "pending_grants": [],
        "event_log": [],
    }

    counter = {"n": 0}

    def mint(card_id: str, owner: int, zone: str) -> str:
        counter["n"] += 1
        iid = f"c{counter['n']:02d}_{card_id}"
        state["instances"][iid] = {"card_id": card_id, "owner": owner,
                                   "controller": owner, "zone": zone}
        return iid

    for player in (0, 1):
        harvester = mint(harvesters[player], player, "field")
        side = {
            "root": root[player],
            "hand": [], "deck": [], "drained": [], "decay": [],
            "observation": [None, None, None],
            "observation_decay": [],
            "harvester": harvester,
            "refresh_used": False,
            "steps_used": {"movement": False, "summon": False, "strike": False},
            "open_step": None,
        }
        state["players"].append(side)
        tile = harvester_tiles[player]
        zones.enter_field(state, harvester, board.tile(*tile), board.facing_for(player),
                          player, exhausted=False)
        state["instances"][harvester]["summoned_this_turn"] = False
        state["instances"][harvester]["transformed"] = False

    if step is not None:
        state["players"][active]["steps_used"][step] = True
        state["players"][active]["open_step"] = step

    for player, placements in ((0, p0), (1, p1)):
        for card_id, tile in placements:
            iid = mint(card_id, player, "field")
            zones.enter_field(state, iid, board.tile(*tile), board.facing_for(player),
                              player, exhausted=False)
            state["instances"][iid]["summoned_this_turn"] = False

    for player, hand in ((0, p0_hand), (1, p1_hand)):
        for card_id in hand:
            iid = mint(card_id, player, "hand")
            state["players"][player]["hand"].append(iid)

    for player, row in ((0, observation[0]), (1, observation[1])):
        for slot, card_id in enumerate(row):
            iid = mint(card_id, player, "observation")
            state["players"][player]["observation"][slot] = iid

    for player, pile in ((0, observation_decay[0]), (1, observation_decay[1])):
        for card_id in pile:
            state["players"][player]["observation_decay"].append(
                mint(card_id, player, "observation_decay")
            )

    for card_id in aedyn:
        state["aedyn"].append(mint(card_id, 0, "aedyn"))

    return state


def find(state: State, card_id: str, *, owner: int | None = None, index: int = 0) -> str:
    """The instance id of the nth card with this card id, which is how a test names a card it
    placed without having to track generated ids."""
    matches = [iid for iid, inst in state["instances"].items()
               if inst["card_id"] == card_id and (owner is None or inst["owner"] == owner)]
    return matches[index]


def actions_of(state: State, action_type: str) -> list[dict[str, Any]]:
    return [a for a in legal.legal_actions(state) if a["action"]["type"] == action_type]


def action(state: State, **body: Any) -> dict[str, Any]:
    """The one legal action matching the given fields, so a test can say what it means rather
    than index into a list. Fails loudly when the action is not legal, which is usually the more
    interesting assertion."""
    for candidate in legal.legal_actions(state):
        if all(candidate["action"].get(key) == value for key, value in body.items()):
            return candidate
    raise AssertionError(f"no legal action matching {body}\n"
                         f"legal: {[a['action'] for a in legal.legal_actions(state)]}")


def has_action(state: State, **body: Any) -> bool:
    return any(all(candidate["action"].get(key) == value for key, value in body.items())
               for candidate in legal.legal_actions(state))


def begin(state: State, step: str) -> State:
    """Enter a Step, through the engine. For the tests that drive a real session or a real
    opening rather than building the board by hand -- `scenario(step=...)` is the cheaper way
    when the board is made up anyway."""
    import aedyn_climb as engine

    return engine.apply(state, action(state, type="BEGIN_STEP", step=step))


def settle(state: State) -> State:
    """Answer every open decision the obvious way, so a test about damage is not also a test
    about prompts.

    A triggered effect that has to choose a target stops the engine on a CHOOSE, which is exactly
    right and exactly noise in a test whose subject is elsewhere -- Breakthrough's spill names
    `one enemy harvester`, and there is only one. PASS is preferred where it is offered, so a
    response window closes rather than being answered at random; anything else takes the first
    legal answer. A test that cares which answer is given applies it itself.
    """
    import aedyn_climb as engine

    for _ in range(200):
        if state["pending"]["decision"] is None:
            return state
        options = legal.legal_actions(state)
        if not options:
            return state
        passing = [a for a in options if a["action"]["type"] == "PASS"]
        state = engine.apply(state, (passing or options)[0])
    raise AssertionError("decisions did not settle")


def settle_until_respond(state: State) -> State:
    """Answer the link's own questions but stop at its response window, which is where a chain
    test wants to look."""
    import aedyn_climb as engine

    for _ in range(50):
        decision = state["pending"]["decision"]
        if decision is None or decision["kind"] == "RESPOND":
            return state
        state = engine.apply(state, legal.legal_actions(state)[0])
    raise AssertionError("questions did not settle")


def damage_on(state: State, iid: str) -> int:
    return st.instance(state, iid).get("damage", 0)


def put_in_hand(state: State, player: int, card_id: str, count: int = 1) -> list[str]:
    made = []
    for index in range(count):
        iid = f"extra{player}_{card_id}_{index}"
        state["instances"][iid] = {"card_id": card_id, "owner": player,
                                   "controller": player, "zone": "hand"}
        state["players"][player]["hand"].append(iid)
        made.append(iid)
    return made


def put_in_deck(state: State, player: int, card_id: str, count: int = 1) -> list[str]:
    made = []
    for index in range(count):
        iid = f"deck{player}_{card_id}_{index}"
        state["instances"][iid] = {"card_id": card_id, "owner": player,
                                   "controller": player, "zone": "deck"}
        state["players"][player]["deck"].append(iid)
        made.append(iid)
    return made


def creature_ids() -> list[str]:
    return sorted(c["id"] for c in cards.card_index() if c["type"] == "creature")
