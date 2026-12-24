## The landscape filter, across the top of the bag screen.
##
## **Up here rather than down the side with the other filters**, because it is the one a player
## reaches for constantly. The shelf holds every landscape's starters, only one landscape's are
## packable at a time, and the question "show me the Mountain cards" is asked far more often than
## "show me the cards with Taunt". A filter that is used on every visit belongs where it is seen on
## every visit.
##
## **Each pill wears its own landscape's colour**, taken from `CardLayout.FACTION_COLOUR`, which is
## the CARD's table -- so the chip and the card's own name bar agree, and a player learns one colour
## per landscape rather than two.
##
## The landscapes come from the pools the engine shipped, not from a list typed here: whatever
## landscapes have starter cards are the landscapes worth filtering by, so Q27 adding one adds a
## chip. It filters nothing itself -- it reports what was chosen, and `CardFilters` owns the test.
class_name LandscapeBar
extends HBoxContainer

## A landscape was chosen, or "" for all of them.
signal chosen(faction: String)

const HEADING_SIZE := 15

var _pills: Dictionary = {}


func _init(gap: int = 8) -> void:
	name = "LandscapeBar"
	add_theme_constant_override("separation", gap)

	var heading := Label.new()
	heading.text = tr("ui.bag.filter_faction").to_upper()
	heading.add_theme_font_size_override("font_size", HEADING_SIZE)
	heading.add_theme_color_override("font_color", Palette.INK_FAINT)
	heading.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	add_child(heading)

	_pill("", tr("ui.bag.filter_all"), Palette.ACCENT)
	for faction in _landscapes():
		_pill(faction, _name_of(faction), Palette.lit(faction))
	(_pills[""] as Pill).on = true


## Show this landscape as the chosen one without emitting -- setting a control is not a player
## choosing. Used when the Harvester changes and the screen swings the shelf round to match.
func select(faction: String) -> void:
	for held in _pills:
		(_pills[held] as Pill).on = held == faction


## Every landscape that has starter cards, in a stable order. Read off the cards themselves rather
## than off a list of four written here, for the reason at the top.
func _landscapes() -> PackedStringArray:
	var seen := {}
	for card_id in Cards.starter_cards():
		var faction := str(Cards.card(card_id).get("faction", ""))
		if faction != "":
			seen[faction] = true
	var out := PackedStringArray(seen.keys())
	out.sort()
	return out


func _pill(faction: String, text: String, colour: Color) -> void:
	var pill := Pill.button(text, func() -> void: _choose(faction))
	pill.accent = colour
	add_child(pill)
	_pills[faction] = pill


func _choose(faction: String) -> void:
	select(faction)
	chosen.emit(faction)


## A landscape nobody wrote a string for shows its raw name -- a missing translation rather than a
## broken filter, the same choice every other screen here makes.
func _name_of(faction: String) -> String:
	var printed := tr("faction.%s.name" % faction)
	return faction if printed.begins_with("faction.") else printed
