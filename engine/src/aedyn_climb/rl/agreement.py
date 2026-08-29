"""How closely a policy reproduces its teacher, on data it was never trained on.

A behaviour clone's whole job is to arrive at the starting line where greedy already stands. That
claim has a number, and until now the number did not exist: `clone_greedy.py` printed an accuracy
computed on the very batches it had just fitted, and then threw it away. Training accuracy on the
training set is the one measurement that cannot fail, and a gate that cannot fail is not a gate.

**Two numbers, because they answer different questions.**

* `exact` -- did it choose the same action? This is what the loss optimises, and on its own it
  understates a clone badly. Greedy breaks ties with a die, so with five interchangeable
  Provisions in hand the best possible student scores 20% on that decision. Collect with
  `tie_break="first"` and this becomes meaningful; collect with the die and it cannot be.
* `type` -- did it choose the same *kind* of action? Move when greedy moved, eat when greedy ate.
  Robust to the tie-break either way, and it is what says whether the policy is doing the right
  thing at all. The first measured clone scored 49.9% exact and 85.9% by type: the gap was almost
  entirely interchangeable Fruits, and the 14% that was not was concentrated in one substitution
  -- declining to eat a Fruit and moving the turn on, which is the economic failure the clone
  exists to fix.

`worst` is what to read when a gate fails: the substitutions it makes, most common first, so the
answer to "what did it get wrong" is a fact rather than a guess.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np

from . import action_index as ai


def score(policy: Any, observations: np.ndarray, actions: np.ndarray, masks: np.ndarray,
          *, device: Any, batch: int = 1024) -> dict[str, Any]:
    """Exact and by-type agreement, plus the substitutions behind the gap.

    `masks` arrives bit-packed, as `clone_greedy` stores it -- a full boolean mask per decision is
    ten thousand bytes and there are hundreds of thousands of decisions.

    The policy is asked for its **argmax under the mask**, which is how a checkpoint is evaluated
    (`eval_agent.py` runs deterministic) rather than how it is trained. Scoring a sampled action
    would measure the sampling noise as well as the policy.
    """
    import torch

    width = ai.space_size()
    exact = same_type = seen = 0
    swaps: Counter[tuple[str, str]] = Counter()
    segment = _segment_table(width)

    policy.set_training_mode(False)
    with torch.no_grad():
        for start in range(0, len(actions), batch):
            stop = start + batch
            x = torch.as_tensor(observations[start:stop], device=device)
            y = actions[start:stop]
            m = torch.as_tensor(
                np.unpackbits(masks[start:stop], axis=1)[:, :width].astype(np.bool_),
                device=device)
            logits = policy.get_distribution(x).distribution.logits
            logits = torch.where(m, logits, torch.full_like(logits, -1e8))
            chosen = logits.argmax(dim=1).cpu().numpy()

            exact += int((chosen == y).sum())
            teacher_kinds, student_kinds = segment[y], segment[chosen]
            same_type += int((teacher_kinds == student_kinds).sum())
            seen += len(y)
            for taught, took in zip(teacher_kinds[teacher_kinds != student_kinds],
                                    student_kinds[teacher_kinds != student_kinds]):
                swaps[(str(taught), str(took))] += 1

    return {
        "n": seen,
        "exact": exact / seen if seen else 0.0,
        "type": same_type / seen if seen else 0.0,
        "worst": [{"teacher": a, "student": b, "count": n, "share": n / seen}
                  for (a, b), n in swaps.most_common(8)],
    }


_SEGMENTS: np.ndarray | None = None


def _segment_table(width: int) -> np.ndarray:
    """`index -> segment name`, as one array built once.

    Calling `ai.segment_of` per decision would walk the layout hundreds of thousands of times for
    an answer that never changes. Built lazily rather than at import, because the layout reads
    `action_index.json` and a module import should not.
    """
    global _SEGMENTS
    if _SEGMENTS is None or len(_SEGMENTS) != width:
        names = np.empty(width, dtype=object)
        for name, (offset, shape) in ai.layout().items():
            size = 1
            for axis in shape:
                size *= axis
            names[offset:offset + size] = name
        _SEGMENTS = names
    return _SEGMENTS


def report(scored: dict[str, Any]) -> str:
    """The block `clone_greedy` prints and a human reads.

    The decisive line is the one to read. The two above it average over every decision as though
    they weighed the same, and the measurement that forced this whole function to exist is that
    they do not: a clone at 94.4% by type declined 47.5% of the unanswerable wins it was offered.
    """
    lines = [
        f"  held out       {scored['n']} decisions the network never saw",
        f"  exact          {100 * scored['exact']:.1f}%  (same action as the teacher)",
        f"  by type        {100 * scored['type']:.1f}%  (same KIND of action)",
    ]
    decisive = scored.get("decisive")
    if decisive:
        lines.append(f"  DECISIVE       {100 * decisive['exact']:.1f}%  exact on the "
                     f"{decisive['n']} decisions the teacher's margin says mattered")
    if scored["worst"]:
        lines.append("  what it does instead, most common first:")
        for swap in scored["worst"]:
            lines.append(f"    {swap['teacher']:<20} -> {swap['student']:<20}"
                         f" {swap['count']:>6}  ({100 * swap['share']:.1f}% of decisions)")
    return "\n".join(lines)
