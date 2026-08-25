## One card, drawn whole: art, name bar, stats, cost, and one row per printed effect.
##
## Q54: the card renderer is a Godot scene built from the card JSON, because the client has to draw
## a card anyway and the real choice was one implementation or two. **This looks like a violation
## of hard rule 1 and is not** -- laying out a card record is presentation. The scene reads a card
## and decides nothing: which row an effect prints in was derived in Python and arrives in the
## bundle, and the stats printed here are the card's PRINTED stats, not its effective ones.
##
## Effective stats are deliberately absent. The state carries `damage` and `modifiers`, and turning
## those into a current attack or a remaining HP is `effective.stats()` in the engine. Summing
## modifiers in GDScript would be rules in the client, and it would be wrong the first time an aura
## changed underneath us -- so the card face shows what is printed on the card and the board piece
## draws live state over the top (see `card_piece.gd`).
##
## Assembly only. The chrome is `card_frame.gd`, the text box is `card_rows.gd`, the glyphs are
## `card_glyphs.gd` and the geometry is `card_layout.gd`.
class_name CardFace
extends Control

## The dev toggle. `--plain-cards` on the command line sets it at startup and F2 flips it at
## runtime; `card_textures.gd` clears its cache when it changes, so every baked face rebuilds.
## Off means no border, no chevrons and no faction tint -- the layout stays put and the decoration
## goes, which is what you want when reading stats off twenty cards in a row.
static var chrome := true

var _card_id := ""
var _card: Dictionary = {}

var _frame: CardFrame
var _ground: ColorRect
var _art: TextureRect
var _name: Label
var _subtitle: Label
var _stats: CardBadges
var _rows: CardRows


func _ready() -> void:
	clip_contents = true
	_build()
	if _card_id != "":
		_apply()


func _build() -> void:
	_frame = CardFrame.new()
	_frame.set_anchors_preset(Control.PRESET_FULL_RECT)
	_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE

	_ground = ColorRect.new()
	_ground.color = Color(0.13, 0.13, 0.15)
	_ground.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_ground)

	_art = TextureRect.new()
	_art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_art.clip_contents = true
	add_child(_art)

	# The frame goes on top of the art: the border and the name bar overlap it, exactly as the
	# printed card does.
	add_child(_frame)

	_name = _make_label(CardLayout.NAME_SIZE, CardLayout.NAME_INK)
	_subtitle = _make_label(CardLayout.SUBTITLE_SIZE, CardLayout.NAME_INK_DIM)
	_stats = CardBadges.new()
	_stats.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_stats)

	_rows = CardRows.new()
	_rows.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_rows)


func _make_label(size_fraction: float, colour: Color) -> Label:
	var label := Label.new()
	label.add_theme_color_override("font_color", colour)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.set_meta("size_fraction", size_fraction)
	add_child(label)
	return label


## Show a card by id. Unknown ids draw nothing rather than crashing a scene: a missing card means a
## stale bundle, which is a data problem to see and not a reason to take the board down.
func show_card(card_id: String) -> void:
	_card_id = card_id
	_card = Cards.card(card_id)
	if is_node_ready():
		_apply()


func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED and is_node_ready() and _card_id != "":
		_apply()


func _apply() -> void:
	if _card.is_empty():
		return

	_frame.show_card(_card, chrome)
	_place_art()
	_place_name_bar()
	_place_rows()


func _place_art() -> void:
	var inset := size.x * CardLayout.BORDER
	# FULL BLEED: the art runs the whole height of the card, and the name bar and the text box are
	# translucent glazes over its lower two thirds. Sizing it to end at the name bar was what made
	# the drawn card read as a picture in a box; the printed one is a picture with writing on it.
	_art.position = Vector2(inset, inset)
	_art.size = Vector2(size.x - inset * 2.0, size.y - inset * 2.0)
	_ground.position = _art.position
	_ground.size = _art.size

	# `assets/art/placeholder/` is empty until step 8, and art is synced into the project by
	# `engine/tools/sync_assets.py`, so a missing file is the normal case rather than an error.
	# Same graceful degrade as the arena backdrop.
	var path := "res://assets/art/%s" % str(_card.get("art", ""))
	_art.texture = load(path) if ResourceLoader.exists(path) else null
	_art.visible = _art.texture != null
	# No art yet: the frame's own dark ground shows instead. Drawn here rather than in the frame
	# so the art, when it arrives, is what covers it.
	_ground.visible = not _art.visible


