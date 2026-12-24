"""The messages a seat may send only before anybody has acted.

**These three are guarded by the same clock rather than by a rule.** `self.log` being empty is a
property of the session's lifetime, not of the game -- the engine has no opinion about when a bag
is packed, only about what a bag may hold -- so the guard lives here beside the messages it guards
rather than in `session.py` among the things that answer to the rules.

Written as functions over a `Session` rather than as methods on one so that `session.py` imports
this and never the reverse. The engine still decides everything it is asked: `setup.check_bag` says
whether a bag is legal, `setup.playable_harvesters` says which Harvesters may be dealt, and
`game.new_game` builds the game. What is decided here is only *when* one may be sent.
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING, Any

from aedyn_climb import cards, game, setup

from .wire import SEATS, error

if TYPE_CHECKING:  # imported for the type alone; at runtime this would be a circular import
    from .session import Session

Message = dict[str, Any]
Outgoing = list[tuple[int, Message]]


def new_game(session: Session, seat: int, message: Message) -> Outgoing:
    """Deal a new game with a setup the client chose.

    **Added with 2.8, because the client grew a menu.** Everything here used to be a server command
    line, which is why the only way to face a different Harvester was to restart the process.
    Nothing about a rule moved: `game.new_game` builds the game exactly as `Session.__init__` does,
    and the guard is the same one `set_bag` has -- refused once anybody has acted, so one seat
    cannot pull a game out from under the other mid-play.

    `opponent` is deliberately NOT read here. Whether the empty seat is a person or a policy is a
    property of the table rather than of the game, the engine cannot tell the difference, and
    `app.py` is the file that knows a seat can have somebody behind it.
    """
    if session.log:
        return [(seat, error("error.game_begun"))]
    harvesters = message.get("harvesters")
    if (not isinstance(harvesters, list) or len(harvesters) != len(SEATS)
            or not all(isinstance(one, str) for one in harvesters)):
        return [(seat, error("error.bad_message"))]
    # Checked before anything is rebuilt: a Harvester that does not exist would otherwise raise out
    # of `new_game` and take the connection with it, ending a game for a seat that did nothing
    # wrong. `playable_harvesters` rather than "is a Harvester card", because the transformed forms
    # are Harvesters and dealing one would start a game mid-transformation.
    playable = setup.playable_harvesters()
    if any(one not in playable for one in harvesters):
        return [(seat, error("error.unknown_harvester"))]
    starting_player = message.get("starting_player", 0)
    if starting_player not in SEATS:
        return [(seat, error("error.bad_message"))]
    seed = message.get("seed")
    if seed is None:
        # A client that does not name a seed is not made to invent randomness, and the number is
        # kept rather than discarded: `reproduction()` is what turns a game somebody was playing
        # into a bug report, and it is worthless if the seed was never written down.
        seed = random.randrange(1, 2 ** 31)
    if not isinstance(seed, int) or isinstance(seed, bool):
        return [(seat, error("error.bad_message"))]

    session.seed = seed
    session.harvesters = (harvesters[0], harvesters[1])
    session.starting_player = starting_player
    # Both bags forgotten rather than carried over: a bag is checked against the faction of the
    # Harvester it was packed for, and the Harvesters have just changed.
    session.bags = [None, None]
    session.state = game.new_game(session.seed, session.harvesters, session.starting_player, None)
    return session.broadcast()


def set_loadout(session: Session, seat: int, message: Message) -> Outgoing:
    """What a seat is bringing: its Harvester and the bag packed for it, and deal the game again.

    **The two arrive together because they are one choice.** This replaced SET_BAG in 2.9. A bag is
    packed against its Harvester's faction, so sending them apart made the order matter -- a bag was
    checked against whichever Harvester happened to be seated when it landed, which is a race no
    player could see. Together, the bag below is checked against the Harvester in the same message
    and there is no window in which the pair disagree.

    **Rebuilt rather than edited.** A bag is shuffled during setup, so changing one after the fact
    would mean reaching into a shuffled pile and putting cards back -- and the seed would no longer
    describe the game. `new_game` from the same seed with the new pair is exact, and it is only free
    because nothing has happened yet, which is precisely the condition below.
    """
    if session.log:
        # A bag is what you bring to the table. Refused rather than queued for a next game, because
        # there is no next game in a session and a queue would be a promise this cannot keep.
        return [(seat, error("error.game_begun"))]
    harvester = message.get("harvester")
    if not isinstance(harvester, str):
        return [(seat, error("error.bad_message"))]
    # The same list, and the same reason, as `new_game`: the transformed forms are Harvesters, and
    # dealing one would start a game mid-transformation.
    if harvester not in setup.playable_harvesters():
        return [(seat, error("error.unknown_harvester"))]
    bag = message.get("bag")
    # Checked against the Harvester ARRIVING, never the one currently seated -- that is the whole
    # point of the pair travelling together. Handed over as it arrived, malformed or not:
    # `check_bag` tells a bag of the wrong SHAPE from one of the wrong SIZE, and flattening one into
    # the other here would report a client bug as a rules refusal.
    refusal = setup.check_bag(cards.card(harvester)["faction"], bag)
    if refusal is not None:
        return [(seat, error(refusal))]

    # Rebuilt as a tuple rather than mutated in place, the move `new_game` makes too, so everything
    # downstream that reads `harvesters` keeps getting the shape it was written against.
    chosen = list(session.harvesters)
    chosen[seat] = harvester
    session.harvesters = (chosen[0], chosen[1])
    # The OTHER seat's bag is deliberately untouched. It was packed for a Harvester nobody moved,
    # and forgetting it here -- as `new_game` forgets both -- would throw away somebody else's work
    # because this seat changed its mind.
    session.bags[seat] = list(bag)
    session.state = game.new_game(session.seed, session.harvesters, session.starting_player,
                                  both_bags(session))
    # Both seats, because the deal changed for both: the bags are shuffled off one generator in
    # player order, so seat 1's opening hand is not what it was before seat 0 repacked.
    return session.broadcast()


def both_bags(session: Session) -> tuple[list[str], list[str]]:
    """Both bags with the defaults filled in, which is the shape `new_game` wants. A seat that never
    packed one gets its faction's 7/3, so one player customising does not silently move the
    other."""
    return tuple(  # type: ignore[return-value]
        bag if bag is not None
        else setup.starter_bag(cards.card(session.harvesters[seat])["faction"])
        for seat, bag in enumerate(session.bags))
