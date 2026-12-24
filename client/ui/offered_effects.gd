## Which effects a card is being offered, and what each one says. A reader, not a rule.
##
## The data half of `activations.gd`, split off for the same reason `steps.gd` is split from
## `steps_bar.gd` and `chain.gd` from `chain_view.gd`: one file decides WHAT, the other decides
## where it goes on screen. Here the split pays twice over -- nothing in this file touches a node,
## an autoload or a board, so a headless check can read every label the client would print without
## a project loaded at all (`activate_check.gd`, which is what found the need).
##
## Nothing is decided here either. An effect is offered because the engine put an `ACTIVATE` for it
## in `legal`; this only sorts those entries by card and quotes the row each one names.
class_name OfferedEffects
extends RefCounted

## What each printed row's glyph means in words. The frame draws these as symbols and a chip has no
## room for one, so the cost is spelled out -- pressing a chip spends the card, and that has to be
## legible BEFORE the press rather than after it.
const COST_KEYS := {
	"exhaust": "keyword.exhaust.name",
	"decay": "keyword.decay.name",
}


## Every ACTIVATE the engine offered for one card, in the order it offered them.
static func for_card(iid: String, legal: Array) -> Array:
	var found: Array = []
	for entry in legal:
		var action: Dictionary = entry.get("action", {})
		if str(action.get("type", "")) == "ACTIVATE" and str(action.get("iid", "")) == iid:
			found.append(entry)
	return found


## What one offered effect says: the card's printed row, with its cost in front of it.
##
## **`effect_index` indexes the card's effects, and the bundle's `rows` are written in that order**
## (`gen_card_data.py`), so the words are looked up rather than composed. Where the index runs past
## the printed rows it is a bare keyword or a granted effect -- `effective.all_effects` numbers
## those after the printed ones -- and the label says so generically instead of guessing at words
## the card does not print.
##
## Takes the rows rather than a card id, which is what keeps this file free of the `Cards`
## autoload: a label is a function of data.
static func label(rows: Array, effect_index: int) -> String:
	if effect_index < 0 or effect_index >= rows.size():
		return _tr("ui.activate.other")
	var row: Dictionary = rows[effect_index]
	# `CardText.plain`, because a chip cannot draw the Root symbol the token stands for, and a raw
	# `[root]2[/root]` on a button is the markup leaking to the player.
	var text := CardText.plain(_tr(str(row.get("text_key", ""))))
	var cost_key := str(COST_KEYS.get(str(row.get("glyph", "")), ""))
	if cost_key == "":
		return text
	return _tr("ui.activate.cost").format({"cost": _tr(cost_key), "text": text})


## `tr()` is a Node method and nothing here is a Node, so keys resolve through the server -- the
## same route `card_text.gd` takes, and for the same reason.
static func _tr(key: String) -> String:
	return "" if key == "" else TranslationServer.translate(key)
