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

## How much of a notch the coloured arrow fills. Under 1 so the dark cut stays visible
## around it, which is what fixes the arrow to the border rather than floating it.
const ARROW := 0.80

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

	# The light frame round the PICTURE, drawn first so everything else covers it. It is the one
	# light-grey line on the card, and it must not appear to cross the name bar.
	var line := box.size.x * CardLayout.INNER_BORDER
	draw_rect(Rect2(inset, inset, inner.size.x, top - inset), CardLayout.INNER, false, line)

	# Everything below the art is dimmed, so the glazes sit on a consistent ground whether the art
	# behind them is a bright sky or a dark forest floor. The rows draw their own light bands on
	# top of this; what shows between them is the artwork, held back.
	draw_rect(Rect2(inner.position.x, top, inner.size.x, inner.end.y - top),
		CardLayout.ART_DIM, true)

	# Lifted toward white before it is glazed on. The name printed on it is DARK -- the same grey
	# as the border -- so the bar has to stay light whatever the art behind it is doing.
	var bar := faction.lerp(Color.WHITE, CardLayout.NAME_BAR_LIFT) if _chrome 		else Color(0.78, 0.78, 0.80)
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
	# Narrower than an arrow. The arrow is wide because it has to be read across a table; the notch
	# only has to say "nothing reaches here", and at full width it competes with the arrows.
	for direction in CardLayout.DIRECTIONS:
		if _run(direction).is_empty():
			draw_colored_polygon(_notch(box, direction, CardLayout.NOTCH, 0.0), CardLayout.FRAME)



## One notch, as a polygon. `scale_by` shrinks it toward its own base so a coloured arrow sits
## inside the dark notch rather than covering it; `slide` moves it ALONG the edge, which is how a
## reach of 2 draws its second arrow beside the first rather than behind it.
##
## A corner notch is a CHAMFER -- the triangle that takes the corner off, and it points outward
## either way. An EDGE notch has two forms: `outward` is the arrow, a wide shallow triangle whose
## tip is on the card's edge; the default is the cut in the border, which juts inward and is drawn
## only where the card reaches nothing.
func _notch(box: Rect2, direction: String, scale_by: float, slide: float,
		outward: bool = false) -> PackedVector2Array:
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

	# **The notch and the arrow point opposite ways, and both are needed.** The notch is a cut in
	# the border and juts INWARD; the arrow says where this card reaches on the BOARD and so points
	# OUTWARD, at the tiles it threatens. Drawing one shape for both is what put a black bar beside
	# every arrow.
	var half := box.size.x * CardLayout.TOOTH * 0.5 * scale_by
	var tooth := box.size.x * CardLayout.TOOTH_DEPTH * scale_by
	var edge := at + along * slide
	if outward:
		var base := edge + inward * tooth
		return PackedVector2Array([base - along * half, base + along * half, edge])
	return PackedVector2Array([edge - along * half, edge + along * half, edge + inward * tooth])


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
	# **The seat points the same way the arrow does.** It used to be the inward notch, which is
	# larger than the arrow sitting on it -- so the pair read as one triangle pointing INTO the
	# artwork, the opposite of what an attack arrow says. The dark shape is now the arrow's own
	# outline, a size up, and the inward notch is left to the directions this card cannot reach.
	draw_colored_polygon(_notch(box, direction, 1.0, slide, true), CardLayout.FRAME)
	draw_colored_polygon(_notch(box, direction, ARROW, slide, true), colour)
