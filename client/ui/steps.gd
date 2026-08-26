## Where the turn stands, read out of the state and out of `legal`. A reader, not a rule.
##
## Step 9a's whole difficulty is that "which Step is open" is a fact the engine works out and the
## protocol does not spell out. `legal.open_step()` reads it off the board -- a card that has moved
## says the Movement Step is under way -- and re-deriving that here would be game logic in the
## client (CLAUDE.md hard rule 1). So this reads it from the one place a client is entitled to: the
## SHAPE of the list the engine sent.
##
## The engine offers `END_STEP` for every Step a player may take right now, and that is
## `[the open one]` when one is under way and `[every unspent one]` when none is. So:
##
## * a Step the state says is spent is **SPENT**;
## * a Step with an `END_STEP` in `legal`, while some other unspent Step has none, is **OPEN** --
##   the engine excluded the others, and only an open Step does that;
## * a Step with an `END_STEP` and no excluded sibling is **OFFERED** -- free to begin;
## * anything else is **LOCKED**: another Step is under way, a chain is open, or it is not this
##   seat's turn at all.
##
## **The one case this cannot tell apart is the one where the difference means nothing.** With a
## single unspent Step left, "under way" and "not begun" offer exactly the same actions, so there
## is nothing on screen to get wrong. The distinction is only ever legible when it EXCLUDES
## another Step, and exactly then it is derivable. That is why the ambiguity is written down here
## rather than fixed by reading `moved_this_turn` -- which would be the engine's rule, restated.
class_name Steps
extends RefCounted

## The three Steps of the Action Phase, in the order the bar prints them. The words are the
## registry's `turn_step` vocabulary, and `ui.step.<name>` is what they print as.
const NAMES := ["movement", "summon", "strike"]

## Already taken this turn. Nothing can be done in it again.
const SPENT := "spent"
## Part-way through: the engine is offering this Step and refusing the others.
const OPEN := "open"
## Free to begin.
const OFFERED := "offered"
## Not spent and not offered -- somebody else's turn, another Step under way, or a chain open.
const LOCKED := "locked"


## Everything the bar draws, as plain data.
##
##     {turn, phase, yours, acting, steps: {name: STATE}, end_step: {name: entry},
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
		"end_step": {},
		"end_turn": {},
	}

	for entry in legal:
		var action: Dictionary = entry.get("action", {})
		match str(action.get("type", "")):
			"END_STEP":
				reading["end_step"][str(action.get("step", ""))] = entry
			"END_TURN":
				reading["end_turn"] = entry

	var used := _steps_used(state)
	var offered: Dictionary = reading["end_step"]
	# How many Steps are still available in principle. When the engine offers fewer than that, the
	# ones it left out are the ones an open Step is excluding.
	var unspent := 0
	for name in NAMES:
		if not used.get(name, false):
			unspent += 1

	for name in NAMES:
		if not reading["yours"]:
			# `steps_used` is not cleared until this seat's own next Preparation, so on the
			# opponent's turn it still describes the turn just finished. Reporting that as three
			# spent Steps would be reading last turn's board as this one's.
			reading["steps"][name] = LOCKED
		elif used.get(name, false):
			reading["steps"][name] = SPENT
		elif not offered.has(name):
			reading["steps"][name] = LOCKED
		elif offered.size() < unspent:
			reading["steps"][name] = OPEN
		else:
			reading["steps"][name] = OFFERED
	return reading


## The seat's own `steps_used`, or an empty dictionary when the document is nobody's view.
##
## A "god" state has no seat and therefore no hand and no Steps of its own -- the same guard
## `hand_bar.gd` makes, and for the same reason: a client only ever shows the seat it is sitting
## in, and `perspective` is what says which that is.
static func _steps_used(state: Dictionary) -> Dictionary:
	var seat := _seat(state)
	if seat < 0:
		return {}
	var player: Dictionary = state["players"][seat]
	return player.get("steps_used", {})


## Which seat is reading this document, or -1 when it is nobody's view.
static func _seat(state: Dictionary) -> int:
	var perspective: Variant = state.get("perspective")
	if not (perspective is float or perspective is int):
		return -1
	var players: Array = state.get("players", [])
	return int(perspective) if int(perspective) < players.size() else -1
