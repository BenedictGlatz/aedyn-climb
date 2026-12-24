## The card's chrome: the printed border, the faction-tinted name bar, the panel behind the printed
## rows, and the arrows that say where the card reaches.
##
## **The border is the owner's artwork, pasted -- not drawn.** `assets/art/frame/frame.png` is the
## frame itself, and it is composited over the art at whatever size the card is being rendered at.
## An earlier version re-implemented it in `draw_rect` and `draw_colored_polygon` calls and spent
## twenty passes not converging on it, which is what you would expect from re-deriving hand-made
## artwork from a screenshot of itself.
##
## What IS still drawn is the coloured arrow, because that is the part that changes per card. The
## frame reserves three slots on each edge and one chamfer at each corner; this fills the ones the
## card reaches through, a little smaller than the slot so the frame's own dark grey shows around the
## colour as an outline. The geometry of those slots was measured off the PNG and lives in
## `CardLayout`'s design space -- nothing here invents a position.
##
## **The border arrows are the frame-legibility principle in practice.** A slot encodes a direction
## and a reach, and reach is always contiguous -- `N=2` means the card hits at distance 1 AND 2 -- so
## a run of lit slots can only mean "out to n". There is no way to draw a gap, which is exactly why a
## range gap is a keyword (Blind Spot) and never a pattern.
##
## Warm arrows are the attack pattern, cool ones the summon pattern. Colour rather than position
## because a card on the board is small and seen at an angle, where "which edge was that on" is a
## question and "which colour was that" is not.
class_name CardFrame
extends Control

## How much of a slot's WIDTH the coloured arrow fills. Under 1 so the frame's dark grey stays
## visible between one arrow and the next -- that grey IS the arrow's outline, which is why none is
## drawn here. The depth is not scaled at all: `SLOT_APEX` and `SLOT_BASE` are the printed tooth
## measured off the frame artwork, and the arrow's whole job is to be that shape in colour.
const ARROW_WIDTH := 1.2

## The corner chamfer has no neighbour to leave room for, so it keeps the single even margin.
const CHAMFER_FILL := 0.85

## Where a corner chamfer is cut in two when it has to carry both an attack and a summon. `1/sqrt(2)`
## rather than a half, because that is what splits a right-isoceles triangle into equal AREAS -- at
## a half the outer piece is a quarter of the shape and reads as a mistake.
const CHAMFER_SPLIT := 0.7071

## Which of an edge's three slots light up, by how many arrows the direction carries. A single arrow
## takes the middle slot and a pair takes the outer two, so reach 1 sits under the card's own centre
## line and reach 2 straddles it -- symmetric either way, which is what stops a one-arrow edge
## looking like it is pointing off to the side.
const RUN_SLOTS := {1: [1], 2: [0, 2], 3: [0, 1, 2]}

var _card: Dictionary = {}

## The dev toggle (`--plain-cards`, or F2 at runtime). With the chrome off the face keeps its
## layout and loses its decoration -- no border, no arrows, no faction tint -- which is what you
## want when you are reading stats off twenty cards in a row rather than looking at a card.
var _chrome := true


func show_card(card: Dictionary, chrome: bool) -> void:
	_card = card
	_chrome = chrome
	queue_redraw()


func _draw() -> void:
	if _card.is_empty():
		return

	var box := Rect2(Vector2.ZERO, size)
	var faction: Color = CardLayout.faction_colour(str(_card.get("faction", "")))

	_draw_ground(box, faction)
	if _chrome:
		_draw_border(box)
		_draw_patterns(box)


