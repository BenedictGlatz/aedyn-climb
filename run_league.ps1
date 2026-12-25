# Train a finished model further, against the bots AND frozen past versions of itself.
#
#   .\run_league.ps1 -Run league1 -From engine\data\runs\net1-cards-ppo\final.zip -Steps 2000000
#
# Then plays 1440 games against greedy. Safe to start again: a finished run is skipped.
param(
  [Parameter(Mandatory)][string]$Run,
  [Parameter(Mandatory)][string]$From,
  [int]$Steps = 2000000,
  [int]$Rollout = 128,
  [int]$Batch = 1024,
  [string]$Rate = '1e-4',
  [int]$SnapshotEvery = 500000,
  [int]$PastSelves = 3,
  # Train and evaluate without feeds that cannot be right; see rl/move_filter.py.
  [switch]$BlockWaste
)

Set-Location $PSScriptRoot
# 12 of this machine's 16 threads, inherited by everything started below. Keeps the PC usable.
(Get-Process -Id $PID).ProcessorAffinity = 0xFFF
$out = "engine\data\runs\$Run"
$filter = @(if ($BlockWaste) { '--block-wasted-feeds' })

if (-not (Test-Path "$out\final.zip")) {
  "start  train $Run  $(Get-Date -Format HH:mm)"
  # 96 games on 12 processes: see grouped_env.py for why not one process per game.
  & python -u engine\tools\train.py --run $Run --start-from $From --steps $Steps `
    --envs 96 --workers 12 --rollout $Rollout --batch $Batch --lr $Rate --lr-schedule linear `
    --baselines greedy greedy-cautious --baseline-share 0.5 --pool-checkpoints $PastSelves `
    --target-kl 0.02 --gamma 0.99 --snapshot-every $SnapshotEvery --device cuda @filter | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "training $Run failed" }
}
if (-not (Test-Path "$out\eval.txt")) {
  "start  evaluate $Run  $(Get-Date -Format HH:mm)"
  $lines = & python -u engine\tools\eval_agent.py --model "$out\final.zip" --opponent greedy `
    --games 1440 --jobs 12 --run-id $Run @filter
  if ($LASTEXITCODE -ne 0) { throw "evaluating $Run failed" }
  $lines | Out-File "$out\eval.txt" -Encoding utf8
}
"done   $Run  $(Get-Date -Format HH:mm)"
(Select-String -Path "$out\eval.txt" -Pattern 'win rate' | Select-Object -First 1).Line
