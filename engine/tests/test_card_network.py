"""The card-aware encoding and the network that rates moves from cards and tiles.

What is protected here:

* the encoding names every visible card and nothing hidden;
* old checkpoints keep the old encoding, so they stay usable as opponents;
* the move scorer writes each rating to the index the action space means. A mix-up there would not
  crash. It would train a policy whose "strike" output is read as a purchase.
"""

from __future__ import annotations

import copy
import itertools

import numpy as np
import pytest

from aedyn_climb import cards, game
from aedyn_climb.rl import action_index as ai, card_observation as co, networks, observation as obs
from aedyn_climb.rl.env import Match
from aedyn_climb.rl.slots import instance_at, offsets, sizes, space_size
from aedyn_climb.bots.match import MatchSetup


def _swap_enemy_harvester(card_id: str) -> dict:
    state = game.new_game(7, ("ember", "tharo"))
    copied = copy.deepcopy(state)
    copied["instances"]["p1_harvester"]["card_id"] = card_id
    return game.view(copied, 0)


def _positions(seed: int, every: int = 25, limit: int = 400) -> list[Match]:
    """Real positions from a game of first offers and random ones, spread over its length."""
    rng = np.random.default_rng(seed)
    match = Match(MatchSetup(seed=seed, harvesters=("eery", "marco"), starting_player=0, bags=None))
    found = []
    while not match.over and match.actions_taken < limit:
        if match.actions_taken % every == 0:
            frozen = copy.copy(match)
            frozen._views = {}
            found.append(frozen)
        offers = sorted(match.indices())
        match.step(offers[int(rng.integers(len(offers)))])
    return found


def test_every_harvester_looks_different() -> None:
    """The gap this encoding exists to close, and the proof that it was one."""
    harvesters = sorted(c["id"] for c in cards.card_index() if cards.is_type(c["id"], "harvester"))
    new = {h: co.encode(_swap_enemy_harvester(h)) for h in harvesters}
    for a, b in itertools.combinations(harvesters, 2):
        assert not np.array_equal(new[a], new[b]), f"{a} and {b} look the same"

    old = [obs.encode(_swap_enemy_harvester(h)) for h in ("ember", "ember_root_induced")]
    assert np.array_equal(*old), "the old encoder changed, which breaks every old checkpoint"


def test_each_slot_holds_the_card_the_action_space_means() -> None:
    names = {number: card for card, number in co.card_numbers().items()}
    hidden = range(offsets()["aedyn_top"], offsets()["aedyn_top"] + sizes()["aedyn_top"])
    checked = 0
    for match in _positions(5):
        player = match.player_to_act()
        slots = co.encode(match.view(player))[co.layout()["slots"]]
        for slot in range(space_size()):
            if slot in hidden:
                assert slots[slot] == 0, "the Aedyn is hidden and must stay hidden"
                continue
            iid = instance_at(match.state, player, slot)
            expected = match.state["instances"][iid]["card_id"] if iid else None
            assert names.get(int(slots[slot])) == expected
            checked += expected is not None
    assert checked > 100, "the positions were too empty to prove anything"


def test_hidden_cards_do_not_leak() -> None:
    """Changing what the opponent holds, or what lies in a deck, must not change the encoding."""
    state = game.new_game(7, ("ember", "tharo"))
    before = co.encode(game.view(state, 0))
    other = copy.deepcopy(state)
    for zone in (other["players"][1]["hand"], other["players"][1]["deck"],
                 other["players"][0]["deck"], other["aedyn"]):
        for iid in zone:
            other["instances"][iid]["card_id"] = "provisions_water"
    assert np.array_equal(before, co.encode(game.view(other, 0)))


def test_hidden_piles_report_their_real_size() -> None:
    state = game.new_game(7, ("ember", "tharo"))
    before = co.encode(game.view(state, 0))
    state["aedyn"] = state["aedyn"][:-8]
    after = co.encode(game.view(state, 0))
    assert np.abs(before - after).sum() == pytest.approx(8 / 80)


