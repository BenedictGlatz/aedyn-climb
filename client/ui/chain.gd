## What is on the chain, and what question is open. A reader, not a rule.
##
## Step 10's half of `steps.gd`, and the same discipline: every field below is copied out of
## `pending` or out of the engine's own `legal`, and nothing here works out whose window it is,
## which effects may respond, or what a legal answer would be. Q23's model lives in the engine and
## `rules_in_depth.md` states it; this file only says what to draw.
##
## **The two questions a chain UI has to answer are different questions.** *What is on the chain*
## comes from `pending.chain` -- it is public, both players see it, and it is drawn whether or not
## anybody is being asked anything. *What is being asked* comes from `pending.decision` together
## with the answers the engine enumerated in `legal`, and it belongs to exactly one seat. A client
## that read the first and inferred the second would be re-deriving priority, which is the rule
## `pending.priority` already carries.
##
## **A RESPOND window needs almost nothing from here.** The quick effects a player may add are
## ordinary `EAT_FRUIT` and `ACTIVATE` entries with an actor, so `targets.gd` and the hand already
## light them exactly as they light a Fruit on an ordinary turn -- which is the point of the engine
## enumerating responses into the same list. What is missing is only the `PASS`, and the fact that
## a window is open at all.
class_name Chain
extends RefCounted

## The decision kinds, spelled as `state.json`'s `decision_kind` vocabulary spells them.
const RESPOND := "RESPOND"
const ORDER_TRIGGERS := "ORDER_TRIGGERS"
const CHOOSE_TARGETS := "CHOOSE_TARGETS"
const CHOOSE_TILE := "CHOOSE_TILE"
const CHOOSE_NUMBER := "CHOOSE_NUMBER"
const CHOOSE_CONSUMER := "CHOOSE_CONSUMER"


## Everything the chain UI draws, as plain data:
##
##     {links: [link], triggers: [trigger], resolving: bool,
##      kind: String, asked: bool, answers: {...}}
##
## `asked` is whether the open question is THIS seat's to answer. A chain gives the inactive
## player decisions too, so it is not the same question as whose turn it is -- and on the seat
## that is merely watching, `legal` is empty and there is nothing to offer.
static func read(state: Dictionary, legal: Array) -> Dictionary:
	var seat := _seat(state)
	var pending: Dictionary = state.get("pending", {})
	var decision: Variant = pending.get("decision")
	var open: Dictionary = decision if decision is Dictionary else {}
	var reading := {
		"links": _frames(state, pending.get("chain", []), seat),
		"triggers": _frames(state, pending.get("triggers", []), seat),
		# Null priority with a non-empty chain is the engine mid-resolution (chain.py). Nobody is
		# being asked anything and the picture should say so rather than looking like a stall.
		"resolving": not (pending.get("chain", []) as Array).is_empty()
			and pending.get("priority") == null and open.is_empty(),
		"kind": str(open.get("kind", "")),
		"asked": not open.is_empty() and int(open.get("player", -1)) == seat
			and not legal.is_empty(),
		"answers": answers(legal),
	}
	return reading


## The engine's enumerated answers, sorted by the shape of their payload:
##
##     {pass: entry|{}, sets: [{ids, entry}], tiles: {Vector2i: entry},
##      numbers: [{value, entry}], orders: [{order, entry}], nothing: entry|{}}
##
## One CHOOSE answers all six kinds of question (`action.json`), so which field a legal entry
## lands in is decided by what it CARRIES -- there is no table of kind → payload here, and adding
## one would be the engine's rule about what answers what, written a second time in GDScript.
##
## `sets` keeps whole answers rather than loose ids because an `up_to 2` question is answered by
## one CHOOSE naming both cards. The picking UI accumulates until what it holds IS one of these.
static func answers(legal: Array) -> Dictionary:
	var found := {"pass": {}, "sets": [], "tiles": {}, "numbers": [], "orders": [], "nothing": {}}
	for entry in legal:
		var action: Dictionary = entry.get("action", {})
		match str(action.get("type", "")):
			"PASS":
				found["pass"] = entry
			"CHOOSE":
				_sort_choice(found, action, entry)
	return found


