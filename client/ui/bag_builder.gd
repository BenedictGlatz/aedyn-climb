## Pack your Starter Bag, before the game begins.
##
## **The bag has been an input to the engine since Q26**; this is the screen that supplies one. It
## counts copies of the cards in the seat's pool, sends a `SET_BAG`, and keeps a bag under a name
## (`BagPresets`) so one you liked survives into the next game.
##
## **Nothing here knows what a bag may hold.** The pool, the size and the default all come from
## `Cards`, which reads them out of the generated bundle, which the ENGINE computed -- so Q27
## widening the pool moves this screen without a line of it changing. The counter under the cards
## is arithmetic on what the player pressed rather than a rule: the server refuses a bag the engine
## dislikes, and the count only saves a refusal you can see coming.
##
## Opened from the MENU it also picks the Harvester, which makes it "choose how you start" rather
## than "pack a bag for whoever you happen to be" -- see `standalone`. What a player chooses today
## is a ratio, since the pool is a faction's creature and its own Provisions; this is Q26's sweep
## with a picture on it, built to be worth more the moment the pool is.
class_name BagBuilder
extends Control

## Send this bag. `main.gd` hands it to `Net.set_bag`, so this control never touches the socket.
signal bag_chosen(bag: PackedStringArray)

## The screen was shut without dealing anything. In a game this is nothing to act on -- the board
## is still behind it -- but the menu opens this screen with no game at all, and there it is the
## way back.
signal closed()

## Opened from the MENU rather than from inside a game. There is nothing to deal into, so the
## confirm button is not offered: what a bag is for here is being saved, and Save is its own
## button. Set by `open_for`, which is the only way in without a state.
var standalone: bool = false

const PANEL := Color(0.05, 0.07, 0.09, 0.94)
const RIM := Color(0.30, 0.55, 0.70, 1.0)
## Small enough that the whole panel fits the 1080 design height with two cards in it, and keeps
## fitting when Q27 puts more there: the pool wraps rather than growing downwards. A card is read
## at this size, not studied -- the inspector is where a card is studied.
const CARD_HEIGHT := 210.0

## Room for the + / count / - column beside each card. Measured rather than derived: a chip sizes
## itself to its label, which the row needs before that is known.
const STEPPER_WIDTH := 70.0
const MARGIN := 28.0
const GAP := 14

var _faction: String = ""
var _counts: Dictionary = {}
var _pool: PackedStringArray = PackedStringArray()
var _rows: HFlowContainer
var _total: Label
var _confirm: StepChip
var _presets: BagPresetRow
## Which Harvester this bag is being packed for, in standalone mode. Kept across `_build`, which
## frees every child including the picker that chose it.
var _harvester: String = ""


func _init() -> void:
	name = "BagBuilder"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# Modal: a click falling through while a bag is packed would select a card in a game that is
	# about to be dealt again.
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false


## Which faction this seat packs for, kept from every state that arrives. Read off the seat's OWN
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
	var card_id := str((instances[harvester] as Dictionary).get("card_id", ""))
	_faction = str(Cards.card(card_id).get("faction", ""))


## Open on a faction named outright, for a bag packed from the MENU rather than from inside a
## game. There is no state to read a Harvester off before a game exists, so the caller says which
## faction is being packed for; everything after that is the same screen.
func open_for(faction: String) -> void:
	standalone = true
	_faction = faction
	if _harvester == "":
		_harvester = _first_harvester_of(faction)
	# A bag kept for another faction is not this faction's bag, so the counts start again.
	_counts = {}
	open()


## Open on that faction's pool. The screen is never told which cards exist, only who is packing --
## `Cards.starter_pool` is the engine's answer, looked up (hard rule 1).
func open() -> void:
	if _faction == "":
		push_warning("no state yet, so no faction to pack for")
		return
	_pool = Cards.starter_pool(_faction)
	if _pool.is_empty():
		push_warning("no starter pool for faction %s; run gen_card_data.py" % _faction)
		return
	if _counts.is_empty():
		_counts = _even_spread()
	_build()
	visible = true
	_refresh()


func close() -> void:
	visible = false
	closed.emit()


## The bag this faction is dealt when nobody packs one -- **the engine's own default, looked up**.
##
## This used to be an even spread, on the reasoning that a copy of `DEFAULT_BAG` in GDScript would
## go stale. The reasoning was right and the conclusion was avoidable: `setup.starter_bag` now
## travels in the generated card bundle exactly as the pool does, so the screen opens on the bag a
## player would really have been dealt (7/3 today) rather than on a different legal one, and still
## holds no copy of the rule.
func _even_spread() -> Dictionary:
	var counts := {}
	for card in _pool:
		counts[card] = 0
	for card in Cards.default_bag(_faction):
		if counts.has(card):
			counts[card] = int(counts[card]) + 1
	return counts


## What changing the Harvester means: a different faction, a different pool, and a bag started
## again -- a Valley bag is not a Mountain one with the cards swapped.
func _pack_for(harvester: String) -> void:
	_harvester = harvester
	_faction = str(Cards.card(harvester).get("faction", ""))
	_counts = {}  # a bag kept for another faction is not this faction's bag
	open()


func _first_harvester_of(faction: String) -> String:
	for card_id in Cards.harvesters():
		if str(Cards.card(card_id).get("faction", "")) == faction:
			return card_id
	return ""


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.0, 0.0, 0.0, 0.55))


