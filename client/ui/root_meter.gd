## How much Root the seat has, top left of the frame.
##
## Root is the whole economy and it was the one number in the state with nowhere on screen to be:
## it decides what may be bought, it resets to 0 every Preparation, and a player who cannot see it
## cannot plan a turn. The market beside it is greyed by what the ENGINE offered (see
## `zone_view.gd`), so this number is the reason a card is grey rather than the rule that made it
## so -- the two say the same thing from different ends, which is what makes the row legible
## instead of merely dim.
##
## Reads `players[perspective].root` and nothing else. No arithmetic: what a purchase would leave
## is the engine's business, and the cross-buy surcharge means the client cannot do that sum
## anyway.
class_name RootMeter
extends Control

const MARGIN := Vector2(26.0, 24.0)
const SYMBOL := 46.0
const FONT_SIZE := 34
const GAP := 10.0

## Amber rather than green: the Root symbol is already green, and a green number beside a green
## symbol reads as part of it. This is the amount, not more symbol.
const AMOUNT_COLOUR := Color(1.0, 0.93, 0.78)

var _amount: int = 0
var _known := false


func _init() -> void:
	name = "RootMeter"
	set_anchors_preset(Control.PRESET_TOP_LEFT)
	position = MARGIN
	custom_minimum_size = Vector2(SYMBOL * 3.0, SYMBOL)
	size = custom_minimum_size
	# The corner belongs to the board behind it; only the two chips at the top take clicks.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## Redraw from a state. A "god" view is nobody's seat and has no Root of its own, which is the
## same guard the hand and the steps bar make.
func show_root(state: Dictionary, _legal: Array, _blocked: Array) -> void:
	var perspective: Variant = state.get("perspective")
	if not (perspective is float or perspective is int):
		return
	var players: Array = state.get("players", [])
	var seat := int(perspective)
	if seat >= players.size():
		return
	_amount = int((players[seat] as Dictionary).get("root", 0))
	_known = true
	queue_redraw()


func _draw() -> void:
	if not _known:
		return
	var centre := Vector2(SYMBOL * 0.5, SYMBOL * 0.5)
	# The frame's own Root symbol, so the amount a player has is drawn with the same mark as the
	# cost printed on the card they are looking at.
	CardSymbols.draw_symbol(self, "root", centre, SYMBOL, Color.WHITE,
		Color(0.02, 0.04, 0.07, 0.9))
	var font := ThemeDB.fallback_font
	var text := str(_amount)
	var at := Vector2(SYMBOL + GAP, centre.y + FONT_SIZE * 0.36)
	# Outlined, because the HUD sits over a bright sky and over the dark table by turns.
	font.draw_string_outline(get_canvas_item(), at, text, HORIZONTAL_ALIGNMENT_LEFT, -1,
		FONT_SIZE, 6, Color(0.02, 0.04, 0.07, 0.9))
	font.draw_string(get_canvas_item(), at, text, HORIZONTAL_ALIGNMENT_LEFT, -1,
		FONT_SIZE, AMOUNT_COLOUR)
