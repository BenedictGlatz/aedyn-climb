## Who won, across the middle of the screen.
##
## A game used to end by simply stopping: the Harvester at 0 HP left the field, `legal` came back
## empty for both seats, and a board with nothing lit is exactly what a seat that may not act sees
## on any ordinary turn. The state has said `winner` since Phase 3 and nothing drew it.
##
## **Read, never decided.** The win condition is the opponent's Harvester at 0 HP, and `state.json`
## says in as many words that the field records the engine having read it *so that a client never
## has to*. This compares that number against `perspective` and picks one of two sentences.
##
## Deliberately thin. A proper end screen -- the log, a rematch, what the last turn did -- is worth
## having and is not this: the thing worth fixing today is a game that ends without saying so.
class_name Outcome
extends Control

const FONT_SIZE := 64
const SUB_FONT_SIZE := 22

const WON := Color(0.72, 1.0, 0.78)
const LOST := Color(1.0, 0.66, 0.62)
const NEUTRAL := Color(0.86, 0.92, 1.0)

var _banner: Label
var _under: Label


func _init() -> void:
	name = "Outcome"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# The board underneath stays readable and stays clickable: the game is over, but the last
	# position is the thing a player wants to look at while working out what happened.
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false


func _ready() -> void:
	_banner = _label(FONT_SIZE, 10)
	_under = _label(SUB_FONT_SIZE, 6)
	_resize()
	get_viewport().size_changed.connect(_resize)


## Redraw from a state. Hidden for the whole game and shown once, which is why nothing here has to
## be undone: a `winner` never goes back to null.
func show_outcome(state: Dictionary, _legal: Array, _blocked: Array) -> void:
	var winner: Variant = state.get("winner")
	visible = winner is float or winner is int
	if not visible:
		return

	var seat: Variant = state.get("perspective")
	if not (seat is float or seat is int):
		# A god document is nobody's seat -- the terminal tools' view, not a player's.
		_banner.text = tr("ui.outcome.over")
		_banner.add_theme_color_override("font_color", NEUTRAL)
	elif int(winner) == int(seat):
		_banner.text = tr("ui.outcome.won")
		_banner.add_theme_color_override("font_color", WON)
	else:
		_banner.text = tr("ui.outcome.lost")
		_banner.add_theme_color_override("font_color", LOST)
	_under.text = tr("ui.outcome.turn").format({"turn": int(state.get("turn", 0))})


func _label(font_size: int, outline: int) -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", NEUTRAL)
	# Outlined like everything else on this HUD: it sits over a bright sky at one end of the board
	# and over the dark table at the other.
	label.add_theme_color_override("font_outline_color", Color(0.02, 0.04, 0.07, 0.92))
	label.add_theme_constant_override("outline_size", outline)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)
	return label


func _resize() -> void:
	var screen := get_viewport_rect().size
	_banner.position = Vector2(0.0, screen.y * 0.5 - float(FONT_SIZE))
	_banner.size = Vector2(screen.x, float(FONT_SIZE) * 1.4)
	_under.position = Vector2(0.0, _banner.position.y + _banner.size.y)
	_under.size = Vector2(screen.x, float(SUB_FONT_SIZE) * 1.6)