func _build() -> void:
	for child in get_children():
		child.queue_free()
	# Cleared with the children it points at: `_build` runs on every open, and a stale reference to
	# a freed chip is the one thing `_refresh` cannot survive.
	_confirm = null

	var panel := PanelContainer.new()
	var style := StyleBoxFlat.new()
	style.bg_color = PANEL
	style.border_color = RIM
	style.set_border_width_all(2)
	style.set_corner_radius_all(10)
	style.set_content_margin_all(MARGIN)
	panel.add_theme_stylebox_override("panel", style)
	panel.set_anchors_preset(Control.PRESET_CENTER)
	panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	add_child(panel)

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", GAP)
	panel.add_child(column)

	var title := Label.new()
	title.text = tr("ui.bag.title")
	title.add_theme_font_size_override("font_size", 26)
	column.add_child(title)

	# **Only outside a game.** Reached from the menu a bag is packed for a Harvester nobody has
	# been dealt yet, so choosing one is the whole point -- "pack a bag" is really "choose how you
	# start". Inside a game the Harvester is what the engine dealt and the faction comes off the
	# state; a picker there would offer to change something a SET_BAG cannot.
	if standalone:
		var picker := HarvesterPicker.new("ui.bag.harvester", GAP, Color(0.70, 0.80, 0.88))
		picker.select(_harvester)
		picker.chosen.connect(_pack_for)
		column.add_child(picker)

	# ACROSS and wrapping, not down: two cards stacked vertically already pushed the buttons off a
	# 1080-tall screen, and Q27 widening the pool would make that worse every card it added.
	_rows = HFlowContainer.new()
	_rows.add_theme_constant_override("h_separation", GAP * 2)
	_rows.add_theme_constant_override("v_separation", GAP)
	column.add_child(_rows)
	# Wide enough for the whole pool in one line, but never wider than the screen -- past that the
	# flow container wraps, which is what keeps a widened pool (Q27) on one panel.
	var each := CARD_HEIGHT * CardLayout.ASPECT + STEPPER_WIDTH + GAP * 2
	_rows.custom_minimum_size.x = minf(each * _pool.size(),
		get_viewport_rect().size.x * 0.8)
	for card in _pool:
		var row := BagCardRow.new(card, GAP, CARD_HEIGHT)
		row.changed.connect(_change)
		_rows.add_child(row)

	_total = Label.new()
	_total.add_theme_font_size_override("font_size", 21)
	column.add_child(_total)

	_presets = BagPresetRow.new(GAP)
	# Asked for the bag rather than told it: Save wants what is packed at the moment it is pressed,
	# and a copy pushed in on every change is a copy that can be stale.
	_presets.current = _bag
	_presets.preset_chosen.connect(_load_preset)
	_presets.show_faction(_faction)
	column.add_child(_presets)

	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", GAP)
	column.add_child(buttons)
	# **No Deal when there is no game.** Opened from the menu this screen has nothing to deal into,
	# and a button that sent a SET_BAG down a socket nobody had opened would refuse itself -- so it
	# is not offered, and the way out is the only button there is.
	if not standalone:
		# Locked until the count is right, which `_refresh` decides. Everything else on this screen
		# is always pressable: the engine gates the BAG, not the buttons, and a stepper that greyed
		# itself out would be the client deciding a rule.
		_confirm = StepChip.button(tr("ui.bag.confirm"), _send, false)
		buttons.add_child(_confirm)
	buttons.add_child(StepChip.button(
		tr("ui.bag.leave") if standalone else tr("ui.bag.cancel"), close))


func _change(card_id: String, by: int) -> void:
	var wanted: int = int(_counts.get(card_id, 0)) + by
	# Clamped to the BAG, not the card: the total is what the engine checks.
	_counts[card_id] = clampi(wanted, 0, Cards.bag_size())
	_refresh()


func _packed() -> int:
	var total := 0
	for card in _pool:
		total += int(_counts.get(card, 0))
	return total


## The bag as the wire wants it: card ids, one per copy, in pool order. **The order is part of the
## game** -- it is what the seed shuffles -- so it is built the same way every time, never from
## whatever order a dictionary happened to iterate in.
func _bag() -> PackedStringArray:
	var bag := PackedStringArray()
	for card in _pool:
		for _copy in range(int(_counts.get(card, 0))):
			bag.append(card)
	return bag


func _refresh() -> void:
	if _rows == null:
		return
	for row in _rows.get_children():
		if row is BagCardRow:
			var card_id := str(row.name).trim_prefix("BagCardRow_")
			row.show_count(int(_counts.get(card_id, 0)))
	var packed := _packed()
	var wanted := Cards.bag_size()
	_total.text = tr("ui.bag.total").format({"packed": packed, "size": wanted})
	if _confirm != null:
		_confirm.clickable = packed == wanted
		_confirm.state = Steps.OFFERED if _confirm.clickable else Steps.LOCKED


func _send() -> void:
	bag_chosen.emit(_bag())
	close()


## Count a kept bag back into the steppers. Cards the pool no longer holds are dropped rather than
## rejected: the bag is checked by the engine when it is sent, and a preset that has gone stale
## should leave a player something to fix rather than nothing to look at.
func _load_preset(bag: Array) -> void:
	_counts = {}
	for card in _pool:
		_counts[card] = 0
	for card in bag:
		if _counts.has(card):
			_counts[card] = int(_counts[card]) + 1
	_refresh()
