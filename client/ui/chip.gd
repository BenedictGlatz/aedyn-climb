## A chip: one small labelled button, drawn over the board where an action has no square.
##
## Split out when the refresh valve needed the second one. `activations.gd` had grown a `_chip` and
## a `_style` that were about how a chip LOOKS rather than about what it offers, and copying them
## into a second file is how two things that are meant to read as one control drift apart -- the
## amber is a statement ("you may do this now") and it only says it while everything wearing it
## agrees.
##
## Nothing here knows what a chip does. It takes a label and hands back a Button; who connects it
## and where it goes belongs to the file that has a reason for both.
class_name Chip
extends RefCounted

const FONT_SIZE := 16
const HEIGHT := 30.0
const GAP := 6.0

## Amber, the same ink the phase bar's open Step wears: a chip is a thing you may do now.
const FILL := Color(1.0, 0.78, 0.25, 0.94)
const INK := Color(0.10, 0.08, 0.04)

## Room for the label's own outline either side of it.
const PADDING := 28.0


## One chip, sized to its own text and clipped rather than wrapped past `max_width` -- a chip that
## grew to hold a long effect row would cover the card it belongs to.
static func button(label: String, max_width: float = 300.0, fill: Color = FILL) -> Button:
	var chip := Button.new()
	chip.text = label
	chip.clip_text = true
	chip.add_theme_color_override("font_color", INK)
	chip.add_theme_color_override("font_hover_color", INK)
	chip.add_theme_color_override("font_pressed_color", INK)
	chip.add_theme_font_size_override("font_size", FONT_SIZE)
	chip.add_theme_stylebox_override("normal", style(fill))
	chip.add_theme_stylebox_override("hover", style(fill.lightened(0.25)))
	chip.add_theme_stylebox_override("pressed", style(fill.darkened(0.2)))
	chip.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	var wanted := chip.get_theme_default_font().get_string_size(
		label, HORIZONTAL_ALIGNMENT_LEFT, -1.0, FONT_SIZE).x + PADDING
	chip.size = Vector2(minf(wanted, max_width), HEIGHT)
	return chip


static func style(colour: Color) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = colour
	box.set_corner_radius_all(6)
	box.set_border_width_all(2)
	box.border_color = Color(0.06, 0.08, 0.10, 0.85)
	box.content_margin_left = 10.0
	box.content_margin_right = 10.0
	return box
