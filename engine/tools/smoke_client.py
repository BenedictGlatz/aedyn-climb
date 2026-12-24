"""Connect to the server, JOIN, and print the STATE. The transport, proved.

    python engine/tools/smoke_client.py --validate
    python engine/tools/smoke_client.py --seat 1

The first thing in Phase 5 that speaks to `engine/server/app.py` over a real socket, and
deliberately the *only* thing until it works -- a GDScript client that cannot connect gives no
clue whether the fault is in the socket, the envelope, or the engine, and this file removes two of
those three from the question.

It imports **nothing from `aedyn_climb`**. That is the point: it proves the wire rather than the
engine, so a green run here means a Godot client is talking to something that already works.

**Seat 1 correctly prints a legal count of 0.** `Session.legal_for` filters to the seat the engine
is asking, and the seat that may not act gets an empty list -- that emptiness is how a client knows
to wait, not a bug. Only seat 0 acts on the opening turn.

Exit codes, so this is usable from a script: 0 a STATE arrived, 1 nothing arrived in time,
2 the server speaks a different protocol version, 3 the server replied ERROR.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOL_DIR = REPO_ROOT / "shared" / "protocol"

Frame = dict[str, Any]

EXIT_OK = 0
EXIT_SILENT = 1
EXIT_VERSION = 2
EXIT_ERROR = 3


def _message_schema() -> dict[str, Any]:
    return json.loads((PROTOCOL_DIR / "message.json").read_text(encoding="utf-8"))


def expected_version() -> str:
    """The protocol version, read from the contract rather than written down again here.

    A literal `"2.2"` in this file would be a fourth place the version lives, and the whole reason
    every frame carries the version is so that exactly one place decides what it is.
    """
    return _message_schema()["properties"]["protocol_version"]["const"]


def join_frame(seat: int) -> Frame:
    return {"protocol_version": expected_version(), "message": {"type": "JOIN", "seat": seat}}


def _validate(frame: Frame) -> list[str]:
    """The received frame against `message.json`. Turns "the transport works" into "the transport
    obeys the contract", which is the more useful thing to know before writing a client."""
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(_message_schema())
    return [f"{list(e.absolute_path)}: {e.message}" for e in validator.iter_errors(frame)]


def report(frame: Frame, validate: bool) -> int:
    """Print what came back, and say what it means. Returns the process exit code."""
    if validate:
        for problem in _validate(frame):
            print(f"SCHEMA: {problem}")

    theirs = frame.get("protocol_version")
    if theirs != expected_version():
        print(f"protocol mismatch: server speaks {theirs!r}, we speak {expected_version()!r}")
        return EXIT_VERSION

    message = frame.get("message", {})
    kind = message.get("type")
    if kind == "ERROR":
        # A locale key, never a sentence -- the server owns no prose, so neither does this.
        print(f"ERROR: {message.get('reason')}")
        return EXIT_ERROR
    if kind != "STATE":
        print(f"unexpected message type: {kind!r}")
        return EXIT_ERROR

    state = message["state"]
    print(json.dumps(state, indent=2))
    print()
    print(f"perspective : {state['perspective']}")
    print(f"instances   : {len(state['instances'])}")
    print(f"legal       : {len(message['legal'])}")
    return EXIT_OK


async def smoke(url: str, seat: int, timeout: float, validate: bool) -> int:
    import websockets  # the one dependency, and the reason this file is not a test

    async with websockets.connect(url) as socket:
        await socket.send(json.dumps(join_frame(seat)))
        try:
            raw = await asyncio.wait_for(socket.recv(), timeout)
        except asyncio.TimeoutError:
            print(f"nothing arrived within {timeout}s")
            return EXIT_SILENT
    return report(json.loads(raw), validate)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="ws://127.0.0.1:8765")
    parser.add_argument("--seat", type=int, default=0, choices=(0, 1))
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--validate", action="store_true",
                        help="check the received frame against shared/protocol/message.json")
    args = parser.parse_args(argv)

    try:
        return asyncio.run(smoke(args.url, args.seat, args.timeout, args.validate))
    except OSError as failure:
        print(f"could not connect to {args.url}: {failure}")
        return EXIT_SILENT


if __name__ == "__main__":
    raise SystemExit(main())
