#!/usr/bin/env bash
# One variable against last night: --oversample 8 -> 1. Everything else is byte-identical to
# STAGE 2/3 of overnight.sh, so a win-rate difference can be attributed to the duplication and
# to nothing else.
#
# Why this is the suspect. `--oversample 8` and `--decisive` were tuned together for GREEDY labels,
# where a decisive decision meant a 1000-point kill and such rows were 0.13% of the set; repeating
# them eight times was a nudge. The search teacher's margins are critic values and the threshold is
# 0.25, which selects 18% of decisions -- so the same multiplier stops being a nudge and becomes
# the training distribution: 63.8% of what the student saw was 18% of the positions, repeated.
set -u
cd "$(dirname "$0")/../.."
RUNS=engine/data/runs
RUN=clone-oversample1-0909

echo "=== $(date +%H:%M:%S) | cloning with --oversample 1 ==="
timeout 28800 python -u engine/tools/clone_greedy.py \
  --run "$RUN" \
  --teacher search \
  --teacher-model "$RUNS/phase7/final.zip" \
  --teacher-value-net "$RUNS/value5.pt" \
  --teacher-width 12 --teacher-expand 3 --teacher-budget 2000 \
  --games 400 --rounds 4 --dagger-games 120 \
  --epochs 4 --margin-weight 3 --oversample 1 \
  --memmap --half --jobs 12
echo "  clone exit: $?  (124 is the time box, not a crash)"

if [ -f "$RUNS/$RUN/final.zip" ]; then
  echo "=== $(date +%H:%M:%S) | evaluating ==="
  timeout 5400 python -u engine/tools/eval_agent.py \
    --model "$RUNS/$RUN/final.zip" --opponent greedy --games 1440 --jobs 12 \
    --run-id "$RUN" \
    --notes "search-taught clone, oversample 1; everything else as search-clone-0909"
else
  echo "  no checkpoint written; nothing to evaluate"
fi
echo "=== $(date +%H:%M:%S) | done ==="
