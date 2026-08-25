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


## The name bar and the text box, as GLAZES over the full-bleed art rather than panels that cover
## it. That is what the printed frame does: Adamant Pear's bar is beige because there is a pond
## behind it, and Nobb's is green because there is a forest behind his.
##
## Drawn even with the chrome off, because without them the text has nothing to sit on -- the
## toggle takes the faction tint out of the bar, not the bar itself.
func _draw_ground(box: Rect2, faction: Color) -> void:
	var inset := box.size.x * CardLayout.BORDER
	var top := box.size.y * CardLayout.ART_BOTTOM
	var inner := Rect2(inset, inset, box.size.x - inset * 2.0, box.size.y - inset * 2.0)

	# Everything below the art is dimmed first, so the two glazes sit on a consistent ground
	# whether the art behind them is a bright sky or a dark forest floor.
	draw_rect(Rect2(inner.position.x, top, inner.size.x, inner.end.y - top),
		CardLayout.ART_DIM, true)

	# Lifted toward white before it is glazed on. The name printed on it is DARK -- the same grey
	# as the border -- so the bar has to stay light whatever the art behind it is doing.
	var bar := faction.lerp(Color.WHITE, CardLayout.NAME_BAR_LIFT) if _chrome 		else Color(0.78, 0.78, 0.80)
	bar.a = CardLayout.NAME_BAR_ALPHA
	draw_rect(Rect2(inner.position.x, top, inner.size.x,
		box.size.y * (CardLayout.NAME_BAR_BOTTOM - CardLayout.ART_BOTTOM)), bar, true)

	var rows_top := box.size.y * CardLayout.NAME_BAR_BOTTOM
	draw_rect(Rect2(inner.position.x, rows_top, inner.size.x, inner.end.y - rows_top),
		CardLayout.PANEL, true)


## The card's two frames: the dark outer edge, notched at eight fixed positions, and a lighter
## inner band around the art. The notches are part of the FRAME and are always cut, whether the
## card reaches that way or not; `_draw_patterns` only colours them in.
##
## That is the whole reason the border is readable across a table: a player checks whether the
## top-left notch is filled, not whether some mark happens to be somewhere near the top-left.
func _draw_border(box: Rect2) -> void:
	var edge := box.size.x * CardLayout.BORDER
	draw_rect(Rect2(0.0, 0.0, box.size.x, edge), CardLayout.FRAME, true)
	draw_rect(Rect2(0.0, box.size.y - edge, box.size.x, edge), CardLayout.FRAME, true)
	draw_rect(Rect2(0.0, 0.0, edge, box.size.y), CardLayout.FRAME, true)
	draw_rect(Rect2(box.size.x - edge, 0.0, edge, box.size.y), CardLayout.FRAME, true)

	# An empty direction gets its notch here. A direction the card DOES reach gets one notch per
	# arrow instead, cut where that arrow sits -- otherwise a reach of 2 leaves an unfilled notch
	# stranded between its own two arrows.
	for direction in CardLayout.DIRECTIONS:
		if _run(direction).is_empty():
			draw_colored_polygon(_notch(box, direction, 1.0, 0.0), CardLayout.FRAME)

	# The inner band, drawn AFTER the notches so an arrow appears to meet it rather than cross it.
	# It encloses the ART and the name bar, and stops where the text box begins -- the rows have
	# their own edges, and running it round them too would put three frames on one card.
	var inner := box.size.x * CardLayout.INNER_BORDER
	draw_rect(Rect2(edge, edge, box.size.x - edge * 2.0,
		box.size.y * CardLayout.NAME_BAR_BOTTOM - edge), CardLayout.INNER, false, inner)


