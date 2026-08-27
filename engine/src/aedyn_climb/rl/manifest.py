"""What a training run leaves behind -- Q61's third question.

A checkpoint on its own is a number nobody can trace. **A balance change invalidates an agent**:
the whole point of Phase 7 is to edit `shared/cards/`, and a policy trained before that edit was
trained on a different game. An artefact that cannot say which card data produced it is worse than
no artefact, because it will be compared against one that was trained on something else.

So every run writes a manifest beside its checkpoint, and the field that matters most is
`card_set_hash`. The rest -- git sha, protocol version, seeds, the pool, the budget -- is what
makes two runs comparable, which is the whole basis of Q26's equal-budget sweep.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
CARDS_DIR = REPO_ROOT / "shared" / "cards"
PROTOCOL_DIR = REPO_ROOT / "shared" / "protocol"


def card_set_hash() -> str:
    """A content hash over every card, order-independent.

    Files are hashed by (relative path, bytes) and sorted, so the digest changes when a card
    changes and not when the filesystem hands them over in a different order. This is the number a
    balance comparison hangs on: two runs with different hashes were playing different games.
    """
    digest = hashlib.sha256()
    for path in sorted(CARDS_DIR.rglob("*.json")):
        digest.update(path.relative_to(CARDS_DIR).as_posix().encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def protocol_hash() -> str:
    """The contracts the agent was built against, including the action space itself."""
    digest = hashlib.sha256()
    for name in ("state.json", "action.json", "action_index.json", "keywords.json"):
        path = PROTOCOL_DIR / name
        if path.exists():
            digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def git_sha() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT,
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip()[:12] or "unknown"
    except Exception:  # noqa: BLE001 -- a manifest must never be the thing that fails a run
        return "unknown"


def git_dirty() -> bool:
    """Recorded rather than forbidden. Training against uncommitted card edits is a normal thing
    to do while balancing; silently forgetting that it happened is not."""
    try:
        out = subprocess.run(["git", "status", "--porcelain"], cwd=REPO_ROOT,
                             capture_output=True, text=True, timeout=10)
        return bool(out.stdout.strip())
    except Exception:  # noqa: BLE001
        return False


def build(*, run_id: str, kind: str, config: dict[str, Any],
          parent: str | None = None) -> dict[str, Any]:
    """The manifest for one run. `parent` is the checkpoint a fine-tune started from -- Q26's
    sweep is three fine-tunes off one baseline, and without this the three could not be told from
    three unrelated runs."""
    from ..legal import PROTOCOL_VERSION
    from . import action_index as ai, observation as obs

    return {
        "run_id": run_id,
        "kind": kind,
        "parent": parent,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "card_set_hash": card_set_hash(),
        "protocol_hash": protocol_hash(),
        "protocol_version": PROTOCOL_VERSION,
        "git_sha": git_sha(),
        "git_dirty": git_dirty(),
        "python": sys.version.split()[0],
        "action_space": ai.space_size(),
        "observation_size": obs.size(),
        "config": config,
    }


def write(path: Path, manifest: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return path


def read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def compatible(a: dict[str, Any], b: dict[str, Any]) -> tuple[bool, list[str]]:
    """Whether two runs may be compared, and if not, why not.

    Used by the report rather than by training: putting two agents in one table when they were
    trained on different card sets is the specific mistake this whole file exists to prevent, and
    a warning printed at the top of the table is how it gets prevented in practice.
    """
    reasons = []
    if a["card_set_hash"] != b["card_set_hash"]:
        reasons.append("different card sets")
    if a["protocol_hash"] != b["protocol_hash"]:
        reasons.append("different protocol or action space")
    if a["action_space"] != b["action_space"]:
        reasons.append("different action-space size")
    return not reasons, reasons
