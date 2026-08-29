## A small rounded chip that is either chosen or not: a filter, a sort order, an opponent, a
## Harvester.
##
## **Distinct from `StepChip`, deliberately.** A StepChip is a place in a TURN -- its four states
## are the engine's (`Steps.OPEN`, `OFFERED`, `SPENT`, `LOCKED`) and it wears a pip that means "the
## turn is here". Nothing on a menu is a place in a turn, so reusing it made every filter button
## claim a game state it did not have. This has one question instead: is it chosen.
##
## **Three tones, and the third is the point.** `NORMAL` is a choice, `MUTED` is a choice that is
## merely available, and `DANGER` is a choice that is NOT VIABLE FOR PLAY -- a starter card outside
## the Harvester's own biome. Red on these screens says that and only that, which is what lets a
## player read a red pill without reading the words on it.
##
## **It answers the pointer.** A pill lifts its ground and brightens its rim while the pointer is
## over it, and sinks while the button is held. Without that a screen of flat rectangles reads as a
## diagram of buttons rather than as buttons -- which is exactly how the first bag screen felt.
##
## `accent` is the colour of "chosen". It defaults to the app's violet, and the bag screen overrides
## it with the Harvester's own landscape colour, so choosing a Mountain Harvester turns that screen
## Mountain.
class_name Pill
extends Control

## Pressed. Emitted whether or not this pill is already `on` -- a pill does not decide what being
## pressed means, and a filter that toggles and a sort that does not are the same control.
signal pressed()

const NORMAL := "normal"
const MUTED := "muted"
const DANGER := "danger"

const HEIGHT := 32.0
const PADDING := 15.0
const FONT_SIZE := 16


## How much lighter the ground goes under the pointer, and how much darker while held. Small
## numbers: this is feedback, not a colour change.
const HOVER_LIFT := 0.07
const HELD_SINK := 0.06

## The convenience the callers all wanted: a pill, its text, and what to do when it is pressed.
static func button(text: String, handler: Callable, chosen: bool = false,
		tone: String = NORMAL) -> Pill:
	var pill := Pill.new()
	pill.tone = tone
	pill.label = text
	pill.on = chosen
	pill.pressed.connect(handler)
	return pill


var label: String = "":
	set(value):
		label = value
		_resize()

## Whether this pill is the chosen one. Chosen means the accent: a violet rim, violet text and a
## wash inside. Everything else is quiet, so exactly one thing on a row is loud.
var on: bool = false:
	set(value):
		on = value
		queue_redraw()

var tone: String = NORMAL:
	set(value):
		tone = value
		queue_redraw()

## What "chosen" looks like. The bag screen sets this to the chosen Harvester's landscape colour so
## the whole screen wears the biome; everywhere else it stays the app's one accent.
var accent: Color = Palette.ACCENT:
	set(value):
		accent = value
		queue_redraw()

## Whether pressing does anything. A dead pill is drawn faint rather than hidden, for the reason
## `bag_preset_row.gd` gives: a button that appears and disappears under the pointer is worse than
## one that is there and grey.
var live: bool = true:
	set(value):
		live = value
		mouse_default_cursor_shape = (Control.CURSOR_POINTING_HAND if value
			else Control.CURSOR_ARROW)
		queue_redraw()


var _hovered: bool = false
var _held: bool = false


func _init() -> void:
	custom_minimum_size = Vector2(0.0, HEIGHT)
	# A pill is its own size, never its container's. Without this a pill sharing a row with a tall
	# column is stretched to that column's height and stops reading as a button at all.
	size_flags_vertical = Control.SIZE_SHRINK_CENTER
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_entered.connect(_on_entered)
	mouse_exited.connect(_on_exited)


func _ready() -> void:
	_resize()


## Clicks stop here whether or not the pill does anything, so a miss on a dead pill does not fall
## through to whatever is behind the panel.
##
## The press and the release are both taken: the press sinks the pill, and firing on the RELEASE is
## what makes a press you slide off before letting go do nothing -- which is the escape hatch every
## button on a screen is expected to have.
func _gui_input(event: InputEvent) -> void:
	if not (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT):
		return
	accept_event()
	if event.pressed:
		_held = true
		queue_redraw()
		return
	var fired := _held and _hovered and live
	_held = false
	queue_redraw()
	if fired:
		pressed.emit()


func _notification(what: int) -> void:
	# The pointer can leave the window entirely while a button is held, and no release ever arrives
	# here -- a pill stuck in its held look is a pill that looks broken.
	if what == NOTIFICATION_WM_MOUSE_EXIT or what == NOTIFICATION_DRAG_END:
		_held = false
		queue_redraw()


func _on_entered() -> void:
	_hovered = true
	queue_redraw()


func _on_exited() -> void:
	_hovered = false
	queue_redraw()


func _draw() -> void:
	var lit := _accent()
	var fill := Palette.PANEL
	var rim := Palette.LINE
	var ink := Palette.INK_DIM
	if on:
		fill = _wash()
		rim = lit
		ink = lit
	elif tone == DANGER:
		# An unchosen DANGER pill still has to say danger -- it is a card that cannot be played,
		# not a card nobody has clicked yet.
		rim = lit
		ink = lit
	if not live:
		ink = Palette.INK_FAINT
		rim = Palette.LINE
	elif _held:
		fill = fill.darkened(HELD_SINK)
	elif _hovered:
		# Both, because either one alone is easy to miss: the ground says "the pointer is here" and
		# the rim and the word say "and this one does something".
		fill = fill.lightened(HOVER_LIFT)
		rim = lit
		ink = Palette.INK
	draw_style_box(Palette.box(fill, rim, 1), Rect2(Vector2.ZERO, size))

	var font := get_theme_default_font()
	var baseline := (size.y + font.get_ascent(FONT_SIZE) - font.get_descent(FONT_SIZE)) * 0.5
	draw_string(font, Vector2(PADDING, baseline), label, HORIZONTAL_ALIGNMENT_LEFT, -1,
		FONT_SIZE, ink)


func _accent() -> Color:
	if tone == DANGER:
		return Palette.DANGER
	if tone == MUTED:
		return Palette.INK_DIM
	return accent


func _wash() -> Color:
	if tone == DANGER:
		return Palette.DANGER_WASH
	return Color(accent, Palette.WASH_ALPHA)


func _resize() -> void:
	if not is_inside_tree():
		return
	var font := get_theme_default_font()
	var width: float = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE).x
	custom_minimum_size = Vector2(width + PADDING * 2.0, HEIGHT)
	queue_redraw()
