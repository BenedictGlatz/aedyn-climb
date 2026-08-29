## The filter column on the bag screen: narrow the shelf by type, by keyword, by landscape.
##
## **Every group is built out of the cards it is filtering**, never out of a list typed here. So the
## keyword group holds exactly the keywords the starter shelf actually prints, and the day Q27
## widens the pool the column grows the chips for it. That is also why there is no COST group: a
## starter card has no buy cost (`cost` is null on every one of them), and a filter over a field
## that is null everywhere is a row of dead chips.
##
## **A group with nothing to choose between is not drawn.** With today's shelf the type group is
## three chips and the keyword group is three; with two cards it would have been one chip that means
## "all", which is furniture rather than a choice. The rule keeps the column honest at both pool
## sizes rather than looking correct only at the one it was designed against.
##
## **The landscape is filtered here and chosen elsewhere.** `LandscapeBar` runs across the top of
## the screen and calls `choose` -- it is the filter a player reaches for on every visit, so it is
## not buried in this column with the rest. The TEST still lives here, because `keeps` is the one
## place a card is asked whether it survives and splitting that across two files is how two filters
## start disagreeing.
##
## Nothing here is a rule. A filter hides tiles; it never decides what a bag may hold -- that is
## `Cards.in_starter_pool`, and the shelf marks it in red rather than filtering it away.
class_name CardFilters
extends VBoxContainer

## The filter changed. `{type, keyword, faction}`, each either a value or "" for "all".
signal changed(filters: Dictionary)

const TYPE := "type"
const KEYWORD := "keyword"
const FACTION := "faction"

## The groups this column draws, in order. FACTION is deliberately absent -- see the note above.
const GROUPS: Array[Dictionary] = [
	{"field": TYPE, "key": "ui.bag.filter_type"},
	{"field": KEYWORD, "key": "ui.bag.filter_keyword"},
]

const HEADING_SIZE := 15

var _chosen: Dictionary = {TYPE: "", KEYWORD: "", FACTION: ""}
## Every pill by field, so choosing one can un-choose its siblings without a second walk of the
## tree: `{field: {value: Pill}}`.
var _pills: Dictionary = {}


func _init(gap: int = Palette.GAP) -> void:
	name = "CardFilters"
	add_theme_constant_override("separation", gap)


## Build the column for these cards. Called again whenever the shelf changes -- a different
## Harvester does not change the shelf today, but Q27 may well give each landscape its own.
func show_cards(ids: PackedStringArray) -> void:
	for child in get_children():
		child.queue_free()
	_pills = {}

	var heading := Label.new()
	heading.text = tr("ui.bag.filters")
	heading.add_theme_font_size_override("font_size", HEADING_SIZE)
	heading.add_theme_color_override("font_color", Palette.INK_FAINT)
	add_child(heading)

	for group in GROUPS:
		var field := str(group["field"])
		var values := _values_of(field, ids)
		# One value is not a choice. See the note at the top: this is what keeps the column right
		# at eight starter cards and right again at eighty.
		if values.size() < 2:
			continue
		_group(str(group["key"]), field, values)

	add_child(Pill.button(tr("ui.bag.filter_clear"), _clear, false, Pill.MUTED))


## Set one filter from outside -- what `LandscapeBar` calls. Emits `changed` like any other choice,
## because a filter set from the top bar and one set from a chip here mean the same thing to the
## shelf.
func choose(field: String, value: String) -> void:
	_choose(field, value)


## The distinct values of one field across these cards, in a stable order. Keywords come off every
## card's own list; the other two are single fields.
func _values_of(field: String, ids: PackedStringArray) -> PackedStringArray:
	var seen := {}
	for card_id in ids:
		var card := Cards.card(card_id)
		if field == KEYWORD:
			for keyword in card.get("keywords", []):
				seen[str(keyword)] = true
		else:
			var value := str(card.get(field, ""))
			if value != "":
				seen[value] = true
	var out := PackedStringArray(seen.keys())
	out.sort()
	return out


func _group(heading_key: String, field: String, values: PackedStringArray) -> void:
	var heading := Label.new()
	heading.text = tr(heading_key)
	heading.add_theme_font_size_override("font_size", HEADING_SIZE)
	heading.add_theme_color_override("font_color", Palette.INK_DIM)
	add_child(heading)

	var row := HFlowContainer.new()
	row.add_theme_constant_override("h_separation", 6)
	row.add_theme_constant_override("v_separation", 6)
	add_child(row)

	_pills[field] = {}
	# "All" first and chosen, so a group always has exactly one pill lit and there is never a state
	# in which the column is showing a filter nobody set.
	_pill(row, field, "", tr("ui.bag.filter_all"))
	for value in values:
		_pill(row, field, value, _label_of(field, value))


func _pill(row: HFlowContainer, field: String, value: String, text: String) -> void:
	var pill := Pill.button(text, _choose.bind(field, value), _chosen.get(field, "") == value)
	row.add_child(pill)
	(_pills[field] as Dictionary)[value] = pill


## What to call one value. A faction and a keyword each have a name of their own in the locale;
## a type is a bare word from the card schema and gets one written for it. A value nobody wrote a
## string for shows its raw name, which is a missing translation rather than a broken filter --
## the same choice `play_menu.gd` makes about a policy the server named.
func _label_of(field: String, value: String) -> String:
	if field == KEYWORD:
		return Cards.keyword_name(value)
	var key := ("faction.%s.name" % value) if field == FACTION else ("ui.card.type_%s" % value)
	var printed := tr(key)
	return value if printed == key else printed


func _choose(field: String, value: String) -> void:
	_chosen[field] = value
	# A field with no pills here is one another control owns -- the landscape. Setting it is still
	# this object's job, because this is where `keeps` reads it from.
	for held in (_pills.get(field, {}) as Dictionary):
		(_pills[field][held] as Pill).on = held == value
	changed.emit(_chosen.duplicate())


## Clear only what this column drew. The landscape is the top bar's, and clearing it from down here
## would leave that bar showing a filter that is no longer set.
func _clear() -> void:
	for field in _pills:
		_choose(field, "")


## Whether one card survives the filter as it stands. Asked by the shelf, so the test lives beside
## the chips that set it rather than being rebuilt from a dictionary at the call site.
func keeps(card_id: String) -> bool:
	var card := Cards.card(card_id)
	for field in [TYPE, FACTION]:
		var wanted := str(_chosen.get(field, ""))
		if wanted != "" and str(card.get(field, "")) != wanted:
			return false
	var keyword := str(_chosen.get(KEYWORD, ""))
	return keyword == "" or keyword in card.get("keywords", [])
