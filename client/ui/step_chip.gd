## One box in the steps bar: a Step, a Phase, or the button that ends the turn.
##
## Drawn rather than themed, for the reason `card_glyphs.gd` gives about the turn arrow and the
## crossed circle: the default font has nothing dependable for a tick or a caret, and a chip whose
## state is carried by a glyph that renders as a box on somebody else's machine is a chip that
## says nothing. Everything here is lines and rectangles.
##
## **Colour never carries a state on its own.** That is step 9's lesson, learned on the tiles when
## idle blue and offered green turned out to be the same grey at that size and angle. So the four
## states differ in HOW MUCH of the chip is lit as well as in hue -- a rim for one that is merely
## available, a flood and a solid pip for the one under way -- and a spent Step is struck through,
## which survives any palette and any eye.
##
## No rule here. Which state a chip is in was decided by `steps.gd` out of the engine's own
## `legal`, and whether it can be pressed is simply whether the engine offered an action for it.
class_name StepChip
extends Control

## Pressed, and only ever emitted when `clickable` is true.
signal chosen()

## A plain button: a label, a handler, and no pip.
##
## **A chip outside the phase bar is not a place in a turn**, so `pips` is off -- the pip means "the
## turn is HERE" and a Save button has no business claiming that. Four files were each writing
## these five lines; the duplication is what asked for this, and having one of them is what stops a
## menu button and a transport button drifting apart in look.
##
## `live` is false for a chip whose caller arms it later out of what the engine offered.
static func button(text: String, handler: Callable, live: bool = true) -> StepChip:
	var chip := StepChip.new()
	chip.label = text
	chip.pips = false
	chip.clickable = live
	chip.state = Steps.OFFERED if live else Steps.LOCKED
	chip.chosen.connect(handler)
	return chip


const HEIGHT := 34.0
const PADDING := 16.0
const FONT_SIZE := 19
const CORNER := 6
const PIP := 9.0
const PIP_GAP := 9.0

## Fill, text and border per state. `border` is also how thick the rim is drawn: the state under
## way gets a wider one, so the chip reads at a glance without reading the word.
const LOOKS := {
	Steps.OPEN: {
		"fill": Color(1.0, 0.78, 0.25, 0.90),
		"text": Color(0.10, 0.08, 0.04),
		"rim": Color(1.0, 0.92, 0.68, 1.0),
		"width": 3,
	},
	Steps.OFFERED: {
		"fill": Color(0.13, 0.22, 0.29, 0.86),
		"text": Color(0.82, 0.94, 1.0),
		"rim": Color(0.33, 0.62, 0.78, 1.0),
		"width": 2,
	},
	Steps.SPENT: {
		"fill": Color(0.06, 0.08, 0.10, 0.80),
		"text": Color(0.42, 0.46, 0.52),
		"rim": Color(0.16, 0.20, 0.24, 1.0),
		"width": 1,
	},
	Steps.LOCKED: {
		# Dark enough to keep the word legible against a bright sky. A locked chip is inert, not
		# invisible: a player still has to be able to read what is unavailable.
		"fill": Color(0.06, 0.08, 0.10, 0.74),
		"text": Color(0.32, 0.36, 0.42),
		"rim": Color(0.12, 0.15, 0.19, 1.0),
		"width": 1,
	},
}

var label: String = "":
	set(value):
		label = value
		_resize()

var state: String = Steps.LOCKED:
	set(value):
		state = value
		queue_redraw()

## Whether this chip is one of the three Steps. The pip means "the turn is HERE", so a chip that
## is a button rather than a place -- End Phase -- must not wear one, or it reads as a fourth
## Step that the player has somehow not reached yet.
var pips: bool = true:
	set(value):
		pips = value
		_resize()

## Whether pressing does anything. Always false unless the engine offered the action this chip
## stands for, which is why it is set beside `state` and never worked out here.
var clickable: bool = false:
	set(value):
		clickable = value
		mouse_default_cursor_shape = (Control.CURSOR_POINTING_HAND if value
			else Control.CURSOR_ARROW)
		queue_redraw()


func _init() -> void:
	custom_minimum_size = Vector2(0.0, HEIGHT)
	mouse_filter = Control.MOUSE_FILTER_STOP


func _ready() -> void:
	_resize()


## Clicks stop here whether or not the chip does anything, so a miss on a dead chip does not fall
## through to the board and clear the player's selection.
func _gui_input(event: InputEvent) -> void:
	if not (event is InputEventMouseButton and event.pressed
			and event.button_index == MOUSE_BUTTON_LEFT):
		return
	accept_event()
	if clickable:
		chosen.emit()


func _draw() -> void:
	var look: Dictionary = LOOKS.get(state, LOOKS[Steps.LOCKED])
	var box := StyleBoxFlat.new()
	box.bg_color = look["fill"]
	box.border_color = look["rim"]
	box.set_border_width_all(int(look["width"]))
	box.set_corner_radius_all(CORNER)
	draw_style_box(box, Rect2(Vector2.ZERO, size))

	var font := get_theme_default_font()
	# The pip's room is always reserved, drawn or not, so a chip's word does not jump sideways
	# when its state changes -- which would read as the bar rearranging itself mid-turn.
	var left := PADDING + (PIP + PIP_GAP if pips else 0.0)
	if pips and (state == Steps.OPEN or state == Steps.OFFERED):
		_draw_pip(look["text"], state == Steps.OPEN)

	var baseline := (size.y + font.get_ascent(FONT_SIZE) - font.get_descent(FONT_SIZE)) * 0.5
	draw_string(font, Vector2(left, baseline), label, HORIZONTAL_ALIGNMENT_LEFT, -1,
		FONT_SIZE, look["text"])

	if state == Steps.SPENT:
		# Struck through, because "already taken" is the one state a player must not misread as
		# "available but dim". A line does not depend on the palette or on the viewer's eyes.
		var width: float = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1,
			FONT_SIZE).x
		var middle := size.y * 0.5
		draw_line(Vector2(left - 2.0, middle), Vector2(left + width + 2.0, middle),
			look["text"], 1.5)


## The mark that says which Step is under way. Solid for the open one, hollow for one merely
## offered -- the same "a rim versus a flood" distinction the tiles make, for the same reason.
func _draw_pip(colour: Color, solid: bool) -> void:
	var box := Rect2(Vector2(PADDING, (size.y - PIP) * 0.5), Vector2(PIP, PIP))
	if solid:
		draw_rect(box, colour, true)
	else:
		draw_rect(box, colour, false, 1.5)


func _resize() -> void:
	if not is_inside_tree():
		return
	var font := get_theme_default_font()
	var width: float = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE).x
	custom_minimum_size = Vector2(
		width + PADDING * 2.0 + (PIP + PIP_GAP if pips else 0.0), HEIGHT)
	queue_redraw()
