# Phase 7 training: clone from greedy-cautious on the NEW observation, then PPO.
#
# NOT a fine-tune of anything in engine\data\runs\. The observation went 8259 -> 8349 floats when
# the threat planes landed, so every earlier checkpoint refuses on shape. Cloning is the only way
# in, and the teacher is greedy-cautious because a flawless clone of plain greedy was measured to
# top out at 59.8% against it.
#
# Sized against the AGGREGATE, not against RAM: capacity is total_games * ROWS_PER_GAME, and the
# cautious teacher makes longer games (374 rows, not the 260 reserved). A 600-game round 1 filled
# the buffer outright and left rounds 3-4 collecting nothing. 350 + 4x140 needs ~340k rows against
# a 418k capacity, and DAgger gets 62% of the collection instead of 4%.
#
# Resumable: snapshots land every million steps in engine\data\runs\phase7\. To continue, point
# --start-from at the highest step_*.zip, set --steps to what is LEFT, and use a new --run name.

Set-Location $PSScriptRoot

$clone = @(
  'engine\tools\clone_greedy.py',
  '--run','cloned6', '--teacher','greedy-cautious',
  '--games','350', '--rounds','5', '--dagger-games','140', '--epochs','4',
  '--half', '--jobs','14', '--device','cuda'
)
& python -u @clone *> engine\data\runs\cloned6.log

if (-not (Test-Path 'engine\data\runs\cloned6\final.zip')) {
  'CLONE FAILED -- see engine\data\runs\cloned6.log' | Out-File engine\data\runs\phase7.log
  exit 1
}

$train = @(
  'engine\tools\train.py',
  '--run','phase7',
  '--start-from','engine\data\runs\cloned6\final.zip',
  '--steps','10000000', '--envs','24',
  '--baselines','greedy-cautious',
  '--lr','1e-4', '--lr-schedule','linear',
  '--target-kl','0.02', '--gamma','0.99',
  '--snapshot-every','1000000', '--device','cuda'
)
& python -u @train *> engine\data\runs\phase7.log