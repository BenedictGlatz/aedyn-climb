"""Fitting a cloned policy: the supervised loop, and which rows it sees.

Split out of `clone_greedy.py` to keep that file under the 300-line limit -- it orchestrates a run
(collect, fit, score, checkpoint, manifest) and this is the one step that is pure training. The
split is where the seam already was.

**The interesting decision here is not the loop, it is `_with_decisive_repeated`.** An unanswerable
win is about 0.13% of decisions, so an average over decisions cannot see one, and a clone that
agreed with its teacher 84% of the time still left 15.8% of forced wins on the table where the
teacher left 0%. `teacher.weights` deliberately refuses to weight hard enough to fix that, because
a weight large enough to dominate the average IS the average. Repeating the rows changes how often
the network meets one instead, which composes with the weight rather than fighting it.
"""

from __future__ import annotations

import argparse
from typing import Any

import numpy as np

from aedyn_climb.rl import action_index as ai, agreement, teacher

#: Rows reserved per game in the aggregate buffer.
#:
#: **This is what silently truncates a DAgger run when it is too low**, and it was. 260 was set
#: against greedy's ~210 decisions a game. `greedy-cautious` retreats instead of trading, so its
#: games run LONGER -- measured at 374 rows a game, 44% over the reservation. Round 1 of a
#: 600/4x100 run therefore ate 96% of the buffer on its own, round 2 got the crumbs and rounds 3
#: and 4 collected nothing at all, leaving a plain behaviour clone. Which is exactly the shape the
#: header above says does not improve play.
#:
#: 460 covers the measured 374 with room for a teacher that stalls more still. The headroom costs
#: memory that is allocated either way; a truncated round costs the whole point of the run.
ROWS_PER_GAME = 460

#: The same trap, one teacher later. A SEARCH teacher logs 720-930 decisions a game, so 460
#: truncates it by roughly half -- silently, exactly as 260 truncated `greedy-cautious`. Kept
#: teacher-dependent rather than raised for everyone: the buffer is allocated up front, and 960
#: rows for a greedy run would double a reservation already measured in gigabytes to hold rows
#: nothing will write.
SEARCH_ROWS_PER_GAME = 960

#: Score margin above which a decision counts as decisive, per teacher.
#:
#: **The two teachers report margins in different UNITS, and that is the whole hazard.** Greedy's
#: is a difference of hand-written scores where a Harvester kill is 1000; 50 sits sensibly between
#: ordinary play and a real decision. `Plan.first_gap` is a difference of critic values, which live
#: in about [-2, +2], so 50 selects nothing: the last run recorded `decisive: null` and printed
#: BELOW THE GATE, and the `--oversample` machinery did nothing at all.
DECISIVE = {"search": 0.25}
DEFAULT_DECISIVE = 50.0


def rows_per_game(teacher: str) -> int:
    """Rows to reserve per game. Too LOW does not raise -- `Aggregate.add` truncates and returns a
    smaller count -- so this has to be right, not merely usually large enough."""
    return SEARCH_ROWS_PER_GAME if teacher == "search" else ROWS_PER_GAME


def _with_decisive_repeated(rows: np.ndarray, margins: np.ndarray, args) -> np.ndarray:
    """`rows`, with the decisions that decide games repeated `--oversample` times.

    **Weighting alone cannot reach these, and the arithmetic says why.** An unanswerable win is
    about 0.13% of decisions. `--margin-weight 1` puts a lethal at roughly eight ordinary choices,
    so it commands ~1% of the loss -- and the resulting clone left 15.8% of forced wins on the
    table while greedy left 0%. Turning the weight up far enough to matter is the thing
    `teacher.weights` deliberately refuses to do, because a weight big enough to dominate the
    average IS the average, and the network stops learning ordinary play.

    Repeating the rows instead changes how OFTEN the network sees them rather than how loudly one
    sighting shouts, which is the standard answer to a rare-but-critical class and composes with
    the weight rather than fighting it. `--decisive` already names the threshold; before this it
    only chose which held-out rows the gate scored, so the run reported on a class it never
    trained on differently.

    Repeats land in the same epoch as the originals and are shuffled with them, so a batch may
    hold a decision twice. That is the point: it is the count that matters.
    """
    if args.oversample <= 1:
        return rows.copy()
    decisive = rows[margins[rows] >= args.decisive]
    if not len(decisive):
        return rows.copy()
    extra = np.tile(decisive, args.oversample - 1)
    share = 100.0 * (len(decisive) + len(extra)) / (len(rows) + len(extra))
    print(f"    decisive rows {len(decisive)} of {len(rows)} "
          f"({100 * len(decisive) / len(rows):.2f}%), repeated x{args.oversample} "
          f"-> {share:.1f}% of the fitting set")
    return np.concatenate([rows, extra])


