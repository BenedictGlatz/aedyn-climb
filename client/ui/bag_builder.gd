## Pack your Starter Bag: the card you are reading on the left, your bag in the middle, and every
## card there is on the right.
##
## **The bag has been an input to the engine since Q26**; this is the screen that supplies one.
##
## **Drag right to left.** The shelf on the right is the whole set -- twelve Harvesters and eight
## starter cards -- and a card goes into the bag by being dragged into the middle, or comes out by
## being dragged back. Clicking does the same in one gesture, so neither way is the one you have to
## know. The Harvester is a card like any other and has its own slot above the bag: drop one there
## and the screen turns that landscape's colour, because a Harvester decides what the bag may hold.
##
## **The shelf shows every starter card and marks the ones this Harvester may not pack.** Filtering
## them away made the restriction invisible: with nothing on screen that could break the rule, a
## player never learned there was one, and "there are only two starter cards" is a different game
## from "these two are yours and those six belong to somebody else". So an off-landscape card is
## drawn dimmed and red-rimmed on the shelf, flagged in the bag if one is packed anyway, and the
## Deal is refused with the reason said out loud.
##
## **Five files, five jobs.** `BagDocument` is the bag -- the counts, the strays, what goes on the
## wire. `BagGrid` is the middle, `CardShelf` the right, `BagDetail` the left, `BagControls` the row
## underneath. This is the screen: it lays them out and carries answers between them, and holds no
## rule of its own. Every rule it states is the ENGINE's, shipped in the generated card bundle (hard
## rule 1), so Q27 widening the starter pool widens this screen without a line of it changing.
class_name BagBuilder
extends Control

## Send this loadout. `table_view.gd` hands it straight to `Net.set_loadout`, so this control
## never touches the socket.
##
## **The Harvester travels with the bag**, because protocol 2.9 made a loadout the pair of them
## and this screen is the one thing that knows both: `remember` reads the Harvester off the
## state, `open_for` is told it outright. Emitting the bag alone left the receiver to find the
## Harvester again from somewhere else, and `table_view` had no somewhere else.
signal bag_chosen(harvester: String, bag: PackedStringArray)

## The screen was shut without dealing anything. In a game this is nothing to act on -- the board is
## still behind it -- but the menu opens this screen with no game at all, and there it is the way
## back.
signal closed()

## Opened from the MENU rather than from inside a game. There is nothing to deal into, so the Deal
## button is not offered and the Harvester slot is this screen's to fill. Set by `open_for`, which
## is the only way in without a state.
var standalone: bool = false

## Wide enough for a card read at arm's length on the left, and for four tiles across on the right.
const DETAIL_WIDTH := 320.0
const SHELF_WIDTH := 560.0
const DETAIL_CARD := 290.0

var _bag := BagDocument.new()
var _detail: BagDetail
var _grid: BagGrid
var _shelf: CardShelf
var _controls: BagControls
var _landscapes: LandscapeBar
var _filters: CardFilters
## Which card the detail column is on, so the first open has something to read and nothing later
## takes it away again.
var _showing: String = ""


func _init() -> void:
	name = "BagBuilder"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# Modal: a click falling through while a bag is packed would select a card in a game that is
	# about to be dealt again.
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false


## Which Harvester this seat packs for, kept from every state that arrives. Read off the seat's OWN
## Harvester rather than the `--seat` we asked for -- the seat is what was requested, the Harvester
## is what was dealt. `perspective` is the seat whose view this is, decided by the engine.
func remember(state: Dictionary, _legal: Array, _blocked: Array) -> void:
	var seat := int(state.get("perspective", -1))
	var players: Array = state.get("players", [])
	if seat < 0 or seat >= players.size():
		return
	var harvester := str((players[seat] as Dictionary).get("harvester", ""))
	var instances: Dictionary = state.get("instances", {})
	if not instances.has(harvester):
		return
	# **Only when it has actually changed.** A state arrives after every action, and `start_for`
	# throws the counts away and deals the default again -- so re-seeding unconditionally would
	# empty a bag the player was halfway through packing, on their opponent's next move.
	var card_id := str((instances[harvester] as Dictionary).get("card_id", ""))
	if card_id != _bag.harvester:
		_bag.start_for(card_id)


## Open on a landscape named outright, for a bag packed from the MENU rather than from inside a
## game. There is no state to read a Harvester off before a game exists, so the caller says which
## landscape is being packed for; everything after that is the same screen.
func open_for(faction: String) -> void:
	standalone = true
	_bag.start_for(_first_harvester_of(faction))
	_showing = ""
	open()


## Open on the shelf. The screen is never told which cards exist, only who is packing.
func open() -> void:
	if _bag.harvester == "":
		push_warning("no state yet, so no Harvester to pack for")
		return
	if not _bag.ready():
		push_warning("no starter cards in the bundle; run python engine/tools/gen_card_data.py")
		return
	_build()
	visible = true
	_refresh()


func close() -> void:
	visible = false
	closed.emit()


func _draw() -> void:
	# **Opaque, in a game as much as from the menu.** The old bag screen was a small centred panel
	# and the board around it was the point; this one fills the window, and any wash the board stays
	# recognisable through is one the phase bar and the Root meter stay legible through too -- they
	# drew straight across the landscape row and the search field. There is nothing here that a
	# glimpse of the board helps with, so it is covered.
	draw_rect(Rect2(Vector2.ZERO, size), Palette.GROUND)


