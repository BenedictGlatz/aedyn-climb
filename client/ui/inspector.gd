## The card under the pointer, drawn big on the right.
##
## Cards on this board are small: a market card is turned sideways at three quarter scale and a
## creature is read at 49 degrees across a table. Everything a player needs is printed on them and
## none of it is legible at that size, so there has to be somewhere to read one.
##
## **Master Duel's arrangement, with one change.** There, hovering pops an enlarged copy next to
## the card and a deliberate right-click opens a full detail window. The two tiers exist because
## its hover zoom is an image; here the panel is already the whole printed face at a readable
## size, so a second tier would have nothing to add. What is kept is the reason its hover does not
## become annoying:
##
## * **a fixed place.** The panel is always in the same corner, so the eye learns where to look
##   instead of chasing a popup around the board;
## * **a delay.** `DELAY` of a fifth of a second, so a pointer crossing the market on its way to
##   the board does not strobe three cards at it;
## * **the same delay both ways.** Pointing at nothing clears the panel, so what is on the right
##   is always the card under the pointer and never one from a moment ago. It empties on the delay
##   rather than at once, which is what stops the gap between two cards flashing the panel blank
##   on the way past: point somewhere else within the delay and it swaps instead;
## * **frozen mid-drag.** Aiming a move is not reading a card, and the panel must never change
##   under a gesture.
##
## No state and no rules: it is handed a card id, and card ids come from instances the state
## already put somewhere. `point_at("")` is the "nothing under the pointer" case, and it empties
## the panel like any other change.
class_name Inspector
extends Control

## How long the pointer has to rest on a card before it is shown.
const DELAY := 0.2

## How tall the panel is, as a fraction of the viewport. Big enough to read a rules paragraph on,
## which is the whole reason it exists.
const HEIGHT_FRACTION := 0.46

const MARGIN := 24.0

var _card: TextureRect
var _timer: Timer
var _wanted: String = ""
var _showing: String = ""
var _frozen := false


func _init() -> void:
	name = "Inspector"
	set_anchors_preset(Control.PRESET_TOP_RIGHT)
	grow_horizontal = Control.GROW_DIRECTION_BEGIN
	# Reference, not a control: the panel never takes the mouse, so a card behind it is still
	# clickable and a drag released over it still reaches the board.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _ready() -> void:
	_card = TextureRect.new()
	_card.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_card.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_card)

	_timer = Timer.new()
	_timer.one_shot = true
	_timer.wait_time = DELAY
	_timer.timeout.connect(_on_settled)
	add_child(_timer)
	_resize()
	get_viewport().size_changed.connect(_resize)


## Point at a card. An empty id means the pointer is over nothing, and it empties the panel on the
## same delay -- see the note above about why that delay is on both directions.
func point_at(card_id: String) -> void:
	if _frozen or card_id == _wanted:
		return
	_wanted = card_id
	if card_id == _showing:
		# Back on the card already up -- from a gap crossed faster than the delay. Nothing to wait
		# for and nothing to change, and stopping the timer is what cancels the pending blank.
		_timer.stop()
		return
	_timer.start()


## How much of the right-hand edge this panel occupies, in pixels. Asked for by the pile browser,
## which centres itself in what is left -- so looking into a Drained Zone never covers the card
## being read out of it.
func reserved_width() -> float:
	return size.x + MARGIN * 2.0


## Hold whatever is showing. Set while a gesture is under way: aiming a move drags the pointer
## across half the board, and every card it crosses is one the player is not reading.
func freeze(on: bool) -> void:
	_frozen = on
	if on:
		_timer.stop()


func _on_settled() -> void:
	_showing = _wanted
	if _showing == "":
		_card.texture = null
		return
	_fill(_showing)


## The face, from the same renderer the board and the hand use (Q54: one implementation). Baking
## is asynchronous, so the id is re-checked afterwards -- the pointer may have moved on to another
## card while this one was rendering, and the last request is the one that should win.
func _fill(card_id: String) -> void:
	var texture: Texture2D = await CardTextures.face(card_id)
	if is_instance_valid(_card) and texture != null and _showing == card_id:
		_card.texture = texture


## Offsets rather than `position`: the panel is anchored to the RIGHT edge, and a Control's
## position is measured from its parent's origin -- setting it would put the card off the left of
## the screen the moment the window was resized.
func _resize() -> void:
	var height := get_viewport_rect().size.y * HEIGHT_FRACTION
	var box := Vector2(height * CardLayout.ASPECT, height)
	offset_right = -MARGIN
	offset_left = -MARGIN - box.x
	offset_top = MARGIN
	offset_bottom = MARGIN + box.y
	if _card != null:
		_card.size = box
