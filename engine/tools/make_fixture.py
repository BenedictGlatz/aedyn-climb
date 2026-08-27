"""Turn a state into the `{state, legal}` document `godot --path client -- --fixture=` loads.

    python engine/tools/make_fixture.py shared/protocol/examples/state_strike_response.json
    python engine/tools/make_fixture.py shared/protocol/examples/state_order_triggers.json

Step 10's done-condition is that both windows in the Phase 2 fixtures are **reachable by hand**,
and those fixtures are god-perspective states: they carry no `legal`, and a client is only ever
handed the two together. So this is the missing half -- it redacts the state to the seat that has
to answer and asks the engine what that seat may say, which is exactly what a STATE message
carries.

**The seat is the one being asked, not seat 0.** A RESPOND window belongs to whichever player was
offered it, and `state.pending.decision.player` says who that is; falling back to `active_player`
covers a position with no question open. Handing the fixture to the other seat would show a
correct board with an empty `legal`, which looks precisely like a broken client.

The output is not tracked. It is a build product of an example and the engine, and regenerating it
is one command -- a checked-in copy would be one more thing to keep in step, which is the drift
this repo keeps paying for.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import legal_actions, view  # noqa: E402

State = dict[str, Any]

#: Where a fixture lands when `-o` is not given. Under the Godot project so `--fixture=` can name
#: it with a short relative path, and gitignored there for the reason in the module docstring.
DEFAULT_DIR = REPO_ROOT / "client" / "fixtures"


def fixture(state: State, seat: int | None = None) -> dict[str, Any]:
    """The two halves of a STATE message, for the seat that is being asked."""
    if seat is None:
        seat = asked_seat(state)
    return {"state": view(state, seat), "legal": legal_actions(state)}


def asked_seat(state: State) -> int:
    """Whose answer the position is waiting on. The open decision names a player outright; with
    none open it is the active player's turn to move."""
    decision = state["pending"]["decision"]
    if decision is not None:
        return int(decision["player"])
    return int(state["active_player"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path, help="a state document, god perspective")
    parser.add_argument("-o", "--out", type=Path, default=None,
                        help="where to write it (default: client/fixtures/<source name>)")
    parser.add_argument("--seat", type=int, default=None,
                        help="force the seat (default: the one being asked)")
    args = parser.parse_args(argv)

    state = json.loads(args.source.read_text(encoding="utf-8"))
    if state.get("perspective") != "god":
        parser.error("expects a god-perspective state: a view has already been redacted")

    out = args.out or DEFAULT_DIR / args.source.name
    out.parent.mkdir(parents=True, exist_ok=True)
    built = fixture(state, args.seat)
    out.write_text(json.dumps(built, indent=1) + "\n", encoding="utf-8")
    print(f"{out}: seat {built['state']['perspective']}, {len(built['legal'])} legal actions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