func _place_name_bar() -> void:
	var inset := size.x * CardLayout.BORDER
	var margin := size.x * CardLayout.MARGIN
	var top := size.y * CardLayout.ART_BOTTOM
	var height := size.y * (CardLayout.NAME_BAR_BOTTOM - CardLayout.ART_BOTTOM)

	var subtitle_key := str(_card.get("subtitle_key", ""))
	var has_subtitle := subtitle_key != ""
	_subtitle.visible = has_subtitle
	_subtitle.text = tr(subtitle_key) if has_subtitle else ""
	_name.text = tr(str(_card.get("name_key", "")))

	# The name gets the left of the bar and the badges get the right. A Fruit has no badges, so its
	# name gets the whole width.
	var stat_width := 0.0
	if typeof(_card.get("stats")) == TYPE_DICTIONARY:
		stat_width = CardLayout.stat_cluster_width(size) + margin
	var text_width := size.x - inset - margin * 2.0 - stat_width

	for label in [_name, _subtitle]:
		label.add_theme_font_size_override("font_size", _fitted_size(label, text_width))
		# Clipping is the backstop, not the plan: a name that has shrunk as far as it may and is
		# still too wide loses its tail rather than printing over the HP badge.
		label.clip_text = true

	# Two lines when there is an epithet, one centred line when there is not. The bar is the same
	# height either way, because a row of cards with bars at two different heights reads as a
	# mistake even when every individual card is fine.
	if has_subtitle:
		_name.position = Vector2(inset + margin, top + height * 0.02)
		_name.size = Vector2(text_width, height * 0.54)
		_subtitle.position = Vector2(inset + margin, top + height * 0.56)
		_subtitle.size = Vector2(text_width, height * 0.42)
	else:
		_name.position = Vector2(inset + margin, top)
		_name.size = Vector2(text_width, height)

	# Spans the whole card, not just the bar: the stats sit on the name bar but the buy cost sits
	# in the top-right corner, and both are the same kind of thing -- a number in a shape.
	_stats.position = Vector2.ZERO
	_stats.size = size
	_stats.show_card(_card)


## The font size a label can use and still fit `available`, down to NAME_SIZE_FLOOR.
##
## `Thunderstorm Behemoth` is two characters longer than the bar holds at the base size. Shrinking
## it is better than clipping it, and better than shrinking every name to the longest one's size --
## a set of cards whose names are all different sizes reads worse than one card whose name is a
## point smaller than its neighbour's.
func _fitted_size(label: Label, available: float) -> int:
	var base := int(size.y * float(label.get_meta("size_fraction")))
	if label.text == "" or available <= 0.0:
		return base
	var font := label.get_theme_font("font")
	var wanted := font.get_string_size(label.text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, base).x
	if wanted <= available:
		return base
	var scale := maxf(CardLayout.NAME_SIZE_FLOOR, available / wanted)
	return maxi(6, int(base * scale))


func _place_rows() -> void:
	var inset := size.x * CardLayout.BORDER
	var margin := size.x * CardLayout.MARGIN * 0.5
	_rows.position = Vector2(inset, size.y * CardLayout.NAME_BAR_BOTTOM + margin)
	_rows.size = Vector2(size.x - inset * 2.0,
		size.y * (1.0 - CardLayout.NAME_BAR_BOTTOM) - inset - margin * 2.0)
	_rows.show_card(_card, Cards, size.y)
