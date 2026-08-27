## The three numbers on the name bar.
##
## Three badges, always in the same order and always the same shapes -- a warm triangle for attack,
## a heart for HP, a yellow chevron for movement -- so the three are told apart by silhouette
## rather than by position. A Fruit has no combat stats at all and prints no badges.
##
## **The numbers are printed unless the caller says otherwise.** A card in hand, in the market or
## in the inspector is the card AS PRINTED, and that is what the whole set is baked as. A card
## standing on the board is handed `live` -- protocol 2.5's `instance.effective`, which is what the
## card is actually at right now. It is never computed here: summing base stats, modifiers and
## auras is the engine's job (hard rule 1), and this scene only chooses which of two numbers the
## engine gave it to print.
##
## A live number that DIFFERS from the printed one is drawn with a ring round its badge as well as
## in a different ink -- red below, green above. Two signals, because this board has twice taught
## that colour alone does not survive the size and the angle a card is read at.
##
## The buy cost is the same kind of thing -- a number in a shape -- but it lives in `card_cost.gd`,
## because it has to be drawn UNDER the frame so the NE arrow passes over it. It calls the two
## statics below rather than carrying its own copy of them.
class_name CardBadges
extends Control

## How heavy the dark outline round a number is, as a fraction of the font size. Deliberately thick:
## a stat badge is a coloured shape and a white digit on yellow has no contrast of its own. At a
## fifth of this it was a hairline that vanished the moment a card was baked down to board size.
const OUTLINE_WEIGHT := 0.33

## Red below what is printed, green above. The ring is the half that survives a bad monitor.
const BELOW := Color(1.0, 0.62, 0.58)
const ABOVE := Color(0.62, 1.0, 0.70)

var _card: Dictionary = {}
var _live: Dictionary = {}


## `live` is `instance.effective` off the wire, or empty for the printed card. Its keys are the
## protocol's -- `attack`, `movement`, `remaining_hp` -- and not this scene's, because renaming
## them on the way in is how the two drift.
func show_card(card: Dictionary, live: Dictionary = {}) -> void:
	_card = card
	_live = live
	queue_redraw()


func _draw() -> void:
	if _card.is_empty():
		return
	# `null` on every Fruit: a Fruit is eaten, never summoned, so it has nothing to fight with.
	if typeof(_card.get("stats")) != TYPE_DICTIONARY:
		return
	var stats: Dictionary = _card["stats"]

	# The badges sit on the name bar, whose top and bottom are the layout's business. This control
	# spans the whole card, so the bar is found rather than given.
	var top := size.y * CardLayout.ART_BOTTOM
	var bar := size.y * (CardLayout.NAME_BAR_BOTTOM - CardLayout.ART_BOTTOM)
	var badge := bar * CardLayout.STAT_BADGE
	var pitch := badge * CardLayout.STAT_PITCH
	var centre := Vector2(size.x - size.x * CardLayout.MARGIN - CardLayout.at(
		Vector2(CardLayout.WINDOW, 0.0), size).x - badge * 0.5, top + bar * 0.5)

	_stat(centre - Vector2(pitch * 2.0, 0.0), badge, CardLayout.ATTACK_STAT,
		int(stats.get("attack", 0)), "attack", "triangle", "attack")
	# Remaining HP, not the current maximum: the number a player wants is how much is left. What
	# the maximum has been moved to is the inspector's business, where there is room to say both.
	_stat(centre - Vector2(pitch, 0.0), badge, CardLayout.HP_STAT,
		int(stats.get("hp", 0)), "remaining_hp", "heart", "hp")
	_stat(centre, badge, CardLayout.MOVE_STAT,
		int(stats.get("movement", 0)), "movement", "triangle", "movement")


## One badge, printing the live value where there is one and the printed value otherwise.
func _stat(centre: Vector2, badge: float, colour: Color, printed: int, live_key: String,
		shape: String, symbol: String) -> void:
	var value := int(_live.get(live_key, printed))
	draw_badge(self, centre, badge, colour, value, shape, symbol, signi(value - printed))


