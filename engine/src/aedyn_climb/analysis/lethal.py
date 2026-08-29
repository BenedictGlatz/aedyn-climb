"""Did the player have a one-action win in front of them, and did they take it?

**A diagnostic, not a rule and not a reward.** Nothing here is fed back into training -- the reward
stays sparse for the reason `CLAUDE.md` gives -- and nothing here decides what is legal. It applies
the engine's own offers and reads the engine's own `winner`, which is why it cannot drift from the
combat maths: it never computes damage, it plays the line.

**Why it exists.** A replay of `step_4000000` showed the agent standing next to a Harvester on 2 HP
with a 4-attack creature that had not attacked, feeding a Fruit that teleported that creature out
of range, and then hitting a different card with it. The greedy bot -- one ply, no lookahead --
takes the kill in that position with a score of 1012 against 12 for its next choice. "The agent
plays badly" is not a number you can watch across a run; **the fraction of unanswerable wins it
walked past** is.

**Declining a win is not always wrong, so this counts two things separately.** A strike opens a
response window (Q56: a STRIKE is a link like any other), and the opponent may hold a Fruit that
absorbs the damage, so a line that looks lethal can be answered -- and playing around that is a
real decision rather than a blunder. So a lethal line is classified by whether the ENGINE ever
offered the opponent anything but PASS while it resolved:

* **unanswerable** -- the opponent was never given a choice. Declining this is a blunder, full
  stop, and `missed` over `offered` is the number worth watching.
* **contested** -- the opponent held a response. Reported beside it and never mixed in, because
  a policy that has learnt to fear the answer would score badly on a metric that counted these.

**Scoped to strikes on the enemy Harvester, deliberately and visibly.** An effect that kills
outright would be missed by this. Testing every legal action instead costs an `apply` per offer
per position -- forty-odd at the positions that matter most -- which is minutes per game on a
1,440-game evaluation. A named limitation is worth more than a hidden cost; widen it here if a
card ever makes it wrong.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .. import effective, game, state as st

State = dict[str, Any]
Action = dict[str, Any]

#: How many response windows to pass through before giving up on a line. A chain that has not
#: resolved after this many passes is not a lethal line anybody could have counted on, and the
#: probe reports nothing rather than guessing.
PASS_CAP = 32


def would_win(state: State, player: int, envelope: Action) -> tuple[bool, bool]:
    """Play `envelope` and pass every response window. Returns `(wins, answerable)`.

    `answerable` is true when the OPPONENT was offered something other than PASS on the way --
    the engine's own answer to "could they have done anything about it", which is why this asks
    the action list rather than reading their hand and judging it.

    Everything is done on a copy the engine makes for itself: `apply` is a pure function over
    plain data (hard rule 4), so probing a line cannot disturb the game it was probed from.
    """
    after = game.apply(state, envelope, check=False)
    answerable = False
    for _ in range(PASS_CAP):
        if after["winner"] is not None:
            break
        if after["pending"].get("decision") is None:
            # The chain resolved without anybody being asked, and the game went on.
            break
        legal = game.legal_actions(after)
        passes = [entry for entry in legal if entry["action"]["type"] == "PASS"]
        if not passes:
            # A decision that cannot be passed -- ordering simultaneous triggers, say. Not
            # something this can resolve honestly, so it declines to call the line lethal.
            return False, answerable
        if legal[0]["player"] != player and len(legal) > len(passes):
            answerable = True
        after = game.apply(after, passes[0], check=False)
    return after["winner"] == player, answerable


def lethal_lines(state: State, player: int,
                 legal: list[Action] | None = None) -> list[tuple[Action, bool]]:
    """Every legal strike at the enemy Harvester that ends the game if nobody answers.

    Returns `(envelope, answerable)` per line. Empty for the overwhelming majority of positions,
    which is what keeps this cheap enough to leave switched on: the filter below is two dictionary
    lookups, and the expensive part runs only where a Harvester is actually being swung at.
    """
    offers = game.legal_actions(state) if legal is None else legal
    # Asked of the player's own record rather than assembled from the seat number: `p1_harvester`
    # is what `new_game` happens to mint, and a hand-built position names its cards differently.
    enemy_harvester = st.harvester(state, 1 - player)
    lines: list[tuple[Action, bool]] = []
    for entry in offers:
        action = entry["action"]
        if action["type"] != "STRIKE" or action.get("target") != enemy_harvester:
            continue
        wins, answerable = would_win(state, player, entry)
        if wins:
            lines.append((entry, answerable))
    return lines


@dataclass
class LethalProbe:
    """Counts across one match, or across many when they are added together.

    One probe per match in the evaluation, summed at the end. It holds counts and one worked
    example rather than every position: a run of 1,440 games would otherwise carry a list nobody
    reads, and the first miss is enough to open the replay at.
    """

    offered: int = 0
    """Positions where an unanswerable one-strike win was on the table."""

    taken: int = 0
    """...and it was taken."""

    contested_offered: int = 0
    """Positions where the win existed but the opponent held a response."""

    contested_taken: int = 0

    first_miss: dict[str, Any] | None = None
    """Turn, Harvester HP and what was played instead, for the first unanswerable miss."""

    def watch(self, state: State, legal: list[Action], chosen: Action) -> None:
        """Look at one decision, before it is applied.

        `chosen` is the envelope the policy is about to play, which is the one the caller already
        decoded -- passing it in rather than re-deriving it here keeps this from having any opinion
        about how a policy addresses its actions.
        """
        player = chosen["player"]
        lines = lethal_lines(state, player, legal)
        if not lines:
            return
        unanswerable = [line for line, answerable in lines if not answerable]
        took = any(line["action"] == chosen["action"] for line, _ in lines)
        if unanswerable:
            self.offered += 1
            self.taken += int(took)
            if not took and self.first_miss is None:
                self.first_miss = self._miss(state, player, unanswerable[0], chosen)
        else:
            self.contested_offered += 1
            self.contested_taken += int(took)

    @staticmethod
    def _miss(state: State, player: int, line: Action, chosen: Action) -> dict[str, Any]:
        # Asked of `effective`, not read off the instance: a raw game state carries `damage` and
        # its modifiers, and only a VIEW carries the sum. This probe runs on the raw state.
        iid = st.harvester(state, 1 - player)
        return {
            "turn": state["turn"],
            "player": player,
            "harvester_hp": effective.remaining_hp(state, iid),
            "win_with": line["action"],
            "played_instead": chosen["action"],
        }

    def add(self, other: "LethalProbe") -> None:
        self.offered += other.offered
        self.taken += other.taken
        self.contested_offered += other.contested_offered
        self.contested_taken += other.contested_taken
        if self.first_miss is None:
            self.first_miss = other.first_miss

    @property
    def missed(self) -> int:
        return self.offered - self.taken

    def summary(self) -> dict[str, Any]:
        """A plain dict, so it crosses a process boundary with the rest of a match record."""
        return {
            "offered": self.offered,
            "taken": self.taken,
            "contested_offered": self.contested_offered,
            "contested_taken": self.contested_taken,
            "first_miss": self.first_miss,
        }


def merge(summaries: Any) -> LethalProbe:
    """Add up the per-match dicts `summary()` produced."""
    total = LethalProbe()
    for summary in summaries:
        if not summary:
            continue
        total.add(LethalProbe(
            offered=int(summary.get("offered", 0)),
            taken=int(summary.get("taken", 0)),
            contested_offered=int(summary.get("contested_offered", 0)),
            contested_taken=int(summary.get("contested_taken", 0)),
            first_miss=summary.get("first_miss")))
    return total


def report(total: LethalProbe) -> str:
    """The paragraph the evaluation prints. Says what the number means, because a bare percentage
    invites being read as a win rate."""
    if not total.offered and not total.contested_offered:
        return "lethal: no one-strike win was ever on the table"
    lines = []
    if total.offered:
        rate = 100.0 * total.missed / total.offered
        lines.append(f"lethal (unanswerable): {total.taken}/{total.offered} taken, "
                     f"{total.missed} missed ({rate:.1f}%)")
    else:
        lines.append("lethal (unanswerable): none offered")
    if total.contested_offered:
        lines.append(f"lethal (the opponent held a response): {total.contested_taken}/"
                     f"{total.contested_offered} taken -- declining these can be correct")
    if total.first_miss:
        miss = total.first_miss
        lines.append(f"first miss: turn {miss['turn']}, Harvester on {miss['harvester_hp']} HP, "
                     f"could play {miss['win_with']}, played {miss['played_instead']}")
    return "\n".join(lines)
