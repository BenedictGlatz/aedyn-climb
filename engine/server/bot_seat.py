"""A seat played by a policy, so a player can face the greedy bot without a second person.

**This is server work, not client work, and roadmap step 11 said so before it was built**: the
server acts for the empty seat on its turn. Nothing here decides anything -- it picks from the
list `Session` already produced and hands it back through the same `handle` a socket would, so a
bot and a person reach the engine by exactly one route. A client cannot tell the difference, which
is the property that makes this cheap.

The policy contract is `aedyn_climb.bots`' own: `policy(view, actions, player) -> action`, handed
the *view* rather than the state, so a bot seat physically cannot read the hidden hand across the
table (see `bots/__init__.py`). `POLICIES` is where the names come from, and it is what the client
is told in `SERVER_INFO` -- so the Phase 6 agent becomes an opponent by being registered there and
nothing in this file or in the client changes.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from aedyn_climb import game, state as st

from .session import Message, Session

log = logging.getLogger("aedyn.server")

#: Actions one bot seat may take before its turn is called a loop. Generous -- a real turn is a
#: handful of actions -- because it exists to stop a broken policy spinning the event loop
#: forever, not to cut a long turn short. `bots.match` caps a whole match for the same reason.
TURN_ACTION_CAP = 200


class BotSeat:
    """One seat, played by a policy."""

    def __init__(self, seat: int, policy: Callable[..., Any],
                 action_cap: int = TURN_ACTION_CAP) -> None:
        self.seat = seat
        self.policy = policy
        self.action_cap = action_cap

    def owes_moves(self, session: Session) -> bool:
        return st.player_to_act(session.state) == self.seat

    def take_turns(self, session: Session) -> list[tuple[int, Message]]:
        """Act until it is somebody else's move, and report the position that leaves.

        **One broadcast, not one per action.** Every intermediate state would arrive in the same
        burst and flash past unread, so sending them would be traffic pretending to be animation.
        Pacing a bot's moves so they can be watched is a real feature and a separate question --
        it needs the client to hold a queue, which is the first piece of client-side game state
        and therefore not something to add by accident.
        """
        taken = 0
        while self.owes_moves(session):
            if taken >= self.action_cap:
                # A policy that cannot end its own turn. The game is left exactly where it stands
                # and both seats are told, because a stuck bot must look stuck rather than look
                # like a server that has gone quiet.
                log.error("bot seat %d took %d actions without ending its turn", self.seat, taken)
                break
            offered = session.legal_for(self.seat)
            if not offered:
                # The engine says it is this seat's move and offers nothing to make. That is an
                # engine bug rather than a bot one, so it is logged as itself.
                log.error("bot seat %d has the move and no legal action", self.seat)
                break
            chosen = self.policy(game.view(session.state, self.seat), offered, self.seat)
            replies = session.handle(self.seat, {"message": {"type": "ACT", "action": chosen}})
            taken += 1
            if _was_refused(replies):
                # The policy returned something the engine would not take. Logged with the seat,
                # because the alternative is a turn that silently never advances.
                log.error("bot seat %d offered an action the engine refused", self.seat)
                break
        return session.broadcast()


def _was_refused(replies: list[tuple[int, Message]]) -> bool:
    return any(message["message"].get("type") == "ERROR" for _, message in replies)


def policy_named(name: str, seed: int) -> Callable[..., Any]:
    """Build one policy by name, or raise `KeyError` with the names that do exist.

    Imported here rather than at module scope so that `session.py` and the protocol tests never
    pull the bots in, and so an RL policy added to `POLICIES` in Phase 6 needs no change here.
    """
    from aedyn_climb.bots import POLICIES

    if name not in POLICIES:
        raise KeyError(f"no policy named {name!r}; have {sorted(POLICIES)}")
    return POLICIES[name](seed)


def policy_names() -> list[str]:
    """What this server can offer as an opponent. Sent to the client in `SERVER_INFO`, so the menu
    lists what exists rather than what somebody typed into GDScript."""
    from aedyn_climb.bots import POLICIES

    return sorted(POLICIES)


def seats_for(opponent: dict[str, Any] | None, asking_seat: int | None,
              seed: int) -> dict[int, "BotSeat"]:
    """Read a NEW_GAME's `opponent` block into the bot seats a table should hold.

    Empty for a human opponent, which is every multiplayer case at once -- hotseat, a second
    window and another machine are one thing to this server and always have been.

    **The policy is seeded off the game's own seed**, the same scheme `make_replay.py` and
    `watch_game.py` use, so a game played against the bot replays exactly from the numbers
    `Session.reproduction()` already writes down. A bot with a clock-seeded generator would make
    hard rule 3 quietly untrue of every game anybody played against it.

    Raises `KeyError` for a policy this server does not have, which the caller turns into
    `error.unknown_policy`.
    """
    if not isinstance(opponent, dict) or opponent.get("kind") != "bot":
        return {}
    seat = opponent.get("seat")
    if seat not in (0, 1):
        # The seat the asking client is not in. A client that joined nothing yet gets seat 1,
        # which is the seat a single player leaves empty.
        seat = 1 if asking_seat in (None, 0) else 0
    name = opponent.get("policy")
    if not isinstance(name, str):
        raise KeyError("a bot opponent must name a policy")
    return {seat: BotSeat(seat, policy_named(name, seed * 2 + seat))}
