## The card's text box: one printed row per effect, plus a Harvester's DNA row under them.
##
## A row is a glyph and a sentence. **The glyph column is structured data** (Q30): the symbol says
## when the effect happens, so a player reads the trigger off the frame instead of inferring it
## from which column the text sat in. Which row an effect prints in is NOT decided here -- it is
## derived once, in Python, and arrives in `card_data.json` (Q54). This lays it out.
##
## The rows are drawn in the order the card lists its effects, which is the order the printed card
## reads in. That is not the same as sorting by row: Coralwhipper carries a Strike, an activated
## effect and an exhaust effect, and its frame shows exactly three rows in that order.
class_name CardRows
extends VBoxContainer

var _glyph_size := 24.0
var _base_font_size := 12


## Rebuild the whole box for one card. Cheap enough to do outright -- a card has at most four rows
## -- and rebuilding avoids the class of bug where a stale row survives a card change.
func show_card(card: Dictionary, db: CardDatabase, height: float) -> void:
	for child in get_children():
		child.queue_free()

	_glyph_size = height * 0.055
	add_theme_constant_override("separation", int(height * CardLayout.ROW_GAP))

	var keywords: PackedStringArray = PackedStringArray(card.get("keywords", []))
	var names := _keyword_display_names(db)

	# Sorted into the frame's row order, not left in the card's effect order. Nobb lists only his
	# activated Teleport, and his Jump prints ABOVE it under the infinity glyph -- so a card whose
	# effects happen to be listed in frame order (Coralwhipper) and one whose are not come out the
	# same way. Stable, so two effects sharing a row keep the order the card lists them in.
	var printed: Array = []
	for row in card.get("rows", []):
		printed.append({"rank": db.row_rank(str(row.get("row", ""))), "row": row})
	printed.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["rank"] < b["rank"])

	var permanent_seen := false
	for entry in printed:
		var row: Dictionary = entry["row"]
		var is_first_permanent := str(row.get("row", "")) == "permanent" and not permanent_seen
		permanent_seen = permanent_seen or is_first_permanent
		var text := CardText.row_text(row, keywords, is_first_permanent, db)
		_add_row(str(row.get("glyph", "")), text, names, height)

	# A card with keywords but no permanent effect -- Chomper is Conqueror and Taunt with only an
	# exhaust row -- still has to print them, so they get a row of their own under the infinity
	# glyph. It goes FIRST, because that is where the infinity row is on the frame.
	if not permanent_seen and not keywords.is_empty():
		_add_row("permanent", CardText.row_text({}, keywords, true, db), names, height)
		move_child(get_child(get_child_count() - 1), 0)

	# The DNA row is last: it is not an effect, and on the printed card it sits under the three.
	if card.has("transformation_row"):
		var dna: Dictionary = card["transformation_row"]
		_add_row(str(dna.get("glyph", "transformation")),
			CardText.transformation_text(dna), names, height)

	_base_font_size = int(height * CardLayout.ROW_TEXT_SIZE)
	# Deferred, because a RichTextLabel only knows how tall it wants to be once the container has
	# given it a width, and that happens on the next layout pass rather than on `add_child`.
	_fit.call_deferred()


## Shrink the row text until the box holds it.
##
## The alternative -- letting a long card overrun -- puts text under the card's own bottom edge,
## and the cards that do it are the interesting ones: three rows plus a DNA row is a Harvester,
## and a Harvester is the card a player reads most carefully. Capped at ROW_TEXT_FLOOR, because
## past that the fix is worse than the overrun and the card wants shorter text instead.
func _fit() -> void:
	if not is_inside_tree() or get_child_count() == 0:
		return
	var needed := get_combined_minimum_size().y
	if needed <= size.y or needed <= 0.0:
		return

	var scale := maxf(CardLayout.ROW_TEXT_FLOOR, size.y / needed)
	var scaled := maxi(6, int(_base_font_size * scale))
	for row in get_children():
		for child in row.get_children():
			if child is RichTextLabel:
				child.add_theme_font_size_override("normal_font_size", scaled)
				child.add_theme_font_size_override("bold_font_size", scaled)


func _add_row(glyph: String, text: String, names: PackedStringArray, height: float) -> void:
	var row := RowBand.new()
	# Rows take the height their own text needs and no more, so a one-line card leaves the bottom
	# of the box empty instead of spreading three lines of air between two clauses.
	row.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	row.add_theme_constant_override("separation", 0)
	row.alignment = BoxContainer.ALIGNMENT_BEGIN

	var column := size.x * CardLayout.GLYPH_COLUMN
	row.wedge_width = column
	var box := GlyphBox.new()
	box.setup(glyph, _glyph_size)
	# Square, at the top of the row: the glyph belongs beside the FIRST line of its clause, not
	# floating in the middle of a paragraph.
	# Just taller than the glyph. Any more and a one-line row gets a band twice the height of
	# its own sentence, which is what makes the text look stranded at the top of it.
	box.custom_minimum_size = Vector2(column, _glyph_size * 1.12)
	box.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	row.add_child(box)

	var label := RichTextLabel.new()
	label.bbcode_enabled = true
	# fit_content plus a shrink-to-fit row is what makes a row as tall as its own paragraph.
	label.fit_content = true
	label.scroll_active = false
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	label.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	label.add_theme_font_size_override("normal_font_size", int(height * CardLayout.ROW_TEXT_SIZE))
	label.add_theme_font_size_override("bold_font_size", int(height * CardLayout.ROW_TEXT_SIZE))
	label.add_theme_color_override("default_color", CardLayout.ROW_INK)
	label.text = CardText.emphasise(text, names)
	row.add_child(label)

	add_child(row)


## Every keyword name the locale knows, longest first. Longest first matters: `Move Diagonally`
## has to be matched before `Move`, or the shorter name eats the front of the longer one.
func _keyword_display_names(db: CardDatabase) -> PackedStringArray:
	var names: Array[String] = []
	for keyword in db.keyword_ids():
		var display := db.keyword_name(keyword)
		if display != "":
			names.append(display)
	names.sort_custom(func(a: String, b: String) -> bool: return a.length() > b.length())
	return PackedStringArray(names)


## One printed row: a light band with dark text, and a dark wedge on its left holding the glyph.
##
## A container draws before its children, so the band and the wedge land underneath the glyph and
## the label without any z-ordering to arrange. The wedge is a trapezoid rather than a rectangle
## because that is what the printed frame cuts -- its foot slants back toward the card's edge.
class RowBand extends HBoxContainer:
	var wedge_width := 0.0

	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), CardLayout.ROW_BAND, true)
		if wedge_width <= 0.0:
			return
		draw_colored_polygon(PackedVector2Array([
			Vector2(0.0, 0.0),
			Vector2(wedge_width, 0.0),
			Vector2(wedge_width * CardLayout.GLYPH_WEDGE, size.y),
			Vector2(0.0, size.y),
		]), CardLayout.FRAME)


## The left-hand column of one row. Its own Control because the glyph is drawn, not typed --
## Godot's default font has nothing dependable for the turn arrow or the crossed circle and
## nothing at all for a DNA helix. The glyph is LIGHT: it sits on the dark wedge.
class GlyphBox extends Control:
	var _glyph := ""
	var _size := 24.0

	func setup(glyph: String, glyph_size: float) -> void:
		_glyph = glyph
		_size = glyph_size
		queue_redraw()

	func _draw() -> void:
		if _glyph == "":
			return
		var font := ThemeDB.fallback_font
		CardGlyphs.draw_glyph(self, _glyph, Vector2(size.x * 0.46, _size * 0.8), _size,
			CardLayout.INK, font)
