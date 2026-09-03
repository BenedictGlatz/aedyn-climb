"""Did the player stand somewhere that kills them, when they did not have to?

**The defensive twin of `lethal.py`, and a diagnostic in exactly the same sense**: nothing here is
fed back into training -- the reward stays sparse for the reason `CLAUDE.md` gives -- and nothing
here decides what is legal. It reads the engine's own geometry (`effective.covered_tiles`, the same
function the terminal renderer marks threatened tiles with) and the engine's own offers.

**Why it exists.** `lethal.py` counts the wins a policy walked past. It says nothing about the
losses a policy walked into, and those turned out to be the visible half. In a recorded self-play
game, `ember_vs_doralu_seed500364`, a Harvester on 2 HP moved onto a tile a 2-attack Chomper
covered and died to it the following frame -- with Chomper on **0 Movement**, so standing still was
safe. The same shape appears twice more in the same game with a 1 HP creature that had Movement 2
and was not exhausted.

That is not a bug and not a card being strong. It is a policy that cannot see reach: the
observation carries an enemy's attack and movement as numbers on its tile and carries no covered
map, no facing and no attack pattern. "The agent plays badly" is not a number you can watch across
a run. **The fraction of avoidable deaths it walked into** is.

Three counts, kept apart because they answer different questions:

* **walked in** -- it moved onto a tile an enemy can kill it on, when another destination (or
  staying put) was offered and safe. The clearest blunder of the three.
* **ended under threat** -- it ended the turn with an unexhausted card sitting on a tile that
  kills it. Split by whether that card had moved at all, since several moves fit in one Movement
  Step and a card that never moved still had its move to give. Where the Step was never entered
  the escape is *verified* by opening it on a copy and asking the engine what it would offer,
  rather than by reimplementing movement.
* **movement step skipped** -- it ended the turn without ever entering the Movement Step. Reported
  on its own because it is the precondition for the second: a policy that never opens the Step
  cannot retreat, and whether that is preference or an action-space problem is worth knowing
  before anything is concluded about training.

**Named limitations, because a defensive metric is easy to make dishonest.** "Kills it" means a
single attacker in range whose attack is at least the card's remaining HP: it ignores Absorb,
retaliation, Taunt redirection and anything the defender might do in the response window. It also
cannot tell bait from blunder -- offering a creature to pull an attacker out of position is a real
play. Both of those inflate the count, so read it as an upper bound and as something to WATCH
across checkpoints rather than as a count of mistakes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .. import cards, effective, game, state as st

State = dict[str, Any]
Action = dict[str, Any]


def coverage(state: State, side: int) -> dict[tuple[int, int], list[str]]:
    """Every tile this side's cards currently threaten, and who threatens it.

    An exhausted card projects no range (Q32) and `effective.attack_pattern` already returns an
    empty pattern for one, so exhausted attackers drop out here without a special case.
    """
    covered: dict[tuple[int, int], list[str]] = {}
    for iid, inst in st.field(state):
        if inst["controller"] != side:
            continue
        for tile in effective.covered_tiles(state, iid):
            covered.setdefault((tile["x"], tile["y"]), []).append(iid)
    return covered


def _vulnerable(state: State, iid: str) -> bool:
    """A card that can be standing somewhere dangerous. Fruits ride on their Consumer's tile and
    are not struck in their own right, so they are not the subject of this."""
    card_id = st.card_id(state, iid)
    return not cards.is_type(card_id, "fruit")


def kills_here(state: State, iid: str, tile: tuple[int, int],
               enemy_cover: dict[tuple[int, int], list[str]]) -> bool:
    """Would one enemy strike take this card off the board, if it stood on `tile`.

    A single attacker, not the sum of them: two creatures that must both connect is a line the
    defender gets to answer, and counting it would turn a metric about walking into range into a
    metric about being outnumbered.
    """
    hp = effective.remaining_hp(state, iid)
    if hp <= 0:
        return False
    # An attacker named by `enemy_cover` may have left the board since the map was built -- a
    # caller is allowed to compute coverage once and ask about several tiles, and a chain can
    # resolve in between. A card that is gone threatens nothing, so it is skipped rather than
    # raising: this is a diagnostic and a bot heuristic, and neither should be able to end a game.
    return any(effective.stats(state, attacker)["attack"] >= hp
               for attacker in enemy_cover.get(tile, ())
               if st.on_field(state, attacker))


def _destination(action: Action) -> tuple[int, int] | None:
    path = action.get("path") or []
    if not path:
        return None
    return (path[-1]["x"], path[-1]["y"])


@dataclass
class ExposureProbe:
    """Counts across one match, or across many when they are added together.

    One probe per match in the evaluation, summed at the end -- the same arrangement `LethalProbe`
    uses, and for the same reason: a 1,440-game run should carry counts and one worked example,
    not a list of every position nobody will read.
    """

    moves_with_a_safe_option: int = 0
    """Moves where at least one offered destination was not lethal."""

    walked_in: int = 0
    """...and the one chosen was."""

    turns_ended: int = 0

    movement_step_skipped: int = 0
    """Turns ended without the Movement Step ever being entered."""

    ended_under_threat: int = 0
    """Turns ended with an unexhausted card of ours standing on a tile that kills it."""

    ended_under_threat_unmoved: int = 0
    """...and that card had not moved, so it still had its move to give."""

    escape_verified: int = 0
    """...and the Movement Step was also unspent, so the engine could be ASKED whether a safe
    tile was on offer -- and answered yes. A strict subset: once the Step has been entered it
    cannot be re-entered on a copy, so a turn that spent it is counted above and not here."""

    first_walk_in: dict[str, Any] | None = field(default=None)

    # --- watching one decision -----------------------------------------------------------------

    def watch(self, state: State, legal: list[Action], chosen: Action) -> None:
        """Look at one decision, before it is applied. `chosen` is the envelope the policy is
        about to play, decoded by the caller -- the same contract `LethalProbe.watch` takes, so
        the two probes hook into an evaluation the same way."""
        player = chosen["player"]
        action = chosen["action"]
        if action["type"] == "MOVE":
            self._watch_move(state, legal, player, action)
        elif action["type"] == "END_TURN":
            self._watch_end_turn(state, player)

    def _watch_move(self, state: State, legal: list[Action], player: int,
                    action: Action) -> None:
        mover = action.get("iid")
        target = _destination(action)
        if mover is None or target is None or not _vulnerable(state, mover):
            return
        enemy_cover = coverage(state, 1 - player)

        # Staying put counts as an option: the whole point of the Chomper case is that the card
        # was safe where it stood.
        here = st.instance(state, mover)["tile"]
        options = {(here["x"], here["y"])}
        options.update(
            tile for tile in (
                _destination(entry["action"]) for entry in legal
                if entry["action"].get("type") == "MOVE"
                and entry["action"].get("iid") == mover
            ) if tile is not None
        )
        safe = [tile for tile in options if not kills_here(state, mover, tile, enemy_cover)]
        if not safe:
            # Nowhere to go. Walking into range is forced, and a forced move is not a blunder.
            return

        self.moves_with_a_safe_option += 1
        if kills_here(state, mover, target, enemy_cover):
            self.walked_in += 1
            if self.first_walk_in is None:
                self.first_walk_in = {
                    "turn": state["turn"],
                    "player": player,
                    "card": st.card_id(state, mover),
                    "hp": effective.remaining_hp(state, mover),
                    "onto": {"x": target[0], "y": target[1]},
                    "killed_by": [st.card_id(state, threat)
                                  for threat in enemy_cover.get(target, ())],
                    "safe_tiles": sorted(safe),
                }

    def _watch_end_turn(self, state: State, player: int) -> None:
        self.turns_ended += 1
        unspent = not state["players"][player]["steps_used"]["movement"]
        if unspent:
            self.movement_step_skipped += 1

        enemy_cover = coverage(state, 1 - player)
        stranded = [
            (iid, inst) for iid, inst in st.field(state)
            if inst["controller"] == player and not inst.get("exhausted")
            and _vulnerable(state, iid)
            and kills_here(state, iid, (inst["tile"]["x"], inst["tile"]["y"]), enemy_cover)
        ]
        if not stranded:
            return

        self.ended_under_threat += 1
        # Several moves fit in one Movement Step, so a card that never moved still had its move
        # to give even on a turn that entered the Step and spent it on something else. That is
        # the Emberfox case: Movement 2, unexhausted, adjacent to a Chomper on 0 Movement.
        unmoved = [iid for iid, inst in stranded if not inst.get("moved_this_turn")]
        if unmoved:
            self.ended_under_threat_unmoved += 1
        # A closed Step cannot be re-opened on a copy, so the engine can only be asked about the
        # turns that never entered it. Verified escapes are therefore a floor, not a total.
        if unmoved and unspent and self._escape_exists(state, player, unmoved, enemy_cover):
            self.escape_verified += 1

    @staticmethod
    def _escape_exists(state: State, player: int, stranded: list[str],
                       enemy_cover: dict[tuple[int, int], list[str]]) -> bool:
        """Open the Movement Step on a copy and ask the engine what it would offer.

        One `apply` per end-of-turn, so once a turn rather than once a decision -- and it means
        this never has its own opinion about what a legal move is, which is the same discipline
        `lethal.py` keeps by playing the line instead of computing damage.
        """
        opening = next((entry for entry in game.legal_actions(state)
                        if entry["action"].get("type") == "BEGIN_STEP"
                        and entry["action"].get("step") == "movement"), None)
        if opening is None:
            return False
        after = game.apply(state, opening, check=False)
        for entry in game.legal_actions(after):
            action = entry["action"]
            if action.get("type") != "MOVE" or action.get("iid") not in stranded:
                continue
            tile = _destination(action)
            if tile is not None and not kills_here(state, action["iid"], tile, enemy_cover):
                return True
        return False

    # --- adding up ----------------------------------------------------------------------------

    def add(self, other: "ExposureProbe") -> None:
        self.moves_with_a_safe_option += other.moves_with_a_safe_option
        self.walked_in += other.walked_in
        self.turns_ended += other.turns_ended
        self.movement_step_skipped += other.movement_step_skipped
        self.ended_under_threat += other.ended_under_threat
        self.ended_under_threat_unmoved += other.ended_under_threat_unmoved
        self.escape_verified += other.escape_verified
        if self.first_walk_in is None:
            self.first_walk_in = other.first_walk_in

    def summary(self) -> dict[str, Any]:
        """A plain dict, so it crosses a process boundary with the rest of a match record."""
        return {
            "moves_with_a_safe_option": self.moves_with_a_safe_option,
            "walked_in": self.walked_in,
            "turns_ended": self.turns_ended,
            "movement_step_skipped": self.movement_step_skipped,
            "ended_under_threat": self.ended_under_threat,
            "ended_under_threat_unmoved": self.ended_under_threat_unmoved,
            "escape_verified": self.escape_verified,
            "first_walk_in": self.first_walk_in,
        }


def merge(summaries: Any) -> ExposureProbe:
    """Add up the per-match dicts `summary()` produced."""
    total = ExposureProbe()
    for summary in summaries:
        if not summary:
            continue
        total.add(ExposureProbe(
            moves_with_a_safe_option=int(summary.get("moves_with_a_safe_option", 0)),
            walked_in=int(summary.get("walked_in", 0)),
            turns_ended=int(summary.get("turns_ended", 0)),
            movement_step_skipped=int(summary.get("movement_step_skipped", 0)),
            ended_under_threat=int(summary.get("ended_under_threat", 0)),
            ended_under_threat_unmoved=int(summary.get("ended_under_threat_unmoved", 0)),
            escape_verified=int(summary.get("escape_verified", 0)),
            first_walk_in=summary.get("first_walk_in")))
    return total


def report(total: ExposureProbe) -> str:
    """The paragraph the evaluation prints. Says what each number means, because "exposure" on its
    own reads like a win rate and is not one."""
    lines: list[str] = []
    if total.moves_with_a_safe_option:
        rate = 100.0 * total.walked_in / total.moves_with_a_safe_option
        lines.append(f"walked into range: {total.walked_in}/{total.moves_with_a_safe_option} "
                     f"moves that had a safe destination ({rate:.1f}%)")
    else:
        lines.append("walked into range: no move ever had a safe alternative")
    if total.turns_ended:
        skipped = 100.0 * total.movement_step_skipped / total.turns_ended
        lines.append(f"movement step never opened: {total.movement_step_skipped}/"
                     f"{total.turns_ended} turns ({skipped:.1f}%) -- retreat was not reachable "
                     f"on those")
    if total.ended_under_threat:
        lines.append(f"ended the turn with a card standing on a tile that kills it: "
                     f"{total.ended_under_threat} turns, "
                     f"{total.ended_under_threat_unmoved} of them with that card unmoved "
                     f"(it still had its move), {total.escape_verified} where the engine was "
                     f"asked and offered a safe tile")
    if total.first_walk_in:
        walk = total.first_walk_in
        lines.append(f"first walk-in: turn {walk['turn']}, {walk['card']} on {walk['hp']} HP "
                     f"onto ({walk['onto']['x']},{walk['onto']['y']}), covered by "
                     f"{', '.join(walk['killed_by'])}; safe tiles were {walk['safe_tiles']}")
    return "\n".join(lines)
