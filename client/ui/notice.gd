## One transient line, shown when the player tries something the engine will not take.
##
## **It exists because a refusal that draws nothing is indistinguishable from a click that missed.**
## Pressing a withheld target -- one a Taunt card has taken away -- was doing nothing at all, and
## nothing at all is what a mis-aimed press looks like too.
##
## Deliberately not an error log and not a modal. It says one thing, in the player's language, and
## goes away on its own: a message a player has to dismiss is a message they learn to dismiss
## without reading, and this one is worth reading exactly once per surprise.
##
## It holds no state about the game and decides nothing about what is legal -- `targeting.gd`
## hands it a sentence that `blocked.gd` built out of what the engine sent.
class_name Notice
extends Control

const SECONDS := 3.2
const FONT_SIZE := 20
const MARGIN := 14.0

## Above the hand rather than over the board: the board is what the player is looking AT, and a
## line printed across it covers the very squares the sentence is about.
const LIFT := 210.0

const INK := Color(0.94, 0.95, 0.98)
const BACKING := Color(0.06, 0.08, 0.12, 0.88)
const EDGE := Color(0.70, 0.72, 0.78, 0.9)

var _panel: PanelContainer
var _label: Label
var _timer: Timer


func _init() -> void:
	name = "Notice"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# It never takes a click. A notice that swallowed the next press would make the player's second
	# attempt -- usually the right one -- disappear.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _ready() -> void:
	var box := StyleBoxFlat.new()
	box.bg_color = BACKING
	box.set_corner_radius_all(8)
	box.set_border_width_all(1)
	box.border_color = EDGE
	box.content_margin_left = MARGIN
	box.content_margin_right = MARGIN
	box.content_margin_top = MARGIN * 0.5
	box.content_margin_bottom = MARGIN * 0.5

	_panel = PanelContainer.new()
	_panel.add_theme_stylebox_override("panel", box)
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel.visible = false
	add_child(_panel)

	_label = Label.new()
	_label.add_theme_font_size_override("font_size", FONT_SIZE)
	_label.add_theme_color_override("font_color", INK)
	_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel.add_child(_label)

	_timer = Timer.new()
	_timer.one_shot = true
	_timer.wait_time = SECONDS
	_timer.timeout.connect(clear)
	add_child(_timer)


## Say one line. Saying the same line again restarts its welcome rather than stacking a second
## copy -- a player pressing a withheld target twice is not asking to be told twice as loudly.
func say(text: String) -> void:
	if text == "":
		clear()
		return
	_label.text = text
	_panel.visible = true
	# The panel's size is only settled once it has laid its label out, so the centring waits a
	# frame -- the same reason `activations.gd` positions its chips after adding them.
	await get_tree().process_frame
	_panel.position = Vector2((size.x - _panel.size.x) * 0.5, size.y - LIFT)
	_timer.start()


func clear() -> void:
	if _panel != null:
		_panel.visible = false


## What is on screen, or "" for nothing. For the headless checks, which cannot photograph a label.
func showing() -> String:
	return _label.text if _panel != null and _panel.visible else ""
