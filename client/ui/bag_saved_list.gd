## The bags this player has kept, listed under the one they are packing.
##
## Replaces the dropdown-with-two-verbs that `bag_preset_row.gd` was. The dropdown was the right
## answer to the problem it had -- a chip per bag grows sideways until it pushes the buttons off the
## panel -- but the bag screen is a COLUMN now, and a column has room to list bags downwards, where
## they are all readable at once and none of them is hidden behind a click.
##
## Load and Delete are still two different verbs and still cannot happen by brushing past: the name
## loads, and Delete is its own button beside it.
##
## **Kept per landscape.** A Valley bag cannot be packed by a Mountain Harvester, so a bag of
## another landscape is not offered here -- offering one across would be offering a bag the engine
## is certain to refuse. Nothing here validates a bag beyond that; the ENGINE checks one when it is
## sent, and a bag holding a card the pool no longer has is drawn red rather than dropped.
class_name BagSavedList
extends VBoxContainer

## Start from this kept bag, by name.
signal preset_chosen(label: String)

## Throw this kept bag away, by name.
signal preset_deleted(label: String)

const HEADING_SIZE := 15
const NAME_SIZE := 17

var _faction: String = ""


func _init(gap: int = 8) -> void:
	name = "BagSavedList"
	add_theme_constant_override("separation", gap)


## List the bags kept for this landscape. Called again after every save and every delete, because
## the store is on disk and this is a view of it rather than a copy.
func show_faction(faction: String) -> void:
	_faction = faction
	for child in get_children():
		child.queue_free()

	var heading := Label.new()
	heading.text = tr("ui.bag.saved")
	heading.add_theme_font_size_override("font_size", HEADING_SIZE)
	heading.add_theme_color_override("font_color", Palette.INK_FAINT)
	add_child(heading)

	var kept := BagPresets.of_faction(faction)
	if kept.is_empty():
		var none := Label.new()
		none.text = tr("ui.bag.kept_none")
		none.add_theme_font_size_override("font_size", NAME_SIZE)
		none.add_theme_color_override("font_color", Palette.INK_FAINT)
		add_child(none)
		return

	for label in kept:
		_row(str(label), kept[label])

	var note := Label.new()
	note.text = tr("ui.bag.saved_note")
	note.add_theme_font_size_override("font_size", 14)
	note.add_theme_color_override("font_color", Palette.INK_FAINT)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(note)


## One kept bag: its name, who it was packed for, and how many cards it holds. The name is the
## button -- pressing it loads -- and Delete is a separate one, so neither verb can be reached by
## aiming at the other.
func _row(label: String, entry: Dictionary) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	add_child(row)

	var harvester := str(entry.get(BagPresets.HARVESTER, ""))
	var cards: Array = entry.get(BagPresets.CARDS, [])
	row.add_child(Pill.button(_title(label, harvester, cards.size()),
		func() -> void: preset_chosen.emit(label)))

	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(spacer)

	row.add_child(Pill.button(tr("ui.bag.delete"),
		func() -> void: preset_deleted.emit(label), false, Pill.MUTED))


## `The usual · Bronn · 10/10`. The Harvester is named because a bag is packed with one in mind and
## the name a player gave it does not say which; the count is there because a bag that no longer
## holds ten is one the engine will refuse, and seeing that in the list beats finding out at the
## table. A bag kept before bags remembered their Harvester simply has one fewer part.
func _title(label: String, harvester: String, held: int) -> String:
	var parts := PackedStringArray([label])
	if harvester != "" and Cards.has(harvester):
		parts.append(tr(str(Cards.card(harvester).get("name_key", harvester))))
	parts.append(tr("ui.bag.of_size").format({"packed": held, "size": Cards.bag_size()}))
	return " · ".join(parts)
