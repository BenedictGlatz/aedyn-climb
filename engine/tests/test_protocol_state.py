"""Phase 2 contract tests: the game state, and the per-player view of it.

Four things are guarded here, in order of how much they cost if they rot:

  1. Every example in `shared/protocol/examples/` validates, and the schema genuinely rejects the
     mistakes most likely to be made by hand.
  2. **A view cannot leak.** A player's view carrying the opponent's hand, or a deck with ids in
     it, must fail — this is the one bug in `state.json` that cannot be caught by reading it.
  3. The schema's enums and the keyword registry's `vocabularies` say the same words, the same
     arrangement `test_card_schema.py` guards for the card schema (CLAUDE.md hard rule 5).
  4. **Every question a card can ask is answerable from a state.** Phase 1c settled how a card
     names a target; a state that cannot answer one of its predicates or queries is a Phase 2
     that only looks finished. That is the last test in this file, and it is the exit criterion.

The action envelope, the version agreement and the generated GDScript are `test_protocol_action.py`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOL_DIR = REPO_ROOT / "shared" / "protocol"
EXAMPLES_DIR = PROTOCOL_DIR / "examples"
CARDS_DIR = REPO_ROOT / "shared" / "cards"

STATE_EXAMPLES = ["state_opening", "state_opening_p0", "state_opening_p1", "state_chain",
                  "state_strike_response", "state_order_triggers"]


@pytest.fixture(scope="module")
def schema() -> dict[str, Any]:
    return json.loads((PROTOCOL_DIR / "state.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def registry() -> dict[str, Any]:
    return json.loads((PROTOCOL_DIR / "keywords.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def validator(schema: dict[str, Any]) -> Draft202012Validator:
    return Draft202012Validator(schema)


@pytest.fixture(scope="module")
def examples() -> dict[str, dict[str, Any]]:
    return {
        name: json.loads((EXAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8"))
        for name in STATE_EXAMPLES
    }


@pytest.fixture(scope="module")
def cards() -> dict[str, dict[str, Any]]:
    return {
        card["id"]: card
        for card in (
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(CARDS_DIR.rglob("*.json"))
        )
    }


# --- the schema itself --------------------------------------------------------------------


def test_schema_is_a_valid_json_schema(schema: dict[str, Any]) -> None:
    Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize("name", STATE_EXAMPLES)
def test_every_example_validates(
    validator: Draft202012Validator, examples: dict[str, dict[str, Any]], name: str
) -> None:
    errors = [f"{list(e.absolute_path)}: {e.message}" for e in validator.iter_errors(examples[name])]
    assert not errors, f"{name}: {json.dumps(errors, indent=2)}"


def test_every_card_id_in_an_example_exists(
    examples: dict[str, dict[str, Any]], cards: dict[str, dict[str, Any]]
) -> None:
    """A fixture naming a card that was renamed or deleted is a fixture that stops meaning
    anything, and nothing else would notice."""
    unknown = {
        (name, inst["card_id"])
        for name, state in examples.items()
        for inst in state["instances"].values()
        if inst["card_id"] is not None and inst["card_id"] not in cards
    }
    assert not unknown, f"examples naming cards that do not exist: {sorted(unknown)}"


def test_the_schema_actually_rejects_things(
    validator: Draft202012Validator, examples: dict[str, dict[str, Any]]
) -> None:
    """A schema that accepts everything passes the test above just as happily. These are the
    mistakes most likely to be made by hand."""
    base = examples["state_opening"]

    unknown_field = {**base, "score": 3}
    assert not validator.is_valid(unknown_field)

    wrong_version = {**base, "protocol_version": "1.0"}
    assert not validator.is_valid(wrong_version), "a version mismatch must fail loudly"

    off_board = json.loads(json.dumps(base))
    off_board["instances"]["p0_harvester"]["tile"] = {"x": 6, "y": 0}
    assert not validator.is_valid(off_board), "the field is 6 wide, so x=6 is off it"

    card_in_hand_with_a_tile = json.loads(json.dumps(base))
    hand_id = base["players"][0]["hand"][0]
    card_in_hand_with_a_tile["instances"][hand_id]["tile"] = {"x": 0, "y": 0}
    assert not validator.is_valid(card_in_hand_with_a_tile), (
        "only a card on the field has a place on it"
    )


def test_a_token_is_only_ever_on_the_field(
    examples: dict[str, dict[str, Any]], cards: dict[str, dict[str, Any]]
) -> None:
    """Q20: a token that leaves the field enters no zone at all. The schema cannot check this on
    its own -- an instance carries a `card_id`, not a card type, and duplicating the type onto
    the instance would be a second copy that could disagree with the card. So it is a test that
    reads the card set, which is the same division of labour the keyword arity checks use."""
    bad = [
        (name, iid, inst["zone"])
        for name, state in examples.items()
        for iid, inst in state["instances"].items()
        if inst["card_id"] in cards
        and cards[inst["card_id"]]["type"] == "token"
        and inst["zone"] != "field"
    ]
    assert not bad, f"tokens outside the field, which Q20 says cannot exist: {bad}"


def test_instance_ids_referenced_by_a_zone_exist(examples: dict[str, dict[str, Any]]) -> None:
    """Zones hold ids and the instance table holds the cards, so a dangling id is a card that is
    somewhere and is nothing."""
    dangling = []
    for name, state in examples.items():
        known = set(state["instances"])
        listed: list[str] = []
        for player in state["players"]:
            for zone in ("hand", "deck", "drained", "decay", "observation_decay"):
                if isinstance(player[zone], list):
                    listed += player[zone]
            listed += [slot for slot in player["observation"] if slot]
            listed.append(player["harvester"])
        if isinstance(state["aedyn"], list):
            listed += state["aedyn"]
        dangling += [(name, iid) for iid in listed if iid not in known]
    assert not dangling, f"zones naming instances that do not exist: {dangling}"


# --- the view cannot leak -----------------------------------------------------------------


@pytest.mark.parametrize("name,viewer", [("state_opening_p0", 0), ("state_opening_p1", 1)])
def test_a_view_hides_what_a_table_hides(
    examples: dict[str, dict[str, Any]], name: str, viewer: int
) -> None:
    """The standard is what a player can see at a physical table: both Observations and both
    Drained and Decay Zones are face up, the field is public, and deck counts are countable. The
    opponent's hand, both deck orders and the Aedyn are not."""
    state = examples[name]
    assert state["perspective"] == viewer
    assert state["aedyn"] == {"hidden": True, "count": state["aedyn"]["count"]}
    for i, player in enumerate(state["players"]):
        assert player["deck"].get("hidden") is True, "a deck order is nobody's to read"
        if i == viewer:
            assert isinstance(player["hand"], list), "your own hand is yours to see"
        else:
            assert player["hand"].get("hidden") is True, "the opponent's hand is not"
        assert isinstance(player["observation"], list), "an Observation is face up"