def test_a_model_gets_the_encoder_it_was_trained_on() -> None:
    class Model:
        def __init__(self, width: int) -> None:
            self.observation_space = np.zeros(width)

    assert networks.encoder_for_model(Model(obs.size())) is networks.PLANES
    assert networks.encoder_for_model(Model(co.size())) is networks.CARDS
    with pytest.raises(ValueError):
        networks.encoder_for_model(Model(12))


def _policy(network: str):
    pytest.importorskip("sb3_contrib")
    import torch
    from gymnasium import spaces

    torch.manual_seed(0)
    policy_class, kwargs = networks.policy_for(network)
    box = spaces.Box(-10.0, networks.CARDS.high, (co.size(),), np.float32)
    return policy_class(box, spaces.Discrete(ai.space_size()), lambda _: 1e-4, **kwargs)


def _scores(policy, row: np.ndarray) -> np.ndarray:
    import torch

    with torch.no_grad():
        features = policy.extract_features(torch.as_tensor(row[None]))
        return policy.action_net(policy.mlp_extractor.forward_actor(features))[0].numpy()


@pytest.mark.parametrize("network", ["cards", "cards-flat"])
def test_a_policy_only_plays_what_is_offered(network: str) -> None:
    policy = _policy(network)
    for match in _positions(9, every=40):
        player = match.player_to_act()
        action, _ = policy.predict(co.encode(match.view(player)),
                                   action_masks=np.array(match.mask()))
        assert int(action) in match.indices()


def test_each_rating_lands_on_the_right_index() -> None:
    """Force one layer at a time to a recognisable value and see which indices move."""
    import torch

    policy = _policy("cards")
    scorer = policy.action_net
    row = co.encode(game.view(game.new_game(7, ("ember", "tharo")), 0))
    parts = {"MOVE": scorer.pairs["WALK"].first_alone, "SUMMON": scorer.pairs["SUMMON"].first_alone,
             "STRIKE": scorer.pairs["STRIKE"].first_alone,
             "EAT_FRUIT": scorer.pairs["EAT_FRUIT"].first_alone, "ACTIVATE": scorer.activate,
             **scorer.single, **scorer.plain}
    assert set(parts) == set(ai.layout()), "a segment has no layer that rates it"
    before = _scores(policy, row)
    for name, layer in parts.items():
        with torch.no_grad():
            layer.bias += 5.0
        moved = np.nonzero(np.abs(_scores(policy, row) - before) > 1.0)[0]
        with torch.no_grad():
            layer.bias -= 5.0
        assert len(moved) and {ai.segment_of(int(i)) for i in moved} == {name}


def test_pairs_are_the_right_way_round() -> None:
    """Changing only the card in hand slot 1 must change that card's ratings most directly: its
    row of SUMMON is `slot * tiles + tile`, not `tile * slots + slot`."""
    import torch

    policy = _policy("cards")
    pair = policy.action_net.pairs["SUMMON"]
    hand, tiles = torch.zeros(1, 96, 128), torch.zeros(1, 30, 128)
    with torch.no_grad():
        flat = pair(hand, tiles).reshape(-1).clone()
        hand[0, 1] = 3.0
        changed = (pair(hand, tiles).reshape(-1) - flat).abs() > 1e-6
    assert set(torch.nonzero(changed).flatten().tolist()) == set(range(30, 60))


def test_two_copies_of_a_card_in_hand_get_the_same_rating() -> None:
    """What the old network could not promise: four Provisions are one decision, not four."""
    state = game.new_game(7, ("ember", "tharo"))
    seat = state["active_player"]
    hand = [state["instances"][i]["card_id"] for i in state["players"][seat]["hand"]]
    twins = [i for i, card in enumerate(hand) if hand.count(card) > 1][:2]
    assert len(twins) == 2
    scores = _scores(_policy("cards"), co.encode(game.view(state, seat)))
    start = ai.layout()["EAT_FRUIT"][0]
    a, b = (scores[start + slot * 30:start + slot * 30 + 30] for slot in twins)
    assert np.allclose(a, b, atol=1e-5)
