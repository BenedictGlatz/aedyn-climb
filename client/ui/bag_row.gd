## One bag you could start with, on the play screen: its name, what is actually in it, and whether
## it is the one chosen.
##
## **The contents are the point, not the name.** A list of bag names says nothing about the choice
## being made -- 7/3 against 5/5 is most of the space today (Q26) and the names a player gave them
## are their own shorthand, so a row that only printed "Loam Wall" left them guessing at what they
## were about to be dealt. The summary spells it out: `7x Provisions · 3x Chomper`.
##
## **The count is there because a bag can be wrong.** A bag kept before the pool changed may no
## longer hold ten cards, and the engine refuses it at the table; seeing `9/10` on the row beats
## finding out after pressing Deal. It is arithmetic on a stored list, not a rule -- the engine
## still decides, and this only saves a refusal a player can see coming.
class_name BagRow
extends Control

signal picked()

const HEIGHT := 56.0
const PAD := 14.0
const DOT := 9.0
const NAME_SIZE := 19
const NOTE_SIZE := 15

## Whether this is the bag the seat will be dealt. Exactly one row in a column is on.
var on: bool = false:
	set(value):
		on = value
		queue_redraw()
		_dot.queue_redraw()

var _label: String
var _summary: String
var _count: String
var _dot: Control


## `cards` is the bag as a flat list of ids, one per copy -- the shape the wire wants and the shape
## `BagPresets` stores, so nothing has to be unpacked before it gets here.
func _init(label: String, cards: PackedStringArray) -> void:
	name = "BagRow"
	_label = label
	_summary = summarise(cards)
	_count = tr("ui.bag.of_size").format({"packed": cards.size(), "size": Cards.bag_size()})
	custom_minimum_size.y = HEIGHT
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND

	# The dot is its own child so it draws OVER the row's ground -- this node's `_draw` paints
	# behind every child it has, which is the same trap `CardTile` documents.
	_dot = Control.new()
	_dot.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_dot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dot.draw.connect(_draw_marks)
	add_child(_dot)


func _gui_input(event: InputEvent) -> void:
	if (event is InputEventMouseButton and event.pressed
			and event.button_index == MOUSE_BUTTON_LEFT):
		accept_event()
		picked.emit()


func _draw() -> void:
	draw_style_box(Palette.box(Palette.RAISED if on else Palette.PANEL,
		Palette.ACCENT if on else Palette.LINE, 1), Rect2(Vector2.ZERO, size))


func _draw_marks() -> void:
	var font := _dot.get_theme_default_font()
	var middle := size.y * 0.5
	_dot.draw_circle(Vector2(PAD + DOT * 0.5, middle), DOT * 0.5,
		Palette.ACCENT if on else Palette.INK_FAINT)

	var left := PAD * 2.0 + DOT
	var baseline := middle + font.get_ascent(NAME_SIZE) * 0.5 - font.get_descent(NAME_SIZE) * 0.5
	_dot.draw_string(font, Vector2(left, baseline - 8.0), _label, HORIZONTAL_ALIGNMENT_LEFT, -1,
		NAME_SIZE, Palette.INK if on else Palette.INK_DIM)
	_dot.draw_string(font, Vector2(left, baseline + 12.0), _summary, HORIZONTAL_ALIGNMENT_LEFT,
		-1, NOTE_SIZE, Palette.INK_FAINT)

	var wide := font.get_string_size(_count, HORIZONTAL_ALIGNMENT_LEFT, -1, NOTE_SIZE).x
	_dot.draw_string(font, Vector2(size.x - PAD - wide, baseline), _count,
		HORIZONTAL_ALIGNMENT_LEFT, -1, NOTE_SIZE, Palette.ACCENT if on else Palette.INK_FAINT)


## `7x Provisions · 3x Chomper`, counted, in the order the cards first appear -- so two bags of the
## same cards read the same way round. Names come from each card's own `name_key`, never from
## anything written here (the i18n rule). Not static, because `tr` is the Node's.
func summarise(cards: PackedStringArray) -> String:
	var counts := {}
	var order := PackedStringArray()
	for card_id in cards:
		if not counts.has(card_id):
			counts[card_id] = 0
			order.append(card_id)
		counts[card_id] = int(counts[card_id]) + 1
	var parts := PackedStringArray()
	for card_id in order:
		parts.append(tr("ui.play.bag_entry").format({
			"count": int(counts[card_id]),
			"card": tr(str(Cards.card(card_id).get("name_key", card_id))),
		}))
	return " · ".join(parts)
