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
## What a chip LOOKS like is `chip.gd`, shared with the refresh valve -- the amber says "you may do
## this now", and it only keeps saying it while everything wearing it agrees.
##
## No rule here: a chip exists because the engine put an ACTIVATE in `legal`, and pressing it sends
## that entry back unaltered. A card with an effect it may not use right now -- exhausted, already
## used this turn, no legal target -- simply has no chip, and that is the engine's answer rather
## than this file's.
class_name Activations
extends Control

## A chip was pressed. The payload is the engine's own `legal` entry, unaltered.
signal action_chosen(entry: Dictionary)

## How far above the card's own square the lowest chip sits, so a chip never covers the card it
## belongs to -- the player is usually looking at both.
const LIFT := 56.0
const MAX_WIDTH := 300.0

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
		var chip := Chip.button(OfferedEffects.label(rows, int(entry["action"]["effect_index"])),
			MAX_WIDTH)
		add_child(chip)
		chip.pressed.connect(_on_chip.bind(entry))
		# Stacked upwards from the card, newest-looking one nearest it. `size` is only settled once
		# the Button is in the tree and has measured its own text, hence the order here.
		var at := _board.project(tile)
		chip.position = Vector2(at.x - chip.size.x * 0.5,
			at.y - LIFT - float(offered.size() - index) * (Chip.HEIGHT + Chip.GAP))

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


func _on_chip(entry: Dictionary) -> void:
	action_chosen.emit(entry)
