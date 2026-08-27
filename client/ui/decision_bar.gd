## The question the engine is waiting on, and the answers it enumerated.
##
## Step 10. Until now a client could only ever be asked things it could answer with a card and a
## tile; a chain asks four more kinds of question, and a seat that cannot answer one is a seat the
## game stops at. So this bar is the general case: it prints what is being asked and offers the
## answers `legal` carries, whatever shape they came in.
##
## **The engine enumerates the answers; this picks between them.** `legal_answers.py` says why in
## as many words -- a client that could work out the legal answers is one step from computing the
## rules. Every chip below is one entry out of `legal`, echoed back unaltered.
##
## **Where an answer names a card on the board, the board is the chip.** A target is lit on the
## field and clicked there, because that is where the player is looking and because a strike
## target already works that way (`targeting.gd` forwards the click here). A named card that is
## NOT on the field -- one in a Drained Zone, or in a hand -- has no tile to light, so it gets a
## chip in the bar. Both send the same document.
##
## **A click answers at once unless the answer could still grow.** `up_to 2` offers one-card and
## two-card answers, so the first click cannot be the whole reply and a confirmation is the only
## honest way to say "that is all". Where no larger answer extends the pick -- every question in
## the set as it stands -- clicking sends, and the confirmation never appears. Both come out of
## `Chain.extendable`, which reads the offered list rather than knowing anything about cards.
class_name DecisionBar
extends HBoxContainer

## An answer was chosen. The payload is the engine's own `legal` entry, unaltered.
signal action_chosen(entry: Dictionary)

## Clear of the steps bar above it.
const MARGIN_TOP := 68.0
const GAP := 8
const GROUP_GAP := 28
const PROMPT_FONT_SIZE := 20

## How many number chips to print before giving up on a row of them. Apex Ibex's X is bounded only
## by the bag, so an unbounded question can offer thirty answers -- more than a bar can hold and
## more than a player wants to read. The rest are reachable by picking a smaller number first,
## which is what the atom means anyway.
const MAX_NUMBERS := 12

## A chip to press as soon as one arrives, from `--answer=`. Either a chip's printed word --
## `--answer=Pass` -- or its place in the row, `--answer=0`. The same kind of dev handle as
## `--press` and for the same reason: answering is the half of step 10 no screenshot can reach.
## Fires once and clears itself, since answering produces a new state with a new question.
var press_on_arrival: String = ""

var _prompt: Label
var _chips: HBoxContainer

var _state: Dictionary = {}
var _reading: Dictionary = {}
## Instances picked so far, in click order. Emptied on every state, because the question that was
## being answered is gone the moment the engine sends a new one.
var _picked: Array = []
## `Vector2i -> iid` for the candidates standing on the board, so a click on a tile becomes a pick.
var _tile_owner: Dictionary = {}


func _init() -> void:
	name = "DecisionBar"
	add_theme_constant_override("separation", GROUP_GAP)
	alignment = BoxContainer.ALIGNMENT_CENTER
	set_anchors_preset(Control.PRESET_TOP_WIDE)
	offset_top = MARGIN_TOP
	grow_vertical = Control.GROW_DIRECTION_END
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _ready() -> void:
	_prompt = Label.new()
	_prompt.add_theme_font_size_override("font_size", PROMPT_FONT_SIZE)
	_prompt.add_theme_color_override("font_color", Color(1.0, 0.93, 0.78))
	_prompt.add_theme_color_override("font_outline_color", Color(0.02, 0.04, 0.07, 0.9))
	_prompt.add_theme_constant_override("outline_size", 6)
	_prompt.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_prompt.custom_minimum_size = Vector2(0.0, StepChip.HEIGHT)
	_prompt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_prompt)
	_chips = HBoxContainer.new()
	_chips.add_theme_constant_override("separation", GAP)
	_chips.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_chips)


## Redraw from a state. Hidden outright when no question is open, because an empty bar under the
## phase bar reads as something broken rather than as nothing to do.
func show_decision(state: Dictionary, legal: Array) -> void:
	_state = state
	_reading = Chain.read(state, legal)
	_picked.clear()
	_tile_owner = _owners()
	var kind: String = _reading["kind"]
	visible = kind != ""
	if not visible:
		return
	_prompt.text = (tr("ui.decision." + kind.to_lower()) if _reading["asked"]
		else tr("ui.decision.waiting"))
	_rebuild()

	if press_on_arrival != "":
		var wanted := press_on_arrival
		press_on_arrival = ""
		press(wanted)


## Press a chip by its printed word or by its place in the row. Returns whether anything was sent,
## which is false exactly when there is no such chip.
func press(which: String) -> bool:
	for index in _chips.get_child_count():
		var chip: StepChip = _chips.get_child(index)
		if which == str(index) or which.to_lower() == chip.label.to_lower():
			chip.chosen.emit()
			return true
	return false


