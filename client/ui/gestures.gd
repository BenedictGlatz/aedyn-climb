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


## Press and release on one slot beside the board: the gesture that buys a card out of an
## Observation, and the one that opens a pile. It is a press on the TABLE rather than on the
## board, and the two lie in different planes, which is the only reason it is not `tap` with
## another argument.
static func tap_slot(board: Board, zone: String, seat: int, index: int = 0) -> void:
	var at := _to_window(board, board.project_slot(zone, seat, index))
	_button(at, true)
	_button(at, false)


## Move the pointer onto a tile and leave it there -- what the inspector reacts to. A motion with
## no button held, because that is what hovering IS: with the button down the panel freezes, and a
## helper that could not tell the two apart would prove nothing.
static func point(board: Board, tile: Vector2i) -> void:
	_motion(_to_window(board, board.project(tile)))


## The same, over an Observation slot.
static func point_market(board: Board, seat: int, index: int) -> void:
	_motion(_to_window(board, board.project_slot(ZoneLayout.OBSERVATION, seat, index)))


static func _motion(at: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = at
	motion.global_position = at
	Input.parse_input_event(motion)


## Every command-line gesture, in the order the arguments were given. Called once, on the first
## state to arrive -- see `main.gd`, which owns the WHEN and leaves the WHAT here.
##
## The arguments are documented at the top of `main.gd`, where a reader looking for "how do I run
## this" will be. What belongs here is that each one goes in as a real input event: `--drag`
## presses on one tile and releases on another, `--tap` clicks one, `--point` moves the pointer
## without a button held.
static func drive(board: Board, hand: HandBar) -> void:
	# A frame first. The hand is an HBoxContainer and it does not put its cards anywhere until it
	# sorts its children at the end of the frame -- so a press aimed at "the second card in hand"
	# taken now lands at the top-left corner of the screen, which looks exactly like a gesture
	# handler that ignores the hand.
	await board.get_tree().process_frame
	# `Cli.arguments()` rather than `OS.get_cmdline_user_args()`, so a gesture can be driven in a
	# browser too -- a web build has no argv, and `?drag=2,0:2,1` is how you reproduce something
	# there that only goes wrong there.
	for argument in Cli.arguments():
		if argument.begins_with("--drag="):
			# Split on ":" rather than something arrow-shaped: a ">" in an argument is a
			# redirection to most shells, and quoting it is a trap for whoever copies the line.
			var ends := argument.trim_prefix("--drag=").split(":")
			if ends.size() == 2:
				Gestures.drag(board, _tile(ends[0]), _tile(ends[1]))
		elif argument.begins_with("--drag-hand="):
			var parts := argument.trim_prefix("--drag-hand=").split(":")
			if parts.size() == 2:
				Gestures.drag_from_hand(hand, int(parts[0]), board, _tile(parts[1]))
		elif argument.begins_with("--tap="):
			Gestures.tap(board, _tile(argument.trim_prefix("--tap=")))
		elif argument.begins_with("--point="):
			Gestures.point(board, _tile(argument.trim_prefix("--point=")))
			await _settle_hover(board)
		elif argument.begins_with("--point-market="):
			var over := _tile(argument.trim_prefix("--point-market="))
			Gestures.point_market(board, over.x, over.y)
			await _settle_hover(board)
		elif argument.begins_with("--pile="):
			# `zone,seat` -- `--pile=drained,0` opens your own Drained Zone. It PRESSES the pad
			# rather than calling the browser, so what runs is the path a player's mouse takes:
			# a handle that opened the panel directly would still pass with the click broken.
			var named := argument.trim_prefix("--pile=").split(",")
			if named.size() == 2:
				Gestures.tap_slot(board, named[0], int(named[1]))
		elif argument.begins_with("--tap-market="):
			# `row,slot`, the two numbers a BUY carries -- so what is driven from a terminal is
			# the same pair the engine offered rather than a screen position typed by hand.
			var slot := _tile(argument.trim_prefix("--tap-market="))
			Gestures.tap_slot(board, ZoneLayout.OBSERVATION, slot.x, slot.y)


## Wait out the inspector's own delay, so that several `--point`s in a row are a SEQUENCE rather
## than one event overwriting the last before it has landed. Without it `--point A --point B` only
## ever proves what B does -- and the interesting case, B emptying the panel A filled, is exactly
## the one that needs A to have arrived first.
static func _settle_hover(board: Board) -> void:
	await board.get_tree().create_timer(Inspector.DELAY * 2.0).timeout


static func _tile(text: String) -> Vector2i:
	var parts := text.split(",")
	return Vector2i(int(parts[0]), int(parts[1])) if parts.size() == 2 else Board.OFF_BOARD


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
