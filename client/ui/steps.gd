## Where the turn stands, read out of the state and out of `legal`. A reader, not a rule.
##
## Step 9a had to work out which Step was open from the SHAPE of `legal`, because the engine
## derived it off the board -- a card that had moved said the Movement Step was under way -- and
## the protocol never wrote it down. That is over. A Step is now **entered**, with `BEGIN_STEP`,
## and `player.open_step` says which one the player is in. Nothing on the board is legal until a
## Step has been entered, so the fact had to become a fact the state carries.
##
## What a chip is, therefore:
##
## * a Step the state says is used **and** open is **OPEN** -- the player is in it now;
## * a Step that is used and not open is **SPENT** -- it has been taken and cannot be returned to;
## * a Step with a `BEGIN_STEP` in `legal` is **OFFERED** -- pressing it enters it;
## * anything else is **LOCKED**: not this seat's turn, or a chain is open.
##
## A Step is spent by being ENTERED rather than by being finished, which is why `steps_used` and
## `open_step` are both read: the Step under way appears in both, and only their difference tells
## OPEN from SPENT.
class_name Steps
extends RefCounted

## The three Steps of the Action Phase, in the order the bar prints them. The words are the
## registry's `turn_step` vocabulary, and `ui.step.<name>` is what they print as.
const NAMES := ["movement", "summon", "strike"]

## Already taken this turn, and left. Nothing can be done in it again.
const SPENT := "spent"
## The Step the player is in. The only one the engine offers board actions from.
const OPEN := "open"
## Free to enter.
const OFFERED := "offered"
## Not enterable -- somebody else's turn, or a chain open.
const LOCKED := "locked"


## Everything the bar draws, as plain data.
##
##     {turn, phase, yours, acting, steps: {name: STATE}, begin_step: {name: entry},
##      end_turn: entry|{}}
##
## `entry` is the engine's own `legal` entry, kept whole so that acting on it is echoing a
## document the engine wrote rather than building one here. `acting` is simply whether `legal` is
## non-empty, which is the server's deliberate signal that it is not this seat's move, and
## `yours` is whether the turn itself belongs to this seat -- **not the same question.** A chain
## gives the inactive player decisions too, so a seat can be acting on somebody else's turn.
static func read(state: Dictionary, legal: Array) -> Dictionary:
	var seat := _seat(state)
	var reading := {
		"turn": int(state.get("turn", 0)),
		"phase": str(state.get("phase", "")),
		"yours": seat >= 0 and int(state.get("active_player", -1)) == seat,
		"acting": not legal.is_empty(),
		"steps": {},
		"begin_step": {},
		"end_turn": {},
	}

	for entry in legal:
		var action: Dictionary = entry.get("action", {})
		match str(action.get("type", "")):
			"BEGIN_STEP":
				reading["begin_step"][str(action.get("step", ""))] = entry
			"END_TURN":
				reading["end_turn"] = entry

	var used := _used(state)
	var open := _open_step(state)
	var offered: Dictionary = reading["begin_step"]

	for name in NAMES:
		if not reading["yours"]:
			# `steps_used` is not cleared until this seat's own next Preparation, so on the
			# opponent's turn it still describes the turn just finished. Reporting that as three
			# spent Steps would be reading last turn's board as this one's.
			reading["steps"][name] = LOCKED
		elif name == open:
			reading["steps"][name] = OPEN
		elif used.get(name, false):
			reading["steps"][name] = SPENT
		elif offered.has(name):
			reading["steps"][name] = OFFERED
		else:
			reading["steps"][name] = LOCKED
	return reading


## The seat's own `steps_used`, or an empty dictionary when the document is nobody's view.
##
## A "god" state has no seat and therefore no hand and no Steps of its own -- the same guard
## `hand_bar.gd` makes, and for the same reason: a client only ever shows the seat it is sitting
## in, and `perspective` is what says which that is.
static func _used(state: Dictionary) -> Dictionary:
	var player := _player(state)
	return player.get("steps_used", {})


## Which Step the seat is in, or "" for none. Read, never derived: working it out from the board
## would be the engine's rule restated in GDScript (CLAUDE.md hard rule 1).
static func _open_step(state: Dictionary) -> String:
	var player := _player(state)
	var open: Variant = player.get("open_step")
	return str(open) if open is String else ""


static func _player(state: Dictionary) -> Dictionary:
	var seat := _seat(state)
	if seat < 0:
		return {}
	return state["players"][seat]


## Which seat is reading this document, or -1 when it is nobody's view.
static func _seat(state: Dictionary) -> int:
	var perspective: Variant = state.get("perspective")
	if not (perspective is float or perspective is int):
		return -1
	var players: Array = state.get("players", [])
	return int(perspective) if int(perspective) < players.size() else -1
