"""Record a bot game as a file of board states, for `--replay=` in the client.

    python engine/tools/make_replay.py --seed 7 --harvesters ember tharo
    python engine/tools/make_replay.py --from-run engine/data/selfplay.jsonl --seed 4213
    python engine/tools/make_replay.py --seed 7 --bot greedy --seat 1
    python engine/tools/make_replay.py --model engine/data/runs/cloned/final.zip --seed 12
    python engine/tools/make_replay.py --from-db engine/data/results.db \
        --run-id agent-v2-det --worst --model engine/data/runs/greedy-heavy/final.zip

**Nothing about a game is stored anywhere, and nothing needs to be** (hard rule 3): the engine is
deterministic and the bots are seeded off the match seed, so `--from-run` reproduces a game out of
a ten-thousand-game sweep from the one line that sweep wrote. This tool plays the match, then walks
its action log from the start, and writes the view after every action.

**The result is a list of positions, not a recording of a game being played.** That distinction is
what keeps hard rule 1 true of the replay viewer: stepping forward is choosing a different index in
a list the ENGINE computed, and the client evaluates no rule to do it. It is the same document
`--fixture=` takes, many times over -- one `{state, legal, blocked}` per frame -- which is why the
client can feed a frame through exactly the path a real STATE takes.

**Each frame carries the action that produced it, already in words.** `text.actions.describe`
is the engine's own renderer -- the one the action-log dump and the terminal menu use -- and it has
to be given the state from BEFORE the action, so the sentence is built here as the log is walked
rather than by the client afterwards. The i18n rule is not bent by that: the sentence still comes
from `ui.action.*` keys, it is merely resolved when the replay is recorded. A replay is a dev
artefact of one run, so a caption in the locale that recorded it is the honest thing anyway.

`legal` is deliberately empty in every frame. A replay is not a game you are in, and an empty
`legal` already means "wait, nothing is yours to do" everywhere else in the client, so a watched
board is dark and unclickable without a mode being added to say so.

**The file is named after the matchup, and carries where it came from.** A shelf of recordings is
only useful if it can be asked a question, and the question a balance pass asks is about a MATCHUP
-- so `ember_vs_tharo_seed7_seat0.json` rather than `seed_7_seat_0.json`, which named nothing and
let two different matchups on the same seed overwrite each other. `--from-run` additionally records
`{run, index, total}`: which sweep, and which game of it.

**That index is a position in a run, not a measure of strength, and the difference matters.** In a
greedy-versus-greedy sweep, game 1 and game 10,000 are played by exactly the same policy -- the
number says which game, and nothing about progress. It becomes a progress axis only when the two
seats are playing DIFFERENT policies and one of them is being trained, which is Phase 6: what would
have to be recorded then is the checkpoint each seat played, and `policies` is the field with room
for it. Reading today's index as a learning curve would be reading noise.

**A trained agent is driven through `rl.env.Match`, not through `play_match`.** The checkpoint
still CHOOSES from `view(state, seat)` and nothing else -- that rule is untouched -- but the MASK
has to be built from the god state, and finding that out is worth recording: a `CHOOSE` answer can
name an instance the view redacts. Scout asks about the cards on top of the shared Aedyn, and a
view drops the Aedyn's instances entirely, so encoding that offer from the view raises
`Unaddressable`. Training never met it because `Match.mask` has always used the god state; only
this path tried the shortcut.

**One seat's view, not the god state.** You watch over a bot's shoulder, hidden hand and all, and
`--seat 1` watches over the other's. That is a smaller thing than it sounds: what a replay is FOR
is seeing what the agent did with what it could see, and a god view would show it holding cards its
policy never knew about. It also means the client draws a document of exactly the shape it already
draws in a real game.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import game  # noqa: E402
from aedyn_climb.text.actions import describe  # noqa: E402
from aedyn_climb.bots import GreedyBot, RandomBot  # noqa: E402
from aedyn_climb.bots.match import MatchSetup, play_match  # noqa: E402
from aedyn_climb.rl.policies import BotOpponent, ModelOpponent  # noqa: E402

#: Beside `client/fixtures/`, and gitignored for the same reason: a replay is a build product of a
#: seed and the engine, so regenerating one beats keeping it in step with the card set.
DEFAULT_DIR = REPO_ROOT / "client" / "replays"

BOTS = {"random": RandomBot, "greedy": GreedyBot}


def play_with_model(setup: MatchSetup, seat_policies: list, turn_cap: int | None):
    """Play a game where at least one seat is a checkpoint, and hand back its action log.

    `rl.env.Match` rather than `bots.match.play_match`, because the model needs a mask and only the
    match can build one -- see the note in the module docstring about why the view cannot. Both
    seats are `Opponent`s, the same shape training uses, and `frames()` then rebuilds the positions
    from the log exactly as it does for a bot game. A replay of an agent is the same document as a
    replay of a bot, which is what lets the client take either without knowing the difference.
    """
    from aedyn_climb.rl.env import Match

    caps = {} if turn_cap is None else {"turn_cap": turn_cap}
    match = Match(setup, **caps)
    while not match.over:
        seat_policies[match.player_to_act()].act(match)
    return match


def setup_from_db(path: Path, run_id: str, seed: int | None,
                  worst: bool) -> tuple[MatchSetup, dict[str, Any]]:
    """One match out of `results.db`, by seed or by "a game the agent lost".

    An eval run writes to the database rather than to JSONL, so `--from-run` cannot reach it. The
    setup is all that is needed to reproduce the game (hard rule 3), and the database has kept it.

    `--worst` is the analysis handle: of the games this run recorded, take a LOSS -- the longest
    one, because a long loss is a game that was playable rather than one decided by the opening.
    Watching what a policy does in games it wins says less than watching what it does in the ones
    it throws away.
    """
    from aedyn_climb.analysis import results_db

    connection = results_db.connect(path)
    if seed is not None:
        rows = connection.execute(
            "SELECT * FROM matches WHERE run_id = ? AND seed = ?", (run_id, seed)).fetchall()
    elif worst:
        rows = connection.execute(
            "SELECT * FROM matches WHERE run_id = ? AND winner IS NOT NULL"
            " ORDER BY turns DESC", (run_id,)).fetchall()
    else:
        rows = connection.execute(
            "SELECT * FROM matches WHERE run_id = ? ORDER BY match_id", (run_id,)).fetchall()
    if not rows:
        raise SystemExit(f"{path}: no matches for run {run_id}")
    row = rows[0]
    total = connection.execute(
        "SELECT COUNT(*) c FROM matches WHERE run_id = ?", (run_id,)).fetchone()["c"]
    setup = MatchSetup(seed=row["seed"],
                       harvesters=(row["harvester0"], row["harvester1"]),
                       starting_player=row["starting_player"])
    return setup, {"run": run_id, "index": row["match_id"] + 1, "total": total,
                   "winner": row["winner"], "turns": row["turns"]}


def frames(setup: MatchSetup, log: list[dict[str, Any]], seat: int) -> list[dict[str, Any]]:
    """One `{state, legal, blocked, action}` per position, starting before anybody has acted.

    Rebuilt by re-applying the log rather than by snapshotting during the match: `apply` is pure
    over plain data (hard rule 4), so this is the same sequence of states the match went through,
    and going through `new_game` again is what proves it.
    """
    state = game.new_game(setup.seed, setup.harvesters, setup.starting_player, setup.bags)
    built = [_frame(state, seat, None, "")]
    for action in log:
        # Described against the state BEFORE it: a BUY names the slot, and the card in that slot
        # is gone by the time the action has been applied.
        caption = describe(state, action)
        state = game.apply(state, action, check=False)
        built.append(_frame(state, seat, action, caption))
    return built


def _frame(state: dict[str, Any], seat: int, action: dict[str, Any] | None,
           caption: str) -> dict[str, Any]:
    """`action` is the one that PRODUCED this position, so frame 0 carries none. The client shows
    the caption as the answer to "what just happened", which is the question a replay is asked."""
    return {
        "state": game.view(state, seat),
        "legal": [],
        "blocked": [],
        "action": action,
        "caption": caption,
    }


def setup_from_run(path: Path, seed: int) -> tuple[MatchSetup, dict[str, Any]]:
    """The setup of one match out of a sweep's `.jsonl`, found by its seed, and where in the sweep
    it was.

    The **where** is the half that is new, and it is what makes a shelf of replays answerable
    rather than merely full: a game is `#4213 of 10000` in a named run, so two recordings can be
    compared knowing which sweep each came from. It is deliberately an INDEX and a filename rather
    than a claim about strength -- see the note in the module docstring about what does and does
    not measure progress.
    """
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for index, line in enumerate(lines):
        record = json.loads(line)
        found = record.get("setup", record)
        if found.get("seed") != seed:
            continue
        bags = found.get("bags")
        setup = MatchSetup(
            seed=found["seed"],
            harvesters=(found["harvesters"][0], found["harvesters"][1]),
            starting_player=found.get("starting_player", 0),
            bags=None if bags is None else (list(bags[0]), list(bags[1])),
        )
        return setup, {"run": path.name, "index": index + 1, "total": len(lines)}
    raise SystemExit(f"{path}: no match with seed {seed}")


def replay_name(setup: MatchSetup, seat: int) -> str:
    """What one recording is called.

    **The matchup is in the name, and it has to be.** The old `seed_7_seat_0.json` said nothing
    about who was playing and, worse, two different Harvester pairs replayed from the same seed
    wrote to the same file -- so recording a second matchup silently destroyed the first. The
    matchup is the thing a balance pass is actually looking for, so it goes first.
    """
    return f"{setup.harvesters[0]}_vs_{setup.harvesters[1]}_seed{setup.seed}_seat{seat}.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--harvesters", nargs=2, default=["nobb_apprentice", "bronn"])
    parser.add_argument("--starting-player", type=int, default=0, choices=(0, 1))
    parser.add_argument("--seat", type=int, default=0, choices=(0, 1),
                        help="whose view is recorded (default: 0)")
    parser.add_argument("--bot", default="greedy", choices=sorted(BOTS),
                        help="which policy plays both seats (default: greedy)")
    parser.add_argument("--from-run", type=Path, default=None,
                        help="a sweep's .jsonl; --seed then picks the match out of it")
    parser.add_argument("--from-db", type=Path, default=None,
                        help="results.db; use with --run-id, and --seed or --worst")
    parser.add_argument("--run-id", default=None, help="which run in --from-db")
    parser.add_argument("--worst", action="store_true",
                        help="with --from-db, take the LONGEST decided game in the run -- a long "
                             "game is one that was playable, so it shows more than a blowout")
    parser.add_argument("--model", type=Path, default=None,
                        help="a checkpoint to play instead of --bot")
    parser.add_argument("--model-seat", default="0", choices=("0", "1", "both"),
                        help="which seat the checkpoint plays; the other is --bot")
    parser.add_argument("--turn-cap", type=int, default=None)
    parser.add_argument("-o", "--out", type=Path, default=None)
    args = parser.parse_args(argv)

    source: dict[str, Any] | None = None
    if args.from_db is not None:
        if not args.run_id:
            parser.error("--from-db needs --run-id")
        setup, source = setup_from_db(args.from_db, args.run_id,
                                      None if args.worst else args.seed, args.worst)
    elif args.from_run is not None:
        setup, source = setup_from_run(args.from_run, args.seed)
    else:
        setup = MatchSetup(args.seed, (args.harvesters[0], args.harvesters[1]),
                           args.starting_player)

    # Seeded off the match seat by seat, the same way `watch_game.py` does it, because that is what
    # makes `--from-run` reproduce a sweep's game rather than merely a game with its setup.
    names = [args.bot, args.bot]
    if args.model is not None:
        # `ModelOpponent` is the same wrapper training and evaluation already use -- it chooses
        # from the view and takes its mask from the match. Writing a second one here would be two
        # definitions of how a checkpoint plays, and they would drift.
        from sb3_contrib import MaskablePPO

        agent = ModelOpponent(MaskablePPO.load(args.model, device="cpu"), args.model.stem)
        seat_policies = [BotOpponent(args.bot, setup.seed * 2),
                         BotOpponent(args.bot, setup.seed * 2 + 1)]
        for seat in ((0, 1) if args.model_seat == "both" else (int(args.model_seat),)):
            seat_policies[seat] = agent
            names[seat] = agent.name
        match = play_with_model(setup, seat_policies, args.turn_cap)
        log, outcome, winner, turns = match.log, match.outcome(), match.winner, match.state["turn"]
    else:
        policy = BOTS[args.bot]
        caps = {} if args.turn_cap is None else {"turn_cap": args.turn_cap}
        record = play_match(setup, (policy(setup.seed * 2), policy(setup.seed * 2 + 1)),
                            keep_log=True, **caps)
        log, outcome, winner, turns = record.log or [], record.outcome, record.winner, record.turns

    built = frames(setup, log, args.seat)
    out = args.out or DEFAULT_DIR / replay_name(setup, args.seat)
    out.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "setup": setup.as_json(),
        "seat": args.seat,
        "bot": args.bot if args.model is None else names[args.seat],
        # Per seat as well as the single name above. One policy plays both seats today, so the two
        # say the same thing -- but the moment Phase 6 puts a trained agent against a frozen
        # checkpoint they will not, and a shelf of replays recorded before that would be unable to
        # say which side was which.
        "policies": names,
        # Where this came from, when it came from a sweep: `{run, index, total}`. Absent for a
        # game generated on the spot, because there is no run it is the nth game of.
        "source": source,
        "outcome": outcome,
        "winner": winner,
        "turns": turns,
        "frames": built,
    }
    out.write_text(json.dumps(document) + "\n", encoding="utf-8")
    size = out.stat().st_size / (1024 * 1024)
    print(f"{out}: {len(built)} frames, {turns} turns, "
          f"{outcome} (winner {winner}), {size:.1f} MB")
    print(f"  seat 0 {names[0]}   seat 1 {names[1]}   recorded from seat {args.seat}")
    # The path is relative to the CLIENT project, so it carries the directory. Printing the bare
    # name sent the first agent replay to a file the client could not find, and an unreadable path
    # surfaces as a JSON parse error rather than as a missing file.
    hint = out.name if out.parent != DEFAULT_DIR else f"replays/{out.name}"
    print(f"  watch it:  godot --path client -- --replay={hint}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
