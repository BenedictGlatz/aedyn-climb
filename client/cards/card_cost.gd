## The buy cost, in the card's top-right corner.
##
## **Drawn UNDER the frame**, which is the whole reason it is its own node rather than a method on
## `card_badges.gd`. The plate overlaps the corner the NE arrow lives in, and the printed card
## resolves that by letting the arrow pass over the plate. Drawn after the frame it did the
## opposite: the plate covered the arrow, and a card that reaches diagonally looked like one that
## does not. `card_face.gd` adds this before `CardFrame` for exactly that reason.
##
## Root is always the green symbol (effect-model.md), and green is used for nothing else on the
## frame -- which is what stops it being confused with the white once-per-turn glyph, the mistake
## that put a phantom Root cost on Nobb's Teleport in Phase 1b (Q5).
class_name CardCost
extends Control

var _card: Dictionary = {}


func show_card(card: Dictionary) -> void:
	_card = card
	queue_redraw()


## A Harvester and every starter card cost nothing -- they are chosen before the game or created
## during it, never bought -- so a null cost prints no badge at all rather than a zero.
func _draw() -> void:
	if _card.is_empty():
		return
	# `null`, not zero, is what "does not cost anything" looks like. Tested against null rather
	# than against a type: Godot's JSON parser hands every number back as a float, so an integer
	# cost from the bundle is a TYPE_FLOAT here and a type check would hide every price on the set.
	if _card.get("cost") == null:
		return

	# Placed in the frame's design pixels, like the border's own features: the corner it tucks into
	# is a fixed distance in from the card's edge, not a fraction of the card's width.
	var centre := CardLayout.at(CardLayout.COST_CENTRE, size)
	var half := CardLayout.at(
		Vector2(CardLayout.COST_PLATE, CardLayout.COST_PLATE), size) * 0.5

	# A dark rounded plate, the way the printed frame does it -- which is what makes a green symbol
	# legible over sky, over rock, or over a bright sunset.
	var plate := StyleBoxFlat.new()
	plate.bg_color = CardLayout.FRAME
	var radius := int(minf(half.x, half.y) * 0.52)
	plate.corner_radius_top_left = radius
	plate.corner_radius_top_right = radius
	plate.corner_radius_bottom_left = radius
	plate.corner_radius_bottom_right = radius
	plate.draw(get_canvas_item(), Rect2(centre - half, half * 2.0))

	CardBadges.draw_badge(self, centre, minf(half.x, half.y) * 2.0 * CardLayout.COST_SYMBOL,
		CardLayout.ROOT, int(_card["cost"]), "circle", "root")
