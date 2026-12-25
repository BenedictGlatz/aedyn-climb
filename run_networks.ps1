# Compare the three networks of engine\src\aedyn_climb\rl\networks.py on equal terms:
#   planes      what every agent until now used
#   cards-flat  also sees which card is where
#   cards       sees the cards AND rates a move from the cards and tiles it involves
#
# Each one is cloned from greedy-cautious, trained for the same number of steps against the same
# opponents, and then plays 1440 games against greedy. Only the network differs.
#
#   .\run_networks.ps1                      all three
#   .\run_networks.ps1 -Networks cards      just one
#
# Safe to stop and start again: a finished stage is skipped. A stage stopped half-way starts over.
param(
  [string[]]$Networks = @('cards', 'planes', 'cards-flat'),
  [int]$Steps = 2000000,
  [string]$Tag = 'net1'
)

Set-Location $PSScriptRoot
# 12 of this machine's 16 threads, inherited by everything started below. Keeps the PC usable.
(Get-Process -Id $PID).ProcessorAffinity = 0xFFF
$runs = 'engine\data\runs'

# Runs one stage unless its result already exists, and stops the script if the stage failed.
function Invoke-Stage([string]$Name, [string]$Result, [string[]]$Arguments) {
  if (Test-Path $Result) { "skip   $Name (already done)"; return }
  "start  $Name  $(Get-Date -Format HH:mm)"
  & python -u @Arguments | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "$Name failed" }
}

foreach ($net in $Networks) {
  $clone = "$Tag-$net-clone"; $ppo = "$Tag-$net-ppo"
  # The manifest is written last, so it is what says a clone is complete.
  Invoke-Stage $clone "$runs\$clone\manifest.json" @(
    'engine\tools\clone_greedy.py', '--run', $clone, '--network', $net,
    '--teacher', 'greedy-cautious', '--games', '350', '--rounds', '5', '--dagger-games', '140',
    '--epochs', '4', '--half', '--jobs', '12', '--device', 'cuda')
  Invoke-Stage $ppo "$runs\$ppo\final.zip" @(
    'engine\tools\train.py', '--run', $ppo, '--start-from', "$runs\$clone\final.zip",
    '--steps', $Steps, '--envs', '24', '--baselines', 'greedy', 'greedy-cautious',
    '--lr', '1e-4', '--lr-schedule', 'linear', '--target-kl', '0.02', '--gamma', '0.99',
    '--snapshot-every', '1000000', '--device', 'cuda')
  foreach ($stage in @($clone, $ppo)) {
    $log = "$runs\$stage\eval.txt"
    if (Test-Path $log) { continue }
    "start  evaluate $stage  $(Get-Date -Format HH:mm)"
    $lines = & python -u engine\tools\eval_agent.py --model "$runs\$stage\final.zip" `
      --opponent greedy --games 1440 --jobs 12 --run-id $stage
    if ($LASTEXITCODE -ne 0) { throw "evaluating $stage failed" }
    $lines | Out-File $log -Encoding utf8
  }
}

"`nRESULTS against greedy, 1440 games each (about +-2.6 points)"
foreach ($net in $Networks) {
  foreach ($stage in @("$Tag-$net-clone", "$Tag-$net-ppo")) {
    $line = Select-String -Path "$runs\$stage\eval.txt" -Pattern 'win rate' | Select-Object -First 1
    '{0,-24} {1}' -f $stage, $line.Line
  }
}
