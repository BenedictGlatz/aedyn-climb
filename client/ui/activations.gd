## The effects a selected card can be activated for, as chips above it.
##
## The last action type with nowhere to be clicked. Every other action names a place -- a MOVE its
## path, a STRIKE its target's square, a BUY its market slot -- so `targets.gd` could light a tile
## and a release on it could send. **An ACTIVATE names no square at all**: it is a card spending
## itself, and the whole economy runs on it. Exhausting a starter creature for 2 Root is how a
## Root-hungry turn is paid for (`CLAUDE.md`, the variance model), and until this file existed a
## player could not do it at all.
##
## So the chips ARE the place. One per `ACTIVATE` the engine offered for the selected card, drawn
## over the board through `Board.project` at the tile the card is standing on -- near the card, for
## the same reason a strike target is lit on the card rather than on the square beneath it.
##
## **What a chip SAYS is `offered_effects.gd`**, which knows nothing about nodes; this file is
## where a chip goes and what happens when it is pressed. The same split as `steps.gd` beside
## `steps_bar.gd`, and here it is load-bearing: a script that names the `Cards` autoload cannot be
## loaded by a headless `--script` run at all, so the half worth checking had to be the half with
## no autoload in it.
##
## No rule here: a chip exists because the engine put an ACTIVATE in `legal`, and pressing it sends
## that entry back unaltered. A card with an effect it may not use right now -- exhausted, already
## used this turn, no legal target -- simply has no chip, and that is the engine's answer rather
## than this file's.
class_name Activations
extends Control

## A chip was pressed. The payload is the engine's own `legal` entry, unaltered.
signal action_chosen(entry: Dictionary)

const FONT_SIZE := 16
const CHIP_HEIGHT := 30.0
const GAP := 6.0
## How far above the card's own square the lowest chip sits, so a chip never covers the card it
## belongs to -- the player is usually looking at both.
const LIFT := 56.0
const MAX_WIDTH := 300.0

## Amber, the same ink the phase bar's open Step wears: this is a thing you may do now.
const FILL := Color(1.0, 0.78, 0.25, 0.94)
const INK := Color(0.10, 0.08, 0.04)

## A chip to press as soon as one arrives, from `--activate=0`. The same dev handle as `--press`
## and `--answer`, and needed for the same reason: pressing is the half of this that no screenshot
## can reach. Fires once and clears itself, since activating produces a new state.
var press_on_arrival: String = ""

var _board: Board


func _init(board: Board) -> void:
	name = "Activations"
	_board = board
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# Only the chips take a click; the space between them belongs to the board behind.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## Rebuild the chips for one selected instance. An empty `iid` clears them, which is what an empty
## selection and a seat that may not act both come to.
func show_for(iid: String, legal: Array, state: Dictionary) -> void:
	clear()
	if iid == "":
		return
	var tile: Variant = Targets.tile_of_instance(state, iid)
	if tile == null:
		return  # not on the field: nothing to hang a chip over

	var offered := OfferedEffects.for_card(iid, legal)
	for index in offered.size():
		var entry: Dictionary = offered[index]
		# The card's printed rows, looked up once: `label` takes them rather than reaching for the
		# `Cards` autoload, which is what lets a headless check call it with no project loaded.
		var card_id := str(state.get("instances", {}).get(iid, {}).get("card_id", ""))
		var rows: Array = Cards.card(card_id).get("rows", [])
		var chip := _chip(OfferedEffects.label(rows, int(entry["action"]["effect_index"])))
		add_child(chip)
		chip.pressed.connect(_on_chip.bind(entry))
		# Stacked upwards from the card, newest-looking one nearest it. `size` is only settled once
		# the Button is in the tree and has measured its own text, hence the order here.
		var at := _board.project(tile)
		chip.position = Vector2(at.x - chip.size.x * 0.5,
			at.y - LIFT - float(offered.size() - index) * (CHIP_HEIGHT + GAP))

	if press_on_arrival != "" and not offered.is_empty():
		var wanted := press_on_arrival
		press_on_arrival = ""
		press(int(wanted))


## Press the n-th chip. Returns whether anything was sent, which is false exactly when the engine
## offered this card no such activation.
func press(index: int) -> bool:
	if index < 0 or index >= get_child_count():
		return false
	(get_child(index) as Button).pressed.emit()
	return true


func clear() -> void:
	for child in get_children():
		child.queue_free()


func _chip(label: String) -> Button:
	var chip := Button.new()
	chip.text = label
	chip.clip_text = true
	chip.add_theme_color_override("font_color", INK)
	chip.add_theme_color_override("font_hover_color", INK)
	chip.add_theme_color_override("font_pressed_color", INK)
	chip.add_theme_font_size_override("font_size", FONT_SIZE)
	chip.add_theme_stylebox_override("normal", _style(FILL))
	chip.add_theme_stylebox_override("hover", _style(FILL.lightened(0.25)))
	chip.add_theme_stylebox_override("pressed", _style(FILL.darkened(0.2)))
	chip.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	var wanted := chip.get_theme_default_font().get_string_size(
		label, HORIZONTAL_ALIGNMENT_LEFT, -1.0, FONT_SIZE).x + 28.0
	chip.size = Vector2(minf(wanted, MAX_WIDTH), CHIP_HEIGHT)
	return chip


func _style(colour: Color) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = colour
	box.set_corner_radius_all(6)
	box.set_border_width_all(2)
	box.border_color = Color(0.06, 0.08, 0.10, 0.85)
	box.content_margin_left = 10.0
	box.content_margin_right = 10.0
	return box


func _on_chip(entry: Dictionary) -> void:
	action_chosen.emit(entry)
