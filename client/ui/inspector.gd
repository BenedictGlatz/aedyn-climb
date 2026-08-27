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
## **The panel is the card AS PRINTED, and what it is at right now goes UNDER it.** Two reasons,
## and the first is not a preference: a face is baked once per card and worn by every copy of it
## (`card_textures.gd`), so a panel showing one copy's damage would either need a bake of its own
## or would be lying about the other three. The second is that the printed card is the reference --
## it is what you check a rule against -- and a strip beneath it is where "and this one has been
## hit" belongs. The board is where a card's live numbers are drawn ON it, since that is the copy
## the player is pointing at.
##
## No state and no rules: it is handed a card id and, when the pointer is over a card in play, that
## card's instance off the wire. Nothing here adds anything up -- `instance.effective` arrives
## summed, because that sum is the engine's (hard rule 1). `point_at("")` is the "nothing under the
## pointer" case, and it empties the panel like any other change.
class_name Inspector
extends Control

## How long the pointer has to rest on a card before it is shown.
const DELAY := 0.2

## How tall the panel is, as a fraction of the viewport. Big enough to read a rules paragraph on,
## which is the whole reason it exists.
const HEIGHT_FRACTION := 0.46

const MARGIN := 24.0
const LIVE_FONT_SIZE := 20
const LIVE_GAP := 8.0

## The live line's ink, matching the badges on the board so the two read as one statement.
const BELOW := CardBadges.BELOW
const ABOVE := CardBadges.ABOVE

var _card: TextureRect
var _live: Label
var _timer: Timer
var _wanted: String = ""
## The instance under the pointer, when it is a card in play. Empty for a card in hand, in a pile
## or in the market: those are printed matter and have nothing live to say.
var _wanted_instance: Dictionary = {}
## A sentence about why this card is not a legal target right now, or "". Handed in rather than
## worked out: `blocked.gd` builds it from what the engine sent.
var _wanted_note: String = ""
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

	# Under the card, and outlined for the same reason the phase bar is: this panel sits over a
	# bright sky at the top of the frame and over the dark table lower down.
	_live = Label.new()
	_live.add_theme_font_size_override("font_size", LIVE_FONT_SIZE)
	_live.add_theme_color_override("font_outline_color", Color(0.02, 0.04, 0.07, 0.9))
	_live.add_theme_constant_override("outline_size", 6)
	_live.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_live.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_live.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_live)

	_timer = Timer.new()
	_timer.one_shot = true
	_timer.wait_time = DELAY
	_timer.timeout.connect(_on_settled)
	add_child(_timer)
	_resize()
	get_viewport().size_changed.connect(_resize)


## Point at a card. An empty id means the pointer is over nothing, and it empties the panel on the
## same delay -- see the note above about why that delay is on both directions.
func point_at(card_id: String, instance: Dictionary = {}, note: String = "") -> void:
	if _frozen or (card_id == _wanted and note == _wanted_note):
		return
	# The note is part of the comparison, not just the card: pointing at the same card can mean
	# something different once it has become a target a rule is withholding, and an early return on
	# the id alone would leave the old line standing.
	var only_the_note_changed := card_id == _wanted and note != _wanted_note
	_wanted = card_id
	_wanted_instance = instance
	_wanted_note = note
	if only_the_note_changed:
		_timer.start()
		return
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
	_live.text = "" if _showing == "" else _live_text(_wanted_instance)
	if _wanted_note != "":
		# **The note wins the line.** A player pointing at a card they have just been refused wants
		# to know why before they want its remaining HP, and the two share one row.
		_live.text = _wanted_note if _live.text == "" else "%s · %s" % [_live.text, _wanted_note]
		_live.add_theme_color_override("font_color", CardPiece.WITHHELD_COLOUR)
	if _showing == "":
		_card.texture = null
		return
	_fill(_showing)


## What this copy of the card is at, in words: how much HP is left of how much, and any stat that
## is not what the card prints.
##
## The board shows the same thing in numbers and has no room to say more than one of them at a
## time; here there is room for `Attack 2 (prints 0)`, which is what answers "why did that hit for
## five". Read straight off `instance.effective` and the card's printed stats -- the comparison is
## not arithmetic anybody could get wrong, and the sum that could be is already done.
func _live_text(instance: Dictionary) -> String:
	var live: Dictionary = instance.get("effective", {})
	if live.is_empty():
		return ""
	var printed: Variant = Cards.card(_showing).get("stats")
	if not (printed is Dictionary):
		return ""

	var parts: PackedStringArray = [tr("ui.live.hp").format({
		"remaining": int(live["remaining_hp"]), "max": int(live["max_hp"])})]
	for stat in [["attack", "ui.frame.attack"], ["movement", "ui.frame.movement"]]:
		var value := int(live[stat[0]])
		if value != int(printed[stat[0]]):
			parts.append(tr("ui.live.changed").format({
				"name": tr(stat[1]), "value": value, "printed": int(printed[stat[0]])}))
	if bool(instance.get("exhausted", false)):
		parts.append(tr("ui.label.exhausted"))

	# The whole line takes the colour of the HP it starts with, because that is the number a player
	# is looking for. The board's badges carry the per-stat detail.
	_live.add_theme_color_override("font_color", _ink(
		int(live["remaining_hp"]), int(printed["hp"])))
	return " · ".join(parts)


static func _ink(value: int, printed: int) -> Color:
	if value < printed:
		return BELOW
	return ABOVE if value > printed else Color(0.86, 0.92, 1.0)


## The face, from the same renderer the board and the hand use (Q54: one implementation). Baking
## is asynchronous, so the id is re-checked afterwards -- the pointer may have moved on to another
## card while this one was rendering, and the last request is the one that should win.
##
## **At the larger bake, because this is the one place a card is read rather than glanced at.** The
## panel is ~1000 physical pixels tall on a 4K display and the board's 512 px face was being
## upscaled to fill it. Same renderer, more pixels -- see `CardLayout.DETAIL_TEXTURE_HEIGHT` for why
## the board is left alone.
func _fill(card_id: String) -> void:
	var texture: Texture2D = await CardTextures.face(card_id, {},
		CardLayout.DETAIL_TEXTURE_HEIGHT)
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
	if _live != null:
		_live.position = Vector2(0.0, box.y + LIVE_GAP)
		_live.size = Vector2(box.x, float(LIVE_FONT_SIZE) * 3.0)
