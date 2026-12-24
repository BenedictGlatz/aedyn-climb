## The curtain between two people sharing one screen.
##
## A shared screen is the one case where the two players' hands must not both be visible, and it is
## the only case the camera swing was ever for: the grid is seat-independent and the seat decides
## only where the camera stands (step 6), so passing the device is an orbit rather than a cut with
## the cards teleporting across the table.
##
## **It reads nothing but its own seat's `legal`.** An empty list means the engine is asking the
## other player, which is the whole condition -- no turn counting, no guessing at the chain, and it
## stays right when a chain decision hands the move to the inactive player mid-turn. A finished
## game is the one exception: `legal` is empty for both seats then, and covering the board would be
## hiding the result nobody has read yet.
##
## `Net.showing` is the other half. One client holding both seats is sent both views of every
## position; this names which of the two is on screen, and the swap happens when the curtain lifts.
class_name Handover
extends Control

## **Fully opaque, and that is the whole feature.** At 0.97 the hand was still readable through it
## -- faint, but a hand you can identify is a hand that is not hidden, which is the one thing this
## screen exists to do. A curtain is not a dimmer.
const SCRIM := Color(0.02, 0.03, 0.05, 1.0)
const TEXT := Color(0.88, 0.94, 1.0)
const GAP := 22

var _board: Board
var _seats: PackedInt32Array
var _waiting_for: int = -1
var _title: Label
var _ready_chip: StepChip


func _init(board: Board, seats: PackedInt32Array) -> void:
	name = "Handover"
	_board = board
	_seats = seats
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# Modal while it is up: a click falling through would act for the player who just left.
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false


func _ready() -> void:
	_build()


## Whose turn it is now, read off the seat this screen is currently showing.
func show_turn(state: Dictionary, legal: Array, _blocked: Array) -> void:
	var mine := int(state.get("perspective", -1))
	if not legal.is_empty() or state.get("winner") != null:
		# Either this player has the move, or the game is over and there is a result to read.
		return
	var next := _other_than(mine)
	if next < 0:
		return
	_waiting_for = next
	_title.text = tr("ui.handover.pass").format({"seat": next + 1})
	# The button names the player too, because "I am player two" on a screen that has just asked
	# for player one is the kind of small lie that makes somebody press it at the wrong moment.
	_ready_chip.label = tr("ui.handover.ready").format({"seat": next + 1})
	visible = true


func _other_than(seat: int) -> int:
	for other in _seats:
		if other != seat:
			return other
	return -1


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), SCRIM)


func _build() -> void:
	var column := VBoxContainer.new()
	column.alignment = BoxContainer.ALIGNMENT_CENTER
	column.add_theme_constant_override("separation", GAP)
	column.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(column)

	_title = Label.new()
	_title.add_theme_font_size_override("font_size", 40)
	_title.add_theme_color_override("font_color", TEXT)
	_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(_title)

	var hint := Label.new()
	hint.text = tr("ui.handover.hint")
	hint.add_theme_font_size_override("font_size", 20)
	hint.add_theme_color_override("font_color", Color(0.58, 0.66, 0.74))
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(hint)

	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	column.add_child(row)
	_ready_chip = StepChip.button(tr("ui.handover.ready").format({"seat": 2}), _take_over)
	row.add_child(_ready_chip)


## The new player is at the screen. Show their view and ask the server for it -- a JOIN of a seat
## already held is the resync `Session._join` has always answered with the current state, so this
## needs no message of its own.
func _take_over() -> void:
	if _waiting_for < 0:
		return
	Net.showing = _waiting_for
	Net.join(_waiting_for)
	_waiting_for = -1
	visible = false
