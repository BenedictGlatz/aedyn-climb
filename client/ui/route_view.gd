## The route a card is about to take, drawn over the board -- and the chooser for when the engine
## offered more than one way to reach one tile.
##
## Two jobs, one concept, so one file: both are about *which route*, and the chooser is the preview
## drawn several times over with something to press.
##
## **Why a chooser exists at all.** The engine now offers one MOVE per distinguishable move rather
## than one per route (`movement.offered_paths`), so a destination usually carries exactly one
## action and this is pure feedback. What survives that pruning is the case where two routes to a
## tile really do differ: walking there, and *jumping* there off one of your own cards, which is
## Moved by Effect and is what a waiting Lie in Wait is looking for. Six cards print Jump and two
## of them are Harvesters, so it is not exotic.
##
## **The client names neither of them.** It does not say "jump" or "walk" -- that would be a rule
## it worked out. It draws the two routes the engine sent, one hopping over a friendly card and one
## going round, and the player picks the shape they meant. The chip's label is the route's own
## length, which is arithmetic on the action rather than a reading of it.
##
## Drawn in 2D over the 3D board, through `Board.project`, because a line on the HUD cannot be
## hidden by a card standing between the camera and the table.
class_name RouteView
extends Control

## A route was chosen from the chooser. The payload is the engine's own `legal` entry, unaltered.
signal route_chosen(entry: Dictionary)

const LINE_WIDTH := 5.0
const DOT := 7.0
## The ring drawn where a route ends, so a one-tile action that draws no line still shows an aim.
const END_RADIUS := 15.0
const CHIP_GAP := 44.0

## The preview, and the chooser's routes in order. Kept apart from the palette below so a third
## competing route -- which nothing in the set can currently produce -- still draws.
const PREVIEW := Color(1.0, 0.86, 0.42, 0.95)
const CHOICES := [
	Color(0.45, 0.95, 1.0, 0.95),
	Color(1.0, 0.62, 0.95, 0.95),
	Color(0.65, 1.0, 0.55, 0.95),
]

var _board: Board
## `[{entry, tiles: Array[Vector2i], colour: Color}]` -- what is on screen right now.
var _routes: Array = []
var _choosing := false


func _init(board: Board) -> void:
	name = "RouteView"
	_board = board
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# The lines are decoration; only the chooser's chips take a click, and they are children.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func is_choosing() -> bool:
	return _choosing


## Draw one route as feedback. Nothing is pressable and nothing is sent -- this is what the player
## sees while aiming at a tile.
func preview(entry: Dictionary, state: Dictionary) -> void:
	_reset()
	if not entry.is_empty():
		_routes.append(_route(entry, state, PREVIEW))
	queue_redraw()


## Offer several routes to one tile. Each gets its own colour and a chip to press.
func choose(entries: Array, state: Dictionary) -> void:
	_reset()
	_choosing = true
	for index in entries.size():
		_routes.append(_route(entries[index], state, CHOICES[index % CHOICES.size()]))
	_build_chips()
	queue_redraw()


func clear() -> void:
	_reset()
	queue_redraw()


func _reset() -> void:
	_choosing = false
	_routes.clear()
	for child in get_children():
		child.queue_free()


func _route(entry: Dictionary, state: Dictionary, colour: Color) -> Dictionary:
	return {
		"entry": entry,
		"tiles": Targets.route_of(entry.get("action", {}), state),
		"colour": colour,
	}


## One chip per route, fanned out beside the destination they share. They share it by definition --
## a chooser only opens for routes that end on the same tile -- so they have to be spread by hand
## or they would sit on top of each other.
func _build_chips() -> void:
	for index in _routes.size():
		var tiles: Array = _routes[index]["tiles"]
		if tiles.is_empty():
			continue
		var chip := Button.new()
		# The number of squares walked. Arithmetic on the action the engine sent, not a judgement
		# about which route is better -- that is the player's, which is the point of asking.
		chip.text = str(tiles.size())
		chip.add_theme_color_override("font_color", Color(0.06, 0.08, 0.10))
		chip.add_theme_font_size_override("font_size", 18)
		chip.add_theme_stylebox_override("normal", _chip_style(_routes[index]["colour"]))
		chip.add_theme_stylebox_override("hover", _chip_style(_routes[index]["colour"].lightened(0.25)))
		chip.add_theme_stylebox_override("pressed", _chip_style(_routes[index]["colour"].darkened(0.2)))
		chip.size = Vector2(38.0, 30.0)
		chip.position = _board.project(tiles[-1]) + Vector2(
			(float(index) - (_routes.size() - 1) * 0.5) * CHIP_GAP - 19.0, -END_RADIUS - 34.0)
		chip.pressed.connect(_on_chip.bind(_routes[index]["entry"]))
		add_child(chip)


func _chip_style(colour: Color) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = colour
	box.set_corner_radius_all(6)
	box.set_border_width_all(2)
	box.border_color = Color(0.06, 0.08, 0.10, 0.8)
	return box


func _on_chip(entry: Dictionary) -> void:
	var chosen := entry
	clear()
	route_chosen.emit(chosen)


func _draw() -> void:
	for route in _routes:
		var tiles: Array = route["tiles"]
		if tiles.is_empty():
			continue
		var points := PackedVector2Array()
		for tile in tiles:
			points.append(_board.project(tile))
		var colour: Color = route["colour"]
		if points.size() > 1:
			# Antialiased, because a projected line runs at every angle and a stepped one over a
			# grid of straight tile edges reads as a rendering fault rather than as a route.
			draw_polyline(points, colour, LINE_WIDTH, true)
			for point in points:
				draw_circle(point, DOT, colour)
		draw_arc(points[-1], END_RADIUS, 0.0, TAU, 32, colour, 3.0, true)
