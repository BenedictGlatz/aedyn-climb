## The card's chrome: the dark border, the faction-tinted name bar, the panel behind the printed
## rows, and the border arrows that say where the card reaches.
##
## Drawn rather than composited, so a balance change lands in the client with no art pass. All of
## it is one `_draw()` over `CardLayout`'s fractions, which is what lets the same face render at
## gallery size and at the small size a board texture is baked at.
##
## **The border arrows are the frame-legibility principle in practice.** A chevron encodes a
## direction and a reach, and reach is always contiguous -- `N=2` means the card hits at distance
## 1 AND 2 -- so `n` nested chevrons on one edge can only mean "out to n". There is no way to draw
## a gap, which is exactly why a range gap is a keyword (Blind Spot) and never a pattern.
##
## Warm chevrons are the attack pattern, cool ones the summon pattern. Colour rather than position
## because a card on the board is small and seen at an angle, where "which edge was that on" is a
## question and "which colour was that" is not.
class_name CardFrame
extends Control

var _card: Dictionary = {}

## The dev toggle (`--plain-cards`, or F2 at runtime). With the chrome off the face keeps its
## layout and loses its decoration -- no border, no chevrons, no faction tint -- which is what you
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


## The panels: a dark ground, the faction-tinted name bar across the middle, and the text box
## under it. Drawn even with the chrome off, because without them the text has nothing to sit on.
func _draw_ground(box: Rect2, faction: Color) -> void:
	draw_rect(box, CardLayout.FRAME, true)

	var name_bar := Rect2(
		Vector2(0.0, box.size.y * CardLayout.ART_BOTTOM),
		Vector2(box.size.x, box.size.y * (CardLayout.NAME_BAR_BOTTOM - CardLayout.ART_BOTTOM)))
	var inset := box.size.x * CardLayout.BORDER
	draw_rect(name_bar.grow_individual(-inset, 0.0, -inset, 0.0),
		faction if _chrome else CardLayout.PANEL, true)

	var rows := Rect2(
		Vector2(inset, box.size.y * CardLayout.NAME_BAR_BOTTOM),
		Vector2(box.size.x - inset * 2.0,
			box.size.y * (1.0 - CardLayout.NAME_BAR_BOTTOM) - inset))
	draw_rect(rows, CardLayout.PANEL, true)


## The dark edge, plus the chevron cuts that take the corners off. Drawn as four bars and four
## triangles rather than as a nine-patch: there is no texture to slice, and at this size the two
## are indistinguishable.
func _draw_border(box: Rect2) -> void:
	var edge := box.size.x * CardLayout.BORDER
	draw_rect(Rect2(0.0, 0.0, box.size.x, edge), CardLayout.FRAME, true)
	draw_rect(Rect2(0.0, box.size.y - edge, box.size.x, edge), CardLayout.FRAME, true)
	draw_rect(Rect2(0.0, 0.0, edge, box.size.y), CardLayout.FRAME, true)
	draw_rect(Rect2(box.size.x - edge, 0.0, edge, box.size.y), CardLayout.FRAME, true)

	var cut := box.size.x * CardLayout.CORNER
	for corner in [Vector2(0, 0), Vector2(1, 0), Vector2(0, 1), Vector2(1, 1)]:
		var origin := Vector2(corner.x * box.size.x, corner.y * box.size.y)
		var toward_x := Vector2(cut * (1.0 if corner.x == 0 else -1.0), 0.0)
		var toward_y := Vector2(0.0, cut * (1.0 if corner.y == 0 else -1.0))
		draw_colored_polygon(
			PackedVector2Array([origin, origin + toward_x, origin + toward_y]),
			CardLayout.FRAME)


## One marker per direction the card reaches, on the edge that direction points at.
func _draw_patterns(box: Rect2) -> void:
	_draw_pattern(box, _card.get("attack_pattern"), CardLayout.ATTACK, 0.0)
	# Nudged inward so a card that attacks and summons the same way -- Root-Induced Nobb reaches
	# N with one and NE/NW with the other -- never stacks two chevrons on one spot.
	_draw_pattern(box, _card.get("summon_pattern"), CardLayout.SUMMON, 1.0)


func _draw_pattern(box: Rect2, pattern: Variant, colour: Color, rank: float) -> void:
	# `null` means the card has no such pattern at all, which is not the same as one that reaches
	# nowhere: normal Nobb HAS a summon step and it reaches nothing. Both draw nothing here, but
	# only because there is no chevron for zero -- the distinction lives in the rules, not the art.
	if typeof(pattern) != TYPE_DICTIONARY:
		return

	var unit := box.size.x * CardLayout.CORNER * 0.48
	for direction in CardLayout.DIRECTIONS:
		var reach := int((pattern as Dictionary).get(direction, 0))
		if reach <= 0:
			continue
		var anchor: Vector2 = CardLayout.DIRECTION_ANCHOR[direction]
		var angle: float = CardLayout.DIRECTION_ANGLE[direction]
		var at := Vector2(anchor.x * box.size.x, anchor.y * box.size.y)
		# Walk in from the edge: the outermost chevron is distance 1, the next is distance 2.
		var inward := Vector2(0.5, 0.5) - anchor
		if inward.length() > 0.0:
			inward = inward.normalized()
		for step in range(reach):
			var offset := unit * (0.9 + float(step) * 1.05 + rank * 0.55)
			_chevron(at + inward * offset, unit, angle, colour)


## An outward-pointing arrowhead. Solid rather than a pair of strokes: on the board a card is a
## couple of centimetres across and seen at an angle, where a thin outline is the first thing to
## disappear. `angle` is measured from "up", and the shape is built pointing up and then rotated,
## so every direction is the same drawing.
func _chevron(centre: Vector2, unit: float, angle: float, colour: Color) -> void:
	var half := unit * 0.62
	var depth := unit * 0.46
	var points := PackedVector2Array([
		Vector2(0.0, -depth),               # the tip, pointing outward
		Vector2(half, depth),
		Vector2(0.0, depth * 0.35),         # the notch that makes it an arrowhead, not a triangle
		Vector2(-half, depth),
	])
	var rotated := PackedVector2Array()
	for point in points:
		rotated.append(centre + point.rotated(angle))
	draw_colored_polygon(rotated, colour)
