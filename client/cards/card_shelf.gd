## The card database, down the right of the bag screen: everything you could start with, to be
## searched, narrowed and dragged out of.
##
## Split from `bag_builder.gd` for the 300-line limit, and the cut is worth having on its own: the
## builder owns a BAG and this owns a way of looking at a card set. Nothing here knows what a bag
## is. It is handed a list of ids and a way of asking about each one, and it reports what was
## clicked, what was pointed at, and what was dropped back.
##
## **It holds the Harvesters as well as the starter cards**, because a Harvester is a card and is
## chosen by dragging one onto its slot. That is also why the type filter has three values here and
## not two.
##
## **Dropping a card back here takes it out of the bag.** The shelf is where cards come from, so it
## is the obvious place to put one down -- and it means a player who picked a card up by mistake has
## somewhere to put it that is not "the button I have not found yet".
##
## **No sort or filter by COST.** A starter card has no buy cost -- `cost` is null on every one of
## them -- so a cost chip would order the shelf by nothing and a cost filter would be a row of dead
## buttons. Both come back on their own the day a starter card is printed with a cost.
class_name CardShelf
extends VBoxContainer

## A tile was clicked: pack one more.
signal picked(card_id: String)

## A copy was dragged out of the bag and dropped here: take it away.
signal returned(card_id: String)

## The pointer came to rest on a tile. The detail column listens.
signal pointed(card_id: String)

const BY_NAME := "name"
const BY_TYPE := "type"
const SORTS: Array[Dictionary] = [
	{"by": BY_NAME, "key": "ui.bag.sort_name"},
	{"by": BY_TYPE, "key": "ui.bag.sort_type"},
]

const HEADING_SIZE := 15
const NOTE_SIZE := 15

## What "packed" looks like on a tile. The screen sets it to the Harvester's landscape.
var accent: Color = Palette.ACCENT

var _tile_height: float
var _filters: CardFilters
var _ids: PackedStringArray = PackedStringArray()
var _sort: String = BY_NAME
var _search: String = ""
var _grid: HFlowContainer
var _found: Label
var _tiles: Dictionary = {}
var _sort_pills: Dictionary = {}


## The filter column is built by the caller and placed by the caller -- it lives in the left-hand
## column while the tiles live here -- but it is this control that acts on it, so the two are wired
## together here rather than in the screen that happens to lay them out.
func _init(filters: CardFilters, tile_height: float, gap: int = Palette.GAP) -> void:
	name = "CardShelf"
	_filters = filters
	_tile_height = tile_height
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_theme_constant_override("separation", gap)
	_filters.changed.connect(func(_now: Dictionary) -> void: _fill())

	var heading := Label.new()
	heading.text = tr("ui.bag.shelf").to_upper()
	heading.add_theme_font_size_override("font_size", HEADING_SIZE)
	heading.add_theme_color_override("font_color", Palette.INK_FAINT)
	add_child(heading)

	add_child(_bar(gap))

	var pane := ScrollContainer.new()
	pane.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	pane.size_flags_vertical = Control.SIZE_EXPAND_FILL
	pane.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	add_child(pane)

	_grid = HFlowContainer.new()
	_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_grid.add_theme_constant_override("h_separation", 8)
	_grid.add_theme_constant_override("v_separation", 8)
	pane.add_child(_grid)


## Anything that came out of the bag. A card dragged from the shelf and dropped back on the shelf is
## refused rather than treated as a removal -- it never left.
func _can_drop_data(_at: Vector2, data: Variant) -> bool:
	return (data is Dictionary
		and str((data as Dictionary).get(CardTile.ORIGIN, "")) == CardTile.BAG)


func _drop_data(_at: Vector2, data: Variant) -> void:
	returned.emit(str((data as Dictionary).get(CardTile.CARD, "")))


## Put these cards on the shelf. Also what re-reads the filter column, so a widened pool (Q27)
## arrives on both at once.
func show_cards(ids: PackedStringArray) -> void:
	_ids = ids
	_filters.show_cards(ids)
	_fill()


