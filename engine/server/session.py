"""One match, as a pure message-in / messages-out function.

**No sockets in this file, on purpose.** A `Session` takes a message and returns the messages that
should go out, so the whole server can be tested by playing a game through it with no network at
all -- and so the transport can be replaced without touching a rule. `app.py` is then a thin
adapter that reads frames off a socket and hands them here.

The engine is not wrapped so much as *guarded*. Three things happen here and nothing else:

* a seat is checked against who the engine says may act;
* an action is offered to `apply`, which is the only thing that decides whether it is legal;
* every seat is sent its own view.

Hard rule 1 is the reason the last one is a rule rather than a convenience: a client is never
handed a state it could compute an illegal move from, because it is never handed anything but its
own view and the list the engine produced.

**Setting a game up lives in `pregame.py`**, not here. Dealing a game and packing a bag are guarded
by the same clock -- nothing has happened yet -- rather than by a rule, and that guard is a
property of the session's lifetime rather than of the game.
"""

from __future__ import annotations

import logging
from typing import Any

from aedyn_climb import game, state as st
from aedyn_climb.apply import IllegalAction

from . import pregame
# Re-exported rather than merely imported: `app.py`, the tests and the protocol checks have always
# reached for these here, and moving a file is not a reason to make every caller learn a new one.
from .wire import PROTOCOL_VERSION, SEATS, envelope, error  # noqa: F401  (re-export)

State = dict[str, Any]
Message = dict[str, Any]

log = logging.getLogger("aedyn.server")


