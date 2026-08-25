## The root scene: connect, join, and hand every state to the board.
##
## Thin on purpose. It owns no rule and no state of its own -- it wires the socket to the board and
## logs what arrives, and that is all. When steps 9 and 10 add targeting and the chain window they
## hang off the HUD layer, not off here.
##
## Command-line options, all after a bare `--`, so the client can be driven from a terminal:
##
##     godot --path client -- --seat=1
##     godot --path client -- --shot=board.png
##
## `--shot` exists because a rendering step cannot be checked by a test that never draws anything,
## and every remaining Phase 5 step is a rendering step.
extends Node3D

## Which seat this client sits in. Step 11 turns this into two JOINs down one socket for hotseat;
## until then it is one seat, with a command-line override for looking at the other.
@export var seat: int = 0

## How long to let the board settle before `--shot` captures it. The first state has to arrive over
## a socket, so this is a network wait rather than a rendering one.
const SHOT_SETTLE_SECONDS := 1.5

@onready var _board: Board = $Board


func _ready() -> void:
	seat = int(_option("--seat=", str(seat)))
	Net.opened.connect(_on_opened)
	Net.closed.connect(_on_closed)
	Net.server_error.connect(_on_server_error)
	Net.protocol_mismatch.connect(_on_protocol_mismatch)
	Net.state_received.connect(_on_state_received)
	Net.open()

	var shot := _option("--shot=", "")
	if shot != "":
		_capture(shot)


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


## The reason is a locale key, and it is logged as one. There is no translation build in the client
## until step 7, and inventing a sentence for it here is exactly what the i18n rule forbids.
func _on_server_error(reason: String) -> void:
	push_warning("server refused: %s" % reason)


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
