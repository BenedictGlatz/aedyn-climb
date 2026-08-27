"""Load a JSONL self-play run into `results.db`.

    python engine/tools/ingest_run.py engine/data/greedy.jsonl --run-id phase4-greedy \
        --policies greedy,greedy --legacy

The Phase 4 baseline is the only thing worth measuring a trained agent's change against, and a
baseline nobody can query is a baseline nobody uses. `selfplay.py` still writes JSONL; this is the
one-way door into the table.

**`--legacy` is not a convenience.** A run recorded before a rules change was played on a
different game -- the Phase 4 greedy sweep predates Q33 variant 1, which changed what every card
in the opponent's row costs and therefore what every bot could afford. Stamping it with today's
card-set hash would make it look poolable with a run it must never be pooled with, so a legacy
import is marked as such and the report warns rather than averaging.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb.analysis import results_db  # noqa: E402

DEFAULT_DB = REPO_ROOT / "engine" / "data" / "results.db"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--kind", default="selfplay")
    parser.add_argument("--policies", default="greedy,greedy",
                        help="what played seat 0 and seat 1")
    parser.add_argument("--bag", default="7/3")
    parser.add_argument("--notes", default="")
    parser.add_argument("--legacy", action="store_true",
                        help="the card set these games were played on is unrecoverable; mark it "
                             "so the report never pools this run with a current one")
    args = parser.parse_args(argv)

    first, _, second = args.policies.partition(",")
    connection = results_db.connect(args.db)
    written = results_db.ingest_jsonl(
        connection, args.path, args.run_id,
        kind=args.kind, policies=(first, second or first), bag=args.bag or None,
        notes=args.notes or ("imported before the current card set" if args.legacy else ""),
        card_set_hash="legacy-unrecoverable" if args.legacy else None,
        config={"source": str(args.path)})
    print(f"ingested {written} matches from {args.path} as run '{args.run_id}'")
    print(f"wrote {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
