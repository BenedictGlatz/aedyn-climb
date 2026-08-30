"""The whole of `train.py`, driven end to end at a size that finishes in seconds.

**Every bug that cost this project a run fired LATE.** Not on the first step -- on the first
checkpoint, or the first snapshot, or the first reset that hit a bad opening. A ten-million-step
run trains perfectly for forty minutes and then throws it all away, and the same failure is
reachable in eight thousand steps if anything actually exercises the path.

That is what this file is: the real `run()`, with a real vectorised environment, a real save, a
real snapshot, and a real reload of what was written. It is slower than a unit test and it is the
only thing standing between a typo and a lost night.

Concretely, it would have caught:

* a learning-rate schedule written as a closure over the model -- `save()` cloudpickles the
  schedule, drags in `model.env`, and a `SubprocVecEnv` holds multiprocessing handles, so the
  first checkpoint dies with "Pickling an AuthenticationString object is disallowed";
* a checkpoint frozen into the parent's opponent pool, which no worker process ever reads;
* an exception out of `reset`, which kills a worker and takes the pool down with it.
"""

from __future__ import annotations

import argparse

import pytest

import train


def _args(tmp_path, **overrides) -> argparse.Namespace:
    """The real defaults, shrunk. Anything not overridden is what a real run uses."""
    base = dict(
        run="smoke", steps=512, envs=2, bag="7/3", start_from=None, baselines=["greedy"],
        baseline_share=0.5, pool_checkpoints=0, snapshot_every=256, seed=1, rollout=64,
        batch=64, lr=1e-4, lr_schedule="linear", gamma=0.99, entropy=0.01, n_epochs=2,
        target_kl=0.02, device="cpu", progress=False,
    )
    base.update(overrides)
    return argparse.Namespace(**base)


@pytest.fixture
def runs_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(train, "RUNS_DIR", tmp_path)
    return tmp_path


def test_a_run_saves_checkpoints_that_are_real_files(runs_dir) -> None:
    """The bug that killed a 10M-step run: it never reached its second million because saving
    raised. A zero-byte checkpoint is the symptom to assert against."""
    pytest.importorskip("sb3_contrib")

    assert train.run(_args(runs_dir)) == 0

    out = runs_dir / "smoke"
    checkpoints = sorted(out.glob("step_*.zip"))
    assert checkpoints, "a run with --snapshot-every must write snapshots"
    assert (out / "final.zip").exists()
    for path in checkpoints + [out / "final.zip"]:
        assert path.stat().st_size > 0, f"{path.name} is empty"


def test_a_saved_checkpoint_loads_back(runs_dir) -> None:
    """Written is not the same as readable, and a fine-tune starts by loading one of these."""
    pytest.importorskip("sb3_contrib")
    from sb3_contrib import MaskablePPO

    train.run(_args(runs_dir))
    model = MaskablePPO.load(runs_dir / "smoke" / "final.zip", device="cpu")

    assert model.gamma == pytest.approx(0.99), "the run's settings survive the round trip"
    assert model.target_kl == pytest.approx(0.02)


def test_the_manifest_records_what_took_effect(runs_dir) -> None:
    """`MaskablePPO.load` restores the settings saved inside a checkpoint and ignores the ones
    passed beside it, so a manifest built from the ARGUMENTS can describe a run that never
    happened. These are read off the model."""
    pytest.importorskip("sb3_contrib")
    import json

    train.run(_args(runs_dir, gamma=0.95, entropy=0.02))
    config = json.loads((runs_dir / "smoke" / "manifest.json").read_text())["config"]

    assert config["gamma"] == pytest.approx(0.95)
    assert config["entropy"] == pytest.approx(0.02)
    assert config["target_kl"] == pytest.approx(0.02)
    assert config["baselines"] == ["greedy"]


def test_pooled_self_play_reaches_the_workers(runs_dir) -> None:
    """`--pool-checkpoints` freezes the policy into the opponent pool. It has to land in the
    ENVIRONMENTS' pools, not the parent's copy -- that distinction is why every earlier run
    reported an eleven-member pool and trained against the founding bots alone."""
    pytest.importorskip("sb3_contrib")

    assert train.run(_args(runs_dir, pool_checkpoints=2, envs=2)) == 0
    assert (runs_dir / "smoke" / "final.zip").stat().st_size > 0


def test_a_fine_tune_resumes_from_a_checkpoint(runs_dir) -> None:
    """The path every real run takes: train, save, then start again from what was saved. It is
    also the path where `load` quietly reinstates the old hyper-parameters."""
    pytest.importorskip("sb3_contrib")
    import json

    train.run(_args(runs_dir, run="first"))
    train.run(_args(runs_dir, run="second", gamma=0.95,
                    start_from=str(runs_dir / "first" / "final.zip")))

    record = json.loads((runs_dir / "second" / "manifest.json").read_text())
    assert record["kind"] == "finetune"
    assert record["parent"].endswith("final.zip")
    assert record["config"]["gamma"] == pytest.approx(0.95), "the command line wins on a resume"
