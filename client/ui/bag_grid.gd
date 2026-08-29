## Your bag, in the middle of the screen: the Harvester at the top and the ten cards under it.
##
## **One tile per COPY, not one row per card with a number beside it.** A Starter Bag is ten cards
## and a player is choosing a shape -- seven and three against five and five -- which is a thing you
## see at a glance when it is ten pictures and have to read when it is two lines of arithmetic. It
## is also what makes the middle a place you can drop something.
##
## **Drop to add, click to take out.** A card dragged from the shelf lands here; a copy clicked here
## leaves. Both work the other way round too -- a copy dragged back to the shelf is removed -- so
## whichever way a player reaches for it, it does the same thing.
##
## **It shows; it does not decide.** The count, the ceiling and whether a card belongs are all the
## ENGINE's, looked up by `BagDocument` and pushed in here. This file turns them into a bar, a
## number and a red flag.
class_name BagGrid
extends VBoxContainer

## A card was dropped in, or clicked on the shelf: pack one more.
signal card_added(card_id: String)

## A copy was clicked, or dragged out: take it away.
signal card_removed(card_id: String)

## Show me this card.
signal pointed(card_id: String)

## A Harvester was dropped on the slot.
signal harvester_chosen(card_id: String)

const HEADING_SIZE := 15
const TOTAL_SIZE := 34
const NOTE_SIZE := 15
const BAR_HEIGHT := 5.0
const TILE := 124.0

var _slot: HarvesterSlot
var _blurb: Label
var _total: Label
var _note: Label
var _bar: ProgressBar
var _grid: HFlowContainer
var _warning: Label
var _accent: Color = Palette.ACCENT


## `pick_harvester` is whether the Harvester is this screen's to choose. False inside a game, where
## it is what the engine dealt.
func _init(pick_harvester: bool, gap: int = Palette.GAP) -> void:
	name = "BagGrid"
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	add_theme_constant_override("separation", gap)

	_heading("ui.bag.heading")

	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", gap)
	add_child(top)

	_slot = HarvesterSlot.new()
	_slot.live = pick_harvester
	_slot.chosen.connect(harvester_chosen.emit)
	_slot.pointed.connect(pointed.emit)
	top.add_child(_slot)

	var beside := VBoxContainer.new()
	beside.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	beside.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	beside.add_theme_constant_override("separation", 6)
	top.add_child(beside)

	_blurb = _label(beside, NOTE_SIZE, Palette.INK_DIM)
	_blurb.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_total = _label(beside, TOTAL_SIZE, Palette.ACCENT)
	_note = _label(beside, NOTE_SIZE, Palette.INK_FAINT)
	_bar = _make_bar()
	beside.add_child(_bar)
	_warning = _label(beside, NOTE_SIZE, Palette.DANGER)
	_warning.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART

	_grid = HFlowContainer.new()
	_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_grid.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_grid.add_theme_constant_override("h_separation", 8)
	_grid.add_theme_constant_override("v_separation", 8)
	add_child(_grid)


## The whole middle is the drop target, not only the row of tiles -- an empty bag has no tiles to
## aim at, and a player dropping a card "into the bag" means the area, not a gap between two cards.
func _can_drop_data(_at: Vector2, data: Variant) -> bool:
	if not (data is Dictionary):
		return false
	var record: Dictionary = data
	if str(record.get(CardTile.ORIGIN, "")) != CardTile.SHELF:
		return false
	# A Harvester is not a card a bag holds. It has its own slot, and dropping one in the grid
	# should do nothing rather than quietly pack something the engine would refuse.
	return str(Cards.card(str(record.get(CardTile.CARD, ""))).get("type", "")) != "harvester"


func _drop_data(_at: Vector2, data: Variant) -> void:
	card_added.emit(str((data as Dictionary).get(CardTile.CARD, "")))


