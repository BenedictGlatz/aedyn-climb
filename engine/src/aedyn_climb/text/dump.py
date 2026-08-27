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

from . import panels
from .. import cards, effective, locale, state as st
from .actions import describe
from .board import board_lines, range_text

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
    """Every card on the field, in full: name, stats, **reach**, keywords and marks.

    The grid truncates names to seven columns and can only say *that* a tile is threatened, not
    by which card or how far. This is where that is answered, which is why the reach is printed
    in world directions rather than the card-local ones the card itself is written in.
    """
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
            f"  P{inst['controller']} {locale.card_name(card_id)}[{iid}] "
            f"{stats['attack']}/{effective.remaining_hp(state, iid)}/{stats['movement']}"
            f"  {range_text(state, iid)}"
            f"{' ' + ','.join(keywords) if keywords else ''}{suffix}"
        )
    return lines


def _threat_key() -> str:
    """What the marks on the empty tiles mean. One line, because a board nobody can read is a
    board nobody checks."""
    return (f"  {locale.text('ui.panel.threatened')} "
            f". {locale.text('ui.panel.threat_p0')}   "
            f": {locale.text('ui.panel.threat_p1')}   "
            f"* {locale.text('ui.panel.threat_both')}")


def _card_list(state: State, iids: Iterable[str]) -> str:
    names = [f"{locale.card_name(st.card_id(state, iid))}[{iid}]" for iid in iids]
    return ", ".join(names) if names else locale.text("ui.label.empty")


def _player_block(state: State, player: int) -> list[str]:
    """What the side panels cannot show: which Steps are spent, and what is actually in hand.

    Counts moved out to `panels.py` when the zones were drawn beside the board -- printing them
    twice would be two places to disagree, and the panel is the one a reader looks at.
    """
    used = [step for step, done in st.steps_used(state, player).items() if done]
    steps = ", ".join(locale.text("ui.step." + step) for step in used)
    head = (f"  {_player_name(state, player)} | "
            f"{locale.text('ui.label.steps_used')}: "
            f"{steps or locale.text('ui.label.steps_none')}")
    # Which Step is OPEN is a different question from which are spent -- a Step is spent by being
    # entered, so the one under way appears in both lists and only this line says so.
    open_step = st.open_step(state, player)
    if open_step is not None:
        head += (f" | {locale.text('ui.label.step_open')}: "
                 f"{locale.text('ui.step.' + open_step)}")
    if state["players"][player]["refresh_used"]:
        head += f" | {locale.text('ui.label.refresh_used')}"
    hand = state["players"][player]["hand"]
    hand_text = (locale.text("ui.label.hidden", count=hand["count"])
                 if isinstance(hand, dict) else _card_list(state, hand))
    return [head, f"    {locale.text('ui.zone.hand')}: {hand_text}"]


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
    """The whole readable state, laid out the way the table is.

    The Aedyn and both Observations on the left, the field in the middle, each player's own piles
    on the right -- which is where `rules_overview.md` puts them, and the reason a cross-buy feels
    like reaching across is that on this page it is.
    """
    field = board_lines(state)
    width = max(len(line) for line in field)
    middle = [line.ljust(width) for line in field]
    height = len(middle)
    lines = [_header(state), ""]
    lines += panels.beside(panels.observation_column(state, height), middle,
                           panels.piles_column(state, height))
    lines.append(_threat_key())
    lines.append("")
    lines += _legend(state)
    lines.append("")
    for player in (0, 1):
        lines += _player_block(state, player)
    lines += _pending_block(state)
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
