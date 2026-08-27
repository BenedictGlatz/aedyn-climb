## Which tiles a legal action points at. A reader, not a rule.
##
## The whole of step 9 rests on one sentence from CLAUDE.md hard rule 1: **the client never works
## out what is legal.** The engine already sent the answer -- `legal` arrives in the same STATE
## frame as the board, for exactly this reason -- so this file does no reachability, no range and
## no cost arithmetic. It reads tiles out of actions somebody else decided were legal.
##
## The distinction is worth stating because the two look identical on screen. Lighting the tiles a
## card "can reach" is game logic; lighting the tiles that appear in `legal` is transcription. Only
## the second one stays right when a Symbiosis aura, a Taunt or an exhausted state changes what is
## really possible -- and only the second one lights nothing at all when `legal` is empty, which is
## how a player learns it is not their turn.
##
## Every action type is handled by the table below rather than by a branch, so the eleventh action
## type is a row here and not a new `if`.
class_name Targets
extends RefCounted

## What each action type names, per `shared/protocol/action.json`.
##
## * `actor` -- the field holding the instance the player is acting WITH. It is what a click
##   selects, and it is not always called `iid`: a STRIKE acts with its `attacker` and an
##   EAT_FRUIT with the `fruit` being eaten.
## * `tile` -- the field holding a destination tile outright.
## * `path` -- the field holding a list of tiles, of which the LAST is where the card ends up.
## * `at` -- the field holding another INSTANCE whose tile is the thing to light. A strike is
##   aimed at a card, not at a square, but the square under that card is where the player looks.
##
## Types with no actor -- BUY, REFRESH, BEGIN_STEP, END_TURN, PASS -- are absent on purpose:
## nothing on the board is selected to make them, so they can offer no tile. BUY and REFRESH have
## readers of their own below, because a market slot is a place even though it is not a tile. CHOOSE is absent
## for a different reason: it answers an open decision rather than being taken with a card, and
## the decision UI is step 10.
const SHAPES := {
	"MOVE": {"actor": "iid", "path": "path"},
	"SUMMON": {"actor": "iid", "tile": "tile"},
	"STRIKE": {"actor": "attacker", "at": "target"},
	"EAT_FRUIT": {"actor": "fruit", "at": "consumer"},
	"ACTIVATE": {"actor": "iid"},
}


## Every instance the seat may act WITH right now, as `iid -> true`.
##
## This is what makes a card pickable at all: a card with no entry here has nothing offered for it,
## and dimming it is honest rather than decorative -- the engine really did offer the player
## nothing to do with it.
static func actors(legal: Array) -> Dictionary:
	var found: Dictionary = {}
	for entry in legal:
		var action: Dictionary = entry.get("action", {})
		var shape: Dictionary = SHAPES.get(str(action.get("type", "")), {})
		if shape.has("actor"):
			found[str(action[shape["actor"]])] = true
	return found


## Every Observation slot the engine offered a BUY for, as `"row:slot" -> entry`.
##
## The market's half of `for_actor`, and transcription for the same reason: whether a card is
## affordable is a rule. Buying out of the OPPONENT's row costs the cross-buy surcharge on top of
## the printed price and Q33's faction discount may one day take some off, so a client comparing
## the number on the card against the Root total would be wrong in both directions. A slot is
## buyable when there is a BUY for it in `legal` and not otherwise -- which also greys the whole
## row on the opponent's turn, because it is not yours to buy from then.
static func buys(legal: Array) -> Dictionary:
	var found: Dictionary = {}
	for entry in legal:
		var action: Dictionary = entry.get("action", {})
		if str(action.get("type", "")) == "BUY":
			found["%d:%d" % [int(action.get("row", -1)), int(action.get("slot", -1))]] = entry
	return found


## Every Observation slot the engine offered a REFRESH for, as `slot -> entry`.
##
## Keyed by the slot alone, and that is the rule speaking rather than a shortcut: the valve decays
## a card in **your own** row and never anyone else's, which is why `action.json` gives REFRESH no
## `row` at all. Which row it lands in is therefore the entry's own `player`, and a caller that
## wants to draw the chip somewhere reads it off there rather than assuming a seat.
##
## Once per turn and at a price, both of which are the engine's business: a slot is refreshable
## when there is a REFRESH for it in `legal`, so a spent valve and an empty purse are the same
## answer here -- no chip -- and neither is worked out in GDScript.
static func refreshes(legal: Array) -> Dictionary:
	var found: Dictionary = {}
	for entry in legal:
		var action: Dictionary = entry.get("action", {})
		if str(action.get("type", "")) == "REFRESH":
			found[int(action.get("slot", -1))] = entry
	return found


