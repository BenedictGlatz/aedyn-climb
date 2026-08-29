## A recorded game on the board: the file, the transport, and the one line that joins them.
##
## Its own file rather than eight more lines in `main.gd`, which is at the 300-line limit and is
## meant to say only WHEN each handle fires. It is also the honest shape: a replay owns a document
## and an index into it, and that is state -- `main.gd` owns none.
##
## **Nothing here is a rule** (hard rule 1). `engine/tools/make_replay.py` walked a bot game's
## action log and wrote a `{state, legal, blocked, caption}` per position; this reads the list and
## hands one of them to `Net.feed`, which is the same door `--fixture=` uses. Every frame carries an
## empty `legal`, so the board draws the dark, unclickable picture it already draws for a seat that
## may not act -- a watching mode nobody had to invent.
class_name ReplayView
extends Node

var _frames: Array = []
## Done watching. Passed straight up from the transport, because what happens next is a SCREEN
## question and this owns a document rather than a screen.
signal left()

var _bar: ReplayBar = null
var _hud: Node = null
var _path: String = ""
var _start: int = 0


## `hud` is where the transport goes -- a `Node` rather than a `Control`, because `main.tscn`'s HUD
## is a `CanvasLayer`. `start` is `--frame=`, so a position deep in a game can be photographed
## without playing up to it.
func _init(path: String, hud: Node, start: int = 0) -> void:
	name = "ReplayView"
	_path = path
	_hud = hud
	_start = start


func _ready() -> void:
	var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(_path))
	if not (raw is Dictionary) or not (raw as Dictionary).has("frames"):
		push_error("could not read a replay from %s -- see engine/tools/make_replay.py" % _path)
		return
	var document: Dictionary = raw
	_frames = document["frames"]
	if _frames.is_empty():
		push_error("%s holds no frames" % _path)
		return

	# What was watched, on the terminal that started it: how much of the game this recording shows,
	# and how it ended. The board cannot say either -- a replay of a lost game looks like a game in
	# progress until the last frame.
	# `int()` on the numbers, because Godot's JSON parses every number as a float and a seat
	# printed as "0.0" reads like a bug in the recorder rather than a whole number through JSON.
	# `seat` is null for a recording that hides nothing, which is what `--hidden` opts out of.
	var winner: Variant = document.get("winner")
	var seat: Variant = document.get("seat")
	print("REPLAY: %s, %d frames, %s, %s (winner %s)" % [
		_path, _frames.size(),
		"the whole game" if seat == null else "seat %d only" % int(seat),
		str(document.get("outcome", "?")),
		"none" if winner == null else str(int(winner))])

	_bar = ReplayBar.new()
	_hud.add_child(_bar)
	_bar.frame_chosen.connect(_show)
	_bar.left.connect(left.emit)
	# One frame, so the HUD has been given the viewport's size before the bar anchors itself to it.
	await get_tree().process_frame
	_bar.load_replay(_frames.size(), _start)


## The one line that joins the document to the board.
func _show(index: int) -> void:
	if index < 0 or index >= _frames.size():
		return
	var frame: Dictionary = _frames[index]
	_bar.show_caption(str(frame.get("caption", "")))
	Net.feed(frame.get("state", {}), frame.get("legal", []), frame.get("blocked", []))
