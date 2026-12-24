"""Did the player have a creature that could have MOVED into range of the enemy Harvester, and
then fail to strike it?

**A diagnostic, not a rule and not a reward.** Nothing here is fed back into training -- the reward
stays sparse for the reason `CLAUDE.md` gives -- and nothing here decides what is legal. The
questions are put to the engine through `analysis/approach.py`, which asks `combat.legal_targets`
and opens Steps through `game.apply` rather than reimplementing geometry that would then be free to
disagree with the rules.

**Why it exists.** `lethal.py` counts the wins a policy walked past and `exposure.py` counts the
losses it walked into. Neither can see the third thing: a policy that never walks anywhere in order
to attack. In the recorded self-play game `client/replays/ricon_vs_doralu.json` a Crimson
Nightstalker -- whose attack pattern is diagonals only, so it cannot strike the tile in front of it
-- sat directly behind the enemy Harvester for consecutive turns and never sidestepped one tile to
put it on a diagonal. Two damage a turn, left on the table, for as long as it stood there.

Over the seven recorded games (308 turns, both seats the searching agent) the shape is systematic.
The enemy Harvester was already a legal target when the turn opened on 19 turns and went unstruck
on 10 of them (53%); it was reachable **only after moving** on 85 turns and went unstruck on 76
(89%). Whatever else those two numbers are, they are not the same number, and until this probe
existed neither was visible at all.

**The counts are kept apart because the causes are different.** Already-in-range-and-did-not-swing
is a policy that will not attack. Reachable-only-by-moving-and-did-not is a policy that cannot see
that moving *creates* the attack -- a conjunction of two actions, which is exactly what a one-ply
heuristic and a pruned beam each lose, in different ways. Mixing them would hide the 89% inside the
53%. Step ordering is a third count because it is the *precondition*: a Step is spent the moment it
is entered (`apply._begin_step`), so a turn that enters the Strike Step before the Movement Step
cannot move-then-strike for the rest of that turn however much the policy might then want to.

**Named limitations, because an offensive metric is as easy to make dishonest as a defensive one.**

* **The enemy Harvester only**, deliberately and visibly, the scope `lethal.py` takes. A creature
  kill unlocked by a move is not counted, so a policy that repositions constantly to trade creatures
  reads here as though it never moves to attack at all.
* **Verified reach is a floor.** A Movement Step already entered cannot be re-opened on a copy, so
  turns that had spent it are counted under `movement_step_already_spent` and never verified.
* **One move, from the survey position.** The survey runs at the player's first decision of their
  own turn, so a creature summoned later, unexhausted later, or carried by another card's effect is
  invisible to it, and a two-move line is not looked for. All three make this a floor.
* **The opponent is assumed to pass** any window a probe move opens -- `approach.settled`, the same
  assumption `lethal.would_win` makes and for the same reason. A line the opponent could actually
  have answered is counted as available here.
* **It says nothing about whether striking was RIGHT, and the miss rate is confounded by target
  choice.** Walking a 2 HP creature into a 3-attack pattern to deal 2 is a real decision, and this
  counts declining it as a miss; so is swinging at a creature instead, and a policy that gets
  better at killing creatures reads here as though it got worse. That is why every miss is reported
  as two numbers -- swung at something else, and swung at nothing at all. **Only the second is
  unambiguous.** It is what caught the greedy scoring fix looking like a regression when it was
  not: in-range misses rose from 548 to 633 while swung-at-nothing fell from 316 to 207.
* **Cost, which was expected to be the problem and is not.** This simulates moves, so it was built
  to be gated hard: turns where the cheap Chebyshev bound rejects every creature spend no `apply`
  at all, and the rest spend one to open the Step plus at most `approach.MOVE_PROBE_CAP` to confirm
  destinations that already passed a geometric filter. **Measured at 1.2%** -- 144 games against
  greedy ran in 42.9s with every probe off and 43.4s with all four on, spending 1,096 `apply` calls
  across 1,481 turns, under one a turn, which is *below* `lethal.py`'s ~3.5%. The gate is why, so
  loosening it is not free. `probe_applies` is reported so the claim can be re-derived from any run
  rather than believed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from . import approach

State = dict[str, Any]
Action = dict[str, Any]


@dataclass
class ReachProbe:
    """Counts across one match, or across many when they are added together.

    One probe per match in the evaluation, summed at the end -- the arrangement its two siblings
    use, and for the same reason: counts and one worked example, not a list nobody reads.
    """

    turns_surveyed: int = 0

    in_range_at_start: int = 0
    """Turns that opened with the enemy Harvester already a legal target for something."""

    in_range_struck: int = 0
    """...and it was struck at some point in that turn."""

    in_range_swung_elsewhere: int = 0
    """...and it was NOT, but the player did strike something else -- a target choice rather than a
    refusal to attack. The headline cannot tell the two apart; see the confounding note above."""

    reachable_by_moving: int = 0
    """Turns where it was not in range, but the engine confirmed a move that would fix that."""

    reachable_struck: int = 0
    """...and it was struck at some point in that turn."""

    reachable_swung_elsewhere: int = 0
    """...and it was not, but the player did strike something else. Same split, same reason."""

    strike_before_movement: int = 0
    """Turns that entered the Strike Step before the Movement Step, closing off move-then-strike
    for the rest of the turn whatever the policy then wanted."""

    movement_step_already_spent: int = 0
    """Surveys that could not be verified because the Step was gone. The floor caveat, counted."""

    probe_applies: int = 0
    """`apply` calls this probe spent, so its cost claim can be re-derived rather than believed."""

    first_miss: dict[str, Any] | None = None

    #: The turn in progress. Not part of the summary.
    _open: Any = None

    # --- watching one decision -------------------------------------------------------------------

    def watch(self, state: State, legal: list[Action], chosen: Action) -> None:
        """Look at one decision, before it is applied. Same three-argument contract as its
        siblings, so an evaluation hooks all three in the same way.

        **The verdict is deferred to the end of the turn**, for the reason `LethalProbe.watch`
        spells out: a player may bank a Fruit, buy, and swing later in the same turn, and judging
        each decision on its own would book every one of those as a refusal.

        **Only the active player is surveyed.** Answering a response window during the opponent's
        turn is not having a turn -- there is no Movement Step to open and no strike to decline --
        and counting it would put decisions in the denominator that never had the option.
        """
        player = chosen["player"]
        if player != state["active_player"]:
            return
        turn = (state["turn"], player)
        if self._open is not None and self._open["key"] != turn:
            self._settle()
        if self._open is None:
            self._open = self._survey(state, player, turn)

        action = chosen["action"]
        if action["type"] == "STRIKE":
            if action["target"] == self._open["target"]:
                self._open["struck"] = True
            else:
                self._open["swung"] = True
        elif action["type"] == "BEGIN_STEP" and self._open["first_step"] is None:
            self._open["first_step"] = action["step"]

    def _survey(self, state: State, player: int, turn: tuple[int, int]) -> dict[str, Any]:
        """What was on offer when this turn began. One record, filled in once."""
        self.turns_surveyed += 1
        record: dict[str, Any] = {"key": turn, "target": None, "struck": False,
                                  "swung": False, "first_step": None, "state": "nothing"}
        target = approach.enemy_harvester(state, player)
        if target is None:
            return record
        record["target"] = target

        if approach.already_in_range(state, player, target):
            record["state"] = "in range"
            return record

        able = approach.candidates(state, player, target)
        if not able:
            return record
        if state["players"][player]["steps_used"]["movement"]:
            # A closed Step cannot be re-opened on a copy, so the engine cannot be asked and this
            # turn is counted as unverifiable rather than guessed at either way.
            self.movement_step_already_spent += 1
            return record

        found, spent = approach.verified_move(state, player, target, able)
        self.probe_applies += spent
        if found is not None:
            record["state"] = "after moving"
            record["how"] = found
        return record

    def _settle(self) -> None:
        """Fold the finished turn into the counters."""
        record, self._open = self._open, None
        if record is None:
            return
        if record["first_step"] == "strike":
            self.strike_before_movement += 1
        missed_elsewhere = int(not record["struck"] and record["swung"])
        if record["state"] == "in range":
            self.in_range_at_start += 1
            self.in_range_struck += int(record["struck"])
            self.in_range_swung_elsewhere += missed_elsewhere
        elif record["state"] == "after moving":
            self.reachable_by_moving += 1
            self.reachable_struck += int(record["struck"])
            self.reachable_swung_elsewhere += missed_elsewhere
            if not record["struck"] and self.first_miss is None:
                self.first_miss = {"turn": record["key"][0], "player": record["key"][1],
                                   "first_step": record["first_step"], **record["how"]}

    def finish(self) -> None:
        """Close the last turn. A caller that forgets this under-counts by at most one."""
        self._settle()

    # --- adding up --------------------------------------------------------------------------------

    def add(self, other: "ReachProbe") -> None:
        self.turns_surveyed += other.turns_surveyed
        self.in_range_at_start += other.in_range_at_start
        self.in_range_struck += other.in_range_struck
        self.in_range_swung_elsewhere += other.in_range_swung_elsewhere
        self.reachable_by_moving += other.reachable_by_moving
        self.reachable_struck += other.reachable_struck
        self.reachable_swung_elsewhere += other.reachable_swung_elsewhere
        self.strike_before_movement += other.strike_before_movement
        self.movement_step_already_spent += other.movement_step_already_spent
        self.probe_applies += other.probe_applies
        if self.first_miss is None:
            self.first_miss = other.first_miss

    def summary(self) -> dict[str, Any]:
        """A plain dict, so it crosses a process boundary with the rest of a match record."""
        self._settle()
        return {
            "turns_surveyed": self.turns_surveyed,
            "in_range_at_start": self.in_range_at_start,
            "in_range_struck": self.in_range_struck,
            "in_range_swung_elsewhere": self.in_range_swung_elsewhere,
            "reachable_by_moving": self.reachable_by_moving,
            "reachable_struck": self.reachable_struck,
            "reachable_swung_elsewhere": self.reachable_swung_elsewhere,
            "strike_before_movement": self.strike_before_movement,
            "movement_step_already_spent": self.movement_step_already_spent,
            "probe_applies": self.probe_applies,
            "first_miss": self.first_miss,
        }


def merge(summaries: Any) -> ReachProbe:
    """Add up the per-match dicts `summary()` produced."""
    total = ReachProbe()
    for summary in summaries:
        if not summary:
            continue
        total.add(ReachProbe(
            turns_surveyed=int(summary.get("turns_surveyed", 0)),
            in_range_at_start=int(summary.get("in_range_at_start", 0)),
            in_range_struck=int(summary.get("in_range_struck", 0)),
            in_range_swung_elsewhere=int(summary.get("in_range_swung_elsewhere", 0)),
            reachable_by_moving=int(summary.get("reachable_by_moving", 0)),
            reachable_struck=int(summary.get("reachable_struck", 0)),
            reachable_swung_elsewhere=int(summary.get("reachable_swung_elsewhere", 0)),
            strike_before_movement=int(summary.get("strike_before_movement", 0)),
            movement_step_already_spent=int(summary.get("movement_step_already_spent", 0)),
            probe_applies=int(summary.get("probe_applies", 0)),
            first_miss=summary.get("first_miss")))
    return total


def _missed(missed: int, offered: int, elsewhere: int) -> str:
    """Both halves, always. A bare miss rate reads as "would not attack" and is not that: most of
    it is usually "attacked something else", which is a target choice this probe has no opinion
    about. The half that is unambiguous is the swung-at-nothing count."""
    if not offered:
        return "none"
    return (f"{missed}/{offered} missed ({100.0 * missed / offered:.1f}%) -- "
            f"{elsewhere} of them swung at something else, "
            f"{missed - elsewhere} swung at nothing at all")


def report(total: ReachProbe) -> str:
    """The paragraph the evaluation prints. Says what each number means, because "reach" reads
    like a percentage of something and is not one."""
    if not total.turns_surveyed:
        return "reach: no turn was ever surveyed"
    lines = [
        f"reach (already in range): the enemy Harvester was a legal target when the turn opened "
        f"on {total.in_range_at_start} turns, "
        f"{_missed(total.in_range_at_start - total.in_range_struck, total.in_range_at_start,
                   total.in_range_swung_elsewhere)}",
        f"reach (only after moving): the engine was asked and offered a move that creates the "
        f"strike on {total.reachable_by_moving} turns, "
        f"{_missed(total.reachable_by_moving - total.reachable_struck, total.reachable_by_moving,
                   total.reachable_swung_elsewhere)}",
        f"strike step entered before the movement step: {total.strike_before_movement}/"
        f"{total.turns_surveyed} turns -- move-then-strike was impossible on those, since a Step "
        f"is spent the moment it is entered",
    ]
    if total.movement_step_already_spent:
        lines.append(f"  ({total.movement_step_already_spent} surveys could not be verified: the "
                     f"Movement Step was already gone, so the count above is a floor)")
    if total.first_miss:
        miss = total.first_miss
        lines.append(f"first miss: turn {miss['turn']}, {miss['card']} could have moved "
                     f"({miss['from']['x']},{miss['from']['y']}) -> "
                     f"({miss['to']['x']},{miss['to']['y']}) and struck the Harvester; the turn "
                     f"opened with the {miss['first_step']} step")
    lines.append(f"cost: {total.probe_applies} apply calls over {total.turns_surveyed} turns")
    return "\n".join(lines)