static func _sort_choice(found: Dictionary, action: Dictionary, entry: Dictionary) -> void:
	if action.has("order"):
		found["orders"].append({"order": _ints(action["order"]), "entry": entry})
	elif action.has("number"):
		found["numbers"].append({"value": int(action["number"]), "entry": entry})
	elif action.has("tile"):
		var tile: Dictionary = action["tile"]
		found["tiles"][Vector2i(int(tile["x"]), int(tile["y"]))] = entry
	elif action.has("consumer"):
		found["sets"].append({"ids": [str(action["consumer"])], "entry": entry})
	elif action.has("targets"):
		var ids: Array = []
		for iid in action["targets"]:
			ids.append(str(iid))
		# An answer naming nobody is a real answer: it is what the engine offers when the question
		# has no legal target left, and it has to be pressable or the chain stops here.
		if ids.is_empty():
			found["nothing"] = entry
		else:
			found["sets"].append({"ids": ids, "entry": entry})
	else:
		found["nothing"] = entry


## Every instance any answer names, as `iid -> true`. What a picking UI may light.
static func candidates(sets: Array) -> Dictionary:
	var found: Dictionary = {}
	for answer in sets:
		for iid in answer["ids"]:
			found[iid] = true
	return found


## The answer that names exactly these instances, or an empty dictionary for none. Order does not
## matter: a CHOOSE names a SET of targets, and the order they were clicked in is a fact about the
## mouse rather than about the answer.
static func answer_for(sets: Array, picked: Array) -> Dictionary:
	for answer in sets:
		var ids: Array = answer["ids"]
		if ids.size() != picked.size():
			continue
		var same := true
		for iid in ids:
			if not picked.has(iid):
				same = false
				break
		if same:
			return answer["entry"]
	return {}


## Whether some larger answer starts with everything picked so far -- i.e. whether adding another
## card could still lead somewhere.
##
## This is what decides whether a click sends at once or waits for a confirmation, and it is a
## fact about the offered list rather than a rule: where nothing extends the pick, waiting would
## make every single-target question cost two clicks for no reason.
static func extendable(sets: Array, picked: Array) -> bool:
	for answer in sets:
		var ids: Array = answer["ids"]
		if ids.size() <= picked.size():
			continue
		var covers := true
		for iid in picked:
			if not ids.has(iid):
				covers = false
				break
		if covers:
			return true
	return false


## One link or one waiting trigger, flattened for drawing:
##
##     {kind, source, card_id, effect_index, mine}
##
## `card_id` is what the inspector and the card renderer take, and it is looked up rather than
## carried: a frame names the INSTANCE, because two copies of one card are two links.
static func _frames(state: Dictionary, frames: Array, seat: int) -> Array:
	var read: Array = []
	for frame in frames:
		var source := str(frame.get("source", ""))
		read.append({
			"kind": str(frame.get("kind", "EFFECT")),
			"source": source,
			"card_id": str(state.get("instances", {}).get(source, {}).get("card_id", "")),
			"effect_index": int(frame.get("effect_index", -1)),
			"mine": int(frame.get("resolver", -1)) == seat,
		})
	return read


static func _ints(raw: Array) -> Array:
	var numbers: Array = []
	for value in raw:
		numbers.append(int(value))
	return numbers


## Which seat is reading this document, or -1 when it is nobody's view -- the same guard
## `steps.gd` makes, for the same reason.
static func _seat(state: Dictionary) -> int:
	var perspective: Variant = state.get("perspective")
	if not (perspective is float or perspective is int):
		return -1
	var players: Array = state.get("players", [])
	return int(perspective) if int(perspective) < players.size() else -1
