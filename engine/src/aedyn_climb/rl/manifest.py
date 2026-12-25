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
from functools import lru_cache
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


#: The battery `rules_hash` plays. Fixed forever: changing it changes the digest for every run,
#: which would look exactly like a rules change and defeat the point. Three games, mixed
#: Harvesters, capped short enough to stay cheap and long enough to reach a Fruit and a purchase.
_RULES_BATTERY = (
    (20260820, ("nobb_apprentice", "bronn"), 0, 120),
    (161803, ("ember", "tharo"), 1, 120),
    (4242, ("marco", "ricon"), 0, 120),
)


@lru_cache(maxsize=1)
def rules_hash() -> str:
    """A fingerprint of how the game PLAYS, for Q68.

    `card_set_hash` covers the cards and nothing else, and Q67 is the case that proved it is not
    enough: it changed no card file, so the card hash was identical before and after -- while a
    Fruit had started paying the other player. Two runs either side of it look comparable and are
    not, and `balance_report` would have averaged them into one table.

    So this hashes **behaviour rather than source**. A fixed battery of seeded games is played to
    a fixed depth by a deterministic driver, and the resulting states are digested. It moves when
    play moves and stays still when a comment is reworded, which is what a hash used to REFUSE a
    comparison has to do -- a source hash would cry wolf on every refactor and be ignored inside a
    week.

    The driver always takes the engine's first offer. That is a legal game, not a sensible one,
    and it does not need to be sensible: it needs to be reproducible and to touch enough rules to
    notice a change. `legal_actions` ordering is itself part of what is being fingerprinted.
    """
    from .. import game

    digest = hashlib.sha256()
    for seed, harvesters, starting_player, depth in _RULES_BATTERY:
        state = game.new_game(seed, harvesters, starting_player)
        for _ in range(depth):
            legal = game.legal_actions(state)
            if not legal or state["winner"] is not None:
                break
            state = game.apply(state, legal[0], check=False)
        digest.update(json.dumps(state, sort_keys=True, default=str).encode("utf-8"))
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
          parent: str | None = None, observation_size: int | None = None) -> dict[str, Any]:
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
        "rules_hash": rules_hash(),
        "protocol_hash": protocol_hash(),
        "protocol_version": PROTOCOL_VERSION,
        "git_sha": git_sha(),
        "git_dirty": git_dirty(),
        "python": sys.version.split()[0],
        "action_space": ai.space_size(),
        "observation_size": obs.size() if observation_size is None else observation_size,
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
    # `.get`, not `[]`: a manifest written before Q68 has no rules hash at all, and the honest
    # answer for one of those is "unknown", which compares unequal to a known hash and refuses.
    if a.get("rules_hash") != b.get("rules_hash"):
        reasons.append("different rules")
    if a["protocol_hash"] != b["protocol_hash"]:
        reasons.append("different protocol or action space")
    if a["action_space"] != b["action_space"]:
        reasons.append("different action-space size")
    # Not a rule and not the card set, so neither hash above moves when the encoding does -- but
    # two agents that saw different features are not comparable either. Loading the checkpoint
    # itself fails loudly on the shape, which is the guard that matters; this is the one that
    # stops two RECORDED runs being put in one table.
    if a.get("observation_size") != b.get("observation_size"):
        reasons.append("different observation size")
    return not reasons, reasons
