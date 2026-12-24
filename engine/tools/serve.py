"""Run the WebSocket server from anywhere, by absolute path.

    python engine/tools/serve.py --seed 31 --harvesters ember tharo --opponent greedy

**Exactly the same server as `python -m engine.server.app`**, and every argument is passed straight
through -- this file adds no option and no behaviour of its own. What it adds is not needing to be
in the right directory: `engine` is a namespace package with no `__init__.py`, so the module form
only resolves from the repo root, and `aedyn_climb` lives under `engine/src` and needs to be on the
path as well.

That mattered the moment the client learned to start its own server. `OS.create_process` inherits
Godot's working directory, which is the PROJECT folder rather than the repo -- so the module form
failed there with "no module named engine", and the client could see only a server that never came
up. Putting both paths on `sys.path` here is the honest fix; the alternative was a client that
knew where Python's import rules put a namespace package, which is not the client's business.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
# The repo root for `engine.server`, and `engine/src` for `aedyn_climb` -- the two halves the
# module form gets from a working directory and an editable install respectively.
for entry in (REPO_ROOT, REPO_ROOT / "engine" / "src"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from engine.server.app import main  # noqa: E402  (after the path insertion)

if __name__ == "__main__":
    raise SystemExit(main())