## The name bar and the text box, as GLAZES over the full-bleed art rather than panels that cover
## it. That is what the printed frame does: Adamant Pear's bar is beige because there is a pond
## behind it, and Nobb's is green because there is a forest behind his.
##
## Drawn even with the chrome off, because without them the text has nothing to sit on -- the
## toggle takes the faction tint out of the bar, not the bar itself.
func _draw_ground(box: Rect2, faction: Color) -> void:
	var inset := CardLayout.at(Vector2(CardLayout.WINDOW, CardLayout.WINDOW), box.size)
	var top := box.size.y * CardLayout.ART_BOTTOM
	var inner := Rect2(inset, box.size - inset * 2.0)
	var line := CardLayout.at(Vector2(CardLayout.HAIRLINE, 0.0), box.size).x

	# **No light line round the picture.** The drawn frame had one, because it needed a second edge
	# to make its border read as two frames rather than one flat band. The printed frame does not --
	# the artwork runs straight up to the dark border -- so drawing one put a grey rule inside the
	# owner's own border and made it look twice as thick as it is.

	# Everything below the art is dimmed, so the glazes sit on a consistent ground whether the art
	# behind them is a bright sky or a dark forest floor. The rows draw their own light bands on
	# top of this; what shows between them is the artwork, held back.
	draw_rect(Rect2(inner.position.x, top, inner.size.x, inner.end.y - top),
		CardLayout.ART_DIM, true)

	# Lifted toward white before it is glazed on. The name printed on it is DARK -- the same grey
	# as the border -- so the bar has to stay light whatever the art behind it is doing.
	var bar := faction.lerp(Color.WHITE, CardLayout.NAME_BAR_LIFT) if _chrome \
		else Color(0.78, 0.78, 0.80)
	bar.a = CardLayout.NAME_BAR_ALPHA
	var bar_box := Rect2(inner.position.x, top, inner.size.x,
		box.size.y * (CardLayout.NAME_BAR_BOTTOM - CardLayout.ART_BOTTOM))
	draw_rect(bar_box, bar, true)
	# ...and its own dark edge, the same grey as the border.
	draw_rect(bar_box, CardLayout.FRAME, false, line)

	# The rows region goes darker still. The bands are drawn on top of this, so what it governs is
	# the GAP between two of them -- which was showing whatever the illustration was doing there.
	var rows_top := box.size.y * CardLayout.NAME_BAR_BOTTOM
	draw_rect(Rect2(inner.position.x, rows_top, inner.size.x, inner.end.y - rows_top),
		CardLayout.ROWS_DIM, true)


## The printed border, scaled onto this card. One texture, one call.
##
## A missing file draws no border rather than crashing -- the same graceful degrade `_place_art` and
## `arena.gd` use, and it is what lets a fresh clone render before anyone has run the asset sync.
func _draw_border(box: Rect2) -> void:
	var frame := CardSymbols.texture("frame")
	if frame == null:
		return
	draw_texture_rect(frame, box, false)


## Colour the slots this card reaches through.
##
## **Reach is drawn side by side, not nested.** `E=2` lights the two outer slots on the right edge,
## which is how the printed Coral Koi-Dragon says it. Reach is always contiguous -- `2` means
## distance 1 AND 2 -- so a run of lit slots can only mean "out to n".
func _draw_patterns(box: Rect2) -> void:
	for key in CardLayout.EDGE_OUT:
		var direction := str(key)
		var run := _run(direction)
		if run.is_empty():
			continue
		# More arrows than the frame has slots is a data problem, not a reason to draw off the edge
		# of the card: the extra ones are dropped and the direction still reads as "reaches far".
		var slots: Array = RUN_SLOTS.get(run.size(), RUN_SLOTS[3])
		for index in mini(run.size(), slots.size()):
			draw_colored_polygon(_tooth(box, direction, int(slots[index])), run[index])

	for key in CardLayout.CORNER_AT:
		var direction := str(key)
		var run := _run(direction)
		if run.is_empty():
			continue
		_draw_chamfer(box, direction, run)


## The three arrows one direction carries, in the order they are drawn outward: attack first, then
## summon. A list rather than two numbers, so the one card that reaches BOTH ways in a single
## direction -- Marco -- needs no rule of its own.
func _run(direction: String) -> Array[Color]:
	var run: Array[Color] = []
	for pattern_and_colour in [[_card.get("attack_pattern"), CardLayout.ATTACK],
			[_card.get("summon_pattern"), CardLayout.SUMMON]]:
		var pattern: Variant = pattern_and_colour[0]
		# `null` means the card has no such pattern at all, which is not the same as one that
		# reaches nowhere: normal Nobb HAS a summon step and it reaches nothing. Both colour no
		# slots -- the distinction lives in the rules, not in the art.
		if typeof(pattern) != TYPE_DICTIONARY:
			continue
		for _step in range(int((pattern as Dictionary).get(direction, 0))):
			run.append(pattern_and_colour[1])
	return run


