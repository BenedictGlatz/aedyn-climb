@echo off
REM ############################################################################
REM SUPERSEDED BY run_phase7.ps1, AND IT WILL NOT WORK AS WRITTEN.
REM --start-from dagger3 refuses: that checkpoint has an 8,259-float observation
REM and the threat planes took it to 8,349, so it fails on shape rather than
REM degrading. Cloning fresh is the only way in. Kept for the record.
REM ############################################################################
REM Start the Phase 7 fine-tune. Safe to run whenever the GPU is free.
REM
REM Resumable: if it stops for any reason, look in engine\data\runs\overnight\ for the
REM highest step_*.zip and restart with --start-from pointing at it, --steps set to what
REM is LEFT, and --run overnight2 so the first run's checkpoints are not overwritten.
REM
REM Watch it at http://localhost:6008/ (TensorBoard), or read engine\data\runs\overnight.log.

cd /d "%~dp0"
python -u engine\tools\train.py ^
  --run overnight ^
  --start-from engine\data\runs\dagger3\final.zip ^
  --steps 10000000 ^
  --envs 24 ^
  --baselines greedy ^
  --lr 1e-4 --lr-schedule linear ^
  --target-kl 0.02 ^
  --gamma 0.99 ^
  --snapshot-every 1000000 ^
  --device cuda ^
  > engine\data\runs\overnight.log 2>&1

echo Finished. Result in engine\data\runs\overnight\