## One badge: the owner's symbol if it exists, a drawn shape if it does not, and the number on top.
##
## `symbol` is the name of the artwork; `shape` is what to draw in its place. The number goes on top
## either way -- values vary per card, so no badge can have one baked in.
##
## Static, and taking its canvas, because the buy cost is the same thing drawn on a different node.
## `changed` is -1, 0 or +1: below what the card prints, exactly it, or above. It is passed in
## rather than worked out, because the buy cost calls this too and a cost is never modified.
static func draw_badge(canvas: CanvasItem, centre: Vector2, badge: float, colour: Color,
		value: int, shape: String, symbol: String, changed: int = 0) -> void:
	# Sized so the number sits inside the symbol's SOLID part.
	if not CardSymbols.draw_symbol(canvas, symbol, centre, badge * 1.05, Color.WHITE,
			CardLayout.OUTLINE):
		# The fallback gets the same dark outline as the artwork, drawn as a larger shape behind,
		# so a card with only some of its symbols does not look like two different frames.
		match shape:
			"triangle":
				_triangle(canvas, centre, badge * 1.16, CardLayout.OUTLINE)
				_triangle(canvas, centre, badge, colour)
			"heart":
				_heart(canvas, centre, badge * 1.16, CardLayout.OUTLINE)
				_heart(canvas, centre, badge, colour)
			_:
				canvas.draw_circle(centre, badge * 0.58, CardLayout.OUTLINE)
				canvas.draw_circle(centre, badge * 0.5, colour)

	# **All three numbers sit at the same height**, on the name bar's centre line. Movement used to
	# be nudged down onto the solid body of its chevron, which did make the digit clearer and made
	# the row of three look broken -- three badges printed at three heights reads as a mistake even
	# when each one on its own is fine. The size and the outline are what carry legibility now.
	if changed != 0:
		# Drawn OUTSIDE the symbol rather than over it: the three badges are told apart by their
		# silhouettes, and a ring that ate the heart would cost more than it says.
		canvas.draw_arc(centre, badge * 0.78, 0.0, TAU, 32,
			BELOW if changed < 0 else ABOVE, badge * 0.09, true)
	draw_number(canvas, centre, badge, str(value),
		OUTLINE_WEIGHT, CardLayout.INK if changed == 0 else (BELOW if changed < 0 else ABOVE))


static func _triangle(canvas: CanvasItem, centre: Vector2, badge: float, colour: Color) -> void:
	var half := badge * 0.56
	canvas.draw_colored_polygon(PackedVector2Array([
		centre + Vector2(0.0, -half),
		centre + Vector2(half, half * 0.75),
		centre + Vector2(-half, half * 0.75),
	]), colour)


## Two lobes and a point. Drawn rather than glyphed for the same reason the row symbols are: a
## font's heart is a different shape on every machine, and this one has to sit beside two
## triangles without looking borrowed.
static func _heart(canvas: CanvasItem, centre: Vector2, badge: float, colour: Color) -> void:
	var radius := badge * 0.26
	var lift := badge * 0.16
	canvas.draw_circle(centre + Vector2(-radius * 0.86, -lift), radius, colour)
	canvas.draw_circle(centre + Vector2(radius * 0.86, -lift), radius, colour)
	canvas.draw_colored_polygon(PackedVector2Array([
		centre + Vector2(-radius * 1.72, -lift),
		centre + Vector2(radius * 1.72, -lift),
		centre + Vector2(0.0, badge * 0.58),
	]), colour)


## White, with the same dark grey outline as everything else on the frame.
##
## **The outline is what makes it readable at all**, and it is deliberately heavy: a stat badge is a
## coloured shape and a white digit on yellow has no contrast of its own. At a fifth of the font
## size it was a hairline that disappeared the moment a card was baked down to board size.
##
## Takes a String rather than an int, because the Root chip prints `X` -- Root Bat's amount is
## whatever the board says it is, and the card explains it in the same sentence.
##
## `outline` is a fraction of the font size, and the Root chip turns it down: a chip is printed at
## about half the size of a badge, and at the badge's weight the outline closes over the digit and
## leaves a dark blob where the amount should be.
static func draw_number(canvas: CanvasItem, centre: Vector2, badge: float, text: String,
		outline := OUTLINE_WEIGHT, ink := CardLayout.INK) -> void:
	var font := ThemeDB.fallback_font
	var font_size := int(maxf(8.0, badge * 0.72))
	var measured := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size)
	var origin := centre + Vector2(-measured.x * 0.5,
		font.get_ascent(font_size) * 0.5 - font.get_descent(font_size) * 0.3)
	canvas.draw_string_outline(font, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size,
		maxi(2, int(font_size * outline)), CardLayout.OUTLINE)
	canvas.draw_string(font, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size, ink)
