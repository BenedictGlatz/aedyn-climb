## Looking into a pile beside the board.
##
## The Drained and Decay Zones are **face up at a physical table** (`rules_overview.md`), and both
## players' are. A player counting what is left in their bag, or checking whether the card they
## need is coming back on the next reshuffle, is doing something the rules already allow -- the
## client simply had nowhere to do it, and drew every pile as one face-down card and a number.
##
## **What may be opened is not a list of zone names kept here.** A public pile arrives on the wire
## as a list of instance ids and a hidden one arrives as `{hidden, count}`, so the question is
## whether the engine sent the contents -- `Targets.pile_contents` reads that, and this file shows
## whatever it hands over. A deck order cannot leak through a browser that has nothing to browse.
##
## The panel is centred and stays clear of the inspector on the right, so a card in the pile can
## be pointed at and READ while the pile is open. That is the whole reason the two are separate
## pieces: the grid says what is in there, and the inspector says what one of them does. The
## inspector is drawn ABOVE this panel's backdrop for the same reason -- a card you opened a pile
## in order to read should not be dimmed by the pile.
class_name PileView
extends Control

## How tall a card in the grid is, as a fraction of the viewport. Smaller than a card in hand: a
## Drained Zone late in a game holds a whole bag and then some, and the grid has to fit it.
const CARD_HEIGHT_FRACTION := 0.155

const GAP := 10
const PADDING := 22.0
const TITLE_FONT_SIZE := 22

## How much of the screen the browser may take. The rest is the board, deliberately still visible:
## this is a reference panel, not a screen the game goes behind. It takes only the room its cards
## need, up to these -- a Drained Zone of three drawn in a panel sized for twenty reads as a
## mistake rather than as a short pile.
const MAX_WIDTH_FRACTION := 0.66
const MAX_HEIGHT_FRACTION := 0.72

## The panel's own colours. Given explicitly rather than left to the default theme, which draws a
## pale translucent box that reads as a wash over the board instead of as something on top of it.
const PANEL_FILL := Color(0.05, 0.07, 0.11, 0.96)
const PANEL_EDGE := Color(0.36, 0.58, 0.78, 0.9)
const TITLE_COLOUR := Color(0.86, 0.92, 1.0)

## A card in the pile was pointed at. Wired to the inspector, so reading one is the same gesture
## it is everywhere else.
signal card_hovered(card_id: String)

var _backdrop: ColorRect
var _panel: PanelContainer
var _title: Label
var _grid: GridContainer
var _scroll: ScrollContainer
## How wide the inspector's column is, in pixels. Taken off BOTH sides when deciding how wide the
## panel may be -- the panel is centred, so keeping it clear of a thing on the right means leaving
## the same room on the left. Handed in rather than measured off the other node: this file knows
## it must not cover the card being read, and nothing more about what is doing the reading.
var reserved_right: float = 0.0


func _init() -> void:
	name = "PileView"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# Takes the mouse while it is open, which is what makes a click anywhere outside the panel
	# close it -- and what stops that same click also reaching the board underneath.
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false


func _ready() -> void:
	_backdrop = ColorRect.new()
	_backdrop.color = Color(0.02, 0.04, 0.07, 0.55)
	_backdrop.set_anchors_preset(Control.PRESET_FULL_RECT)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_backdrop)

	_panel = PanelContainer.new()
	_panel.mouse_filter = Control.MOUSE_FILTER_STOP
	_panel.add_theme_stylebox_override("panel", _panel_style())
	add_child(_panel)

	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", GAP)
	_panel.add_child(box)

	_title = Label.new()
	_title.add_theme_font_size_override("font_size", TITLE_FONT_SIZE)
	_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_title.add_theme_color_override("font_color", TITLE_COLOUR)
	box.add_child(_title)

	_scroll = ScrollContainer.new()
	var scroll := _scroll
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	box.add_child(scroll)

	_grid = GridContainer.new()
	_grid.add_theme_constant_override("h_separation", GAP)
	_grid.add_theme_constant_override("v_separation", GAP)
	_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_grid)