def _fit(policy, optimiser, data, rows, args, epochs: int, device) -> None:
    """One stretch of supervised fitting over `rows` of `data`."""
    import torch
    from torch import nn

    observations, actions, masks, returns, _game_of, margins, accept = data
    weights = teacher.weights(margins, args.margin_weight)
    value_loss_fn = nn.MSELoss()
    width = ai.space_size()
    order = _with_decisive_repeated(rows, margins, args)
    policy.set_training_mode(True)
    for epoch in range(epochs):
        np.random.default_rng(epoch).shuffle(order)
        total, correct, seen, value_total = 0.0, 0, 0, 0.0
        for start in range(0, len(order), args.bc_batch):
            batch = order[start:start + args.bc_batch]
            # float32 on the way in, whatever the store holds: the network's first layer wants
            # single precision and the saving being bought is in the dataset, not the maths.
            x = torch.as_tensor(np.asarray(observations[batch], dtype=np.float32), device=device)
            y = torch.as_tensor(actions[batch], device=device)
            m = torch.as_tensor(np.unpackbits(masks[batch], axis=1)[:, :width].astype(np.bool_),
                                device=device)
            g = torch.as_tensor(returns[batch], device=device)
            w = torch.as_tensor(weights[batch], device=device)
            ok = torch.as_tensor(np.unpackbits(accept[batch], axis=1)[:, :width].astype(np.bool_),
                                 device=device)
            features = policy.extract_features(x)
            if isinstance(features, tuple):
                features = features[0]
            latent = policy.mlp_extractor.forward_actor(features)
            logits = policy.action_net(latent)
            values = policy.value_net(policy.mlp_extractor.forward_critic(features)).squeeze(-1)
            # Only legal actions compete. The mask says the rest at run time anyway, so scoring
            # against them would spend capacity learning what illegality looks like.
            logits = torch.where(m, logits, torch.full_like(logits, -1e8))
            value_loss = value_loss_fn(values, g)
            # **Weighted by how much the decision mattered.** Plain cross-entropy treats every
            # decision as equally worth getting right, and they are nothing like equal: a game is
            # ~200 decisions, one missed lethal loses it, and a thousand arbitrary choices between
            # interchangeable Provisions lose nothing. The weight is greedy's own score margin.
            # **Any of the teacher's tied-best actions is a right answer.** Cross-entropy against
            # one named action makes the others wrong, and 27.4% of decisions are ties -- with
            # CHOOSE_TARGET tied 100% of the time. That asked the network to predict
            # `legal_actions`' ordering, which is deliberately not in its observation, on a
            # quarter of the target. Maximising the total probability of the acceptable set asks
            # the question that has an answer.
            log_probs = torch.log_softmax(logits, dim=1)
            per_row = -torch.logsumexp(log_probs.masked_fill(~ok, -1e9), dim=1)
            actor_loss = (per_row * w).sum() / w.sum()
            # One optimiser over both heads: the critic has to arrive WITH the actor, or PPO's
            # first updates destroy what was just cloned.
            loss = actor_loss + args.value_weight * value_loss
            optimiser.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(policy.parameters(), 0.5)
            optimiser.step()
            total += loss.detach().item() * len(batch)
            value_total += value_loss.detach().item() * len(batch)
            with torch.no_grad():
                correct += int(ok.gather(1, logits.argmax(dim=1, keepdim=True)).sum())
            seen += len(batch)
        print(f"    epoch {epoch + 1}/{epochs}  loss {total / seen:.4f}  "
              f"value {value_total / seen:.4f}  train agreement {100 * correct / seen:.1f}%")


def _score(policy, data, test_rows, args, device) -> dict:
    """Held-out agreement, overall and on the decisions that decide games.

    The decisive line is the gate. The aggregate one passed a clone that then declined 47.5% of
    its unanswerable wins, because those positions were 0.16% of its decisions and an average
    cannot see 0.16%.
    """
    observations, actions, masks, _returns, _game_of, margins, accept = data
    scored = agreement.score(policy, observations[test_rows], actions[test_rows],
                             masks[test_rows], device=device, batch=args.bc_batch,
                             accept=accept[test_rows])
    decisive = test_rows[margins[test_rows] >= args.decisive]
    scored["decisive"] = agreement.score(
        policy, observations[decisive], actions[decisive], masks[decisive],
        device=device, batch=args.bc_batch, accept=accept[decisive]) if len(decisive) else None
    return scored
