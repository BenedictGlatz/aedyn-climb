## The root scene: connect, join, and hand every state to the board.
##
## Thin on purpose. It owns no rule and no state of its own -- it wires the socket to the board and
## logs what arrives, and that is all. Step 9's selection lives in `targeting.gd`, the hand in
## `hand_bar.gd` and step 9a's phase bar in `steps_bar.gd` -- all built here and none reached into
## afterwards; step 10's chain window joins them on the HUD layer rather than in this file.
##
## Command-line options, all after a bare `--`, so the client can be driven from a terminal:
##
##     godot --path client -- --seat=1
##     godot --path client -- --server=ws://127.0.0.1:8766
##     godot --path client -- --fixture=position.json --shot=board.png
##     godot --path client -- --shot=board.png
##     godot --path client -- --select=p0_harvester --shot=board.png
##     godot --path client -- --press=movement --shot=board.png
##     godot --path client -- --drag=2,0:2,1 --shot=board.png
##     godot --path client -- --drag-hand=0:2,0 --shot=board.png
##     godot --path client -- --tap=2,0 --tap=2,1 --shot=board.png
##     godot --path client -- --gallery --page=1 --shot=cards.png
##     godot --path client -- --gallery --card=coral_koi_dragon --shot=one.png
##     godot --path client -- --plain-cards
##
## `--shot` exists because a rendering step cannot be checked by a test that never draws anything,
## and every remaining Phase 5 step is a rendering step. `--gallery` is step 7's version of that:
## it draws the whole card set and talks to no socket at all. `--plain-cards` strips the frame's
## decoration, which is also F2 at runtime.
extends Node3D

## Which seat this client sits in. Step 11 turns this into two JOINs down one socket for hotseat;
## until then it is one seat, with a command-line override for looking at the other.
@export var seat: int = 0

## How long to let the board settle before `--shot` captures it. The first state has to arrive over
## a socket, so this is a network wait rather than a rendering one.
const SHOT_SETTLE_SECONDS := 1.5

@onready var _board: Board = $Board

var _gallery: CardGallery = null
var _page := 0
var _hand: HandBar = null
var _steps: StepsBar = null


func _ready() -> void:
	seat = int(_option("--seat=", str(seat)))
	CardFace.chrome = not _flag("--plain-cards")

	var shot := _option("--shot=", "")
	if _flag("--gallery"):
		# A gallery renders the card set and nothing else. Opening a socket here would make the
		# one check that needs no server depend on one being up.
		_open_gallery(int(_option("--page=", "1")) - 1)
		if shot != "":
			_capture(shot)
		return

	_build_table()

	var fixture := _option("--fixture=", "")
	if fixture != "":
		# A position from a file, with no server at all. `{state, legal}` -- the two halves of a
		# STATE message, which is what makes it the same thing the socket would have delivered.
		_show_fixture(fixture)
		if shot != "":
			_capture(shot)
		return

	Net.opened.connect(_on_opened)
	Net.closed.connect(_on_closed)
	Net.server_error.connect(_on_server_error)
	Net.protocol_mismatch.connect(_on_protocol_mismatch)
	Net.state_received.connect(_on_state_received)
	Net.state_received.connect(_on_first_state, CONNECT_ONE_SHOT)
	# `--server=` so a second server can be run beside a first one. Step 13 is two machines, and
	# in the meantime it is how a test game runs without taking the port off a game in progress.
	Net.open(_option("--server=", Net.DEFAULT_URL))

	if shot != "":
		_capture(shot)


## F2 flips the card frame's decoration on and off. A dev convenience, so a balance pass can read
## twenty faces without the chrome and then put it back without restarting.
func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and event.keycode == KEY_F2:
		CardFace.chrome = not CardFace.chrome
		CardTextures.clear()
		if _gallery:
			_gallery.show_page(_page)
		else:
			_board.redraw()
		get_viewport().set_input_as_handled()


## The hand, the steps bar, and the thing that decides what is selected. Built together because
## neither is any use without the other: a hand with nothing to light is a picture, and a
## targeting layer with nothing but the board can only ever select a card already in play.
##
## **The only two places the client speaks to the server are the `action_chosen` lines below.**
## Both carry a `legal` entry the engine itself wrote, so `Net.act` forwards a document rather than
## composing one -- which is what keeps hard rule 1 true of a client that sends actions.
func _build_table() -> void:
	_hand = HandBar.new()
	$HUD.add_child(_hand)
	_steps = StepsBar.new()
	# `--press=movement` alongside `--shot`, so what a spent Step looks like -- and that pressing
	# a chip really does send -- can be checked from a terminal. `--press=end_turn` ends the turn.
	_steps.press_on_arrival = _option("--press=", "")
	$HUD.add_child(_steps)
	Net.state_received.connect(_steps.show_turn)
	_steps.action_chosen.connect(Net.act)
	# The route overlay is added last so its lines draw over the hand rather than under it, and it
	# is handed to the targeting layer rather than found: nothing in this file reaches into it.
	var routes := RouteView.new(_board)
	$HUD.add_child(routes)
	var targeting := Targeting.new(_board, _hand, routes)
	# `--select=p0_harvester` alongside `--shot`, so what a selection lights can be looked at from
	# a terminal. Without it the only way to photograph a highlight is to click one by hand.
	targeting.preselect = _option("--select=", "")
	targeting.action_chosen.connect(Net.act)
	add_child(targeting)


