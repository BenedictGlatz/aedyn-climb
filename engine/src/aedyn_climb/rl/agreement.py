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
          *, device: Any, batch: int = 1024,
          accept: np.ndarray | None = None) -> dict[str, Any]:
    """Exact and by-type agreement, plus the substitutions behind the gap.

    `masks` arrives bit-packed, as `clone_greedy` stores it -- a full boolean mask per decision is
    ten thousand bytes and there are hundreds of thousands of decisions.

    The policy is asked for its **argmax under the mask**, which is how a checkpoint is evaluated
    (`eval_agent.py` runs deterministic) rather than how it is trained. Scoring a sampled action
    would measure the sampling noise as well as the policy.

    `accept` is the bit-packed set of actions the teacher rated equal-best, and any of them counts.
    Without it, 27.4% of decisions are scored against one arbitrary member of a tie.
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
            x = torch.as_tensor(np.asarray(observations[start:stop], dtype=np.float32),
                                device=device)
            y = actions[start:stop]
            allowed = (None if accept is None else
                       np.unpackbits(accept[start:stop], axis=1)[:, :width].astype(np.bool_))
            m = torch.as_tensor(
                np.unpackbits(masks[start:stop], axis=1)[:, :width].astype(np.bool_),
                device=device)
            logits = policy.get_distribution(x).distribution.logits
            logits = torch.where(m, logits, torch.full_like(logits, -1e8))
            chosen = logits.argmax(dim=1).cpu().numpy()

            hit = (chosen == y) if allowed is None else allowed[np.arange(len(chosen)), chosen]
            exact += int(hit.sum())
            teacher_kinds, student_kinds = segment[y], segment[chosen]
            same_type += int((teacher_kinds == student_kinds).sum())
            seen += len(y)
            wrong = teacher_kinds != student_kinds
            for taught, took in zip(teacher_kinds[wrong], student_kinds[wrong]):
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


def on_trajectories(model: Any, games: int, *, bag: dict[str, int] | None,
                    seed: int = 8100, student_drives: bool) -> dict[str, Any]:
    """Agreement measured while a game is actually played, not over stored rows.

    **This is the number that predicts the win rate, and the array-based one is not.** Four clones
    were built, agreement on the teacher's stored games went from 50% to 90% exact, and every one
    of them scored 44% against greedy. Held-out agreement could not see the difference because it
    was scoring the wrong positions.

    `student_drives` is the whole distinction:

    * False -- greedy plays and the model is asked what it would have done. This is the regime the
      clone TRAINED in, and it flatters the clone.
    * True -- the model plays and greedy is asked. This is the regime it is EVALUATED in, and its
      error rate here is what a win rate can be read off.

    A calibration exists for that reading, measured by corrupting greedy with a known error rate:
    0-10% of decisions wrong is a ~55% win rate against greedy, 20% wrong is 44.4%. `dagger1`
    measured 19% wrong here and scored 44.4%.
    """
    import numpy as np

    from .. import cards, setup as game_setup
    from ..bots.greedy_bot import GreedyBot
    from ..bots.match import MatchSetup
    from .env import Match
    from . import networks

    encode = networks.encoder_for_model(model).encode

    harvesters = game_setup.playable_harvesters()
    pairs = [(a, b) for a in harvesters for b in harvesters]
    exact = same_type = total = ties = 0
    decisive_hits = decisive = 0
    for number in range(games):
        pair = pairs[number % len(pairs)]
        bags = None if bag is None else tuple(
            game_setup.starter_bag(cards.card(h)["faction"], bag) for h in pair)
        match = Match(MatchSetup(seed=seed + number, harvesters=pair, starting_player=0,
                                 bags=bags))
        bots = (GreedyBot(number, "first"), GreedyBot(number + 7, "first"))
        while not match.over:
            player = match.player_to_act()
            view = match.view(player)
            table = match.indices()
            legal = match.legal()
            acceptable, margin = bots[player].tied_best(view, legal, player)
            # Any of the tied-best counts. Naming one of them and marking the rest wrong asks the
            # student to predict `legal_actions`' ordering, which is not in its observation -- and
            # that was 27.4% of decisions, `CHOOSE_TARGET` being tied 100% of the time.
            allowed = {i for i, e in table.items() if e in acceptable}
            envelope = acceptable[0]
            taught = next((i for i, e in table.items() if e == envelope), None)
            took, _ = model.predict(encode(view),
                                    action_masks=np.array(match.mask(), dtype=bool),
                                    deterministic=True)
            took = int(took)
            if allowed:
                hit = took in allowed
                exact += hit
                same_type += any(ai.segment_of(took) == ai.segment_of(i) for i in allowed)
                total += 1
                ties += len(allowed) > 1
                if margin >= DECISIVE:
                    decisive_hits += hit
                    decisive += 1
            match.step(took if student_drives else (taught if taught is not None else took))
    return {
        "n": total,
        "exact": exact / total if total else 0.0,
        "type": same_type / total if total else 0.0,
        "decisive": decisive_hits / decisive if decisive else None,
        "decisive_n": decisive,
        "error": 1 - (exact / total) if total else 1.0,
        "tied_share": ties / total if total else 0.0,
    }


#: Score margin above which greedy's own scoring says the decision mattered. Clears a creature
#: kill (60) and a Harvester kill (1000); ordinary play sits below it.
DECISIVE = 50.0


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
