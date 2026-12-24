"""The engine over a socket.

Two files and a hard line between them. `session.py` is a game as a pure message-in/messages-out
function with no network in it; `app.py` is a WebSocket adapter with no rules in it. The line is
what makes the protocol testable without opening a port, and it is the same split the text
renderer used -- render, then choose -- one layer further out.

`websockets` is an optional dependency and only `app.py` needs it.
"""

from __future__ import annotations

from .session import PROTOCOL_VERSION, SEATS, Session, envelope, error

__all__ = ["Session", "envelope", "error", "PROTOCOL_VERSION", "SEATS"]
