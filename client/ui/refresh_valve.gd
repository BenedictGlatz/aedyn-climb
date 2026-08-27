## The refresh valve: a chip on each Observation slot the engine offered a REFRESH for.
##
## The last legal action with nowhere to be clicked, and the second one to need a chip rather than
## a tile. A REFRESH names a market slot, so unlike an ACTIVATE it does have a place -- but that
## place is already spoken for: a press on a market card BUYS it (`targeting.gd`), and one square
## cannot mean two actions. So the valve gets a chip of its own, over the slot it would decay.
##
## Why it matters enough to draw at all: the valve is what stops a row of three unaffordable cards
## freezing a player out of the market for the rest of the game (`state.json`). Until this file
## existed the client could not send it, so the only way out of a stuck row was to stop buying.
##
## **The chip does not print the price.** The market slot prints one because `state.prices` puts it
## on the wire, and the number a player pays for a card is a rule that has already moved once (Q33).
## The valve's price is a flat constant in `market.py` and is not on the wire, so a "1" typed here
## would be a second copy of an engine constant with nothing to keep the two in step -- and it is a
## constant the balance work is explicitly watching (CLAUDE.md, the flat tax against the flat
## valve). A chip appears exactly when the engine offered the action, which already says the one
## thing a client is entitled to say: you can afford this now. If the price ever stops being flat it
## belongs beside `prices` in the view, not here.
class_name RefreshValve
extends Control

## A chip was pressed. The payload is the engine's own `legal` entry, unaltered.
signal action_chosen(entry: Dictionary)

## How far off its slot a chip sits, in pixels, and which way.
##
## **Out of the column, towards the board.** The Observation is a column of three, so below a slot
## is on top of the next one -- the first version put every chip half over the card beneath it. The
## direction is measured rather than typed: the board's middle tile is projected and the chip
## pushed that way, which stays right for either seat without a mirror rule of its own (the flanks
## mirror for the viewer, and a hard-coded "to the right" would be one more thing agreeing with
## that by luck).
const NUDGE := 84.0
const TOWARDS := Vector2i(2, 2)

## A chip to press as soon as one arrives, from `--refresh=1`. The same dev handle as `--activate`,
## and needed for the same reason: a chip is not a tile, so no synthesised drag can reach it.
var press_on_arrival: String = ""

var _board: Board
## Which slot each chip is for, in the order they were built, so `--refresh=` names the SLOT rather
## than a position in a row that depends on what happened to be offered.
var _slots: Array[int] = []


func _init(board: Board) -> void:
	name = "RefreshValve"
	_board = board
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# Only the chips take a click; the table between them belongs to the board behind.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## Rebuild from a state and its `legal`. Connected straight to the socket rather than driven by
## `targeting.gd`: nothing about the valve depends on what is selected, and a chip that came and
## went with the selection would be a market action that looked like a card's.
func show_valve(_state: Dictionary, legal: Array, _blocked: Array) -> void:
	clear()
	var offered := Targets.refreshes(legal)
	var slots: Array = offered.keys()
	slots.sort()
	for slot in slots:
		var entry: Dictionary = offered[slot]
		# The row is the acting player's own -- REFRESH carries no `row`, because it is never
		# anybody else's Observation. Read off the envelope rather than assumed to be this seat:
		# one socket can hold both seats, and in hotseat the seat looking is the seat acting.
		var row := int(entry.get("player", 0))
		var chip := Chip.button(tr("ui.refresh.chip"))
		add_child(chip)
		chip.pressed.connect(_on_chip.bind(entry))
		var at := _board.project_slot(ZoneLayout.OBSERVATION, row, int(slot))
		var inward := (_board.project(TOWARDS) - at).normalized()
		chip.position = at + inward * NUDGE - chip.size * 0.5
		_slots.append(int(slot))

	if press_on_arrival != "":
		var wanted := press_on_arrival
		press_on_arrival = ""
		press(int(wanted))


## Press the chip for one slot. Returns whether anything was sent, which is false exactly when the
## engine offered no refresh for that slot -- the valve already spent, or nothing to spend on it.
func press(slot: int) -> bool:
	var index := _slots.find(slot)
	if index < 0:
		return false
	(get_child(index) as Button).pressed.emit()
	return true


func clear() -> void:
	_slots.clear()
	for child in get_children():
		child.queue_free()


func _on_chip(entry: Dictionary) -> void:
	action_chosen.emit(entry)
