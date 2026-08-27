## The phase bar: where the turn stands, and the two things a player ends from it.
##
## Step 9a exists because of something the first playtest found: a card would simply stop offering
## moves, and nothing on screen said why. The reason is a rule the engine has always had -- the
## Action Phase is three Steps, in any order, each once, and once one is under way the engine
## offers nothing from the other two until it is ended. Every part of that was already in the
## state and in `legal`; none of it was drawn.
##
## Master Duel's phase bar is the reference, and it is now the reference in the obvious direction:
## pressing a chip **enters** that Step. Step 9a inverted it -- there was no action that began a
## Step, so a chip could only end one -- and the engine has since grown `BEGIN_STEP` for exactly
## this reason. Nothing on the board is legal until a Step has been entered, so the bar is where a
## turn is driven from rather than only where it is reported.
##
## Pressing the next Step leaves the current one. There is no chip that merely ends a Step,
## because there is no such action: leaving a Step without entering another could only ever cost a
## player something, so the engine does not offer it and the bar cannot invent it.
##
## **Nothing here decides what a Step permits.** The engine narrows `legal` to the Step that is
## open, so a card offering only moves is the engine's doing and this bar merely explains it.
## `steps.gd` reads which chip is in which state; this file is the picture.
class_name StepsBar
extends HBoxContainer

## A chip was pressed. The payload is the engine's own `legal` entry, unaltered -- `main.gd` hands
## it straight to `Net.act`, so the client chooses BETWEEN documents the engine wrote and never
## writes one.
signal action_chosen(entry: Dictionary)

const MARGIN_TOP := 18.0
const GAP := 8
## A wider gap where the bar changes subject: after the status, and around the three Steps.
const GROUP_GAP := 36
const STATUS_FONT_SIZE := 18

## A chip to press as soon as one arrives pressable, from `--press=`. The same kind of dev handle
## as `--select`: pressing is the half of this step no screenshot can reach, so it has to be
## possible to drive it without a hand on the mouse. Fires once and clears itself -- pressing on
## every state would enter a Step, be told the new state, and enter the next one.
var press_on_arrival: String = ""

var _status: Label
var _preparation: StepChip
var _steps: Dictionary = {}
var _end_turn: StepChip


func _init() -> void:
	name = "StepsBar"
	add_theme_constant_override("separation", GAP)
	alignment = BoxContainer.ALIGNMENT_CENTER
	set_anchors_preset(Control.PRESET_TOP_WIDE)
	offset_top = MARGIN_TOP
	grow_vertical = Control.GROW_DIRECTION_END
	# Only the chips take clicks; the gaps between them belong to the board behind.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## Built here rather than in `_init` because every label is a `tr()` of a locale key, and a chip
## also needs the theme's font before it can measure its own width -- neither of which a node has
## before it is in the tree.
func _ready() -> void:
	_build()


## Redraw from a state. Every chip's state comes out of `Steps.read`, which is the only thing in
## the client entitled to an opinion about the turn.
func show_turn(state: Dictionary, legal: Array, _blocked: Array) -> void:
	var reading := Steps.read(state, legal)

	# Whose turn it is, rather than whether this seat may act -- those come apart during a chain,
	# and "waiting" would be a lie on a seat that has been offered a response.
	_status.text = tr("ui.bar.turn").format({"turn": reading["turn"]}) + " · " + (
		tr("ui.bar.your_turn") if reading["yours"] else tr("ui.bar.their_turn"))

	# Preparation is not a Step and has no action that ends it -- it becomes the Action Phase the
	# moment a Step is taken. So the chip is an indicator: lit while the phase is open, and never
	# pressable. It is in the bar because a player who has not yet acted needs to see that the
	# turn has begun and is theirs.
	var in_preparation: bool = reading["phase"] == "PREPARATION" and reading["yours"]
	_preparation.state = (Steps.OPEN if in_preparation
		else (Steps.SPENT if reading["yours"] else Steps.LOCKED))
	_preparation.clickable = false

	for step in Steps.NAMES:
		var chip: StepChip = _steps[step]
		chip.state = reading["steps"][step]
		# Pressable exactly when the engine put a `BEGIN_STEP` for it in `legal`. The Step already
		# open is not pressable: it is where the player is, and there is nothing to send.
		chip.clickable = reading["begin_step"].has(step)
		chip.set_meta("entry", reading["begin_step"].get(step, {}))

	var end_turn: Dictionary = reading["end_turn"]
	_end_turn.state = Steps.OFFERED if not end_turn.is_empty() else Steps.LOCKED
	_end_turn.clickable = not end_turn.is_empty()
	_end_turn.set_meta("entry", end_turn)

	if press_on_arrival != "":
		var wanted := press_on_arrival
		press_on_arrival = ""
		press(wanted)


## Press a chip by name -- one of `Steps.NAMES` or `end_turn`. Returns whether anything was sent,
## which is false exactly when the engine offered no such action.
func press(chip_name: String) -> bool:
	var chip: StepChip = _end_turn if chip_name == "end_turn" else _steps.get(chip_name)
	if chip == null or not chip.clickable:
		return false
	_on_chosen(chip)
	return true


func _build() -> void:
	_status = Label.new()
	_status.add_theme_font_size_override("font_size", STATUS_FONT_SIZE)
	_status.add_theme_color_override("font_color", Color(0.86, 0.92, 1.0))
	# The bar sits over a bright sky, so the status text is outlined rather than trusted to
	# contrast with whatever the backdrop happens to be doing behind it.
	_status.add_theme_color_override("font_outline_color", Color(0.02, 0.04, 0.07, 0.85))
	_status.add_theme_constant_override("outline_size", 5)
	_status.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_status.custom_minimum_size = Vector2(0.0, StepChip.HEIGHT)
	_status.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_status)
	_spacer(GROUP_GAP)

	# The two Phases wear no pip: the pip says "the turn is here", and only the three Steps are
	# somewhere a turn can be. End Phase is a button.
	_preparation = _chip(tr("ui.phase.preparation"))
	_preparation.pips = false
	_spacer(GROUP_GAP)
	for step in Steps.NAMES:
		_steps[step] = _chip(tr("ui.step." + step))
	_spacer(GROUP_GAP)
	_end_turn = _chip(tr("ui.phase.end"))
	_end_turn.pips = false


func _chip(label: String) -> StepChip:
	var chip := StepChip.new()
	chip.label = label
	add_child(chip)
	chip.chosen.connect(_on_chosen.bind(chip))
	return chip


## An empty Control, because an HBoxContainer has one separation for all its children and the bar
## reads better with the three Steps set apart from the two Phases either side of them.
func _spacer(width: int) -> void:
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(float(width - GAP), 0.0)
	gap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(gap)


func _on_chosen(chip: StepChip) -> void:
	var entry: Dictionary = chip.get_meta("entry", {})
	if not entry.is_empty():
		action_chosen.emit(entry)
