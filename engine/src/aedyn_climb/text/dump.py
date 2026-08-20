"""A whole state, and a whole game, as text.

`render_state` is what a person reads when something has gone wrong: the grid, a legend naming
every card on it, both players' zones, and whatever the chain is holding. It works on a **view**
as readily as on the god state -- a hidden zone prints its count, which is exactly what a player
sees across the table -- so the Phase 4 bots can be run on views and still be debuggable.

`render_action_log` is the other half of hard rule 3. A seed and an action log reproduce a game;
this turns that log into sentences, replaying as it goes because an action can only be described
against the state it was legal in.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable

from .. import cards, effective, locale, market, state as st
from .actions import describe
from .board import board_lines

State = dict[str, Any]
Action = dict[str, Any]


def _player_name(state: State, player: int) -> str:
    harvester = st.harvester(state, player)
    card_id = st.instance(state, harvester)["card_id"]
    return locale.text("ui.player.name", index=player, harvester=locale.card_name(card_id))


def _header(state: State) -> str:
    if state["winner"] is not None:
        return locale.text("ui.header.over", turn=state["turn"],
                           player=_player_name(state, state["winner"]))
    phase = locale.text("ui.phase." + state["phase"].lower())
    acting = st.player_to_act(state)
    if acting is None:
        return locale.text("ui.header.stuck", turn=state["turn"], phase=phase)
    return locale.text("ui.header.state", turn=state["turn"], phase=phase,
                       player=_player_name(state, acting))


def _legend(state: State) -> list[str]:
    """Every card on the field, in full. The grid truncates names to seven columns; this is
    where you find out which Trunkswinging thing `Trunks` was."""
    lines = []
    for iid, inst in sorted(st.field(state)):
        card_id = inst.get("card_id")
        if card_id is None:
            continue
        stats = effective.stats(state, iid)
        marks = []
        if inst.get("damage"):
            marks.append(locale.text("ui.label.damage", damage=inst["damage"]))
        if inst.get("exhausted"):
            marks.append(locale.text("ui.label.exhausted"))
        keywords = sorted(effective.keywords(state, iid))
        suffix = "  (" + "; ".join(marks) + ")" if marks else ""
        lines.append(
            f"    P{inst['controller']} {locale.card_name(card_id)}[{iid}] "
            f"{stats['attack']}/{effective.remaining_hp(state, iid)}/{stats['movement']}"
            f"{' ' + ','.join(keywords) if keywords else ''}{suffix}"
        )
    return lines


def _zone_summary(state: State, player: int, zone: str) -> str:
    contents = state["players"][player][zone]
    label = locale.text("ui.zone." + zone)
    if isinstance(contents, dict):
        return f"{label} {locale.text('ui.label.hidden', count=contents['count'])}"
    return f"{label} {len(contents)}"


def _card_list(state: State, iids: Iterable[str]) -> str:
    names = [f"{locale.card_name(st.card_id(state, iid))}[{iid}]" for iid in iids]
    return ", ".join(names) if names else locale.text("ui.label.empty")


def _observation(state: State, player: int) -> str:
    """Prices are the owner's, which is the number that matters when reading your own row. A
    cross-buy costs more, and the BUY description says so at the point of buying."""
    parts = []
    for slot, iid in enumerate(st.pile(state, player, "observation")):
        if iid is None:
            parts.append(f"{slot}: {locale.text('ui.label.empty')}")
            continue
        due = market.price(state, player, player, slot)
        cost = locale.text("ui.label.cost", cost=due) if due is not None else ""
        parts.append(f"{slot}: {locale.card_name(st.card_id(state, iid))}[{iid}] {cost}".strip())
    return " | ".join(parts)


def _player_block(state: State, player: int) -> list[str]:
    used = [step for step, done in st.steps_used(state, player).items() if done]
    steps = ", ".join(locale.text("ui.step." + step) for step in used)
    head = (f"  {_player_name(state, player)} | "
            f"{st.root(state, player)} {locale.text('ui.label.root')} | "
            f"{locale.text('ui.label.steps_used')}: "
            f"{steps or locale.text('ui.label.steps_none')}")
    if state["players"][player]["refresh_used"]:
        head += f" | {locale.text('ui.label.refresh_used')}"
    hand = state["players"][player]["hand"]
    hand_text = (locale.text("ui.label.hidden", count=hand["count"])
                 if isinstance(hand, dict) else _card_list(state, hand))
    return [
        head,
        f"    {locale.text('ui.zone.hand')}: {hand_text}",
        f"    {locale.text('ui.zone.observation')}: {_observation(state, player)}",
        "    " + " | ".join(_zone_summary(state, player, zone)
                            for zone in ("deck", "drained", "decay", "observation_decay")),
    ]


def _pending_block(state: State) -> list[str]:
    """Only printed when there is something to print. A chain that is empty on almost every line
    of a dump would drown the lines where it is not."""
    pending = state["pending"]
    lines = []
    if pending["chain"]:
        links = [locale.text("ui.label.link", card=link.get("source", "?"),
                             index=link.get("effect_index", "?")) for link in pending["chain"]]
        lines.append(f"  {locale.text('ui.label.chain')}: " + " <- ".join(links))
        priority = pending["priority"]
        shown = locale.text("ui.label.resolving") if priority is None else f"P{priority}"
        lines.append(f"  {locale.text('ui.label.priority')}: {shown}")
    if pending["triggers"]:
        lines.append(f"  {locale.text('ui.label.triggers')}: {len(pending['triggers'])}")
    if pending["decision"]:
        lines.append(f"  {locale.text('ui.label.decision')}: {pending['decision'].get('kind')}")
    return lines


def render_state(state: State) -> str:
    """The whole readable state. Newline-joined, so a caller prints it and nothing else."""
    aedyn = state["aedyn"]
    left = aedyn["count"] if isinstance(aedyn, dict) else len(aedyn)
    lines = [_header(state), ""]
    lines += board_lines(state)
    lines += _legend(state)
    lines.append("")
    for player in (0, 1):
        lines += _player_block(state, player)
    lines += _pending_block(state)
    lines.append(f"  {locale.text('ui.label.aedyn', count=left)}")
    return "\n".join(lines)


def render_action_log(state: State, actions: Iterable[Action],
                      apply_fn: Callable[..., State] | None = None) -> str:
    """Replay `actions` from `state`, describing each against the state it was chosen in.

    `apply_fn` is injected rather than imported at module level so that this stays a renderer --
    it takes `game.apply` in practice, and a test can hand it something that counts calls.
    """
    if apply_fn is None:
        from ..apply import apply as apply_fn
    lines = [locale.text("ui.label.log")]
    turn = None
    for index, envelope in enumerate(actions):
        if state["turn"] != turn:
            turn = state["turn"]
            lines.append("  -- " + locale.text("ui.label.turn_of", turn=turn))
        lines.append(f"  {index:>4}  P{envelope['player']}  {describe(state, envelope)}")
        state = apply_fn(state, envelope)
    return "\n".join(lines)


def card_title(card_id: str) -> str:
    """A card's name and printed cost, for a list that is about card types rather than about
    instances on a board."""
    cost = cards.card(card_id)["cost"]
    name = locale.card_name(card_id)
    return name if cost is None else f"{name} ({locale.text('ui.label.cost', cost=cost)})"