## One of an edge's three arrow slots, as a polygon on this card.
##
## Built in a local (along the edge, in from the edge) frame and then mapped, which is what lets ONE
## definition serve all four edges: the frame's slot pitch is the same number of pixels on the short
## edge and the long one, and a fraction of the card's width would not be.
func _tooth(box: Rect2, direction: String, slot: int) -> PackedVector2Array:
	var outward: Vector2 = CardLayout.EDGE_OUT[direction]
	var inward := -outward
	var along := Vector2(-inward.y, inward.x)
	# The middle of this edge, in the frame artwork's own pixel space.
	var midpoint := CardLayout.DESIGN * 0.5 + outward * CardLayout.DESIGN * 0.5
	var offset := (float(slot) - 1.0) * CardLayout.SLOT_PITCH

	# **The printed tooth, in colour** -- apex just short of the card's edge, base where the frame's
	# own teeth meet each other. That base is at `SLOT_BASE` and NOT at the border's inner edge:
	# reaching all the way in made a triangle twice as deep as the one the frame draws, and a
	# triangle of the same width reads as a spike once it is that deep. See `CardLayout.SLOT_BASE`
	# for the measurement.
	#
	# Narrowed here in the local frame rather than by `_shrunk` afterwards, because only width is
	# given away and "along the edge" is only separable from "in from the edge" while the shape is
	# still local. Shrinking both axes about the centroid is what used to make these spikes.
	var half := CardLayout.SLOT_HALF * ARROW_WIDTH
	var local := [
		Vector2(0.0, CardLayout.SLOT_APEX),
		Vector2(half, CardLayout.SLOT_BASE),
		Vector2(-half, CardLayout.SLOT_BASE),
	]
	var design: Array[Vector2] = []
	for point in local:
		design.append(midpoint + along * (offset + point.x) + inward * point.y)
	return _placed(design, box)


## The corner chamfer, filled -- or split in two when a corner carries an attack AND a summon.
##
## Only Marco does that (NE), and Marco Root-Induced (NE and NW). Every other corner in the set
## carries at most one arrow, so the split is the exception and the whole triangle is the rule.
## Attack takes the outer half, nearer the card's corner; summon takes the inner half.
func _draw_chamfer(box: Rect2, direction: String, run: Array[Color]) -> void:
	var corner := _chamfer(direction)
	if run.size() == 1:
		draw_colored_polygon(_placed(_shrunk(corner, CHAMFER_FILL), box), run[0])
		return

	var right := corner[0]
	var cut_a := right.lerp(corner[1], CHAMFER_SPLIT)
	var cut_b := right.lerp(corner[2], CHAMFER_SPLIT)
	var outer: Array[Vector2] = [right, cut_a, cut_b]
	var inner: Array[Vector2] = [cut_a, corner[1], corner[2], cut_b]
	draw_colored_polygon(_placed(_shrunk(outer, CHAMFER_FILL), box), run[0])
	draw_colored_polygon(_placed(_shrunk(inner, CHAMFER_FILL), box), run[1])


## A corner's chamfer in design space: the right angle first, then the two leg ends. The right angle
## sits in from the card's corner on both axes and the hypotenuse faces the artwork.
func _chamfer(direction: String) -> Array[Vector2]:
	var corner: Vector2 = CardLayout.CORNER_AT[direction]
	# Which way "into the card" is from this corner, per axis.
	var step := Vector2(1.0 if corner.x == 0.0 else -1.0, 1.0 if corner.y == 0.0 else -1.0)
	var right := corner * CardLayout.DESIGN + step * CardLayout.CHAMFER_INSET
	return [
		right,
		right + Vector2(step.x * CardLayout.CHAMFER_LEG, 0.0),
		right + Vector2(0.0, step.y * CardLayout.CHAMFER_LEG),
	]


## Shrink a shape toward its own centre, so the frame's grey shows all the way round the colour.
func _shrunk(design: Array[Vector2], factor: float) -> Array[Vector2]:
	var centre := Vector2.ZERO
	for point in design:
		centre += point
	centre /= float(design.size())

	var out: Array[Vector2] = []
	for point in design:
		out.append(centre + (point - centre) * factor)
	return out


## Design-space points onto the card being drawn.
func _placed(design: Array[Vector2], box: Rect2) -> PackedVector2Array:
	var out := PackedVector2Array()
	for point in design:
		out.append(CardLayout.at(point, box.size))
	return out
