# Waits for the phase7 run to finish, then spends the spare hours EVALUATING it rather than
# training 1.7M more steps -- the previous lineage went 64.0% at 10M to 64.1% at 20M, so the tail
# of a run buys almost nothing, while an evaluation is an hour you would otherwise spend awake.
#
# Two opponents on purpose. The published 64% was measured against plain `greedy`, so that is the
# only like-for-like comparison; `greedy-cautious` is what this agent actually trained against.
# 864 games each matches the sample the published number used.
#
# --device cpu is deliberate: eval_agent's own help says batch-of-one inference across many
# workers beats one GPU doing round trips.

Set-Location $PSScriptRoot
$deadline = (Get-Date).AddHours(6)

while (-not (Test-Path 'engine\data\runs\phase7\final.zip')) {
  if ((Get-Date) -gt $deadline) { 'gave up waiting for phase7' | Out-File engine\data\runs\eval.log; exit 1 }
  if (-not (Get-Process python -ErrorAction SilentlyContinue)) {
    if (-not (Test-Path 'engine\data\runs\phase7\final.zip')) {
      'training died before finishing; evaluating the newest snapshot instead' |
        Out-File engine\data\runs\eval.log
      break
    }
  }
  Start-Sleep -Seconds 60
}

$model = 'engine\data\runs\phase7\final.zip'
if (-not (Test-Path $model)) {
  $model = (Get-ChildItem engine\data\runs\phase7\step_*.zip |
            Sort-Object LastWriteTime | Select-Object -Last 1).FullName
}
"evaluating $model" | Out-File engine\data\runs\eval.log -Append

foreach ($foe in @('greedy','greedy-cautious')) {
  & python -u engine\tools\eval_agent.py `
      --model $model --opponent $foe --games 864 --swap-seats `
      --run-id "phase7-vs-$foe" --device cpu `
      --notes "10M PPO on the threat-plane observation, cloned from greedy-cautious" `
      *>> engine\data\runs\eval.log
}
'ALL EVALS DONE' | Out-File engine\data\runs\eval.log -Append