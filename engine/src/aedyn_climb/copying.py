"""Copying a state document quickly.

`apply` and `view` each start by copying the whole state, because purity at that boundary is hard
rule 4. `copy.deepcopy` pays for generality the state does not need: it looks up how to copy every
value and remembers each one in case it turns up twice. A state is plain JSON data, so copying the
dicts and lists and sharing everything else gives the same document several times faster.

**One difference from `deepcopy`:** an object reachable by two paths comes out as two separate
copies. The state is a JSON document, which cannot express sharing in the first place, so nothing
may rely on it.
"""

from __future__ import annotations

from typing import Any

#: Values that can never change, so the copy may share them with the original.
_IMMUTABLE = frozenset({str, int, float, bool, type(None)})


def copy_state(value: Any) -> Any:
    """A copy of a JSON-shaped value that shares no dict or list with the original.

    Leaves are tested before recursing rather than after: most values in a state are leaves, and
    a function call for each one was most of the cost.
    """
    kind = type(value)
    if kind is dict:
        return {key: item if type(item) in _IMMUTABLE else copy_state(item)
                for key, item in value.items()}
    if kind is list:
        return [item if type(item) in _IMMUTABLE else copy_state(item) for item in value]
    if kind is tuple:
        return tuple(copy_state(item) for item in value)
    if kind in _IMMUTABLE:
        return value
    # Loud rather than shared by accident: anything else in a state is a bug (hard rule 4).
    raise TypeError(f"a state may only hold JSON data, not {kind.__name__}")