func _open_gallery(page: int) -> void:
	_page = maxi(0, page)
	_board.visible = false
	_gallery = CardGallery.new()
	$HUD.add_child(_gallery)
	# One frame, so the Control has been given the viewport's size before it lays cards out
	# against it.
	await get_tree().process_frame
	# The Root chips have to exist before a row can put one in a sentence, and baking them needs a
	# couple of frames of its own. Cheap and once per run -- see `CardChip.warm()`.
	await CardChip.warm()
	var one := _option("--card=", "")
	if one != "":
		_gallery.show_one(one)
	else:
		_gallery.show_page(_page)


## Drive a gesture once the board has something on it. `--drag=2,0>2,1` presses on one tile and
## releases on another, `--tap=2,0` clicks one; both go in as real input events, so what runs is
## the path a player's mouse takes. See `gestures.gd`.
##
## One shot, on the FIRST state: a gesture that fired on every state would act, be told the new
## board, and act again.
func _on_first_state(_state: Dictionary, _legal: Array) -> void:
	# A frame first. The hand is an HBoxContainer and it does not put its cards anywhere until it
	# sorts its children at the end of the frame -- so a press aimed at "the second card in hand"
	# taken now lands at the top-left corner of the screen, which looks exactly like a gesture
	# handler that ignores the hand.
	await get_tree().process_frame
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--drag="):
			# Split on ":" rather than something arrow-shaped: a ">" in an argument is a
			# redirection to most shells, and quoting it is a trap for whoever copies the line.
			var ends := argument.trim_prefix("--drag=").split(":")
			if ends.size() == 2:
				Gestures.drag(_board, _tile(ends[0]), _tile(ends[1]))
		elif argument.begins_with("--drag-hand="):
			var parts := argument.trim_prefix("--drag-hand=").split(":")
			if parts.size() == 2:
				Gestures.drag_from_hand(_hand, int(parts[0]), _board, _tile(parts[1]))
		elif argument.begins_with("--tap="):
			Gestures.tap(_board, _tile(argument.trim_prefix("--tap=")))


func _tile(text: String) -> Vector2i:
	var parts := text.split(",")
	return Vector2i(int(parts[0]), int(parts[1])) if parts.size() == 2 else Board.OFF_BOARD


func _show_fixture(path: String) -> void:
	var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (raw is Dictionary):
		push_error("could not read a position from %s" % path)
		return
	var fixture: Dictionary = raw
	Net.state_received.connect(_on_state_received)
	Net.state_received.connect(_on_first_state, CONNECT_ONE_SHOT)
	# One frame, so the board and the HUD have been sized before anything is drawn into them.
	await get_tree().process_frame
	Net.feed(fixture.get("state", {}), fixture.get("legal", []))


func _flag(name: String) -> bool:
	return name in OS.get_cmdline_user_args()


func _option(prefix: String, fallback: String) -> String:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with(prefix):
			return argument.trim_prefix(prefix)
	return fallback


func _on_opened() -> void:
	print("net: connected, joining as seat %d" % seat)
	Net.join(seat)


func _on_closed(code: int, reason: String) -> void:
	print("net: closed (%d) %s" % [code, reason])


## The reason is a locale key. Step 7 brought the translation build, so it resolves now -- and it
## still goes through `tr()` rather than through a sentence written here, which is the i18n rule.
func _on_server_error(reason: String) -> void:
	push_warning("server refused: %s" % tr(reason))


func _on_protocol_mismatch(theirs: String) -> void:
	push_error("protocol mismatch: server speaks %s, client speaks %s"
		% [theirs, Protocol.PROTOCOL_VERSION])


func _on_state_received(state: Dictionary, legal: Array) -> void:
	print("STATE: perspective=%s turn=%s instances=%d legal=%d" % [
		str(state.get("perspective")),
		str(state.get("turn")),
		state.get("instances", {}).size(),
		legal.size(),
	])
	# The board's occupancy, in the form the ASCII renderer can be compared against by eye.
	for line in _board.debug_grid_lines(state):
		print("  ", line)


func _capture(path: String) -> void:
	await get_tree().create_timer(SHOT_SETTLE_SECONDS).timeout
	await RenderingServer.frame_post_draw
	var saved: Error = get_viewport().get_texture().get_image().save_png(path)
	if saved != OK:
		push_error("could not write %s: %d" % [path, saved])
	else:
		print("shot: %s" % path)
	get_tree().quit()