## Show one pile. Silently does nothing for a pile the state did not send the contents of, which
## is the deck and the Aedyn -- there is no error to report, because asking is how a caller finds
## out, and the answer *you may not look at this* is a legitimate one.
func open(state: Dictionary, zone: String, seat: int) -> void:
	var contents := Targets.pile_contents(state, zone, seat)
	if contents.is_empty():
		close()
		return
	_title.text = "%s · %d" % [tr("ui.zone." + zone), contents.size()]
	_fill(state, contents)
	visible = true
	_layout()


func close() -> void:
	visible = false


func is_open() -> bool:
	return visible


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		# Anywhere outside the panel closes. Inside it the PanelContainer takes the press first,
		# so a click meant for a card never reaches this.
		close()
		accept_event()


func _unhandled_key_input(event: InputEvent) -> void:
	if visible and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		close()
		get_viewport().set_input_as_handled()


func _fill(state: Dictionary, contents: Array) -> void:
	for child in _grid.get_children():
		child.queue_free()
	var instances: Dictionary = state.get("instances", {})
	for iid in contents:
		var inst: Dictionary = instances.get(iid, {})
		_grid.add_child(_card(str(inst.get("card_id", ""))))


## One card. A TextureRect rather than a button: nothing in a pile can be acted on -- a card in a
## Drained Zone is not playable from there -- so the only thing it answers to is being looked at.
func _card(card_id: String) -> Control:
	var height := get_viewport_rect().size.y * CARD_HEIGHT_FRACTION
	var card := TextureRect.new()
	card.custom_minimum_size = Vector2(height * CardLayout.ASPECT, height)
	card.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	card.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	card.mouse_filter = Control.MOUSE_FILTER_STOP
	card.mouse_entered.connect(card_hovered.emit.bind(card_id))
	_paint(card, card_id)
	return card


## Baking a face is asynchronous and a rebuild frees these nodes, so the node is re-checked after
## the await -- the same care `card_piece.gd` and `hand_bar.gd` take, for the same reason.
func _paint(card: TextureRect, card_id: String) -> void:
	if card_id == "":
		return
	var texture: Texture2D = await CardTextures.face(card_id)
	if is_instance_valid(card) and texture != null:
		card.texture = texture


## Sized and placed after the cards are in, because how many of them there are is what decides
## both how wide the panel wants to be and how tall.
##
## **Centred on the screen, and kept narrow enough to stay centred.** Centring it in the room the
## inspector leaves put it visibly off to one side, which reads as a mistake rather than as a
## panel deferring to something. So the inspector's column is taken off BOTH sides when deciding
## how wide the panel may be, and the panel then sits in the middle -- symmetrical, and still
## never under the card being read.
func _layout() -> void:
	var screen := get_viewport_rect().size
	var card := Vector2(screen.y * CARD_HEIGHT_FRACTION * CardLayout.ASPECT,
		screen.y * CARD_HEIGHT_FRACTION)
	var count := _grid.get_child_count()
	# Both caps bind on the COLUMN COUNT, not on the panel afterwards: a Container is at least as
	# big as its contents demand, so a grid eleven cards wide simply ignores a narrower panel and
	# grows out over the inspector.
	var usable := minf(screen.x * MAX_WIDTH_FRACTION,
		screen.x - reserved_right * 2.0) - PADDING * 2.0
	var widest := maxi(1, int(usable / (card.x + GAP)))
	_grid.columns = mini(maxi(1, count), widest)
	var rows := int(ceil(float(count) / float(_grid.columns)))

	var width := float(_grid.columns) * (card.x + GAP) + PADDING * 2.0
	# Title, then the rows, then the padding either side. Capped, at which point the ScrollContainer
	# takes over and the pile scrolls -- which is the case a late-game Decay Zone actually hits.
	var wanted := (float(TITLE_FONT_SIZE) + GAP + float(rows) * (card.y + GAP) + PADDING * 2.0)
	var height := minf(screen.y * MAX_HEIGHT_FRACTION, wanted)
	_panel.position = Vector2((screen.x - width) * 0.5, (screen.y - height) * 0.5)
	_panel.size = Vector2(width, height)


func _panel_style() -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = PANEL_FILL
	style.border_color = PANEL_EDGE
	style.set_border_width_all(2)
	style.set_corner_radius_all(10)
	style.set_content_margin_all(PADDING)
	return style
