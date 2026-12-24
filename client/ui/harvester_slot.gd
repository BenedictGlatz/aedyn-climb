## The one card at the top of the bag: who you are starting as. Drop a Harvester on it.
##
## **The Harvester is a card, so it is chosen the way a card is chosen** -- dragged out of the shelf
## and onto its own place, not picked from a row of twelve name chips. Twelve chips was a list of
## words for twelve pieces of art, and it put the most consequential pre-game choice on the screen
## in the form least like the rest of it.
##
## **It is also what colours the screen.** A Harvester's landscape decides which starter cards the
## bag may hold (the biome rule), so it decides what the whole screen is about -- and the slot
## reports the landscape rather than deciding anything with it. `BagBuilder` takes the answer to
## `BagDocument`, which asks the ENGINE.
##
## Empty is a real state, and it is what a game that has not been dealt starts in. The slot draws
## its own dashed outline and says what goes there, because "nothing yet" and "something broken"
## must not look the same.
class_name HarvesterSlot
extends Control

## A Harvester was dropped here.
signal chosen(card_id: String)

## Or clicked, which is only ever "show me this card".
signal pointed(card_id: String)

const HEIGHT := 168.0
const RIM := 2
const RIM_WANTED := 3
const HINT_SIZE := 15
const DASH := 7.0

## Whether a Harvester may be put here at all. False inside a game: the Harvester is what the engine
## dealt, and a slot that accepted a drop there would be offering to change something a SET_BAG
## cannot carry.
var live: bool = true

## The landscape's colour, so the slot itself wears the biome it decides.
var accent: Color = Palette.ACCENT

var _card_id: String = ""
var _face: TextureRect
var _wanted: bool = false


func _init(tile_height: float = HEIGHT) -> void:
	name = "HarvesterSlot"
	custom_minimum_size = Vector2(tile_height * CardLayout.ASPECT, tile_height)
	size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	mouse_filter = Control.MOUSE_FILTER_STOP

	_face = TextureRect.new()
	_face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_face.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_face.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_face)


## Show this Harvester. Emits nothing -- setting a control is not a player choosing.
func show_harvester(card_id: String, colour: Color) -> void:
	accent = colour
	if card_id == _card_id:
		queue_redraw()
		return
	_card_id = card_id
	_face.texture = null
	if card_id != "":
		_fill_face(card_id)
	queue_redraw()


## Only a Harvester, and only when this screen is allowed to change one. A starter card dropped here
## is refused rather than silently added to the bag: the two drop targets mean two different things
## and a drag that lands in the wrong one should do nothing.
func _can_drop_data(_at: Vector2, data: Variant) -> bool:
	if not live or not (data is Dictionary):
		return false
	var card_id := str((data as Dictionary).get(CardTile.CARD, ""))
	var accepts := str(Cards.card(card_id).get("type", "")) == "harvester"
	# Lit while a droppable card is over it. Godot asks this on every frame of the drag, which is
	# exactly the signal a target needs to show itself.
	if accepts != _wanted:
		_wanted = accepts
		queue_redraw()
	return accepts


func _drop_data(_at: Vector2, data: Variant) -> void:
	_wanted = false
	chosen.emit(str((data as Dictionary).get(CardTile.CARD, "")))


func _notification(what: int) -> void:
	if what == NOTIFICATION_DRAG_END and _wanted:
		_wanted = false
		queue_redraw()


func _gui_input(event: InputEvent) -> void:
	if (event is InputEventMouseButton and event.pressed
			and event.button_index == MOUSE_BUTTON_LEFT and _card_id != ""):
		accept_event()
		pointed.emit(_card_id)


func _draw() -> void:
	var rim := accent if _card_id != "" else Palette.LINE
	var width := RIM
	if _wanted:
		rim = accent
		width = RIM_WANTED
	draw_style_box(Palette.box(Palette.PANEL, rim, width, 5), Rect2(Vector2.ZERO, size))
	if _card_id != "":
		return

	# Empty. A dashed edge and a word, so the slot reads as somewhere to put something rather than
	# as a card that failed to load.
	_draw_dashes()
	var font := get_theme_default_font()
	var hint := tr("ui.bag.drop_harvester")
	var wide := font.get_string_size(hint, HORIZONTAL_ALIGNMENT_LEFT, -1, HINT_SIZE).x
	draw_string(font, Vector2((size.x - wide) * 0.5, size.y * 0.5), hint,
		HORIZONTAL_ALIGNMENT_LEFT, -1, HINT_SIZE, Palette.INK_FAINT)


## A dashed rectangle just inside the rim. Drawn by hand because a StyleBoxFlat has no dashes and a
## texture for four dotted lines is a texture to keep in step with the palette.
func _draw_dashes() -> void:
	var inset := 7.0
	var box := Rect2(Vector2(inset, inset), size - Vector2(inset, inset) * 2.0)
	for along in [true, false]:
		var span: float = box.size.x if along else box.size.y
		var at := 0.0
		while at < span:
			var to: float = minf(at + DASH, span)
			if along:
				draw_line(Vector2(box.position.x + at, box.position.y),
					Vector2(box.position.x + to, box.position.y), Palette.LINE, 1.5)
				draw_line(Vector2(box.position.x + at, box.end.y),
					Vector2(box.position.x + to, box.end.y), Palette.LINE, 1.5)
			else:
				draw_line(Vector2(box.position.x, box.position.y + at),
					Vector2(box.position.x, box.position.y + to), Palette.LINE, 1.5)
				draw_line(Vector2(box.end.x, box.position.y + at),
					Vector2(box.end.x, box.position.y + to), Palette.LINE, 1.5)
			at += DASH * 2.0


func _fill_face(card_id: String) -> void:
	var texture: Texture2D = await CardTextures.face(card_id, {}, CardLayout.TEXTURE_HEIGHT)
	# Checked after the await: another Harvester may have been dropped while this baked, and the
	# last one dropped is the one that should be on screen.
	if is_instance_valid(_face) and texture != null and card_id == _card_id:
		_face.texture = texture
