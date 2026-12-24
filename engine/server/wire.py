"""What every frame is wrapped in, and what a refusal looks like.

Split out of `session.py` so that `pregame.py` can build a message without importing the session it
is handed -- the two would otherwise import each other. Nothing here knows about a game, a seat or
a socket; it is the envelope and nothing else.
"""

from __future__ import annotations

from typing import Any

Message = dict[str, Any]

PROTOCOL_VERSION = "2.10"

SEATS = (0, 1)


def envelope(message: Message) -> Message:
    """Wrap one message for the wire. The version rides on every frame rather than being agreed
    once at connect: a reconnect against a redeployed server is exactly when a mismatch matters,
    and a handshake would have been over long before."""
    return {"protocol_version": PROTOCOL_VERSION, "message": message}


def error(reason: str) -> Message:
    """A refusal, as a locale key. The server never writes a sentence -- see `message.json`."""
    return envelope({"type": "ERROR", "reason": reason})
