"""One match, as a pure message-in / messages-out function.

**No sockets in this file, on purpose.** A `Session` takes a message and returns the messages that
should go out, so the whole server can be tested by playing a game through it with no network at
all -- and so the transport can be replaced without touching a rule. `app.py` is then a thin
adapter that reads frames off a socket and hands them here.

The engine is not wrapped so much as *guarded*. Three things happen here and nothing else:

* a seat is checked against who the engine says may act;
* a new game is dealt from a setup the client chose, before anybody has acted;
* a Starter Bag is offered to the engine's own `check_bag`, before anybody has acted;
* an action is offered to `apply`, which is the only thing that decides whether it is legal;
* every seat is sent its own view.

Hard rule 1 is the reason the last one is a rule rather than a convenience: a client is never
handed a state it could compute an illegal move from, because it is never handed anything but its
own view and the list the engine produced.
"""

from __future__ import annotations

import logging
import random
from typing import Any

from aedyn_climb import cards, game, setup, state as st
from aedyn_climb.apply import IllegalAction

State = dict[str, Any]
Message = dict[str, Any]

log = logging.getLogger("aedyn.server")

PROTOCOL_VERSION = "2.8"

SEATS = (0, 1)


def envelope(message: Message) -> Message:
    """Wrap one message for the wire. The version rides on every frame rather than being agreed
    once at connect: a reconnect against a redeployed server is exactly when a mismatch matters,
    and a handshake would have been over long before."""
    return {"protocol_version": PROTOCOL_VERSION, "message": message}


def error(reason: str) -> Message:
    """A refusal, as a locale key. The server never writes a sentence -- see `message.json`."""
    return envelope({"type": "ERROR", "reason": reason})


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
        if kind == "SET_BAG":
            return self._set_bag(seat, message)
        if kind == "NEW_GAME":
            return self._new_game(seat, message)
        # STATE and ERROR are server-to-client. A client sending one is confused, not malicious,
        # and gets told so rather than being disconnected.
        return [(seat, error("error.bad_message"))]

    def _join(self, message: Message) -> list[tuple[int, Message]]:
        seat = message.get("seat")
        if seat not in SEATS:
            return [(None, error("error.unknown_seat"))]
        self.joined.add(seat)
        return [(seat, self.state_message(seat))]

    def _new_game(self, seat: int, message: Message) -> list[tuple[int, Message]]:
        """Deal a new game with a setup the client chose.

        **Added with 2.8, because the client grew a menu.** Everything here used to be a server
        command line, which is why the only way to face a different Harvester was to restart the
        process. Nothing about a rule moved: `game.new_game` builds the game exactly as `__init__`
        does, and the guard is the same one `_set_bag` has -- refused once anybody has acted, so
        one seat cannot pull a game out from under the other mid-play.

        `opponent` is deliberately NOT read here. Whether the empty seat is a person or a policy
        is a property of the table rather than of the game, the engine cannot tell the difference,
        and `app.py` is the file that knows a seat can have somebody behind it.
        """
        if self.log:
            return [(seat, error("error.game_begun"))]
        harvesters = message.get("harvesters")
        if (not isinstance(harvesters, list) or len(harvesters) != len(SEATS)
                or not all(isinstance(one, str) for one in harvesters)):
            return [(seat, error("error.bad_message"))]
        # Checked before anything is rebuilt: a Harvester that does not exist would otherwise
        # raise out of `new_game` and take the connection with it, ending a game for a seat that
        # did nothing wrong. `playable_harvesters` rather than "is a Harvester card", because the
        # transformed forms are Harvesters and dealing one would start a game mid-transformation.
        playable = setup.playable_harvesters()
        if any(one not in playable for one in harvesters):
            return [(seat, error("error.unknown_harvester"))]
        starting_player = message.get("starting_player", 0)
        if starting_player not in SEATS:
            return [(seat, error("error.bad_message"))]
        seed = message.get("seed")
        if seed is None:
            # A client that does not name a seed is not made to invent randomness, and the number
            # is kept rather than discarded: `reproduction()` is what turns a game somebody was
            # playing into a bug report, and it is worthless if the seed was never written down.
            seed = random.randrange(1, 2 ** 31)
        if not isinstance(seed, int) or isinstance(seed, bool):
            return [(seat, error("error.bad_message"))]

        self.seed = seed
        self.harvesters = (harvesters[0], harvesters[1])
        self.starting_player = starting_player
        # Both bags forgotten rather than carried over: a bag is checked against the faction of
        # the Harvester it was packed for, and the Harvesters have just changed.
        self.bags = [None, None]
        self.state = game.new_game(self.seed, self.harvesters, self.starting_player, None)
        return self.broadcast()

    def _set_bag(self, seat: int, message: Message) -> list[tuple[int, Message]]:
        """Pack a seat's Starter Bag and deal the game again.

        **Rebuilt rather than edited.** A bag is shuffled during setup, so changing one after the
        fact would mean reaching into a shuffled pile and putting cards back -- and the seed would
        no longer describe the game. `new_game` from the same seed with the new bags is exact, and
        it is only free because nothing has happened yet, which is precisely the condition below.

        The engine decides whether the bag is allowed (`setup.check_bag`); this method decides
        only *when* one may be sent, which is a property of the session rather than of the rules.
        """
        if self.log:
            # A bag is what you bring to the table. Refused rather than queued for a next game,
            # because there is no next game in a session and a queue would be a promise this
            # cannot keep.
            return [(seat, error("error.game_begun"))]
        bag = message.get("bag")
        faction = cards.card(self.harvesters[seat])["faction"]
        # Handed over as it arrived, malformed or not: `check_bag` tells a bag of the wrong SHAPE
        # from a bag of the wrong SIZE, and flattening one into the other here would report a
        # client bug as a rules refusal.
        refusal = setup.check_bag(faction, bag)
        if refusal is not None:
            return [(seat, error(refusal))]

        self.bags[seat] = list(bag)
        self.state = game.new_game(self.seed, self.harvesters, self.starting_player,
                                   self._both_bags())
        # Both seats, because the deal changed for both: the bags are shuffled off one generator
        # in player order, so seat 1's opening hand is not what it was before seat 0 repacked.
        return self.broadcast()

    def _both_bags(self) -> tuple[list[str], list[str]]:
        """Both bags with the defaults filled in, which is the shape `new_game` wants. A seat that
        never packed one gets its faction's 7/3, so one player customising does not silently move
        the other."""
        return tuple(  # type: ignore[return-value]
            bag if bag is not None
            else setup.starter_bag(cards.card(self.harvesters[seat])["faction"])
            for seat, bag in enumerate(self.bags))

    def _act(self, seat: int, message: Message) -> list[tuple[int, Message]]:
        action = message.get("action")
        if not isinstance(action, dict):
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
            "bags": [list(bag) for bag in self._both_bags()],
            "actions": list(self.log),
        }