@pytest.mark.parametrize("name", ["state_opening_p0", "state_opening_p1"])
def test_a_hidden_zone_names_no_instances(
    examples: dict[str, dict[str, Any]], name: str
) -> None:
    """Counting is allowed; naming is not. If a hidden zone listed its ids, a card could be
    followed from a hand through a reshuffle back into a deck by watching one id move."""
    state = examples[name]
    viewer = state["perspective"]
    hidden_ids = set(examples["state_opening"]["aedyn"])
    for i, player in enumerate(examples["state_opening"]["players"]):
        hidden_ids |= set(player["deck"])
        if i != viewer:
            hidden_ids |= set(player["hand"])
    leaked = hidden_ids & set(state["instances"])
    assert not leaked, f"view {viewer} carries instances it should not know about: {sorted(leaked)}"


@pytest.mark.parametrize("viewer", [0, 1])
def test_the_schema_rejects_a_leaking_view(
    validator: Draft202012Validator, examples: dict[str, dict[str, Any]], viewer: int
) -> None:
    """The redaction is structural, not merely conventional: a view that shows too much fails
    validation. This is the test that says so, in both directions."""
    leaking = json.loads(json.dumps(examples[f"state_opening_p{viewer}"]))
    leaking["players"][1 - viewer]["hand"] = []
    assert not validator.is_valid(leaking), "an opponent's hand may not be a list in a view"

    leaking = json.loads(json.dumps(examples[f"state_opening_p{viewer}"]))
    leaking["aedyn"] = []
    assert not validator.is_valid(leaking), "the Aedyn may not be a list in a view"

    leaking = json.loads(json.dumps(examples[f"state_opening_p{viewer}"]))
    leaking["players"][viewer]["deck"] = []
    assert not validator.is_valid(leaking), "your own deck ORDER is hidden from you too"


def test_the_god_view_hides_nothing(
    validator: Draft202012Validator, examples: dict[str, dict[str, Any]]
) -> None:
    """The mirror of the rule above. A redaction left in place on the engine's own state would
    mean the engine could not see its own game."""
    redacted = json.loads(json.dumps(examples["state_opening"]))
    redacted["aedyn"] = {"hidden": True, "count": 74}
    assert not validator.is_valid(redacted)