## Who you are starting as. The line beside the slot is the Harvester's own printed subtitle -- what
## it does, in one sentence -- so a player choosing between twelve of them is choosing on something
## more than a picture.
func show_harvester(card_id: String, accent: Color) -> void:
	_accent = accent
	_slot.show_harvester(card_id, accent)
	var card := Cards.card(card_id)
	var subtitle := str(card.get("subtitle_key", ""))
	_blurb.text = ("" if subtitle == ""
		else "%s — %s" % [tr(str(card.get("name_key", card_id))), tr(subtitle)])
	_blurb.visible = _blurb.text != ""


## The copies, in bag order -- one tile each. Rebuilt rather than patched: ten tiles is nothing to
## be clever about, and patching would have to track which tile was which copy.
func show_copies(cards: PackedStringArray, viable: Callable) -> void:
	for child in _grid.get_children():
		child.queue_free()
	for card_id in cards:
		var tile := CardTile.new(card_id, TILE, CardTile.BAG)
		tile.accent = _accent
		tile.show_viable(bool(viable.call(card_id)))
		tile.picked.connect(card_removed.emit)
		tile.pointed.connect(pointed.emit)
		_grid.add_child(tile)


## The count line, the bar, and the one sentence that says why a bag cannot be dealt.
##
## **Two different refusals, and they are not the same sentence.** A bag of the wrong SIZE is
## arithmetic a player can see; a bag holding a card of the wrong LANDSCAPE is the biome rule, and
## saying "9 of 10" about that would be describing the wrong problem. The landscape is reported
## first because it is the one a player cannot work out from the numbers in front of them.
func show_total(packed: int, size: int, strays: PackedStringArray, harvester: String) -> void:
	var faction := _faction_name(str(Cards.card(harvester).get("faction", "")))
	var wrong_landscape := not strays.is_empty()
	_total.text = tr("ui.bag.total").format({"packed": packed, "size": size})
	_total.add_theme_color_override("font_color",
		Palette.DANGER if wrong_landscape else _accent)
	_note.text = tr("ui.bag.limits").format({
		"copies": Cards.max_copies(""),
		"faction": faction,
	})
	_bar.max_value = maxi(size, packed)
	_bar.value = packed
	_bar.add_theme_stylebox_override("fill", Palette.box(
		Palette.DANGER if wrong_landscape else _accent, Color(0, 0, 0, 0), 0, 3))

	if wrong_landscape:
		var names := PackedStringArray()
		for card_id in strays:
			names.append(tr(str(Cards.card(card_id).get("name_key", card_id))))
		_warning.text = tr("ui.bag.strays").format({
			"cards": ", ".join(names),
			"harvester": tr(str(Cards.card(harvester).get("name_key", harvester))),
			"faction": faction,
		})
	else:
		_warning.text = "" if packed == size else tr("ui.bag.wrong_size").format({"size": size})
	_warning.visible = _warning.text != ""


func _faction_name(faction: String) -> String:
	var printed := tr("faction.%s.name" % faction)
	return faction if printed.begins_with("faction.") else printed


func _heading(key: String) -> void:
	var label := Label.new()
	label.text = tr(key).to_upper()
	label.add_theme_font_size_override("font_size", HEADING_SIZE)
	label.add_theme_color_override("font_color", Palette.INK_FAINT)
	add_child(label)


func _label(parent: Control, font_size: int, colour: Color) -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", colour)
	parent.add_child(label)
	return label


## A flat two-colour bar. Godot's default ProgressBar prints its own percentage over itself, which
## is a second count beside the one above it and disagrees with it whenever a bag is over size --
## so the text is off and the bar is only a bar.
func _make_bar() -> ProgressBar:
	var bar := ProgressBar.new()
	bar.show_percentage = false
	bar.custom_minimum_size.y = BAR_HEIGHT
	bar.add_theme_stylebox_override("background",
		Palette.box(Palette.RAISED, Color(0, 0, 0, 0), 0, 3))
	bar.add_theme_stylebox_override("fill", Palette.box(Palette.ACCENT, Color(0, 0, 0, 0), 0, 3))
	return bar