## What dropping a Harvester means: a different landscape, and a bag started again. A Valley bag is
## not a Mountain one with the cards swapped, which is the biome rule stated as a consequence.
func _pack_for(harvester: String) -> void:
	if harvester == _bag.harvester:
		return
	_bag.start_for(harvester)
	# The shelf swings round to the new landscape: a player who has just chosen a Mountain Harvester
	# is about to want the Mountain cards. Only a filter -- everything is still one chip away.
	_landscapes.select(_bag.faction)
	_filters.choose(CardFilters.FACTION, _bag.faction)
	_refresh()


func _first_harvester_of(faction: String) -> String:
	for card_id in Cards.harvesters():
		if str(Cards.card(card_id).get("faction", "")) == faction:
			return card_id
	return ""


# --- the three columns ----------------------------------------------------------------------

func _build() -> void:
	for child in get_children():
		child.queue_free()

	var margin := MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_%s" % side, int(Palette.PAD))
	add_child(margin)

	var page := VBoxContainer.new()
	page.add_theme_constant_override("separation", int(Palette.PAD))
	margin.add_child(page)

	# The filter column is built here and placed on the left, and the landscape row across the top,
	# but the SHELF is what acts on both -- they are one question that the layout separates.
	_filters = CardFilters.new()
	_landscapes = LandscapeBar.new()
	_landscapes.chosen.connect(func(faction: String) -> void:
		_filters.choose(CardFilters.FACTION, faction))
	page.add_child(_landscapes)

	var columns := HBoxContainer.new()
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	columns.add_theme_constant_override("separation", int(Palette.PAD))
	page.add_child(columns)

	columns.add_child(_left_column())
	columns.add_child(_middle_column())
	columns.add_child(_right_column())
	_shelf.show_cards(_bag.catalogue())


## The card being read, and the filters under it. Both are about ONE card at a time, which is why
## they share a column: the bag and the shelf are the plural halves of the screen.
func _left_column() -> Control:
	var pane := _scrolling(DETAIL_WIDTH)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", int(Palette.PAD))
	pane.add_child(column)
	_detail = BagDetail.new(DETAIL_CARD)
	column.add_child(_detail)
	column.add_child(_filters)
	return pane


func _middle_column() -> Control:
	var column := VBoxContainer.new()
	column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	column.add_theme_constant_override("separation", int(Palette.PAD))

	_grid = BagGrid.new(standalone)
	_grid.card_added.connect(_add_one)
	_grid.card_removed.connect(_remove_one)
	_grid.pointed.connect(_point_at)
	_grid.harvester_chosen.connect(_pack_for)
	column.add_child(_grid)

	_controls = BagControls.new(int(Palette.GAP), not standalone)
	_controls.save_pressed.connect(_keep)
	_controls.preset_chosen.connect(_load_preset)
	_controls.preset_deleted.connect(_forget)
	_controls.confirm_pressed.connect(_send)
	_controls.leave_pressed.connect(close)
	column.add_child(_controls)
	return column


func _right_column() -> Control:
	_shelf = CardShelf.new(_filters, CardTile.HEIGHT)
	_shelf.custom_minimum_size.x = SHELF_WIDTH
	_shelf.picked.connect(_add_one)
	_shelf.returned.connect(_remove_one)
	_shelf.pointed.connect(_point_at)
	return _shelf


## A fixed-width column that scrolls. The detail column is taller than 1080 with the filters under
## it, and a screen that cannot reach its own controls is the bug this prevents.
func _scrolling(width: float) -> ScrollContainer:
	var pane := ScrollContainer.new()
	pane.custom_minimum_size.x = width
	pane.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	pane.size_flags_vertical = Control.SIZE_EXPAND_FILL
	return pane


# --- what the columns say to each other -----------------------------------------------------

## Pack one more. A Harvester clicked or dropped in the bag is not packed -- it is chosen, which is
## the slot's job -- so it goes there instead of being counted into a bag the engine would refuse.
func _add_one(card_id: String) -> void:
	if str(Cards.card(card_id).get("type", "")) == "harvester":
		if standalone:
			_pack_for(card_id)
		return
	_bag.change(card_id, 1)
	_refresh()


func _remove_one(card_id: String) -> void:
	_bag.change(card_id, -1)
	_refresh()


func _point_at(card_id: String) -> void:
	_showing = card_id
	_detail.show_card(card_id, _bag.viable(card_id), _bag.harvester)


## Everything that changed because the bag changed.
func _refresh() -> void:
	var accent := _bag.accent()
	_shelf.accent = accent
	_shelf.show_counts(_bag.count, _bag.viable)
	_grid.show_harvester(_bag.harvester, accent)
	_grid.show_copies(_bag.cards(), _bag.viable)
	_grid.show_total(_bag.packed(), Cards.bag_size(), _bag.strays(), _bag.harvester)
	_controls.show_state(_bag.legal(), accent)
	_controls.show_saved(_bag.faction)
	# Something to read before anything has been pointed at. Only once: re-showing a default on
	# every press would snatch the detail column away from the card being packed.
	if _showing == "":
		_point_at(_bag.harvester)


func _keep(label: String) -> void:
	if not _bag.keep(label):
		if label != "":
			push_warning("could not keep a bag at %s" % BagPresets.PATH)
		return
	_controls.show_saved(_bag.faction)


func _load_preset(label: String) -> void:
	_bag.load_preset(label)
	_controls.show_name(label)
	_refresh()


func _forget(label: String) -> void:
	if not _bag.forget(label):
		push_warning("could not rewrite %s" % BagPresets.PATH)
		return
	_controls.show_saved(_bag.faction)


func _send() -> void:
	bag_chosen.emit(_bag.harvester, _bag.cards())
	close()