class Session:
    """A game and the two seats watching it."""

    def __init__(self, seed: int, harvesters: tuple[str, str] = ("nobb_apprentice", "bronn"),
                 starting_player: int = 0,
                 bags: tuple[list[str], list[str]] | None = None) -> None:
        self.seed = seed
        self.harvesters = harvesters
        self.starting_player = starting_player
        #: Each seat's Starter Bag, or `None` for "whatever the faction's default is". Kept
        #: because SET_BAG rebuilds the game, and rebuilding needs the OTHER seat's choice too --
        #: a bag that was only ever an argument to `new_game` would be forgotten the first time
        #: the opponent packed one.
        self.bags: list[list[str] | None] = ([None, None] if bags is None
                                             else [list(bags[0]), list(bags[1])])
        self.state: State = game.new_game(seed, harvesters, starting_player, bags)
        #: Every action applied, in order. This plus the seed is the whole game (hard rule 3), so
        #: a session can be replayed into a bug report without storing a single board.
        self.log: list[dict[str, Any]] = []
        self.joined: set[int] = set()

    # --- what a seat is shown ------------------------------------------------------------

    def legal_for(self, seat: int) -> list[dict[str, Any]]:
        """The engine's legal actions, filtered to this seat.

        Filtered rather than recomputed: `legal_actions` answers for whoever may act, and the
        other seat gets an empty list. That empty list is information -- it is how a client knows
        to wait, without deducing it from `active_player` and the chain.
        """
        return [action for action in game.legal_actions(self.state)
                if action["player"] == seat]

    def blocked_for(self, seat: int) -> list[Message]:
        """What this seat could otherwise do that a rule is withholding, and why.

        Filtered by seat exactly as `legal_for` is, and empty for the seat that may not act --
        the two lists answer the same question from opposite sides and must not disagree about
        whose turn it is.
        """
        return [action for action in game.blocked_actions(self.state)
                if action["player"] == seat]

    def state_message(self, seat: int) -> Message:
        return envelope({
            "type": "STATE",
            "state": game.view(self.state, seat),
            "legal": self.legal_for(seat),
            "blocked": self.blocked_for(seat),
        })

    def broadcast(self) -> list[tuple[int, Message]]:
        """One STATE per seat, each redacted for its own reader."""
        return [(seat, self.state_message(seat)) for seat in SEATS]

    # --- what a seat may send ------------------------------------------------------------

    def handle(self, seat: int | None, frame: Message) -> list[tuple[int, Message]]:
        """One incoming frame, and the outgoing frames it causes, as `(seat, message)` pairs.

        `seat` is who the transport believes is talking, or `None` before anyone has joined. It
        is not taken from the message body: a client that could name its own seat could act for
        the opponent, and the body is the one part of a frame an attacker controls. A returned
        pair whose seat is `None` goes back to whoever sent the frame, which is the only reply
        possible before a seat is known.
        """
        if not isinstance(frame, dict) or not isinstance(frame.get("message"), dict):
            return [(seat, error("error.bad_message"))] if seat is not None else []
        message = frame["message"]
        kind = message.get("type")

        if kind == "JOIN":
            return self._join(message)
        if seat is None or seat not in SEATS:
            return []
        if kind == "ACT":
            return self._act(seat, message)
        if kind == "SET_LOADOUT":
            return pregame.set_loadout(self, seat, message)
        if kind == "NEW_GAME":
            return pregame.new_game(self, seat, message)
        # STATE and ERROR are server-to-client. A client sending one is confused, not malicious,
        # and gets told so rather than being disconnected.
        return [(seat, error("error.bad_message"))]

    def _join(self, message: Message) -> list[tuple[int, Message]]:
        seat = message.get("seat")
        if seat not in SEATS:
            return [(None, error("error.unknown_seat"))]
        self.joined.add(seat)
        return [(seat, self.state_message(seat))]

    def _act(self, seat: int, message: Message) -> list[tuple[int, Message]]:
        action = message.get("action")
        if not isinstance(action, dict):
            return [(seat, error("error.bad_message"))]
        # A seat has to be an INT, and it is checked here rather than left to the engine to
        # stumble over. Every number Godot parses out of JSON is a float, `0.0 == 0` in Python, so
        # a float seat passes the legality comparison and then indexes `state["players"]` with a
        # float. That used to raise, and the catch-all below turned the raise into a polite error
        # -- but a guarantee that depends on which line happens to index a list first is not a
        # guarantee. Q67 proved it: rerouting one GAIN_ROOT away from `players[resolver]` was
        # enough to make a float seat sail through and mutate the game. `bool` is excluded
        # because it is an `int` subclass and `True` is not a seat.
        player = action.get("player")
        if not isinstance(player, int) or isinstance(player, bool):
            return [(seat, error("error.bad_message"))]
        if st.player_to_act(self.state) != seat:
            return [(seat, error("error.not_your_turn"))]
        try:
            self.state = game.apply(self.state, action)
        except IllegalAction:
            # The engine is the only thing that decides this, which is why the check is a caught
            # exception rather than a rule restated here.
            return [(seat, error("error.illegal_action"))]
        except Exception:
            # A well-formed action the engine cannot even evaluate -- a tile that is not a pair
            # of numbers, a seat that arrived as a float. `legal_actions` answers *legality*, not
            # *shape*, so nothing upstream of here rejects those, and letting one propagate takes
            # down the connection and ends a game somebody was playing.
            #
            # Logged with its traceback rather than swallowed: the reason for this arm is a
            # malformed client, but it is also where an engine bug would surface, and the two
            # must not look the same from the server's console. The state is untouched either
            # way -- `apply` works on a copy, so the assignment above never happened.
            log.exception("action could not be evaluated; the seat is told and the game stands")
            return [(seat, error("error.bad_message"))]
        self.log.append(action)
        return self.broadcast()

    # --- for a bug report ----------------------------------------------------------------

    def reproduction(self) -> dict[str, Any]:
        """Everything needed to play this session again: the seed, the Harvesters, who started,
        and the actions. No board, because a board is a symptom."""
        return {
            "seed": self.seed,
            "harvesters": list(self.harvesters),
            "starting_player": self.starting_player,
            # Since SET_BAG, the seed alone no longer describes the deal (Q26 said as much of
            # `replay`), so a reproduction that left the bags out would rebuild a different game.
            "bags": [list(bag) for bag in pregame.both_bags(self)],
            "actions": list(self.log),
        }
