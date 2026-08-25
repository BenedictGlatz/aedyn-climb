## Every card in the set, laid out on one screen.
##
## The step-7 done-condition is that every card renders, and a rendering step cannot be checked by
## a test that never draws anything. So this is the check:
##
##     godot --path client -- --gallery --shot=cards.png
##     godot --path client -- --gallery --page=2 --shot=cards2.png
##
## It talks to nothing. No socket, no state, no board -- it reads the card bundle and draws faces,
## which is the whole of what a card face is meant to need.
class_name CardGallery
extends Control

const COLUMNS := 8
const ROWS := 3
const PAD := 10.0


func _ready() -> void:
	# Offsets as well as anchors: a Control parented to a CanvasLayer is not laid out by anyone, so
	# anchors alone leave it at zero size and every card lands in a cell zero pixels wide.
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	# Dark ground: the cards are dark-framed, and a white page would make every edge look wrong.
	var background := ColorRect.new()
	background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	background.color = Color(0.07, 0.07, 0.08)
	add_child(background)


## Draw one page of the set. Pages rather than one enormous screenshot: seventy-three cards on a
## 1080p viewport gives each one about a hundred pixels, which is too small to check text in.
func show_page(page: int) -> void:
	for child in get_children():
		if child is CardFace or child is Label:
			child.queue_free()

	# Said out loud, because a fallback that nobody notices is how a missing symbol ships.
	var absent := CardSymbols.absent()
	if not absent.is_empty():
		print("gallery: no artwork yet for %s (drawing the fallbacks)" % ", ".join(absent))

	var ids := Cards.ids()
	var per_page := COLUMNS * ROWS
	var first := page * per_page
	if first >= ids.size():
		push_warning("gallery: page %d is past the end of the set (%d cards)" % [page, ids.size()])
		return

	var cell := Vector2((size.x - PAD) / float(COLUMNS), (size.y - PAD) / float(ROWS))
	var card := Vector2(cell.y * CardLayout.ASPECT, cell.y) - Vector2(PAD, PAD)
	if card.x > cell.x - PAD:
		card = Vector2(cell.x - PAD, (cell.x - PAD) / CardLayout.ASPECT)

	for index in range(first, mini(first + per_page, ids.size())):
		var slot := index - first
		var face := CardFace.new()
		face.size = card
		face.position = Vector2(
			PAD + (slot % COLUMNS) * cell.x + (cell.x - PAD - card.x) * 0.5,
			PAD + float(slot / COLUMNS) * cell.y)
		add_child(face)
		face.show_card(ids[index])

	var caption := Label.new()
	caption.text = "%d-%d of %d" % [first + 1, mini(first + per_page, ids.size()), ids.size()]
	caption.position = Vector2(PAD, size.y - 24.0)
	caption.add_theme_color_override("font_color", CardLayout.INK_DIM)
	add_child(caption)


## One card, as big as the window allows. This is how a drawn card gets compared against the
## printed one it is meant to match -- a grid of twenty-four is the wrong tool for checking
## whether an arrow meets the inner border.
func show_one(card_id: String) -> void:
	for child in get_children():
		if child is CardFace or child is Label:
			child.queue_free()

	if not Cards.has(card_id):
		push_warning("gallery: no card %s" % card_id)
		return

	var height := size.y - PAD * 2.0
	var face := CardFace.new()
	face.size = Vector2(height * CardLayout.ASPECT, height)
	face.position = Vector2((size.x - face.size.x) * 0.5, PAD)
	add_child(face)
	face.show_card(card_id)


func pages() -> int:
	return int(ceil(float(Cards.ids().size()) / float(COLUMNS * ROWS)))
