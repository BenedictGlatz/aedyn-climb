#!/usr/bin/env bash
# An unattended run that ends with a new agent and a balance report.
#
#     bash engine/tools/overnight.sh 2>&1 | tee engine/data/runs/overnight.log
#
# **Every stage is time-boxed and no stage trusts the one before it.** A long unattended chain
# fails in the middle by default rather than by exception, and the failure that matters is the
# quiet one: a stage that produces a truncated artefact which the next stage happily reports on.
# So each stage checks that its input exists before it runs, and the script says which stages it
# skipped rather than ending with a report built on nothing.
#
# `clone_greedy.py` saves its checkpoint after EVERY DAgger round, so a clone killed by its
# timeout still leaves the best agent it had reached. That is what makes a time box safe here
# rather than merely brutal.

set -u

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO" || exit 1

RUNS="engine/data/runs"
STAMP="$(date +%m%d)"
CLONE_RUN="search-clone-$STAMP"
CLONE_CK="$RUNS/$CLONE_RUN/final.zip"
BASELINE_ID="phase7-baseline-$STAMP"
CLONE_ID="search-clone-$STAMP"
REPORTS="$RUNS/reports"
mkdir -p "$REPORTS"

TEACHER_MODEL="$RUNS/phase7/final.zip"
# value5 adds the six reach scalars (Q76). Adopted over value3 on four measurements pointing the
# same way: 1440 games 60.3% vs 56.7%, 144 games 59.0% vs 56.2%, and on critic_probe an AUC of
# 0.745 vs 0.736 with a sibling-spread ratio of 0.155 vs 0.125 -- the last is the one that matters
# to a beam, since it is the spread BETWEEN the children of one position that a search ranks.
VALUE_NET="$RUNS/value5.pt"

say() { echo ""; echo "=== $(date +%H:%M:%S) | $* ==="; }

say "overnight run starting; repo $REPO"
say "teacher $TEACHER_MODEL + $VALUE_NET"

# --- 0. the baseline eval, unless it is already in the database ------------------------------
# Guarded rather than unconditional because this may have been started by hand before the script
# was launched. Re-running it would spend twenty minutes to write the same rows twice, and a run
# id appearing under two different collections is exactly the confusion `results_db` is meant to
# prevent.
say "STAGE 0  baseline eval (skipped if already recorded)"
# **"Present" is not the same as "finished".** `eval_agent` writes its run row up front and its
# matches at the end, so a run that is still going -- or one that was killed halfway -- shows up
# in the listing with zero matches. Skipping on the name alone would build the morning's report
# on an empty run and report nothing as if it were something.
BASELINE_ROW="$(python engine/tools/balance_report.py --list 2>/dev/null | grep "$BASELINE_ID" || true)"
if [ -n "$BASELINE_ROW" ] && ! echo "$BASELINE_ROW" | grep -q "  *0 matches"; then
  echo "  $BASELINE_ID already recorded, skipping:"
  echo "    $BASELINE_ROW"
else
  timeout 5400 python -u engine/tools/eval_agent.py \
    --model "$TEACHER_MODEL" --opponent greedy --games 1440 --jobs 12 \
    --run-id "$BASELINE_ID" \
    --notes "phase7 10M checkpoint vs greedy; baseline card telemetry"
  echo "  baseline eval exit: $?"
fi

# --- 1. the baseline report ------------------------------------------------------------------
# Cheap, and it is the deliverable that does not depend on the clone working. If the clone stage
# fails outright there is still a card table to read in the morning.
say "STAGE 1  baseline balance report"
if timeout 900 python engine/tools/balance_report.py --run "$BASELINE_ID" \
      --md "$REPORTS/baseline-$STAMP.md" --html "$REPORTS/baseline-$STAMP.html"; then
  echo "  wrote $REPORTS/baseline-$STAMP.md"
else
  echo "  SKIPPED/FAILED -- is there a run called $BASELINE_ID in results.db?"
  python engine/tools/balance_report.py --list || true
fi

# --- 2. the new agent ------------------------------------------------------------------------
# Cheaper search settings than the probe uses, deliberately. The teacher is run on BOTH seats of
# every game, so its per-game cost is roughly double the probe's, and a teacher that labels 800
# games beats a better teacher that labels 200 -- a clone is bounded by its teacher's quality but
# starved by its teacher's throughput.
say "STAGE 2  cloning from the turn search (time-boxed to 8h)"
if [ ! -f "$TEACHER_MODEL" ] || [ ! -f "$VALUE_NET" ]; then
  echo "  MISSING teacher inputs; skipping"
else
  # **Sized from whole games, not from one search.** A single `plan_turn` costs 0.48s, and the
  # first sizing multiplied that by an assumed sixty searches per game and got 29 seconds. Two
  # timed games then said 440 seconds -- 0.53s per DECISION across 720-930 decisions, so the plan
  # is being re-derived far more often than once a turn. At 1,200 games and eight workers that is
  # 12.5 hours for ROUND ONE, which would have spent the night and saved no checkpoint at all.
  #
  # So: twelve workers, and the games sized from the box rather than the box from the games. At
  # 0.53s a decision and twelve workers that is about 37s of wall clock per game, so 400 + 3x120 =
  # 760 games is roughly 7.7 hours inside an 8 hour box. Round 1 has no driver and each worker
  # holds only the teacher's two networks; a DAgger round adds the student's checkpoint on top,
  # still inside memory at twelve. Why the search replans per decision is still worth finding.
  #
  # **Overrunning the box is safe and undersizing it is not.** A timeout leaves the checkpoint from
  # the last completed round on disk, so an optimistic size costs one unfinished round while a
  # pessimistic one costs hours of an idle machine. Sized to overrun slightly, on purpose.
  timeout 28800 python -u engine/tools/clone_greedy.py \
    --run "$CLONE_RUN" \
    --teacher search \
    --teacher-model "$TEACHER_MODEL" \
    --teacher-value-net "$VALUE_NET" \
    --teacher-width 12 --teacher-expand 3 --teacher-budget 2000 \
    --games 400 --rounds 4 --dagger-games 120 \
    --epochs 4 --margin-weight 3 --oversample 8 \
    --memmap --half --jobs 12
  echo "  clone stage exit: $?  (124 means the time box, not a crash --"
  echo "   the checkpoint from the last completed round is still on disk)"
fi

# --- 3. what the new agent is worth, with card telemetry -------------------------------------
say "STAGE 3  evaluating the new agent"
if [ -f "$CLONE_CK" ]; then
  timeout 5400 python -u engine/tools/eval_agent.py \
    --model "$CLONE_CK" --opponent greedy --games 1440 --jobs 12 \
    --run-id "$CLONE_ID" \
    --notes "clone taught by the turn search with the value5 evaluator"
  echo "  eval exit: $?"
else
  echo "  NO CHECKPOINT at $CLONE_CK -- stage 2 produced nothing, skipping"
fi

# --- 4. the report, and the diff that says whether anything moved ----------------------------
say "STAGE 4  balance report for the new agent"
if [ -f "$CLONE_CK" ]; then
  timeout 900 python engine/tools/balance_report.py --run "$CLONE_ID" \
    --against "$BASELINE_ID" \
    --md "$REPORTS/$CLONE_ID.md" --html "$REPORTS/$CLONE_ID.html" \
    && echo "  wrote $REPORTS/$CLONE_ID.md"
else
  echo "  skipped, no agent to report on"
fi

say "done"
echo "reports in $REPORTS:"
ls -la "$REPORTS" 2>/dev/null || true