## Push the counts and the biome answer onto the tiles WITHOUT rebuilding them. A tile owns a baked
## texture, and rebuilding the grid under the pointer drops the hover that is showing the card in
## the detail column -- which is every time a player packs one.
func show_counts(counts: Callable, viable: Callable) -> void:
	for card_id in _tiles:
		var tile: CardTile = _tiles[card_id]
		tile.accent = accent
		tile.show_count(int(counts.call(card_id)))
		tile.show_viable(bool(viable.call(card_id)))


func _bar(gap: int) -> Control:
	var bar := VBoxContainer.new()
	bar.add_theme_constant_override("separation", 8)

	var search := LineEdit.new()
	search.placeholder_text = tr("ui.bag.search")
	search.text_changed.connect(func(text: String) -> void:
		_search = text.strip_edges().to_lower()
		_fill())
	bar.add_child(search)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", gap)
	bar.add_child(row)

	_found = Label.new()
	_found.add_theme_font_size_override("font_size", NOTE_SIZE)
	_found.add_theme_color_override("font_color", Palette.INK_DIM)
	_found.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(_found)

	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(spacer)

	var sorting := Label.new()
	sorting.text = tr("ui.bag.sort")
	sorting.add_theme_font_size_override("font_size", NOTE_SIZE)
	sorting.add_theme_color_override("font_color", Palette.INK_FAINT)
	sorting.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(sorting)
	for record in SORTS:
		var by := str(record["by"])
		var pill := Pill.button(tr(str(record["key"])), _sort_by.bind(by), by == _sort)
		row.add_child(pill)
		_sort_pills[by] = pill
	return bar


## The tiles, filtered, searched and sorted. Rebuilt rather than hidden in place -- a hidden tile
## still costs its texture.
func _fill() -> void:
	for child in _grid.get_children():
		child.queue_free()
	_tiles = {}
	var shown := _shown()
	for card_id in shown:
		var tile := CardTile.new(card_id, _tile_height, CardTile.SHELF)
		tile.accent = accent
		tile.picked.connect(picked.emit)
		tile.picked.connect(pointed.emit)
		tile.pointed.connect(pointed.emit)
		_grid.add_child(tile)
		_tiles[card_id] = tile
	_found.text = tr("ui.bag.found").format({"shown": shown.size(), "all": _ids.size()})


func _shown() -> PackedStringArray:
	var kept := []
	for card_id in _ids:
		if _filters.keeps(card_id) and _matches(card_id):
			kept.append(card_id)
	kept.sort_custom(_before)
	return PackedStringArray(kept)


## Whether the typed text is in this card's name or in anything it prints. Both, because a player
## looking for "the one that gives a grain" is searching the effect rather than the name -- and both
## are read through the locale, so the search works in whatever language is on screen.
func _matches(card_id: String) -> bool:
	if _search == "":
		return true
	var card := Cards.card(card_id)
	if tr(str(card.get("name_key", card_id))).to_lower().contains(_search):
		return true
	for row in card.get("rows", []):
		if tr(str((row as Dictionary).get("text_key", ""))).to_lower().contains(_search):
			return true
	return false


## Name, or type and then name. Sorted on the DISPLAYED name, so the shelf reads alphabetically in
## the language it is being read in rather than in card-id order.
func _before(left: String, right: String) -> bool:
	if _sort == BY_TYPE:
		var mine := str(Cards.card(left).get("type", ""))
		var theirs := str(Cards.card(right).get("type", ""))
		if mine != theirs:
			return mine < theirs
	return _name_of(left).nocasecmp_to(_name_of(right)) < 0


func _name_of(card_id: String) -> String:
	return tr(str(Cards.card(card_id).get("name_key", card_id)))


func _sort_by(by: String) -> void:
	_sort = by
	for held in _sort_pills:
		(_sort_pills[held] as Pill).on = held == by
	_fill()
