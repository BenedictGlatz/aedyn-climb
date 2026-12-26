"""One match: played, watched, and packed into a record.

Split out of `eval_agent.py`, which had grown into two jobs wearing one file -- "play a game and
write down what happened" and "schedule 1,440 of them and report the total". The seam is real:
nothing here knows what a run is, and nothing in the scheduler needs to know how a turn is watched.

**The probes are a registry rather than a parameter each.** They used to arrive as one boolean per
probe, threaded through `play_one`'s signature, the multiprocessing job tuple, and the reporting
block -- five edits to add one number, and a job tuple that grew a positional element every time.
They are named in a tuple now, so a new probe is one line here and one flag in the scheduler.

Every probe watches the AGENT only. The opponent's blunders are not the question a run is asking,
and counting them would make a checkpoint's numbers depend on who it happened to be playing.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "engine" / "src"))

from aedyn_climb import turn  # noqa: E402
from aedyn_climb.analysis import (exposure as exposure_probe,  # noqa: E402
                                  feeding as feeding_probe, lethal as lethal_probe,
                                  reach as reach_probe)
from aedyn_climb.bots.match import MatchSetup  # noqa: E402
from aedyn_climb.rl import checkpoint, manifest as manifest_lib  # noqa: E402
from aedyn_climb.rl.env import Match  # noqa: E402
from aedyn_climb.rl.move_filter import play_mask  # noqa: E402
from aedyn_climb.rl.policies import BotOpponent, ModelOpponent, RandomIndexOpponent  # noqa: E402

#: What each probe is called on the wire and on the command line, and how to make one.
PROBES: dict[str, Any] = {
    "lethal": lethal_probe.LethalProbe,
    "exposure": exposure_probe.ExposureProbe,
    "reach": reach_probe.ReachProbe,
    "feeding": feeding_probe.FeedProbe,
}

#: How each one is added up and printed. Kept beside `PROBES` so a probe added to one and not the
#: other is a visible omission rather than a silently missing paragraph.
REPORTS: dict[str, tuple[Any, Any]] = {
    "lethal": (lethal_probe.merge, lethal_probe.report),
    "exposure": (exposure_probe.merge, exposure_probe.report),
    "reach": (reach_probe.merge, reach_probe.report),
    "feeding": (feeding_probe.merge, feeding_probe.report),
}

#: Loaded once per worker process. A model reloaded per game would dominate the run time.
_WORKER: dict[str, object] = {}


class Watchers:
    """The probes enabled for one match, watched together.

    A thin thing on purpose: it holds the enabled probes and forwards one decision to each. What
    it buys is that both the searching path and the plain path have exactly one line of probe
    wiring, so the two cannot drift into watching different things -- which they would, being
    twenty lines apart and edited one at a time.
    """

    def __init__(self, names: tuple[str, ...]) -> None:
        self._probes = {name: PROBES[name]() for name in names if name in PROBES}

    def __bool__(self) -> bool:
        return bool(self._probes)

    def watch(self, state: dict, legal: list[dict], chosen: dict) -> None:
        for probe in self._probes.values():
            probe.watch(state, legal, chosen)

    def finish(self) -> None:
        """Close the last turn on the probes that defer a verdict to the end of one.

        `lethal` and `reach` hold an open turn; `exposure` and `feeding` settle each decision as
        it comes and have nothing to close. Asked for rather than listed, so a probe that grows a
        `finish` later is not silently left uncalled.
        """
        for probe in self._probes.values():
            closing = getattr(probe, "finish", None)
            if closing is not None:
                closing()

    def summaries(self) -> dict[str, Any]:
        return {name: probe.summary() for name, probe in self._probes.items()}


def make_opponent(spec: str, seed: int, device: str, block_waste: bool = False):
    """`random`, `greedy`, `random-index`, or `model:<path>`."""
    if spec.startswith("model:"):
        path = Path(spec.split(":", 1)[1])
        return ModelOpponent(checkpoint.load_for_play(path, device), path.stem,
                             block_waste=block_waste)
    if spec == "random-index":
        return RandomIndexOpponent(seed)
    return BotOpponent(spec, seed)


def play_one(model, opponent, setup: MatchSetup, agent_seat: int, device: str,
             deterministic: bool = True, probes: tuple[str, ...] = (), searcher=None,
             block_waste: bool = False, never_buy: str | None = None) -> dict:
    """One match: the agent in `agent_seat`, the opponent in the other.

    **Deterministic by default, and it has to match how the opponent plays.** `ModelOpponent`
    takes its argmax, so evaluating the subject by SAMPLING made the same checkpoint play two
    different strengths depending on which side of the table it sat -- an unfair comparison that
    cost the subject whatever the sampling noise was worth. Greedy is near-deterministic too, up
    to its tie-breaking.

    `probes` names what to watch. `lethal` counts the one-strike wins the agent was offered and
    whether it took them; `exposure` is its defensive twin, the kills it walked into; `reach` is
    the offensive one, the strikes it could have repositioned to make; `feeding` counts Fruits
    handed to the opponent for nothing. The first three cost `apply` calls -- `lethal` about 3.5%
    of a run and `reach` about 1.2%, measured -- and `feeding` costs nothing at all.
    """
    from aedyn_climb.rl import networks

    encode = networks.encoder_for_model(model).encode

    match = Match(setup, telemetry=True)
    watchers = Watchers(probes)
    while not match.over:
        player = match.player_to_act()
        if player != agent_seat:
            opponent.act(match)
            continue
        if searcher is not None:
            # **The probes read the position BEFORE the action, as they do on the plain path.**
            # A searching seat delivers one action per call like any other, so what changes here
            # is only who chose it -- which is the point: the telemetry has to stay comparable
            # between a searching agent and a plain one or the two runs cannot be read together.
            position, offers, before = match.state, match.legal(), len(match.log)
            searcher.act(match)
            if watchers and len(match.log) > before:
                watchers.watch(position, offers, match.log[before])
            continue
        vector = encode(match.view(player))
        mask = play_mask(match, block_waste, never_buy)
        index, _ = model.predict(vector, action_masks=mask, deterministic=deterministic)
        if watchers:
            # Before stepping, and against the same cached offer table the mask was built
            # from -- so what the probes read is exactly what the policy was choosing among.
            offers, chosen = match.legal(), match.indices()[int(index)]
            watchers.watch(match.state, offers, chosen)
        match.step(int(index))

    # Closes the last turn: a win still on the table when the game ended is a miss, and so is a
    # reposition never taken.
    watchers.finish()
    record = {
        "setup": setup.as_json(),
        "outcome": match.outcome(),
        "winner": match.state["winner"],
        "turns": match.state["turn"],
        "agent_seat": agent_seat,
        **watchers.summaries(),
        **match.tally.summary(),
    }
    return record


def use_rules(first_turn_hand: int) -> None:
    """Play this process's games with this first hand (Q78).

    Called in the parent AND in every worker: Windows starts workers from a fresh import, so a
    switch set only in the parent would silently measure the default rules.
    """
    turn.FIRST_TURN_HAND = first_turn_hand
    # The fingerprint is cached per process and was possibly taken before the switch.
    manifest_lib.rules_hash.cache_clear()


def init_worker(model_path: str, device: str, search: dict | None = None,
                block_waste: bool = False,
                first_turn_hand: int = turn.FIRST_TURN_HAND,
                never_buy: str | None = None) -> None:
    use_rules(first_turn_hand)
    checkpoint.single_threaded()
    set_worker(checkpoint.load_for_play(model_path, device), device, search, block_waste, never_buy)


def set_worker(model, device: str, search: dict | None = None,
               block_waste: bool = False, never_buy: str | None = None) -> None:
    """What every game of this process shares; called directly when there is no pool."""
    _WORKER["model"], _WORKER["device"], _WORKER["search"] = model, device, search
    _WORKER["block_waste"], _WORKER["never_buy"] = block_waste, never_buy


def make_searcher(model, device: str):
    """A `SearchOpponent` for the AGENT seat, or `None` to leave it playing the plain policy.

    **The value net scores leaves; the checkpoint still supplies the prior and the fallback.**
    Keeping that split is what makes a searching run comparable to a plain one -- the actions on
    offer are the same, only the choosing changes.
    """
    spec = _WORKER.get("search")
    if not spec:
        return None
    from aedyn_climb.rl import search_policy
    from aedyn_climb.rl.search_policy import SearchOpponent
    from aedyn_climb.rl.value_net import NetEvaluator, load as load_value_net

    evaluator = None
    if spec.get("value_net"):
        net, meta = load_value_net(Path(spec["value_net"]), device)
        evaluator = NetEvaluator(net, device, scalars=bool(meta.get("scalars")),
                                 names=meta.get("scalar_names"))
    return SearchOpponent(model, "search", device=device, width=spec["width"],
                          budget=spec["budget"], expand=spec["expand"],
                          promote_unlocks=spec.get("promote_unlocks", False),
                          trust=spec.get("trust", search_policy.TRUST),
                          keep_policy_line=spec.get("keep_policy_line", True),
                          evaluator=evaluator)


def play_job(job: tuple) -> dict:
    """One match in a worker. Returns a plain dict either way: an exception here would lose the
    reproduction, so a failure is packed up and returned like any other result."""
    (number, pair, seat, seed, bags, opponent_spec, opponent_seed, deterministic, probes) = job
    setup = MatchSetup(seed=seed, harvesters=tuple(pair), starting_player=0,
                       bags=None if bags is None else tuple(list(b) for b in bags))
    device = str(_WORKER["device"])
    block_waste = bool(_WORKER.get("block_waste"))
    opponent = make_opponent(opponent_spec, opponent_seed, device, block_waste)
    try:
        record = play_one(_WORKER["model"], opponent, setup, seat, device,
                          deterministic=deterministic, probes=tuple(probes),
                          searcher=make_searcher(_WORKER["model"], device),
                          block_waste=block_waste, never_buy=_WORKER.get("never_buy"))
    except Exception as error:  # noqa: BLE001 -- reported, with the seed that reproduces it
        return {"setup": setup.as_json(), "outcome": "crash", "winner": None, "turns": 0,
                "agent_seat": seat, "match_id": number,
                "error": f"{type(error).__name__}: {error}"}
    record["match_id"] = number
    return record
