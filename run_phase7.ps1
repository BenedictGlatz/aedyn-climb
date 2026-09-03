# Phase 7 training: clone from greedy-cautious on the NEW observation, then PPO.
#
# NOT a fine-tune of anything in engine\data\runs\. The observation went 8259 -> 8349 floats when
# the threat planes landed, so every earlier checkpoint refuses on shape. Cloning is the only way
# in, and the teacher is greedy-cautious because a flawless clone of plain greedy was measured to
# top out at 59.8% against it.
#
# Sized for 31 GB of RAM: --half puts the aggregate ceiling near 1,100 games and 900 leaves
# headroom. Collection runs ~1.9 games/s, so the clone is ~30 min and PPO ~43 min per million.
#
# Resumable: snapshots land every million steps in engine\data\runs\phase7\. To continue, point
# --start-from at the highest step_*.zip, set --steps to what is LEFT, and use a new --run name.

Set-Location $PSScriptRoot

$clone = @(
  'engine\tools\clone_greedy.py',
  '--run','cloned6', '--teacher','greedy-cautious',
  '--games','600', '--rounds','4', '--dagger-games','100', '--epochs','4',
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