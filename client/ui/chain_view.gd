## The chain, down the left of the frame: what is waiting to resolve, newest first.
##
## Step 10, and the part players will find confusing if it is not drawn. A chain is the one thing
## in this game where several cards are half-done at once, and until now the whole of it lived in
## `pending` with nothing on screen -- a Fruit eaten in response to a Strike simply happened, in an
## order the player had no way to see.
##
## **Newest at the top, because that is the order it resolves in.** Q23 resolves from the back, so
## the link added last is the one that happens first, and a list that put the oldest at the top
## would read as a queue -- exactly the wrong mental model. The stack reads downwards as "this,
## then this".
##
## **The waiting triggers are a separate list, and they are not the chain.** They fired while it
## was resolving and go on together afterwards as a new chain (`chain.py` rule 4). Drawing them in
## the same column would say they are next in the same sequence, which is not what they are.
## Ordering them is a decision, and it is answered HERE rather than in the decision bar because
## the answer is "these, in this order" -- the list IS the question.
##
## Nothing here decides anything: `chain.gd` read it out of `pending`, and the orderings offered
## are the engine's own `legal` entries.
class_name ChainView
extends VBoxContainer

## An ordering was completed. The payload is the engine's own `legal` entry, unaltered.
signal action_chosen(entry: Dictionary)

## Clear of the Root meter above it.
const MARGIN := Vector2(26.0, 96.0)
const WIDTH := 250.0
const GAP := 6
const TITLE_FONT_SIZE := 17
const LABEL_FONT_SIZE := 15
## How tall a link's thumbnail is, as a fraction of the viewport. Small: it is there to say WHICH
## card, and the inspector is where a card is read.
const THUMB_FRACTION := 0.075

## Mine and theirs, on the rim of a link. The same split the tiles make, and for the same reason --
## whose link it is changes what a player does about it.
const MINE := Color(0.33, 0.62, 0.78)
const THEIRS := Color(0.78, 0.36, 0.33)

## What each kind of link prints under the card's name. A MOVE, a SUMMON and a STRIKE are links
## like any other (Q56), so all four are named rather than only the effects.
const KIND_KEYS := {
	"MOVE": "ui.chain.kind_move",
	"SUMMON": "ui.chain.kind_summon",
	"STRIKE": "ui.chain.kind_strike",
}

## Triggers to click as soon as they arrive, from `--order=0,1` -- indices into
## `pending.triggers`, in the order they should go on the chain. The dev handle for the one
## question that is answered by clicking a list, and it fires once for the same reason `--press`
## does: answering produces a new state.
var pick_on_arrival: String = ""

var _title: Label
var _links: VBoxContainer
var _triggers_title: Label
var _triggers: VBoxContainer

var _reading: Dictionary = {}
## Indices into `pending.triggers`, in the order the player clicked them.
var _order: Array = []


func _init() -> void:
	name = "ChainView"
	add_theme_constant_override("separation", GAP)
	set_anchors_preset(Control.PRESET_TOP_LEFT)
	position = MARGIN
	custom_minimum_size = Vector2(WIDTH, 0.0)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _ready() -> void:
	_title = _heading()
	_links = _column()
	_triggers_title = _heading()
	_triggers = _column()


## Redraw from a state. Hidden outright when there is no chain and nothing waiting, which is most
## of the game -- an empty column down the side would be furniture.
func show_chain(state: Dictionary, legal: Array, _blocked: Array) -> void:
	_reading = Chain.read(state, legal)
	_order.clear()
	var links: Array = _reading["links"]
	var triggers: Array = _reading["triggers"]
	visible = not (links.is_empty() and triggers.is_empty())
	if not visible:
		return

	# "resolving" is the engine mid-chain with nobody being asked. Saying so is what keeps a board
	# that is doing something from looking like a board that is stuck.
	_title.text = tr("ui.label.chain") + (" · " + tr("ui.label.resolving")
		if _reading["resolving"] else "")
	_title.visible = not links.is_empty()
	_fill(_links, links, false)

	_triggers_title.text = tr("ui.label.triggers")
	_triggers_title.visible = not triggers.is_empty()
	_fill(_triggers, triggers, true)

	if pick_on_arrival != "" and _picking():
		var wanted := pick_on_arrival
		pick_on_arrival = ""
		for index in wanted.split(","):
			pick_trigger(int(index))


## Put one waiting trigger next in the order, exactly as clicking it does. Sends as soon as what
## has been picked is one of the orderings the engine offered.
func pick_trigger(index: int) -> void:
	if _order.has(index):
		_order.erase(index)
	else:
		_order.append(index)
	for offered in _reading["answers"]["orders"]:
		if offered["order"] == _order:
			_order.clear()
			action_chosen.emit(offered["entry"])
			return
	_fill(_triggers, _reading["triggers"], true)


