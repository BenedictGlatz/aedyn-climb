"""One action, in words.

Used three times over and written once: the action-log dump, the legal-action list, and -- when
the interactive loop arrives -- the menu a person picks from. That is why `describe` takes the
state the action is *about to be applied to*: a BUY names a row and a slot, and the card sitting
in that slot is the only thing worth reading, so the description has to look it up.

Describing an action after it has been applied therefore needs the state from before it, which
is what `render_action_log` walks.
"""

from __future__ import annotations

from typing import Any

from .. import locale, market, state as st
from .board import name_of

State = dict[str, Any]
Action = dict[str, Any]


def tile_text(tile: dict[str, int]) -> str:
    return locale.text("ui.label.tile", x=tile["x"], y=tile["y"])


def _card(state: State, iid: str) -> str:
    """A card by name and by instance id. The id is not a display string -- it is the handle a
    bug report quotes -- so it sits outside the localised part rather than inside a key."""
    return f"{name_of(state, iid)}[{iid}]" if st.exists(state, iid) else iid


def _path(path: list[dict[str, int]]) -> str:
    return "->".join(tile_text(step) for step in path)


def _buy(state: State, action: Action, player: int) -> str:
    row, slot = action["row"], action["slot"]
    iid = st.pile(state, row, "observation")[slot]
    due = market.price(state, player, row, slot)
    return locale.text(
        "ui.action.buy",
        card=_card(state, iid) if iid else locale.text("ui.label.empty"),
        row=locale.text("ui.row.own" if row == player else "ui.row.cross"),
        cost=locale.text("ui.label.cost", cost=locale.text("ui.label.unknown")
                         if due is None else due),
    )


def _choose(state: State, action: Action) -> str:
    """A CHOOSE carries exactly one of five answers, so the description names whichever is
    present rather than trying to be a sentence about all of them."""
    if action.get("targets") is not None:
        cards = ", ".join(_card(state, iid) for iid in action["targets"])
        what = locale.text("ui.choose.targets", cards=cards or locale.text("ui.choose.nothing"))
    elif action.get("number") is not None:
        what = locale.text("ui.choose.number", number=action["number"])
    elif action.get("order") is not None:
        what = locale.text("ui.choose.order", order=", ".join(str(i) for i in action["order"]))
    elif action.get("tile") is not None:
        what = locale.text("ui.choose.tile", tile=tile_text(action["tile"]))
    elif action.get("consumer") is not None:
        what = locale.text("ui.choose.consumer", card=_card(state, action["consumer"]))
    else:
        what = locale.text("ui.choose.nothing")
    return locale.text("ui.action.choose", what=what)


def describe(state: State, envelope: Action) -> str:
    """`envelope` is a full action envelope -- player and all -- as `legal_actions` returns."""
    player, action = envelope["player"], envelope["action"]
    kind = action["type"]
    if kind == "MOVE":
        return locale.text("ui.action.move", card=_card(state, action["iid"]),
                           path=_path(action["path"]))
    if kind == "SUMMON":
        return locale.text("ui.action.summon", card=_card(state, action["iid"]),
                           tile=tile_text(action["tile"]))
    if kind == "STRIKE":
        return locale.text("ui.action.strike", card=_card(state, action["attacker"]),
                           target=_card(state, action["target"]))
    if kind == "EAT_FRUIT":
        return locale.text("ui.action.eat_fruit", fruit=_card(state, action["fruit"]),
                           consumer=_card(state, action["consumer"]))
    if kind == "ACTIVATE":
        return locale.text("ui.action.activate", card=_card(state, action["iid"]),
                           index=action["effect_index"])
    if kind == "BUY":
        return _buy(state, action, player)
    if kind == "REFRESH":
        iid = st.pile(state, player, "observation")[action["slot"]]
        return locale.text("ui.action.refresh", row=locale.text("ui.row.own"),
                           card=_card(state, iid) if iid else locale.text("ui.label.empty"))
    if kind == "BEGIN_STEP":
        return locale.text("ui.action.begin_step",
                           step=locale.text(f"ui.step.{action['step']}"))
    if kind == "END_TURN":
        return locale.text("ui.action.end_turn")
    if kind == "PASS":
        return locale.text("ui.action.pass")
    if kind == "CHOOSE":
        return _choose(state, action)
    raise KeyError(f"no description for action type {kind!r}")


def describe_all(state: State, envelopes: list[Action]) -> list[str]:
    """The legal actions, numbered. The number is the index into the list the caller passed, so
    a menu and a log line agree about which action is which."""
    return [f"{index:>3}  P{envelope['player']}  {describe(state, envelope)}"
            for index, envelope in enumerate(envelopes)]