## One notch, as a polygon. `scale_by` shrinks it toward its own base so a coloured arrow sits
## inside the dark notch rather than covering it; `slide` moves it ALONG the edge, which is how a
## reach of 2 draws its second arrow beside the first rather than behind it.
##
## A corner notch is a CHAMFER -- the triangle that takes the corner off. An edge notch is a tooth
## with its base on the edge and its tip pointing inward. Two shapes, because a corner and a
## straight run are not the same cut, which is what the printed frame does.
func _notch(box: Rect2, direction: String, scale_by: float, slide: float) -> PackedVector2Array:
	var anchor: Vector2 = CardLayout.DIRECTION_ANCHOR[direction]
	var at := Vector2(anchor.x * box.size.x, anchor.y * box.size.y)
	var inward: Vector2 = CardLayout.inward(direction)
	var along := Vector2(-inward.y, inward.x)

	if CardLayout.is_corner(direction):
		var reach := box.size.x * CardLayout.CORNER
		var along_x := Vector2(reach * signf(inward.x), 0.0)
		var along_y := Vector2(0.0, reach * signf(inward.y))
		var origin := at + along * slide
		var tip := origin + (along_x + along_y) * (1.0 - scale_by) * 0.5
		return PackedVector2Array([tip, tip + along_x * scale_by, tip + along_y * scale_by])

	var half := box.size.x * CardLayout.TOOTH * 0.5 * scale_by
	var tooth := box.size.x * CardLayout.TOOTH_DEPTH * scale_by
	var base := at + along * slide
	return PackedVector2Array([
		base - along * half, base + along * half, base + inward * tooth,
	])


## Colour the notches this card reaches through.
##
## **Reach is drawn side by side, not nested.** `E=2` is two arrows next to each other along the
## right edge, which is how the printed Coral Koi-Dragon says it. Reach is always contiguous --
## `2` means distance 1 AND 2 -- so a run of `n` arrows can only mean "out to n". There is no way
## to draw a gap, which is exactly why a range gap is a keyword (Blind Spot) and never a pattern.
##
## Attack and summon share one run when a card reaches both ways in one direction, which only
## Marco does. Building the run as a list first is what keeps that case from needing its own rule.
func _draw_patterns(box: Rect2) -> void:
	var pitch := box.size.x * CardLayout.TOOTH * CardLayout.TOOTH_PITCH

	for direction in CardLayout.DIRECTIONS:
		var run := _run(direction)
		# Centred on the notch, so one arrow sits where the notch is and two straddle it evenly.
		for index in run.size():
			var slide := (float(index) - float(run.size() - 1) * 0.5) * pitch
			_arrow(box, direction, slide, run[index])


## The arrows one direction carries, in the order they are drawn outward: attack first, then
## summon. A list rather than two numbers, so the one card that reaches BOTH ways in a single
## direction -- Marco -- needs no rule of its own.
func _run(direction: String) -> Array[Color]:
	var run: Array[Color] = []
	for pattern_and_colour in [[_card.get("attack_pattern"), CardLayout.ATTACK],
			[_card.get("summon_pattern"), CardLayout.SUMMON]]:
		var pattern: Variant = pattern_and_colour[0]
		# `null` means the card has no such pattern at all, which is not the same as one that
		# reaches nowhere: normal Nobb HAS a summon step and it reaches nothing. Both colour no
		# notches -- the distinction lives in the rules, not in the art.
		if typeof(pattern) != TYPE_DICTIONARY:
			continue
		for _step in range(int((pattern as Dictionary).get(direction, 0))):
			run.append(pattern_and_colour[1])
	return run


## An arrow, outlined. The outline is a slightly larger polygon in grey behind the fill -- it is
## what stops a salmon arrow disappearing into a salmon sunset behind it.
func _arrow(box: Rect2, direction: String, slide: float, colour: Color) -> void:
	# Its own notch cut in the frame, then the arrow inside it. The fill is most of the notch and
	# the outline only its edge -- the other way round reads as a grey arrow with a coloured
	# centre, which is what a thick rim looks like at board size.
	draw_colored_polygon(_notch(box, direction, 1.0, slide), CardLayout.FRAME)
	draw_colored_polygon(_notch(box, direction, 0.88, slide), CardLayout.OUTLINE)
	draw_colored_polygon(_notch(box, direction, 0.76, slide), colour)