## Whether the board is currently answering a question rather than acting on a selection. While it
## is, `targeting.gd` lights what this bar says and forwards every click to `pick_tile`.
func owns_board() -> bool:
	if not _reading.get("asked", false):
		return false
	return not (_tile_owner.is_empty() and _answers()["tiles"].is_empty())


## The tiles to light, as `Vector2i -> Array` of entries -- the shape `Board.light` and
## `targeting.gd` already speak. A tile that is a PICK rather than a whole answer carries an empty
## list, which is why every click goes through `pick_tile` instead of being sent from there.
func board_tiles() -> Dictionary:
	var tiles: Dictionary = {}
	for tile in _answers()["tiles"]:
		tiles[tile] = [_answers()["tiles"][tile]]
	for tile in _tile_owner:
		if not tiles.has(tile):
			tiles[tile] = []
	return tiles


## A tile was clicked while the board was answering. **The bar sends its own answers**, here and
## from every chip, so the caller has nothing to do afterwards -- a click that only adds to a
## half-finished pick and a click that completes one look the same from the outside.
func pick_tile(tile: Vector2i) -> void:
	var tiles: Dictionary = _answers()["tiles"]
	if tiles.has(tile):
		_send(tiles[tile])  # CHOOSE_TILE: one tile is one whole answer
	elif _tile_owner.has(tile):
		pick(str(_tile_owner[tile]))


## An instance was picked, from the board or from a chip. Toggles, so a misclick is taken back the
## same way it was made.
func pick(iid: String) -> void:
	if _picked.has(iid):
		_picked.erase(iid)
	else:
		_picked.append(iid)
	var sets: Array = _answers()["sets"]
	var entry: Dictionary = Chain.answer_for(sets, _picked)
	if not entry.is_empty() and not Chain.extendable(sets, _picked):
		_send(entry)
	else:
		_rebuild()


func _answers() -> Dictionary:
	return _reading.get("answers", Chain.answers([]))


## Every candidate that is standing on the field, as `Vector2i -> iid`. Off-field candidates are
## deliberately absent: they have no tile, and they are offered as chips instead.
func _owners() -> Dictionary:
	var owners: Dictionary = {}
	if not _reading.get("asked", false):
		return owners
	for iid in Chain.candidates(_answers()["sets"]):
		var tile: Variant = Targets.tile_of_instance(_state, str(iid))
		if tile != null:
			owners[tile] = iid
	return owners


func _rebuild() -> void:
	for child in _chips.get_children():
		child.queue_free()
	if not _reading["asked"]:
		return
	var answers := _answers()
	if not (answers["pass"] as Dictionary).is_empty():
		_chip(tr("ui.decision.pass"), answers["pass"])
	if not (answers["nothing"] as Dictionary).is_empty():
		_chip(tr("ui.choose.nothing"), answers["nothing"])
	_number_chips(answers["numbers"])
	_off_field_chips()
	_confirm_chip(answers["sets"])


## One chip per offered number, in the order the engine offered them -- which is ascending, so the
## row reads as a scale.
func _number_chips(numbers: Array) -> void:
	for offered in numbers.slice(0, MAX_NUMBERS):
		_chip(tr("ui.choose.number").format({"number": offered["value"]}), offered["entry"])


## A chip for every candidate that is not on the board. A card in a Drained Zone or a hand is a
## legal target of several effects in the set and has no tile to light, so the bar is the only
## place it can be offered.
func _off_field_chips() -> void:
	for iid in Chain.candidates(_answers()["sets"]):
		if _tile_owner.values().has(iid):
			continue
		var card_id := str(_state.get("instances", {}).get(iid, {}).get("card_id", ""))
		var label := (tr(str(Cards.card(card_id).get("name_key", "")))
			if Cards.has(card_id) else tr("ui.label.unknown"))
		var chip := _chip(label, {})
		chip.state = Steps.OPEN if _picked.has(iid) else Steps.OFFERED
		chip.chosen.connect(func() -> void: pick(str(iid)))


## The chip that says "that is all", offered only while the pick is a complete answer that
## something bigger could still extend. Where nothing extends it the click has already sent, so a
## confirmation would be a button that can never be pressed.
func _confirm_chip(sets: Array) -> void:
	if _picked.is_empty():
		return
	var entry: Dictionary = Chain.answer_for(sets, _picked)
	var chip := _chip(tr("ui.decision.confirm"), entry)
	chip.state = Steps.OPEN if not entry.is_empty() else Steps.LOCKED


func _chip(label: String, entry: Dictionary) -> StepChip:
	var chip := StepChip.new()
	chip.pips = false
	chip.label = label
	chip.state = Steps.OFFERED if not entry.is_empty() else Steps.LOCKED
	chip.clickable = true
	_chips.add_child(chip)
	if not entry.is_empty():
		chip.chosen.connect(func() -> void: _send(entry))
	return chip


func _send(entry: Dictionary) -> void:
	_picked.clear()
	action_chosen.emit(entry)
