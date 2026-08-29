## The transport for a recorded game: step, play, pause, and how fast.
##
## **A replay is a list of positions the engine computed, and this picks one of them.** That is the
## whole reason a replay viewer does not break hard rule 1: stepping forward is choosing a different
## index, not advancing a game. Nothing here knows what a turn is, what an action costs, or whether
## anything was legal -- `engine/tools/make_replay.py` walked the action log and wrote a
## `{state, legal, blocked, caption}` per frame, and each one goes through `Net.feed` exactly as a
## `--fixture=` does. Every frame carries an empty `legal`, so the board is dark and unclickable
## without a "watching" mode having to be invented: an empty `legal` already means "nothing here is
## yours" everywhere else in the client.
##
## Backwards costs nothing for the same reason. There is no undo in the engine and there does not
## need to be one -- frame 11 is a state that was computed once and kept, so going back to it is a
## lookup rather than a rewind.
class_name ReplayBar
extends VBoxContainer

## Show this frame. `main.gd` owns the frames and feeds the one named through `Net.feed`, so this
## bar never touches a state.
signal frame_chosen(index: int)

## Done watching. `main.gd` takes it back to the menu -- this bar knows nothing about screens, only
## that somebody pressed the button.
signal left()

const MARGIN := 24.0
const GAP := 8
const CAPTION_FONT_SIZE := 17

## Moves per second, cycled by pressing the rate chip. Half a move a second is slow enough to read
## a board at; eight is fast enough to skim a whole game and still see the shape of it.
const RATES: Array[float] = [0.5, 1.0, 2.0, 4.0, 8.0]

var _total: int = 0
var _index: int = 0
var _playing: bool = false
var _rate_step: int = 1
## Seconds owed since the last frame was shown. Accumulated rather than reset, so a rate that is
## not a whole number of frames per second does not drift.
var _owed: float = 0.0

var _caption: Label
var _position: Label
var _first: StepChip
var _back: StepChip
var _play: StepChip
var _forward: StepChip
var _last: StepChip
var _rate: StepChip
var _leave: StepChip


func _init() -> void:
	name = "ReplayBar"
	add_theme_constant_override("separation", GAP)
	set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	offset_left = MARGIN
	offset_bottom = -MARGIN
	grow_horizontal = Control.GROW_DIRECTION_END
	grow_vertical = Control.GROW_DIRECTION_BEGIN
	# Bottom LEFT, because the hand is bottom centre and the inspector is top right. A transport
	# that covered either would be a control you have to move off the thing you are studying.
	# IGNORE on the container, not on the chips: the bar itself must not swallow a click meant for
	# the board behind it, and each chip takes its own.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _ready() -> void:
	_build()
	_refresh()


## How many frames there are, and where to start. Called once, by `main.gd`, after the file is read.
func load_replay(total: int, start: int = 0) -> void:
	_total = maxi(0, total)
	_index = clampi(start, 0, maxi(0, _total - 1))
	_refresh()
	frame_chosen.emit(_index)


## What just happened, in the engine's own words -- `make_replay.py` rendered it with
## `text.actions.describe`, which is the renderer the terminal log uses.
func show_caption(text: String) -> void:
	_caption.text = text if text != "" else tr("ui.replay.start")


func _build() -> void:
	_caption = Label.new()
	_caption.add_theme_font_size_override("font_size", CAPTION_FONT_SIZE)
	_caption.add_theme_color_override("font_outline_color", Color(0.0, 0.0, 0.0, 0.85))
	_caption.add_theme_constant_override("outline_size", 6)
	add_child(_caption)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", GAP)
	add_child(row)

	_first = _chip(row, "ui.replay.first", _to_first)
	_back = _chip(row, "ui.replay.back", _to_back)
	_play = _chip(row, "ui.replay.play", _toggle_play)
	_forward = _chip(row, "ui.replay.forward", _to_forward)
	_last = _chip(row, "ui.replay.last", _to_last)
	_rate = _chip(row, "ui.replay.rate", _cycle_rate)
	# The way out. A replay was reachable only by a command line before the menu, so quitting the
	# window WAS the way back; now there is somewhere to go, and a screen with no exit is a screen
	# that has to be closed.
	_leave = _chip(row, "ui.replay.leave", _leave_pressed)

	_position = Label.new()
	_position.add_theme_font_size_override("font_size", CAPTION_FONT_SIZE)
	_position.add_theme_color_override("font_outline_color", Color(0.0, 0.0, 0.0, 0.85))
	_position.add_theme_constant_override("outline_size", 6)
	row.add_child(_position)


