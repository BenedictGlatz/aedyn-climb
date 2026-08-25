## The symbols in the frame's left-hand column, drawn rather than typed.
##
## Q30 gives the glyph column its meaning: it is structured data, one symbol per printed row, and
## a player reads the trigger off the symbol instead of inferring it from which column the text
## sits in. Q39 added the second symbol in the third row, and step 7 added the DNA symbol for a
## Harvester's transformation.
##
## | Glyph | Row | What it says |
## |---|---|---|
## | infinity | permanent | nothing to activate |
## | circled 1 | once per turn | you choose to use it, once a turn |
## | turn arrow | spend the card | exhaust it |
## | crossed circle | spend the card | decay it |
## | DNA | transformation | not an effect at all: how this Harvester transforms |
##
## **Drawn, not typed.** Godot's default font has nothing dependable for the turn arrow or the
## crossed circle and nothing at all for a DNA helix, so a Label would print a blank box on some
## machines and a symbol on others. `card_data.json` therefore carries the glyph's NAME and this
## draws it, which also means the symbols scale with the card instead of with a font size.
class_name CardGlyphs
extends RefCounted

## The names the bundle uses. `aedyn_climb.frame.GLYPHS` is where they come from, so a new glyph
## there needs a branch here -- `draw_glyph` falls back to a question mark rather than nothing, so
## that shows up on the card instead of silently drawing empty space.
const NAMES := ["permanent", "once_per_turn", "exhaust", "decay", "transformation"]


## Draw one glyph centred on `centre`, sized to fit a box `size` across.
##
## `canvas` is whatever CanvasItem is mid-`_draw()`; every call here is a `canvas.draw_*`, so this
## class holds no nodes and no state of its own.
static func draw_glyph(canvas: CanvasItem, name: String, centre: Vector2, size: float,
		colour: Color, font: Font) -> void:
	match name:
		"permanent": _infinity(canvas, centre, size, colour)
		"once_per_turn": _circled_one(canvas, centre, size, colour, font)
		"exhaust": _turn_arrow(canvas, centre, size, colour)
		"decay": _crossed_circle(canvas, centre, size, colour)
		"transformation": _helix(canvas, centre, size, colour)
		_: _text(canvas, "?", centre, size, colour, font)


## Two overlapping circles. A lemniscate would be the true shape, but at the size this prints --
## a few dozen pixels -- two rings read as an infinity sign and a thin curve reads as a smudge.
static func _infinity(canvas: CanvasItem, centre: Vector2, size: float, colour: Color) -> void:
	var radius := size * 0.26
	var width := maxf(1.5, size * 0.1)
	for side in [-1.0, 1.0]:
		canvas.draw_arc(centre + Vector2(side * radius * 0.92, 0.0), radius,
			0.0, TAU, 32, colour, width, true)


static func _circled_one(canvas: CanvasItem, centre: Vector2, size: float, colour: Color,
		font: Font) -> void:
	var radius := size * 0.42
	canvas.draw_arc(centre, radius, 0.0, TAU, 40, colour, maxf(1.5, size * 0.09), true)
	# The white (1) is the once-per-turn marker and NOT a price. Reading it as one is what put a
	# phantom Root cost on Nobb's Teleport in Phase 1b (Q5), which is why the Root badge in the
	# corner is a different shape and a different colour from this.
	_text(canvas, "1", centre, size * 0.72, colour, font)


## A circle open at the top right with an arrowhead on the open end: the card turning sideways,
## which is what exhausting it looks like on the table.
static func _turn_arrow(canvas: CanvasItem, centre: Vector2, size: float, colour: Color) -> void:
	var radius := size * 0.38
	var width := maxf(1.5, size * 0.1)
	var start := deg_to_rad(-50.0)
	var end := deg_to_rad(250.0)
	canvas.draw_arc(centre, radius, start, end, 40, colour, width, true)

	var tip := centre + Vector2(cos(start), sin(start)) * radius
	var along := Vector2(-sin(start), cos(start))          # tangent, in the sweep's direction
	var out := Vector2(cos(start), sin(start))             # radially outward
	var head := size * 0.22
	canvas.draw_colored_polygon(PackedVector2Array([
		tip + along * head * 0.5,
		tip - along * head * 0.5 + out * head * 0.55,
		tip - along * head * 0.5 - out * head * 0.55,
	]), colour)


## A circle with a bar through it. Q39 made decaying the alternative to exhausting, so it shares
## the third row with the turn arrow and has to be legible beside it -- a different silhouette,
## not a different weight of the same one.
static func _crossed_circle(canvas: CanvasItem, centre: Vector2, size: float,
		colour: Color) -> void:
	var radius := size * 0.38
	var width := maxf(1.5, size * 0.1)
	canvas.draw_arc(centre, radius, 0.0, TAU, 40, colour, width, true)
	var slash := Vector2(radius, -radius) * 0.78
	canvas.draw_line(centre - slash, centre + slash, colour, width, true)


## Two sine strands with rungs between them. The card frame's own symbol for a Harvester that can
## enter its Root-Induced State; it marks a row that is not an effect, so it deliberately looks
## nothing like the other four.
static func _helix(canvas: CanvasItem, centre: Vector2, size: float, colour: Color) -> void:
	var height := size * 0.9
	var width := size * 0.34
	var line := maxf(1.2, size * 0.075)
	var steps := 14

	var strands: Array[PackedVector2Array] = [PackedVector2Array(), PackedVector2Array()]
	for step in range(steps + 1):
		var t := float(step) / float(steps)
		var y := centre.y - height * 0.5 + height * t
		var phase := t * TAU
		strands[0].append(Vector2(centre.x + sin(phase) * width, y))
		strands[1].append(Vector2(centre.x - sin(phase) * width, y))
	for strand in strands:
		canvas.draw_polyline(strand, colour, line, true)

	# Rungs only where the strands are far enough apart to have room for one; drawn at the
	# crossings they would just thicken the waist into a blob.
	for step in [2, 5, 9, 12]:
		canvas.draw_line(strands[0][step], strands[1][step], colour, line * 0.8, true)


static func _text(canvas: CanvasItem, glyph: String, centre: Vector2, size: float, colour: Color,
		font: Font) -> void:
	var font_size := int(maxf(6.0, size))
	var measured := font.get_string_size(glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size)
	# draw_string takes a BASELINE, not a top-left, so half the ascent is what centres it.
	var origin := centre - Vector2(measured.x * 0.5, -font.get_ascent(font_size) * 0.5
		+ font.get_descent(font_size) * 0.25)
	canvas.draw_string(font, origin, glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size, colour)
