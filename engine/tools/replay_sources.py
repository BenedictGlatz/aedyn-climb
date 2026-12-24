"""Where a replay's game comes from, when it is not made up on the spot.

Split out of `make_replay.py` when the recorder passed the 300-line limit, along the cut the file
already had: these two answer **which game**, and everything left in the recorder answers **what a
recording of it looks like**. They are also the half with no opinion about frames, so a tool that
wants a `MatchSetup` out of a sweep can have one without importing the recorder.

Neither stores a game. Hard rule 3 means a `(seed, harvesters, starting_player, bags)` IS the
game, so a sweep's one-line record is enough to play all of it again.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb.bots.match import MatchSetup  # noqa: E402


def setup_from_db(path: Path, run_id: str, seed: int | None,
                  worst: bool) -> tuple[MatchSetup, dict[str, Any]]:
    """One match out of `results.db`, by seed or by "a game the agent lost".

    An eval run writes to the database rather than to JSONL, so `--from-run` cannot reach it. The
    setup is all that is needed to reproduce the game (hard rule 3), and the database has kept it.

    `--worst` is the analysis handle: of the games this run recorded, take a LOSS -- the longest
    one, because a long loss is a game that was playable rather than one decided by the opening.
    Watching what a policy does in games it wins says less than watching what it does in the ones
    it throws away.
    """
    from aedyn_climb.analysis import results_db

    connection = results_db.connect(path)
    if seed is not None:
        rows = connection.execute(
            "SELECT * FROM matches WHERE run_id = ? AND seed = ?", (run_id, seed)).fetchall()
    elif worst:
        rows = connection.execute(
            "SELECT * FROM matches WHERE run_id = ? AND winner IS NOT NULL"
            " ORDER BY turns DESC", (run_id,)).fetchall()
    else:
        rows = connection.execute(
            "SELECT * FROM matches WHERE run_id = ? ORDER BY match_id", (run_id,)).fetchall()
    if not rows:
        raise SystemExit(f"{path}: no matches for run {run_id}")
    row = rows[0]
    total = connection.execute(
        "SELECT COUNT(*) c FROM matches WHERE run_id = ?", (run_id,)).fetchone()["c"]
    setup = MatchSetup(seed=row["seed"],
                       harvesters=(row["harvester0"], row["harvester1"]),
                       starting_player=row["starting_player"])
    return setup, {"run": run_id, "index": row["match_id"] + 1, "total": total,
                   "winner": row["winner"], "turns": row["turns"]}


def setup_from_run(path: Path, seed: int) -> tuple[MatchSetup, dict[str, Any]]:
    """The setup of one match out of a sweep's `.jsonl`, found by its seed, and where in the sweep
    it was.

    The **where** is the half that is new, and it is what makes a shelf of replays answerable
    rather than merely full: a game is `#4213 of 10000` in a named run, so two recordings can be
    compared knowing which sweep each came from. It is deliberately an INDEX and a filename rather
    than a claim about strength -- see the note in the module docstring about what does and does
    not measure progress.
    """
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for index, line in enumerate(lines):
        record = json.loads(line)
        found = record.get("setup", record)
        if found.get("seed") != seed:
            continue
        bags = found.get("bags")
        setup = MatchSetup(
            seed=found["seed"],
            harvesters=(found["harvesters"][0], found["harvesters"][1]),
            starting_player=found.get("starting_player", 0),
            bags=None if bags is None else (list(bags[0]), list(bags[1])),
        )
        return setup, {"run": path.name, "index": index + 1, "total": len(lines)}
    raise SystemExit(f"{path}: no match with seed {seed}")
