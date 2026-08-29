"""The behaviour clone: its teacher, its held-out split, and how it is scored.

A clone exists to start PPO at greedy's level rather than forty points below it, so the only
question about one is **how closely it reproduces greedy** — and until this the answer was a
number computed on the training batches and printed to a terminal. Three things are on trial:

* the teacher can be made a **function instead of a distribution**, because greedy's random
  tie-break makes a share of the imitation target unlearnable by construction;
* the held-out split holds out **whole games**, since two decisions from one game are nearly the
  same position and splitting between them measures memorisation;
* agreement is reported as **exact and by type**, because exact alone understates a clone badly.
"""

from __future__ import annotations

import numpy as np
import pytest

from aedyn_climb import setup as game_setup
from aedyn_climb.bots.greedy_bot import GreedyBot
from aedyn_climb.bots.match import MatchSetup
from aedyn_climb.rl import action_index as ai, agreement, teacher
from aedyn_climb.rl.env import Match


def _match(seed: int = 4242) -> Match:
    pair = tuple(game_setup.playable_harvesters()[:2])
    return Match(MatchSetup(seed=seed, harvesters=pair, starting_player=0, bags=None))


# --- the teacher ---------------------------------------------------------------------------


def test_the_first_tie_break_is_a_function_of_the_position() -> None:
    """Two bots with different seeds must agree, or it is not deterministic. This is the whole
    point: a student can only be scored against a teacher that answers the same question the
    same way twice."""
    match = _match()
    legal = match.legal()
    player = match.player_to_act()

    choices = {id(GreedyBot(seed, "first")(match.view(player), legal, player))
               for seed in (1, 2, 999)}
    assert len(choices) == 1


def test_the_random_tie_break_is_still_the_default() -> None:
    """A bot used as a baseline or an opponent keeps its die. Taking the engine's first offer
    makes play an artefact of `legal_actions`' ordering, which is fine for a teacher and not for
    the published Phase 4 baseline."""
    assert GreedyBot(1).tie_break == "random"
    with pytest.raises(ValueError):
        GreedyBot(1, "lowest-index")


def test_a_deterministic_teacher_still_picks_a_best_scoring_action() -> None:
    """It must be no weaker, only more predictable. The tied actions are equal under the bot's own
    scoring, so taking the first is a free choice among equals rather than a worse one."""
    match = _match()
    player = match.player_to_act()
    view, legal = match.view(player), match.legal()
    bot = GreedyBot(7, "first")

    chosen = bot(view, legal, player)
    best = max(bot.score(view, envelope["action"], player) for envelope in legal)
    assert bot.score(view, chosen["action"], player) == best


# --- the split -----------------------------------------------------------------------------


def test_the_holdout_splits_whole_games_and_never_one_game_in_half() -> None:
    """The failure this prevents: turn 4 of a game training and turn 5 of the same game testing.
    Two nearly identical positions with the same answer, and the score reports memorisation."""
    game_of = np.repeat(np.arange(20), 10)

    train, held = teacher.split(game_of, 0.25, seed=3)

    assert len(train) + len(held) == len(game_of)
    assert not set(game_of[train]) & set(game_of[held]), "a game landed on both sides"
    assert len(set(game_of[held])) == 5


def test_a_tiny_collection_still_holds_something_out() -> None:
    """Rounding to zero would report a gate score over an empty set, which is worse than a small
    one: it would pass silently."""
    train, held = teacher.split(np.repeat(np.arange(3), 4), 0.05, seed=1)
    assert len(held) > 0 and len(train) > 0


# --- the score -----------------------------------------------------------------------------


def test_agreement_separates_the_exact_action_from_the_kind_of_action() -> None:
    """The measurement that changed the diagnosis. A clone at 49.9% exact was at 85.9% by type --
    almost all of the gap was interchangeable Fruits, which is the teacher's die and not the
    student's mistake."""
    pytest.importorskip("torch")
    import torch

    width = ai.space_size()
    move = ai.layout()["MOVE"][0]
    eat = ai.layout()["EAT_FRUIT"][0]

    # Three decisions: agrees exactly; picks a different MOVE; picks an EAT_FRUIT instead.
    taught = np.array([move, move + 1, move + 2], dtype=np.int64)
    student = np.array([move, move + 5, eat], dtype=np.int64)

    class Stub:
        """Emits a one-hot for `student`, which is what an argmax under any mask will return."""

        def set_training_mode(self, mode: bool) -> None:
            self._mode = mode

        def get_distribution(self, x):
            rows = torch.full((len(x), width), -50.0)
            for row, index in enumerate(student[: len(x)]):
                rows[row, index] = 50.0
            return type("D", (), {"distribution": type("L", (), {"logits": rows})()})()

    masks = np.packbits(np.ones((3, width), dtype=bool), axis=1)
    scored = agreement.score(Stub(), np.zeros((3, 4), dtype=np.float32), taught, masks,
                             device="cpu", batch=8)

    assert scored["n"] == 3
    assert scored["exact"] == pytest.approx(1 / 3)
    assert scored["type"] == pytest.approx(2 / 3), "two of three are still a MOVE"
    assert scored["worst"][0]["teacher"] == "MOVE"
    assert scored["worst"][0]["student"] == "EAT_FRUIT"


def test_every_index_in_the_space_names_a_segment() -> None:
    """`segment_of` is what turns a predicted index into an action kind, so a hole in it would
    silently mis-bucket a whole segment of the score."""
    for index in (0, ai.space_size() - 1, ai.layout()["BUY"][0]):
        assert ai.segment_of(index)
    with pytest.raises(ai.Unencodable):
        ai.segment_of(ai.space_size())


# --- the margin, and why it is the weight ----------------------------------------------------


def test_the_margin_is_zero_on_a_tie_and_large_on_a_kill() -> None:
    """Greedy's own opinion of what is at stake, computed anyway on the way to a decision. It is
    the natural weight for an imitation loss, and the only one available without inventing a
    second scoring function to sit beside the bot's."""
    match = _match()
    player = match.player_to_act()
    bot = GreedyBot(3, "first")

    _, margin = bot.choose(match.view(player), match.legal(), player)
    assert margin >= 0.0

    tied_only = [envelope for envelope in match.legal()
                 if bot.score(match.view(player), envelope["action"], player)
                 == max(bot.score(match.view(player), e["action"], player)
                        for e in match.legal())]
    _, tie_margin = bot.choose(match.view(player), tied_only, player)
    assert tie_margin == 0.0, "nothing to choose between means nothing is at stake"


def test_the_weight_compresses_a_thousand_point_margin_to_single_digits() -> None:
    """The failure this avoids: weighting by the raw margin makes one lethal worth a thousand
    ordinary decisions, and the gradient becomes that decision instead of including it."""
    ordinary, kill = teacher.weights(np.array([0.0, 6.0, 1000.0], dtype=np.float32), 1.0)[[0, 2]]

    assert ordinary == pytest.approx(1.0), "a tie still counts, it just does not count extra"
    assert 5.0 < kill < 10.0, "a lethal is worth several ordinary choices, not a thousand"
    assert (teacher.weights(np.array([0.0, 1000.0], dtype=np.float32), 0.0) == 1.0).all(), \
        "strength 0 is plain cross-entropy"