def test_a_spectator_document_is_a_god_document(validator: Draft202012Validator) -> None:
    """What a replay is recorded as. `view.spectate` hides nothing and carries no `prices`, so it
    has to validate down the god branch rather than the two view branches -- which is also what
    keeps a recording structurally distinguishable from a view that leaked both hands."""
    import sys

    sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))
    from aedyn_climb import game

    watched = game.spectate(game.new_game(7, ("ember", "tharo")))
    validator.validate(watched)
    assert watched["perspective"] == "god"
    assert "prices" not in watched, "a spectator is not a buyer"
    assert all(isinstance(watched["players"][seat]["hand"], list) for seat in (0, 1))
    # The derived numbers a view carries are here too: a spectator may read a card's current
    # attack and remaining HP, which are sums the client is not allowed to do (hard rule 1).
    on_field = [inst for inst in watched["instances"].values()
                if inst["zone"] == "field" and inst.get("card_id")]
    assert any("effective" in inst for inst in on_field), "no card on the field says what it is"
    # ...and so is the one price a document with no reader CAN quote (2.10): what the player now
    # to move would pay. Not a way round the rule above -- `prices` still means "what YOU pay" and
    # is still absent -- but the answer to the neighbouring question, which `active_player` makes
    # askable. Without it a replay drew six face-up Observation cards and no numbers.
    # Asserted against the active player's OWN view rather than against six copied-out numbers:
    # the claim is "a watcher sees what the player to move sees", and a literal would still pass
    # if the two ever drifted apart.
    state = game.new_game(7, ("ember", "tharo"))
    playing = game.view(state, state["active_player"])["prices"]
    assert game.spectate(state)["active_prices"] == playing


def test_a_player_view_is_refused_a_spectator_s_prices(validator: Draft202012Validator,
                                                       examples: dict) -> None:
    """One document, one answer to "what does this cost". A view already carries `prices` for the
    reader it was redacted for, so `active_prices` beside it would be a second price on the same
    slot -- and a reader who is IN the game has no use for the other seat's terms."""
    both = json.loads(json.dumps(examples["state_opening_p0"]))
    both["active_prices"] = both["prices"]
    assert not validator.is_valid(both)


# --- the chain windows (Q23) ---------------------------------------------------------------


def test_a_respond_window_has_something_to_respond_to(
    validator: Draft202012Validator, examples: dict[str, dict[str, Any]]
) -> None:
    """Q23: a window opens when a link is added, so a RESPOND decision over an empty chain is the
    engine asking a player to answer nothing. Caught here rather than as a client rendering an
    empty prompt."""
    state = examples["state_strike_response"]
    assert state["pending"]["decision"]["kind"] == "RESPOND"
    assert state["pending"]["priority"] != state["active_player"], (
        "the active player is asked first, so priority on the other half means they passed"
    )

    empty = json.loads(json.dumps(state))
    empty["pending"]["chain"] = []
    assert not validator.is_valid(empty)


def test_ordering_triggers_needs_more_than_one_trigger(
    validator: Draft202012Validator, examples: dict[str, dict[str, Any]]
) -> None:
    """Q23: the active player's triggers go on first and each player orders their own -- but one
    trigger has no order, and asking would be a decision point Phase 6 pays for and nobody uses."""
    state = examples["state_order_triggers"]
    assert state["pending"]["decision"]["kind"] == "ORDER_TRIGGERS"
    assert state["pending"]["chain"] == [], "triggers wait for the chain to empty before going on"
    assert len(state["pending"]["triggers"]) >= 2

    lonely = json.loads(json.dumps(state))
    lonely["pending"]["triggers"] = lonely["pending"]["triggers"][:1]
    assert not validator.is_valid(lonely)


def test_a_quick_effect_is_the_only_thing_that_can_respond(
    examples: dict[str, dict[str, Any]], cards: dict[str, dict[str, Any]]
) -> None:
    """Q23 ruled that a normal effect may START a chain and never JOIN one, which is the whole
    difference the printed `(Quick)` buys. Three cards in the set carry it, and the fixture's
    responder must be one of them -- otherwise the example teaches a rule the game does not have."""
    state = examples["state_strike_response"]
    responder = state["pending"]["decision"]["player"]
    hand = state["players"][responder]["hand"]
    quick_in_hand = [
        iid for iid in hand
        if any(effect["quick"] for effect in cards[state["instances"][iid]["card_id"]]["effects"])
    ]
    assert quick_in_hand, (
        "a RESPOND window is only worth opening for a player holding something Quick"
    )


# --- what protocol 2.1 added (Q56) ---------------------------------------------------------


def test_a_chain_link_says_which_of_the_four_things_it_is(
    schema: dict[str, Any], registry: dict[str, Any]
) -> None:
    """rules_overview.md lists moving, summoning and striking as chain starters beside effects,
    so a frame that could only name an effect could not hold the very link the set's three Quick
    Fruits exist to answer. The words come from the registry like every other vocabulary."""
    assert schema["$defs"]["frame"]["properties"]["kind"]["enum"] == (
        registry["vocabularies"]["frame_kind"]
    )
    assert "kind" in schema["$defs"]["frame"]["required"]