func _fill(column: VBoxContainer, frames: Array, orderable: bool) -> void:
	for child in column.get_children():
		child.queue_free()
	# Newest first: the last link added is the first to resolve. Triggers keep the engine's own
	# order, since an unordered pool has no newest -- ordering it is the question being asked.
	#
	# Walked by INDEX rather than over the frames themselves, because an ordering answers with
	# indices into `pending.triggers` and two frames of one card's two rows are equal documents.
	# Searching for a frame to recover its index would find the first of them either time.
	for step in frames.size():
		var index: int = (step if orderable else frames.size() - 1 - step)
		column.add_child(_link_row(frames[index], orderable, index))


## One link: a thumbnail, the card's name, and what kind of link it is.
func _link_row(frame: Dictionary, orderable: bool, index: int) -> Control:
	var pickable := orderable and _picking() and bool(frame["mine"])
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _box(bool(frame["mine"])))
	panel.mouse_filter = (Control.MOUSE_FILTER_STOP if pickable
		else Control.MOUSE_FILTER_IGNORE)
	if pickable:
		panel.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		panel.gui_input.connect(_on_trigger_input.bind(index))

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", GAP)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(row)
	row.add_child(_thumbnail(str(frame["card_id"])))

	var text := Label.new()
	text.add_theme_font_size_override("font_size", LABEL_FONT_SIZE)
	text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	text.mouse_filter = Control.MOUSE_FILTER_IGNORE
	text.text = _caption(frame, index)
	row.add_child(text)
	return panel


## The card's name, the kind of link, and -- while an ordering is being picked -- the place this
## trigger has been given so far.
func _caption(frame: Dictionary, index: int) -> String:
	var card_id := str(frame["card_id"])
	var card_name := (tr(str(Cards.card(card_id).get("name_key", "")))
		if Cards.has(card_id) else tr("ui.label.unknown"))
	var kind := str(frame["kind"])
	var what := (tr(KIND_KEYS[kind]) if KIND_KEYS.has(kind)
		else tr("ui.chain.kind_effect").format({"index": int(frame["effect_index"]) + 1}))
	var place := _order.find(index)
	var prefix := "%d. " % (place + 1) if place >= 0 else ""
	return "%s%s\n%s" % [prefix, card_name, what]


func _thumbnail(card_id: String) -> Control:
	var height := get_viewport_rect().size.y * THUMB_FRACTION
	var card := TextureRect.new()
	card.custom_minimum_size = Vector2(height * CardLayout.ASPECT, height)
	card.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	card.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_paint(card, card_id)
	return card


## Baking a face is asynchronous and a redraw frees these nodes, so the node is re-checked after
## the await -- the same care `pile_view.gd` takes, for the same reason.
func _paint(card: TextureRect, card_id: String) -> void:
	if card_id == "":
		return
	var texture: Texture2D = await CardTextures.face(card_id)
	if is_instance_valid(card) and texture != null:
		card.texture = texture


## Whether this seat is being asked to order its triggers right now.
func _picking() -> bool:
	return _reading.get("asked", false) and _reading.get("kind", "") == Chain.ORDER_TRIGGERS


## Clicking a trigger puts it next in the order. When what has been clicked IS one of the
## orderings the engine offered, it is sent -- so a player with two triggers clicks the one they
## want first and the answer completes itself, and a misclick is undone by clicking it again.
func _on_trigger_input(event: InputEvent, index: int) -> void:
	if event is InputEventMouseButton and event.pressed \
			and event.button_index == MOUSE_BUTTON_LEFT:
		pick_trigger(index)


## A link's rim says whose it is; the fill is the same dark panel either way, so the column reads
## as one list rather than as two.
func _box(mine: bool) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = Color(0.05, 0.07, 0.10, 0.86)
	box.border_color = MINE if mine else THEIRS
	box.set_border_width_all(2)
	box.set_corner_radius_all(6)
	box.content_margin_left = 6.0
	box.content_margin_right = 6.0
	box.content_margin_top = 5.0
	box.content_margin_bottom = 5.0
	return box


func _heading() -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", TITLE_FONT_SIZE)
	label.add_theme_color_override("font_color", Color(0.86, 0.92, 1.0))
	label.add_theme_color_override("font_outline_color", Color(0.02, 0.04, 0.07, 0.9))
	label.add_theme_constant_override("outline_size", 5)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)
	return label


func _column() -> VBoxContainer:
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", GAP)
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(column)
	return column