## What is in one of a player's piles, as a list of instance ids -- empty when there is nothing to
## show and empty when the pile is one the seat may not look into.
##
## **The wire says which is which, by its SHAPE.** A public pile arrives as a list of ids; a
## hidden one arrives as `{hidden, count}`, with the instances behind it dropped from the map
## entirely so there is nothing to look up even by accident (`view.py`). So "may I look at this
## pile" is not a judgement the client makes and not a list of zone names it keeps -- it is
## whether the engine sent the contents. A deck order can therefore never leak through this
## function, whatever a caller asks it for.
##
## Both players' Drained and Decay Zones are face up at a physical table, which is why they arrive
## as lists for either seat and why looking into the opponent's is not a peek.
static func pile_contents(state: Dictionary, zone: String, seat: int) -> Array:
	var players: Array = state.get("players", [])
	if seat < 0 or seat >= players.size():
		return []
	var contents: Variant = (players[seat] as Dictionary).get(zone)
	return contents if contents is Array else []


## The tiles offered for one selected instance, as `Vector2i -> Array` of the legal entries that
## land there.
##
## The value is a list rather than a single action because two different actions can point at the
## same square -- a creature that may both move onto a tile and strike the card standing next to
## it, or two routes to one destination. Which of them a click means is a question for the step
## that sends actions; step 9 only has to light the square.
static func for_actor(legal: Array, state: Dictionary, iid: String) -> Dictionary:
	var tiles: Dictionary = {}
	for entry in legal:
		var action: Dictionary = entry.get("action", {})
		var shape: Dictionary = SHAPES.get(str(action.get("type", "")), {})
		if not shape.has("actor") or str(action[shape["actor"]]) != iid:
			continue
		var tile: Variant = _tile_of(action, shape, state)
		if tile == null:
			continue  # ACTIVATE and anything else that names no square
		if not tiles.has(tile):
			tiles[tile] = []
		tiles[tile].append(entry)
	return tiles


## The tiles a rule is WITHHOLDING from one selected instance, as `Vector2i -> Array` of the
## blocked entries that land there. The same shape as `for_actor`, read out of `blocked` instead
## of `legal`.
##
## **Transcription again, and here it matters most.** Which tiles an attacker "could normally
## reach" is geometry and why one of them is not on offer is the engine's two-stage narrowing --
## a client working out either would be holding a rule (hard rule 1), and one guessing at the
## reason would be inventing it. Both arrive already answered, in the same frame as `legal`, so
## the offered and the withheld can never be a state apart.
static func withheld(blocked: Array, state: Dictionary, iid: String) -> Dictionary:
	var tiles: Dictionary = {}
	for entry in blocked:
		var action: Dictionary = entry.get("action", {})
		var shape: Dictionary = SHAPES.get(str(action.get("type", "")), {})
		if not shape.has("actor") or str(action[shape["actor"]]) != iid:
			continue
		var tile: Variant = _tile_of(action, shape, state)
		if tile == null:
			continue
		if not tiles.has(tile):
			tiles[tile] = []
		tiles[tile].append(entry)
	return tiles


## Where one action points, or null when it points nowhere on the board.
static func _tile_of(action: Dictionary, shape: Dictionary, state: Dictionary) -> Variant:
	if shape.has("tile"):
		return _as_tile(action.get(shape["tile"]))
	if shape.has("path"):
		var path: Array = action.get(shape["path"], [])
		# The LAST step. A path is the route, and the route is offered because of where it ends.
		return _as_tile(path[-1]) if not path.is_empty() else null
	if shape.has("at"):
		return tile_of_instance(state, str(action.get(shape["at"], "")))
	return null


## The tiles to DRAW for one legal action -- its route across the board, ending where it points.
##
## A MOVE carries its whole path, so a route is a real line: the card walks those squares. Every
## other action names one place, so its "route" is a single point and the drawing is a marker
## rather than a line. Transcription again -- the tiles come out of the action, and nothing here
## works out a route of its own.
static func route_of(action: Dictionary, state: Dictionary) -> Array:
	var shape: Dictionary = SHAPES.get(str(action.get("type", "")), {})
	if shape.has("path"):
		var route: Array = []
		for step in action.get(shape["path"], []):
			var tile: Variant = _as_tile(step)
			if tile != null:
				route.append(tile)
		return route
	var single: Variant = _tile_of(action, shape, state)
	return [] if single == null else [single]


## Where an instance stands, or null when it is not on the field. Off-field is ordinary: a Fruit
## may be eaten by a card in hand's own controller, and `EAT_FRUIT` names Consumers that are not
## always pieces on the board.
static func tile_of_instance(state: Dictionary, iid: String) -> Variant:
	var inst: Dictionary = state.get("instances", {}).get(iid, {})
	return _as_tile(inst.get("tile"))


static func _as_tile(raw: Variant) -> Variant:
	if not (raw is Dictionary):
		return null
	return Vector2i(int(raw["x"]), int(raw["y"]))
