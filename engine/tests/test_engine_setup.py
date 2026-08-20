"""The Starter Bag, now that Q26 made it an argument.

Two things worth pinning, and they pull in opposite directions. The bag must be a *choice*, so a
caller can hand in any ten cards; and the default must be exactly what the game has always
played with, so nothing that was measured before this change quietly means something else. The
second is the one a `copies` edit could break without anybody noticing, which is why it is a test
rather than a comment.
"""

from __future__ import annotations

from aedyn_climb import cards, game, setup


def _copies_derived(faction: str) -> list[str]:
    """The bag as it used to be built: every starter card of the faction, `copies` times over.

    Kept here rather than in `setup` because it is the *old* rule, and the point of the test is
    that the new rule agrees with it -- if it moves into the engine, the two stop being
    independent and the test stops saying anything.
    """
    bag: list[str] = []
    for card in sorted(cards.card_index().of_source("starter"), key=lambda c: c["id"]):
        if card["faction"] != faction or card["type"] not in ("creature", "fruit"):
            continue
        bag += [card["id"]] * card["copies"]
    return bag


FACTIONS = ("forest", "mountain", "valley", "water")


def test_default_bag_is_ten_cards_seven_three() -> None:
    for faction in FACTIONS:
        bag = setup.starter_bag(faction)
        kinds = [cards.card(card_id)["type"] for card_id in bag]
        assert len(bag) == 10
        assert kinds.count("fruit") == 7
        assert kinds.count("creature") == 3


def test_default_bag_still_matches_the_card_copies() -> None:
    """Q26 moved the composition out of `copies`; the numbers still agree, and a `copies` edit
    that means to move the bag has to say so here."""
    for faction in FACTIONS:
        assert setup.starter_bag(faction) == _copies_derived(faction)


def test_bag_holds_only_its_own_faction() -> None:
    """Not cosmetic: a Forest bag is mostly Forest Provisions, and "your Forest cards" counts
    them."""
    for faction in FACTIONS:
        assert {cards.card(card_id)["faction"] for card_id in setup.starter_bag(faction)} \
            == {faction}


def test_counts_choose_the_composition() -> None:
    heavy = setup.starter_bag("mountain", {"creature": 5, "fruit": 5})
    assert heavy.count("chomper") == 5
    assert heavy.count("provisions_mountain") == 5
    thin = setup.starter_bag("mountain", {"creature": 1, "fruit": 9})
    assert thin.count("chomper") == 1
    assert len(thin) == 10


def test_a_bag_may_leave_a_type_out_entirely() -> None:
    """A count of zero and an absent key mean the same thing, so a sweep can write either."""
    assert setup.starter_bag("water", {"fruit": 10}) == ["provisions_water"] * 10


def test_new_game_uses_the_given_bags() -> None:
    bags = (["provisions_forest"] * 10, ["chomper"] * 10)
    state = game.new_game(11, ("nobb_apprentice", "bronn"), 0, bags)
    for player, expected in enumerate(bags):
        held = [state["instances"][iid]["card_id"]
                for iid in state["players"][player]["deck"] + state["players"][player]["hand"]]
        assert sorted(held) == sorted(expected)


def test_bag_order_is_part_of_the_seed() -> None:
    """The bag is shuffled, so the same ten cards in a different order are a different game. That
    is why `starter_bag` sorts by id rather than grouping by type."""
    ordered = ["provisions_valley"] * 7 + ["emberfox"] * 3
    other = ["emberfox"] * 3 + ["provisions_valley"] * 7
    first = game.new_game(5, ("ember", "bronn"), 0, (ordered, ordered))
    second = game.new_game(5, ("ember", "bronn"), 0, (other, other))
    hand_of = lambda s: [s["instances"][i]["card_id"] for i in s["players"][0]["hand"]]  # noqa: E731
    assert hand_of(first) != hand_of(second)


def test_a_bag_replays() -> None:
    """Hard rule 3 has to hold for a chosen bag too, which is why `replay` takes one."""
    bags = (["provisions_water"] * 8 + ["craxolobster"] * 2, ["chomper"] * 10)
    state = game.new_game(9, ("dalora", "bronn"), 0, bags)
    actions = [game.legal_actions(state)[0]]
    state = game.apply(state, actions[0])
    assert game.replay(9, actions, ("dalora", "bronn"), 0, bags) == state