def test_a_link_carries_only_the_fields_its_kind_means(
    validator: Draft202012Validator, examples: dict[str, dict[str, Any]]
) -> None:
    """The rule the card schema applies to `role` and `count`, applied here: a field that only
    means something on one member of a union may only appear on that member. Without it a STRIKE
    could claim an `effect_index`, which is exactly the fixture 2.1 had to correct -- it pointed
    at the Supersonic Beetle's SWAP activation and called itself a Strike."""
    strike = examples["state_strike_response"]
    assert strike["pending"]["chain"][0]["kind"] == "STRIKE"

    with_an_effect = json.loads(json.dumps(strike))
    with_an_effect["pending"]["chain"][0]["effect_index"] = 0
    assert not validator.is_valid(with_an_effect), "a Strike has no effect record to point at"

    effect_link = json.loads(json.dumps(examples["state_chain"]))
    assert effect_link["pending"]["chain"][0]["kind"] == "EFFECT"
    del effect_link["pending"]["chain"][0]["effect_index"]
    assert not validator.is_valid(effect_link), "an effect link must say which effect"

    strayed = json.loads(json.dumps(examples["state_chain"]))
    strayed["pending"]["chain"][0]["path"] = [{"x": 0, "y": 0}]
    assert not validator.is_valid(strayed), "only a MOVE travels a route"


def test_a_move_link_carries_the_route_and_a_summon_the_destination(
    validator: Draft202012Validator, examples: dict[str, dict[str, Any]]
) -> None:
    """A MOVE's route is on the link for the same reason it is on the action: two routes to one
    tile can cost different amounts, and one of them can be illegal, so a destination alone would
    leave the engine choosing on the player's behalf."""
    base = json.loads(json.dumps(examples["state_strike_response"]))

    base["pending"]["chain"] = [{"kind": "MOVE", "source": "p0_beetle",
                                "path": [{"x": 2, "y": 1}]}]
    assert validator.is_valid(base)

    base["pending"]["chain"] = [{"kind": "MOVE", "source": "p0_beetle"}]
    assert not validator.is_valid(base), "a MOVE with no route says nothing"

    base["pending"]["chain"] = [{"kind": "SUMMON", "source": "p0_beetle",
                                "tile": {"x": 1, "y": 1}}]
    assert validator.is_valid(base)

    base["pending"]["chain"] = [{"kind": "SUMMON", "source": "p0_beetle"}]
    assert not validator.is_valid(base), "a SUMMON with no destination places nothing"


def test_a_card_on_the_field_says_whether_it_has_moved_and_struck(
    validator: Draft202012Validator, examples: dict[str, dict[str, Any]]
) -> None:
    """`steps_used` is per PLAYER, so it cannot answer a question about one card -- and without
    an answer nothing stopped a creature walking its full movement twice, or striking twice on a
    board where EXTRA_ATTACKS exists precisely because the base is one."""
    for state in examples.values():
        for iid, inst in state["instances"].items():
            if inst["zone"] == "field":
                assert "moved_this_turn" in inst and "attacks_used" in inst, iid
            else:
                assert "moved_this_turn" not in inst and "attacks_used" not in inst, iid

    missing = json.loads(json.dumps(examples["state_opening"]))
    del missing["instances"]["p0_harvester"]["attacks_used"]
    assert not validator.is_valid(missing)

    off_field = json.loads(json.dumps(examples["state_opening"]))
    hand_id = examples["state_opening"]["players"][0]["hand"][0]
    off_field["instances"][hand_id]["moved_this_turn"] = False
    assert not validator.is_valid(off_field), "a card in hand has no turn to have moved in"


def test_every_lasting_atom_has_somewhere_to_live(schema: dict[str, Any]) -> None:
    """The gap 2.1 closed. Four atoms carry a `duration` and had no slot on a modifier, so an
    engine resolving them had nowhere to write the result down: Granite Magora's damage shield,
    Doralu's extra attack, Dan's summon lock and Crimson Nightstalker's suppression. Pinned as a
    test because the next atom with a duration should fail here rather than in Phase 4."""
    slots = set(schema["$defs"]["modifier"]["properties"])
    assert {"absorb", "extra_attacks", "prevent_summon", "modify_effect"} <= slots

    absorb = schema["$defs"]["modifier"]["properties"]["absorb"]
    assert absorb["required"] == ["used"], (
        "a one-shot shield has to remember it has been spent, so `used` is the only required half"
    )
    assert "amount" not in absorb["required"], "an omitted amount already means all of it (Q41)"
