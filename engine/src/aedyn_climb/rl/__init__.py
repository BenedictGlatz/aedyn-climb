"""Phase 6: the reinforcement-learning half of the engine's consumers.

Nothing in here is a rule. The engine answers every legality question exactly as it does for the
client (hard rule 1); this package only decides how a policy NAMES an action and how it SEES a
state -- Q61's first question, settled in `shared/protocol/action_index.json`.

Two properties everything here is built to keep:

* **Agent-relative.** `own` is always the player to act, so one policy plays both seats.
* **View-only.** Everything is derived from `game.view(state, player)`, never from the god
  document. Phase 4 made that a rule for the bots and it is what found the Scout bug; a policy
  that could read a hidden hand would train against information no player has.
"""

from __future__ import annotations
