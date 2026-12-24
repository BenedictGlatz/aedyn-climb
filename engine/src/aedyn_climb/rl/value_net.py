"""A value head fitted to outcomes directly, instead of falling out of policy optimisation.

**Why this exists rather than another PPO run.** `tools/critic_probe.py` measured the 10M
checkpoint's value head at the job a beam actually gives it and found two things. It scores 0.94
AUC after turn 20 and 0.56 before turn 15 -- worse, early, than Harvester HP differential, which
is a subtraction. And the children of one position, which are the only things a beam ever compares,
differ by 9% of its overall range. A beam ranking near-identical options with a near-noise signal
is the whole explanation for the search playing worse than the policy it wraps.

PPO's value head is trained to reduce the variance of a policy gradient. Ranking positions is a
by-product, and a by-product is what it behaves like. **This asks the question directly**: given a
position, who won? That is a supervised regression with a label the engine already produces, and
it optimises exactly what the search consumes.

Three consequences worth stating, because they are the reasons to expect an improvement rather
than hopes:

* **It can be fitted on the positions a beam scores.** PPO only ever saw positions where the
  encoding seat was about to act. A beam leaf is usually the opposite. Here every ply is a
  training row from both seats, so the off-turn case is in the data rather than extrapolated.
* **No rollouts.** The cost is playing games and one pass of gradient descent, not the
  policy-gradient machinery that made the previous runs ten hours long.
* **It is falsifiable in minutes.** `critic_probe.py` reads a net of this shape, so the AUC and
  the sibling spread can be compared against the numbers above before this is ever wired into a
  search.

**This does not touch training.** Nothing here is a reward and nothing here is fed back into PPO
-- the reward stays sparse for the reason `CLAUDE.md` gives. It is an evaluator for a search, and
`CLAUDE.md`'s warning about HP-differential shaping is about the reward, not about this.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from .. import game
from . import observation as obs, value_features as vf

State = dict[str, Any]

#: The fitted shape. Deliberately the same 512x512 as the PPO policy's `net_arch`, so a difference
#: in the measurements is a difference in what was OPTIMISED rather than in capacity.
HIDDEN = (512, 512)


def input_size(scalars: bool) -> int:
    """The observation, plus the hand-picked scalars when they are switched on."""
    return obs.size() + (vf.size() if scalars else 0)


def scalar_names_for(size: int) -> tuple[str, ...] | None:
    """Which scalar columns a net of this input width was fitted on.

    **A saved net records its width and nothing about which columns produced it**, so the width is
    the only identifier there is. That was harmless while there was one feature set and became a
    silent brick the moment a second existed: an old net handed six columns it has never seen does
    not fail, it produces confident nonsense. This turns that into a loud failure, and lets
    `value3.pt` keep running while a wider net is fitted beside it.

    `None` means the net took the planes alone.
    """
    if size == obs.size():
        return None
    for candidate in (vf.NAMES, vf.LEGACY_NAMES):
        if size == obs.size() + len(candidate):
            return candidate
    raise ValueError(f"no scalar set produces an input of {size}; the feature set has changed "
                     f"under a saved net and it cannot be loaded honestly")


def encode(view: dict[str, Any], scalars: bool,
           names: tuple[str, ...] | None = None) -> np.ndarray:
    """One row for the network: the planes, and optionally the scalars alongside them.

    **Alongside, never instead.** The planes are what tell two children of the same position
    apart when the only difference is where a creature stands, and that sibling signal is the one
    the beam is short of. The scalars only spare the network from having to rediscover a
    subtraction -- see `value_features`.
    """
    row = obs.encode(view)
    if not scalars:
        return row
    return np.concatenate([row, vf.encode(view, names)])


def build(size: int | None = None, hidden: tuple[int, ...] = HIDDEN) -> Any:
    """The network. `tanh` on the output because the target is a result in [-1, +1]."""
    import torch

    width = obs.size() if size is None else size
    layers: list[Any] = []
    previous = width
    for units in hidden:
        layers += [torch.nn.Linear(previous, units), torch.nn.ReLU()]
        previous = units
    layers += [torch.nn.Linear(previous, 1), torch.nn.Tanh()]
    return torch.nn.Sequential(*layers)


def save(path: Path, model: Any, meta: dict[str, Any]) -> Path:
    """Weights and the provenance needed to know what they were fitted on.

    `meta` carries the card set and rules hashes for the same reason `manifest.py` does: a value
    net fitted against one card set is not a value net for another, and a silent mismatch is a
    measurement that looks fine and means nothing.
    """
    import torch

    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(), "meta": meta,
                "size": int(meta.get("input_size") or obs.size()),
                "scalars": bool(meta.get("scalars", False)),
                "hidden": list(HIDDEN)}, path)
    return path


def load(path: Path, device: str = "cpu") -> tuple[Any, dict[str, Any]]:
    import torch

    blob = torch.load(path, map_location=device, weights_only=False)
    model = build(blob["size"], tuple(blob["hidden"]))
    model.load_state_dict(blob["state_dict"])
    model.eval()
    model.to(device)
    meta = dict(blob.get("meta", {}))
    meta.setdefault("scalars", blob.get("scalars", False))
    # Resolved from the width rather than trusted from the file: nets saved before this existed
    # carry no column list at all, and the width is what the first Linear layer actually demands.
    meta["scalar_names"] = scalar_names_for(int(blob["size"]))
    return model, meta


class NetEvaluator:
    """A `search.Evaluator` backed by a fitted value net.

    **Terminal positions are short-circuited to +-1, exactly as `CriticEvaluator` does**, and for
    the same reason: a finished game is known rather than estimated, and it is what makes a beam
    take a forced win by construction. Keeping the two evaluators identical here is also what
    makes a comparison between them a comparison of the network alone.
    """

    def __init__(self, model: Any, device: str = "cpu", scalars: bool = False,
                 names: tuple[str, ...] | None = None) -> None:
        self._model = model
        self._device = device
        self._scalars = scalars
        #: Which scalar columns this net was fitted on. `load` puts it in the meta; passing it is
        #: what lets an older net go on being evaluated after the feature set grows.
        self._names = names

    def __call__(self, states: list[State], player: int) -> np.ndarray:
        import torch

        out = np.zeros(len(states), dtype=np.float32)
        vectors: list[np.ndarray] = []
        where: list[int] = []
        for i, state in enumerate(states):
            winner = state["winner"]
            if winner is not None:
                out[i] = 1.0 if winner == player else -1.0
            else:
                vectors.append(encode(game.view(state, player), self._scalars,
                                      self._names))
                where.append(i)
        if vectors:
            with torch.no_grad():
                batch = torch.as_tensor(np.asarray(vectors, dtype=np.float32),
                                        device=self._device)
                values = self._model(batch)
            out[where] = values.cpu().numpy().reshape(-1)
        return out
