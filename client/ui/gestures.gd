## Synthesised mouse gestures, so a drag can be checked from a terminal.
##
## `--select` renders what a selection lights and `--press` drives the phase bar; this is the same
## handle for step 9b, and it is needed for the same reason as both: a gesture is the one part of
## the client no screenshot can reach, and "press here, release there" is exactly what a
## screenshot cannot do for itself.
##
## It goes through `Input.parse_input_event`, **not** by calling `Targeting` directly. That is the
## whole point -- an event pushed in at the top runs the real handlers, the real hit-testing and
## the real hand pass-through, so what is checked is the path a player's mouse takes. A helper
## that called `_release()` would test the arithmetic and none of the wiring.
class_name Gestures
extends RefCounted


## Press on one tile, drag across the board, release on another. `board.project` is what turns a
## tile into the screen position a mouse would be at, which is the same mapping the click path
## inverts -- so a gesture that lands on the wrong square means the projection is wrong, not the
## gesture.
static func drag(board: Board, from_tile: Vector2i, to_tile: Vector2i) -> void:
	var start := _to_window(board, board.project(from_tile))
	var end := _to_window(board, board.project(to_tile))
	_button(start, true)
	_slide(start, end)


## The moving half of a drag: a stream of motion and then the release. A couple of intermediate
## positions rather than one jump, because a handler that only ever saw the last one would pass a
## test it should not.
static func _slide(start: Vector2, end: Vector2) -> void:
	for step in [0.34, 0.67, 1.0]:
		var motion := InputEventMouseMotion.new()
		motion.position = start.lerp(end, step)
		motion.global_position = motion.position
		motion.button_mask = MOUSE_BUTTON_MASK_LEFT
		Input.parse_input_event(motion)
	_button(end, false)


## Press on the n-th card in hand and release on a tile -- the gesture the whole step is named
## after: pick a Fruit up and put it on a card.
##
## It starts on a Control rather than on the board, which is the half that can break on its own:
## the hand has to stop taking the mouse for the length of the drag, or the release is eaten by
## whatever card the pointer happens to be back over. See `HandBar.set_pass_through`.
static func drag_from_hand(hand: HandBar, index: int, board: Board, tile: Vector2i) -> void:
	if index < 0 or index >= hand.get_child_count():
		push_error("no card %d in hand" % index)
		return
	var button := hand.get_child(index).get_child(0) as Control
	var start := _to_window(board, button.get_global_rect().get_center())
	_button(start, true)
	_slide(start, _to_window(board, board.project(tile)))


## Press and release on one tile -- the click path, which has to keep working beside the drag.
static func tap(board: Board, tile: Vector2i) -> void:
	var at := _to_window(board, board.project(tile))
	_button(at, true)
	_button(at, false)


## **The two ends of an event live in different spaces, and this is the whole of the trick.**
##
## `unproject_position` answers in the VIEWPORT's coordinates, which under the project's
## `canvas_items` stretch is the 1920x1080 design space. `Input.parse_input_event` takes a raw
## WINDOW position and applies that stretch on the way in. Push a design-space point in unhandled
## and it lands wherever the scale factor drops it -- which is a tile somewhere else, or off the
## board, and looks exactly like a gesture handler that does not work.
##
## `get_screen_transform` is the mapping between the two, asked for rather than computed from the
## window size and the design size, which would be a second copy of the stretch rule.
static func _to_window(board: Board, viewport_point: Vector2) -> Vector2:
	return board.get_viewport().get_screen_transform() * viewport_point


## **`position` and `global_position` are both needed, and they are read by different halves of
## the engine.** Unhandled input looks at `position`; the GUI finds which Control was hit with
## `global_position`. Set only the first and a drag across the board works perfectly while every
## press on a card in hand silently misses -- the GUI tests at (0, 0) and finds nothing there.
static func _button(at: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = pressed
	event.position = at
	event.global_position = at
	Input.parse_input_event(event)
