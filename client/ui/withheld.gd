## The targets a rule is holding back from the selected card, and the sentence that says so.
##
## Split from `targeting.gd` to keep that file under the 300-line rule, and the seam is the usual
## one in this client: `blocked.gd` builds words out of data and touches no autoload, this looks
## cards up in the `Cards` bundle, and `targeting.gd` decides WHEN to ask. Three files, one thing
## each, and the middle one is the only reason the first can be checked headlessly.
##
## **Nothing is worked out here.** Which targets were taken away and which rule took them arrive
## from the engine in `blocked`, beside `legal` and in the same frame. A client deriving either
## would be holding a rule (CLAUDE.md hard rule 1): what a card could otherwise reach is geometry,
## and why it may not is `combat.py`'s two-stage narrowing.
class_name Withheld
extends RefCounted


## The withheld tiles for one selected instance, as `Vector2i -> Array` of blocked entries.
static func tiles(blocked: Array, state: Dictionary, iid: String) -> Dictionary:
	return Targets.withheld(blocked, state, iid)


## Why the target on `tile` is not on offer, in words, or "" when nothing is withholding it.
##
## The card names are resolved here because that needs the bundle. A source that is not in the
## state at all is skipped rather than printed as a raw id: the engine only ever names cards this
## seat can see, so an id with no card behind it is a bug in this lookup and not a fact worth
## showing a player.
static func reason_at(blocked: Array, state: Dictionary, iid: String, tile: Vector2i) -> String:
	var entries: Array = tiles(blocked, state, iid).get(tile, [])
	if entries.is_empty():
		return ""
	var reason: Dictionary = (entries[0] as Dictionary).get("reason", {})
	return Blocked.line(reason, names_of(state, reason.get("sources", [])))


## The printed names of the cards a reason blames.
static func names_of(state: Dictionary, sources: Array) -> Array:
	var names: Array = []
	for source in sources:
		var card_id := str(state.get("instances", {}).get(str(source), {}).get("card_id", ""))
		if card_id == "":
			continue
		names.append(TranslationServer.translate(
			str(Cards.card(card_id).get("name_key", ""))))
	return names
