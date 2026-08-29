## One card, small: on the shelf to be dragged from, or in the bag as one of the copies you packed.
##
## **The tile IS the card.** The mock-ups this screen was built from draw a placeholder rectangle
## and then repeat the name, the cost and the stats underneath it -- which is a second card
## renderer, and Q54 says there is one. So the face is the bake `CardTextures` already produces for
## the board and the inspector, and everything this file adds is a mark laid OVER it.
##
## **Small on purpose.** A tile is for recognising a card and picking it up; the column on the left
## is for reading one. Sizing tiles to be readable made the shelf four cards wide and turned
## "compare what is available" into scrolling.
##
## **Two origins, and a drag means different things from each.** From the SHELF a drag adds a copy
## to the bag; from the BAG it takes that copy out. The tile carries where it came from and reports
## it in the drag payload -- it never acts on either, because what a drag means is the screen's
## business and a tile cannot see the bag.
##
## **Red means not viable for play**, and nothing else on this screen is red. It is drawn in two
## strengths, because a card outside the Harvester's landscape is two different things depending on
## whether any are packed: on the shelf it is *not yours* -- dimmed, thin red rim -- and in the bag
## it is a rule being broken, and wears the full red rim and a corner flag. Whether it is viable is
## `Cards.in_starter_pool`, the ENGINE's pool looked up; this file decides only how a false is drawn.
class_name CardTile
extends Control

## Clicked without being dragged. The screen decides what that means.
signal picked(card_id: String)

## The pointer came to rest on it. The detail column listens; the tile does not know it exists.
signal pointed(card_id: String)

const SHELF := "shelf"
const BAG := "bag"

## The payload keys. Named because three files read this dictionary and a typo in a string literal
## is a drag that silently does nothing.
const CARD := "card_id"
const ORIGIN := "origin"

## Small enough to compare a shelf of them, big enough that the artwork identifies the card.
const HEIGHT := 124.0

const RIM := 2
const RIM_BROKEN := 3
const COUNT_FONT := 15
const FLAG := 14.0
const HOVER_LIFT := 0.08

var origin: String = SHELF
## What "packed" looks like. The bag screen sets this to the Harvester's landscape colour.
var accent: Color = Palette.ACCENT

var _card_id: String
var _count: int = 0
var _viable: bool = true
var _hovered: bool = false
## A left button is down on this tile and has not yet become a drag.
var _pressing: bool = false
var _face: TextureRect
var _marks: Control


func _init(for_card: String, tile_height: float = HEIGHT, from: String = SHELF) -> void:
	name = "CardTile_%s" % for_card
	_card_id = for_card
	origin = from
	custom_minimum_size = Vector2(tile_height * CardLayout.ASPECT, tile_height)
	size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND

	_face = TextureRect.new()
	# `EXPAND_IGNORE_SIZE` or the card is drawn at the TEXTURE's size: a TextureRect takes its
	# minimum size from its texture, and the detail bake is 1024 px tall, which silently overrides
	# `custom_minimum_size` and blows the grid's row height out.
	_face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_face.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_face.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_face)

	# The marks go in their own child rather than in this node's `_draw`, which paints BEHIND every
	# child it has -- a count drawn there would be under the card it counts.
	_marks = Control.new()
	_marks.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_marks.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_marks.draw.connect(_draw_marks)
	add_child(_marks)

	mouse_entered.connect(_on_entered)
	mouse_exited.connect(_on_exited)


func _ready() -> void:
	_fill_face()


func card_id() -> String:
	return _card_id


## How many of this card are packed, for a SHELF tile. Pushed in by the bag rather than counted
## here: the total is what a rule is about and a tile cannot see the total.
func show_count(count: int) -> void:
	if count == _count:
		return
	_count = count
	_redraw()


## Whether a Harvester of the chosen landscape may pack this one.
func show_viable(viable: bool) -> void:
	if viable == _viable:
		return
	_viable = viable
	_redraw()


# --- picking it up --------------------------------------------------------------------------

