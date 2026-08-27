## A labelled dropdown of the Harvesters a game may start with.
##
## Shared by the Play screen, which picks two, and the Starter Bag screen, which picks the one it
## is packing for. Written once because both were building the same control out of the same list,
## and the list is the part worth having in one place.
##
## **The list is `Cards.harvesters()`, which is the ENGINE's** (`setup.playable_harvesters`) shipped
## in the generated card bundle. Not "every card whose type is harvester": the four `*_root_induced`
## forms are Harvesters too, and they are states a Harvester transforms INTO mid-game rather than
## ones anybody sits down as. Filtering by type here would offer those, which is the
## second-copy-of-a-rule mistake the bundle exists to prevent.
##
## Names come from each card's own `name_key`, so a Harvester is called what its card calls it in
## the player's language -- never a string written here (the i18n rule).
class_name HarvesterPicker
extends HBoxContainer

## A different Harvester was chosen, by card id.
signal chosen(card_id: String)

var _ids: PackedStringArray
var _picker: OptionButton


func _init(label_key: String, gap: int, label_colour: Color, label_width: float = 0.0) -> void:
	name = "HarvesterPicker"
	add_theme_constant_override("separation", gap)

	var label := Label.new()
	label.text = tr(label_key)
	label.add_theme_font_size_override("font_size", 20)
	label.add_theme_color_override("font_color", label_colour)
	if label_width > 0.0:
		label.custom_minimum_size.x = label_width
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(label)

	_ids = Cards.harvesters()
	_picker = OptionButton.new()
	for card_id in _ids:
		_picker.add_item(tr(str(Cards.card(card_id).get("name_key", card_id))))
	_picker.item_selected.connect(func(index: int) -> void: chosen.emit(_at(index)))
	add_child(_picker)


## Show this Harvester without emitting `chosen` -- setting a control is not a player choosing.
func select(card_id: String) -> void:
	for index in _ids.size():
		if _ids[index] == card_id:
			_picker.selected = index
			return


## Show the nth Harvester in the list. Used for a default that wants two different ones rather than
## a mirror match nobody asked for.
func select_index(index: int) -> void:
	_picker.selected = clampi(index, 0, maxi(0, _ids.size() - 1))


func harvester() -> String:
	return _at(_picker.selected)


func faction() -> String:
	return str(Cards.card(harvester()).get("faction", ""))


func _at(index: int) -> String:
	return str(_ids[index]) if index >= 0 and index < _ids.size() else ""
