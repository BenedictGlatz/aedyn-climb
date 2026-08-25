## The numbers on the name bar, and the buy cost in the corner.
##
## Three badges, always in the same order and always the same shapes -- a warm triangle for attack,
## a heart for HP, a yellow triangle for movement -- so the three are told apart by silhouette
## rather than by position. A Fruit has no combat stats at all and prints no badges.
##
## **These are the card's PRINTED stats.** Damage, modifiers and auras never reach this scene; the
## board piece draws live state over the top. Adding them up here would be rules in the client
## (hard rule 1) and would be wrong the moment an aura changed underneath us.
##
## The buy cost is drawn here too, in the top-right corner, because it belongs to the same family:
## a number in a shape. Root is always the green symbol (effect-model.md), and green is used for
## nothing else on the frame -- which is what stops it being confused with the white once-per-turn
## glyph, the mistake that put a phantom Root cost on Nobb's Teleport in Phase 1b (Q5).
class_name CardBadges
extends Control

var _card: Dictionary = {}


func show_card(card: Dictionary) -> void:
	_card = card
	queue_redraw()


func _draw() -> void:
	if _card.is_empty():
		return
	_draw_stats()
	_draw_cost()


func _draw_stats() -> void:
	# `null` on every Fruit: a Fruit is eaten, never summoned, so it has nothing to fight with.
	if typeof(_card.get("stats")) != TYPE_DICTIONARY:
		return
	var stats: Dictionary = _card["stats"]

	# The badges sit on the name bar, whose top and bottom are the layout's business. This control
	# spans the whole card so the cost can reach the corner, so the bar is found rather than given.
	var top := size.y * CardLayout.ART_BOTTOM
	var bar := size.y * (CardLayout.NAME_BAR_BOTTOM - CardLayout.ART_BOTTOM)
	var badge := bar * CardLayout.STAT_BADGE
	var pitch := badge * CardLayout.STAT_PITCH
	var centre := Vector2(size.x - size.x * (CardLayout.BORDER + CardLayout.MARGIN) - badge * 0.5,
		top + bar * 0.5)

	_badge(centre - Vector2(pitch * 2.0, 0.0), badge, CardLayout.ATTACK_STAT,
		int(stats.get("attack", 0)), "triangle", "attack")
	_badge(centre - Vector2(pitch, 0.0), badge, CardLayout.HP_STAT,
		int(stats.get("hp", 0)), "heart", "hp")
	_badge(centre, badge, CardLayout.MOVE_STAT,
		int(stats.get("movement", 0)), "triangle", "movement")


## A Harvester and every starter card cost nothing -- they are chosen before the game or created
## during it, never bought -- so a null cost prints no badge at all rather than a zero.
## The buy cost sits on a dark rounded plate in the corner, the way the printed frame does it --
## which is what makes a green symbol legible over sky, over rock, or over a bright sunset.
func _draw_cost() -> void:
	# `null`, not zero, is what "does not cost anything" looks like. Tested against null rather
	# than against a type: Godot's JSON parser hands every number back as a float, so an integer
	# cost from the bundle is a TYPE_FLOAT here and a type check would hide every price on the set.
	if _card.get("cost") == null:
		return
	var badge := size.y * CardLayout.COST_SIZE
	# Pinned INTO the top-right corner, and drawn after the border, so the NE arrow passes behind
	# it cleanly instead of tangling with the symbol. Overlapping the corner is what the printed
	# frame does; the two sharing the space and neither winning is what it does not.
	var centre := Vector2(size.x - badge * 0.72, badge * 0.72)

	var plate := StyleBoxFlat.new()
	plate.bg_color = CardLayout.FRAME
	var radius := int(badge * 0.42)
	plate.corner_radius_top_left = radius
	plate.corner_radius_top_right = radius
	plate.corner_radius_bottom_left = radius
	plate.corner_radius_bottom_right = radius
	var half := Vector2(badge * 1.05, badge * 1.05)
	plate.draw(get_canvas_item(), Rect2(centre - half, half * 2.0))

	_badge(centre, badge, CardLayout.ROOT, int(_card["cost"]), "circle", "root")


## `symbol` is the name of the owner's artwork; `shape` is what to draw if it is not there yet.
## The number goes on top either way -- values vary per card, so no badge can have one baked in.
func _badge(centre: Vector2, badge: float, colour: Color, value: int, shape: String,
		symbol: String) -> void:
	# Sized so the number sits inside the symbol's SOLID part. Bigger, and the digit lands on the
	# thin end of an arrowhead where no outline saves it -- which is what made movement unreadable.
	if not CardSymbols.draw_symbol(self, symbol, centre, badge * 1.05, Color.WHITE,
			CardLayout.OUTLINE):
		# The fallback gets the same dark outline as the artwork, drawn as a larger shape behind,
		# so a card with only some of its symbols does not look like two different frames.
		match shape:
			"triangle":
				_triangle(centre, badge * 1.16, CardLayout.OUTLINE)
				_triangle(centre, badge, colour)
			"heart":
				_heart(centre, badge * 1.16, CardLayout.OUTLINE)
				_heart(centre, badge, colour)
			_:
				draw_circle(centre, badge * 0.58, CardLayout.OUTLINE)
				draw_circle(centre, badge * 0.5, colour)
	_number(centre, badge, value)


func _triangle(centre: Vector2, badge: float, colour: Color) -> void:
	var half := badge * 0.56
	draw_colored_polygon(PackedVector2Array([
		centre + Vector2(0.0, -half),
		centre + Vector2(half, half * 0.75),
		centre + Vector2(-half, half * 0.75),
	]), colour)


## Two lobes and a point. Drawn rather than glyphed for the same reason the row symbols are: a
## font's heart is a different shape on every machine, and this one has to sit beside two
## triangles without looking borrowed.
func _heart(centre: Vector2, badge: float, colour: Color) -> void:
	var radius := badge * 0.26
	var lift := badge * 0.16
	draw_circle(centre + Vector2(-radius * 0.86, -lift), radius, colour)
	draw_circle(centre + Vector2(radius * 0.86, -lift), radius, colour)
	draw_colored_polygon(PackedVector2Array([
		centre + Vector2(-radius * 1.72, -lift),
		centre + Vector2(radius * 1.72, -lift),
		centre + Vector2(0.0, badge * 0.58),
	]), colour)


## White, with the same dark grey outline as everything else on the frame. The outline is what
## makes it readable at all: a stat badge is a coloured shape and a white digit on yellow has no
## contrast of its own.
func _number(centre: Vector2, badge: float, value: int) -> void:
	var font := ThemeDB.fallback_font
	var font_size := int(maxf(6.0, badge * 0.58))
	var text := str(value)
	var measured := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size)
	var origin := centre + Vector2(-measured.x * 0.5,
		font.get_ascent(font_size) * 0.5 - font.get_descent(font_size) * 0.3)
	# A grey outline, matching the one on the symbol under it. Without it a light number on a
	# light-ish badge is the one place this frame gets hard to read at board size.
	draw_string_outline(font, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size,
		maxi(2, font_size / 5), CardLayout.OUTLINE)
	draw_string(font, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size, CardLayout.INK)