## One chip. `pips = false` because a pip means "the turn is HERE" on the phase bar, and a
## transport button is not a place in a turn.
func _chip(row: HBoxContainer, key: String, handler: Callable) -> StepChip:
	var chip := StepChip.new()
	chip.label = tr(key)
	chip.pips = false
	chip.chosen.connect(handler)
	row.add_child(chip)
	return chip


## Playback. A `_process` clock rather than a `Timer`, so a rate change takes effect on the next
## frame instead of after the current interval has run out.
func _process(delta: float) -> void:
	if not _playing or _total == 0:
		return
	_owed += delta * RATES[_rate_step]
	while _owed >= 1.0:
		_owed -= 1.0
		if _index >= _total - 1:
			# Stop AT the end rather than looping: a replay that restarted itself would look like
			# a game that had begun again, which is a real thing this could be showing.
			#
			# Refreshed, because stopping is a state change nothing else reports: without it the
			# chip that has just stopped playing still says "Pause" and still wears the lit
			# colour, and a transport that claims to be running when it is not reads as a viewer
			# that has frozen on the last frame.
			_playing = false
			_owed = 0.0
			_refresh()
			break
		_show(_index + 1)


## Keyboard, because a transport that can only be clicked is one you cannot use while reading the
## board. Left and right step, space plays and pauses, Home and End jump.
func _unhandled_key_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed) or _total == 0:
		return
	match (event as InputEventKey).keycode:
		KEY_LEFT: _to_back()
		KEY_RIGHT: _to_forward()
		KEY_SPACE: _toggle_play()
		KEY_HOME: _to_first()
		KEY_END: _to_last()
		KEY_ESCAPE: _leave_pressed()
		_: return
	get_viewport().set_input_as_handled()


func _to_first() -> void:
	_show(0)


func _to_back() -> void:
	# Stepping by hand stops playback: you have taken the wheel, and a bar that carried on running
	# would step away from the frame you just asked for.
	_playing = false
	_show(_index - 1)


func _to_forward() -> void:
	_playing = false
	_show(_index + 1)


func _to_last() -> void:
	_show(_total - 1)


func _toggle_play() -> void:
	if _index >= _total - 1:
		# Pressing play at the end starts again from the top, which is the only reading of it that
		# does anything.
		_show(0)
	_playing = not _playing
	_owed = 0.0
	_refresh()


func _leave_pressed() -> void:
	_playing = false
	left.emit()


func _cycle_rate() -> void:
	_rate_step = (_rate_step + 1) % RATES.size()
	_owed = 0.0
	_refresh()


func _show(index: int) -> void:
	var wanted := clampi(index, 0, maxi(0, _total - 1))
	if wanted != _index:
		_index = wanted
		frame_chosen.emit(_index)
	_refresh()


## Which chips are live, and what the two labels say. Everything here is derived from the index and
## the total, so there is no state to get out of step with the board.
func _refresh() -> void:
	if _play == null:
		return
	var at_start := _index <= 0
	var at_end := _index >= _total - 1
	_arm(_first, not at_start)
	_arm(_back, not at_start)
	_arm(_forward, not at_end)
	_arm(_last, not at_end)
	_arm(_play, _total > 1)
	_arm(_rate, true)
	_arm(_leave, true)
	_play.label = tr("ui.replay.pause") if _playing else tr("ui.replay.play")
	_play.state = Steps.OPEN if _playing else Steps.OFFERED
	_rate.label = tr("ui.replay.rate").format({"rate": _rate_text()})
	_position.text = tr("ui.replay.position").format(
		{"index": _index, "total": maxi(0, _total - 1)})


## Trailing zeroes are noise on a transport: 0.5 stays 0.5 and 2.0 reads as 2.
func _rate_text() -> String:
	var rate := RATES[_rate_step]
	return str(int(rate)) if is_equal_approx(rate, floor(rate)) else str(rate)


## `_arm` rather than `_set`: `Object._set(StringName, Variant) -> bool` is a Godot virtual, and a
## method of that name with a different signature fails to compile the whole script.
func _arm(chip: StepChip, live: bool) -> void:
	chip.clickable = live
	if chip != _play:
		chip.state = Steps.OFFERED if live else Steps.LOCKED
