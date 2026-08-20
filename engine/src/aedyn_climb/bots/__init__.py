"""Bots, and the harness that makes them play.

Phase 4's job is not to play well. It is to press every button in the rules ten thousand times
and see what falls off, which is why the first bot picks uniformly at random from
`legal_actions` and knows nothing else.

A **policy** is a callable, not a class hierarchy:

    policy(view, actions, player) -> action

It is handed the *view*, never the god state, so a policy physically cannot read a hidden hand.
The legal actions come from the engine, because whether a move is legal is the engine's business
(hard rule 1) -- the policy chooses among them and never invents one.
"""

from __future__ import annotations

from .greedy_bot import GreedyBot
from .match import (Deadlock, MatchFailure, MatchRecord, MatchSetup, Stalled,
                    play_match)
from .random_bot import RandomBot

#: The policies a run can be asked for by name. Two, and they answer different questions: random
#: play finds rules holes, greedy play is the least that makes an economic measurement mean
#: anything (see `greedy_bot.py`).
POLICIES = {"random": RandomBot, "greedy": GreedyBot}

__all__ = ["RandomBot", "GreedyBot", "POLICIES", "play_match", "MatchSetup", "MatchRecord",
           "MatchFailure", "Deadlock", "Stalled"]