## Godot asks this when a press turns into a drag. Returning a dictionary starts one; returning
## null leaves the press to `_gui_input`, which is how a plain click still works.
##
## The preview is the card itself at the size it was picked up, half lit -- so what is under the
## pointer during a drag is unmistakably the card that was grabbed rather than a generic marker.
func _get_drag_data(_at: Vector2) -> Variant:
	var preview := TextureRect.new()
	preview.texture = _face.texture
	preview.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	preview.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	preview.size = size
	preview.modulate = Color(1, 1, 1, 0.75)
	# Centred on the pointer rather than hanging below and right of it, which is where Godot puts a
	# preview handed to it bare.
	var holder := Control.new()
	holder.add_child(preview)
	preview.position = -size * 0.5
	set_drag_preview(holder)
	return {CARD: _card_id, ORIGIN: origin}


## **A click is a press that did not become a drag.** Firing on the press instead would make every
## drag also a click -- one card dropped in the bag and a second one added on the way out -- which
## is exactly what happened the first time this was wired up. So the press only arms it, a drag
## starting disarms it (`NOTIFICATION_DRAG_BEGIN`), and the release fires.
func _gui_input(event: InputEvent) -> void:
	if not (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT):
		return
	accept_event()
	if event.pressed:
		_pressing = true
		return
	var clicked := _pressing and _hovered
	_pressing = false
	if clicked:
		picked.emit(_card_id)


func _on_entered() -> void:
	_hovered = true
	pointed.emit(_card_id)
	_redraw()


func _on_exited() -> void:
	_hovered = false
	_redraw()


func _notification(what: int) -> void:
	if what == NOTIFICATION_DRAG_BEGIN:
		# The press became a drag, so it is not a click. See `_gui_input`.
		_pressing = false
	elif what == NOTIFICATION_DRAG_END:
		# A tile the pointer left because a drag started keeps its hover look otherwise, and the
		# shelf ends up with two cards lit at once.
		_hovered = false
		_redraw()


func _redraw() -> void:
	# The face is dimmed rather than tinted red: a red card is a red PICTURE, and the artwork is how
	# a player recognises the card they are being refused.
	_face.modulate = Color(1, 1, 1, 1.0 if _viable else 0.45)
	queue_redraw()
	_marks.queue_redraw()


## The ground and the rim, under the face.
func _draw() -> void:
	var broken := not _viable and origin == BAG
	var rim := Palette.LINE
	var width := RIM
	if not _viable:
		rim = Palette.DANGER
		width = RIM_BROKEN if broken else RIM
	elif _count > 0 or origin == BAG:
		rim = accent
	elif _hovered:
		rim = Palette.INK_FAINT
	var fill := Palette.RAISED if _hovered else Palette.PANEL
	if _hovered:
		fill = fill.lightened(HOVER_LIFT)
		if _viable:
			rim = accent
	draw_style_box(Palette.box(fill, rim, width, 5), Rect2(Vector2.ZERO, size))


## The marks over the face: how many are packed, and the flag on a copy that cannot be dealt.
##
## No words on either. At this size a band of text is a smear -- the count is a numeral and the
## refusal is a corner of solid red, and the sentence that explains it is in the detail column and
## on the count line, where there is room to read it.
func _draw_marks() -> void:
	var font := _marks.get_theme_default_font()
	if not _viable and origin == BAG:
		_marks.draw_colored_polygon(PackedVector2Array([
			Vector2(size.x - FLAG, 0.0), Vector2(size.x, 0.0), Vector2(size.x, FLAG)]),
			Palette.DANGER)
	if _count > 0 and origin == SHELF:
		var text := str(_count)
		var wide := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, COUNT_FONT).x
		var box := Rect2(Vector2(size.x - wide - 14.0, size.y - 22.0), Vector2(wide + 10.0, 18.0))
		_marks.draw_style_box(Palette.box(accent, Color(0, 0, 0, 0), 0, 4), box)
		_marks.draw_string(font, Vector2(box.position.x + 5.0,
			box.position.y + box.size.y * 0.5 + font.get_ascent(COUNT_FONT) * 0.5
			- font.get_descent(COUNT_FONT) * 0.5),
			text, HORIZONTAL_ALIGNMENT_LEFT, -1, COUNT_FONT, Palette.GROUND)


## The renderer the board and the inspector use (Q54: one implementation). At the SMALL bake: a
## tile is recognised, not read, and baking every tile at detail size costs a second of startup for
## pixels nobody looks at.
func _fill_face() -> void:
	var texture: Texture2D = await CardTextures.face(_card_id, {}, CardLayout.TEXTURE_HEIGHT)
	if is_instance_valid(_face) and texture != null:
		_face.texture = texture
