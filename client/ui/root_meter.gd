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
##
## **A god document has no seat, so it shows the ACTIVE player's Root instead** -- the same move
## `zone_view.gd` makes for `active_prices`, and for the same reason: a replay is watched, the
## watcher owns no purse, and the number worth seeing is the one belonging to whoever is acting.
## Root is public at a physical table (it is counted out in front of everybody), so nothing is
## revealed here that a spectator could not already read off the state.
##
## The amount is then drawn in that SEAT's colour rather than the usual amber, because in a
## recording the meter changes hands every turn and a number that silently swaps owner is worse
## than no number. `CardPiece.SIDE_COLOUR` is looked up rather than restated -- it is the colour
## already rimming every card on the board, so a watcher has learned it before reading this.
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
## Amber for your own Root; the acting seat's colour when this is a recording being watched.
var _colour: Color = AMOUNT_COLOUR


func _init() -> void:
	name = "RootMeter"
	set_anchors_preset(Control.PRESET_TOP_LEFT)
	position = MARGIN
	custom_minimum_size = Vector2(SYMBOL * 3.0, SYMBOL)
	size = custom_minimum_size
	# The corner belongs to the board behind it; only the two chips at the top take clicks.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## Redraw from a state. Whose Root it is depends on who the document was written for: a player's
## view has a seat and it is theirs, a god document has none and shows whoever is to move.
func show_root(state: Dictionary, _legal: Array, _blocked: Array) -> void:
	var players: Array = state.get("players", [])
	var perspective: Variant = state.get("perspective")
	var watching := not (perspective is float or perspective is int)
	# `active_player` is required on every state, so a god document always has an answer here.
	var seat := int(state.get("active_player", 0)) if watching else int(perspective)
	if seat < 0 or seat >= players.size():
		return
	_amount = int((players[seat] as Dictionary).get("root", 0))
	_colour = CardPiece.SIDE_COLOUR.get(seat, AMOUNT_COLOUR) if watching else AMOUNT_COLOUR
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
		FONT_SIZE, _colour)
