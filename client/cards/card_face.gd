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
## `instance.effective` off the wire, or empty for the card as printed. Passed to the badges and
## read nowhere else: what a card is AT is one line of the face, and everything else on it is
## printed matter.
var _live: Dictionary = {}
var _card: Dictionary = {}

var _frame: CardFrame
var _ground: ColorRect
var _art: ArtPanel
var _cost: CardCost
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

	_art = ArtPanel.new()
	_art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_art.clip_contents = true
	add_child(_art)

	# **The buy cost goes UNDER the frame**, so the NE arrow passes over its plate rather than
	# disappearing behind it -- which is what the printed card does. Everything else on the card is
	# inside the border and so has nothing to argue with.
	_cost = CardCost.new()
	_cost.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_cost)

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
func show_card(card_id: String, live: Dictionary = {}) -> void:
	_card_id = card_id
	_live = live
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


## How far in the printed border reaches, on this card. **Different on the two axes**, because the
## border is a fixed number of pixels wide in the frame artwork and the card is not square -- see
## `CardLayout.DESIGN`. Using the width's fraction for both is what used to leave the art's top edge
## sitting under the border and its side edges short of it.
func _inset() -> Vector2:
	return CardLayout.at(Vector2(CardLayout.WINDOW, CardLayout.WINDOW), size)


func _place_art() -> void:
	var inset := _inset()
	# FULL BLEED: the art runs the whole height of the card, and the name bar and the text box are
	# translucent glazes over its lower two thirds. Sizing it to end at the name bar was what made
	# the drawn card read as a picture in a box; the printed one is a picture with writing on it.
	_art.position = inset
	_art.size = size - inset * 2.0
	_ground.position = _art.position
	_ground.size = _art.size

	# `assets/art/placeholder/` is empty until step 8, and art is synced into the project by
	# `engine/tools/sync_assets.py`, so a missing file is the normal case rather than an error.
	# Same graceful degrade as the arena backdrop.
	var path := "res://assets/art/%s" % str(_card.get("art", ""))
	_art.show_texture(load(path) if ResourceLoader.exists(path) else null)
	_art.visible = _art.texture != null
	# No art yet: the frame's own dark ground shows instead. Drawn here rather than in the frame
	# so the art, when it arrives, is what covers it.
	_ground.visible = not _art.visible


func _place_name_bar() -> void:
	var inset := _inset().x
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

	# A name with no epithet gets BOTH lines of the bar -- `Timid` over `Megalodon`, as the printed
	# card sets it. A name with one shares the bar and stays on a single line, shrinking to fit.
	#
	# **The break is placed here rather than by `autowrap_mode`.** A Label's minimum size with
	# autowrap on is circular -- it needs a width to know its height, and its height is what the
	# layout uses to give it a width -- and it latches whatever it computed while the width was
	# still zero. That is a 1000px-tall label centring its text somewhere down in the text box.
	if not has_subtitle:
		_name.text = _broken(_name.text, int(size.y * CardLayout.NAME_SIZE), text_width)
	_name.clip_text = has_subtitle
	# Width first, then height: a broken name has to answer to the bar's height as well, or the
	# second line prints under the bar and off the bottom of it -- which is what `Thunderstorm
	# Behemoth` did. The bar is the same height on every card, so the font is what gives.
	var name_size := _fitted_size(_name, text_width)
	if _name.text.contains("
"):
		var stacked := _name.get_theme_font("font").get_height(name_size) * 2.0
		if stacked > height * 0.94:
			name_size = maxi(6, int(name_size * height * 0.94 / stacked))
	_name.add_theme_font_size_override("font_size", name_size)

	_subtitle.add_theme_font_size_override("font_size", _fitted_size(_subtitle, text_width))
	# Clipping is the backstop, not the plan: a subtitle that has shrunk as far as it may and is
	# still too wide loses its tail rather than printing over the HP badge.
	_subtitle.clip_text = true

	# Two lines when there is an epithet, one centred line when there is not. The bar is the same
	# height either way, because a row of cards with bars at two different heights reads as a
	# mistake even when every individual card is fine.
	if has_subtitle:
		_name.position = Vector2(inset + margin, top + height * 0.02)
		_name.size = Vector2(text_width, height * 0.54)
		_subtitle.position = Vector2(inset + margin, top + height * 0.56)
		_subtitle.size = Vector2(text_width, height * 0.42)
	else:
		# The whole bar, so two wrapped lines have somewhere to go and one line still centres.
		_name.position = Vector2(inset + margin, top)
		_name.size = Vector2(text_width, height)

	# Both span the whole card, not just the bar: the stats sit on the name bar and the buy cost
	# sits in the top-right corner, and each finds its own place inside the card's rect.
	_stats.position = Vector2.ZERO
	_stats.size = size
	_stats.show_card(_card, _live)

	_cost.position = Vector2.ZERO
	_cost.size = size
	_cost.show_card(_card)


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
	var wanted := 0.0
	for line in label.text.split("
"):
		wanted = maxf(wanted, font.get_string_size(line, HORIZONTAL_ALIGNMENT_LEFT, -1.0, base).x)
	if wanted <= available:
		return base
	var scale := maxf(CardLayout.NAME_SIZE_FLOOR, available / wanted)
	return maxi(6, int(base * scale))


## Break a name across two lines if it will not fit on one, at the space that balances them best.
##
## Two lines and no more: the bar is sized for two, and a name that needs three is one that wants
## a smaller font, which `_fitted_size` then supplies. A name with no space in it comes back
## unbroken and takes the same route.
func _broken(text: String, font_size: int, available: float) -> String:
	var font := _name.get_theme_font("font")
	if font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size).x <= available:
		return text

	var best := ""
	var best_width := INF
	var words := text.split(" ")
	for split in range(1, words.size()):
		var head := " ".join(words.slice(0, split))
		var tail := " ".join(words.slice(split))
		# The widest of the two lines is what has to fit, so that is what is minimised.
		var width := maxf(
			font.get_string_size(head, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size).x,
			font.get_string_size(tail, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size).x)
		if width < best_width:
			best_width = width
			best = "%s
%s" % [head, tail]
	return best if best != "" else text


func _place_rows() -> void:
	var inset := _inset()
	var margin := size.x * CardLayout.MARGIN * 0.5
	_rows.position = Vector2(inset.x, size.y * CardLayout.NAME_BAR_BOTTOM + margin)
	_rows.size = Vector2(size.x - inset.x * 2.0,
		size.y * (1.0 - CardLayout.NAME_BAR_BOTTOM) - inset.y - margin * 2.0)
	_rows.show_card(_card, Cards, size.y)


## The illustration, cover-cropped and anchored to the TOP.
##
## A `TextureRect` set to cover crops from the CENTRE, which eats the sky and the ground in equal
## measure and zooms in for nothing. These are creature portraits: the subject is in the upper
## half, and the printed card shows the sky above it. So the overflow all comes off the bottom,
## where the name bar and the text box are covering the artwork anyway.
class ArtPanel extends Control:
	var texture: Texture2D = null

	func show_texture(art: Texture2D) -> void:
		texture = art
		queue_redraw()

	func _draw() -> void:
		if texture == null:
			return
		var source := Vector2(texture.get_size())
		if source.x <= 0.0 or source.y <= 0.0:
			return
		var scale := maxf(size.x / source.x, size.y / source.y)
		var drawn := source * scale
		# Centred across, flush with the top.
		draw_texture_rect(texture, Rect2(Vector2((size.x - drawn.x) * 0.5, 0.0), drawn), false)
