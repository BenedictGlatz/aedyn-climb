## The first thing the client shows: play, pack a bag, or watch a game back.
##
## **The step this screen exists for is that every use of this program used to be a different
## command line** -- a server in one terminal and Godot in another to play, the `B` key inside a
## running game to pack a bag, `--replay=` to watch one, and no way at all to face the greedy bot.
## One screen, one command.
##
## The flags did not go away and are not deprecated: they are what the headless checks and every
## screenshot recipe run on, so `main.gd` shows this screen only when no mode flag was given.
class_name MainMenu
extends Control

## Which entry was pressed, as one of the constants below. `main.gd` decides what each one means,
## because deciding that is routing and this is a list of buttons.
signal chosen(entry: String)

const PLAY := "play"
const BAG := "bag"
const REPLAYS := "replays"
const QUIT := "quit"

## The entries, in the order they are drawn, each with the locale key of its label. A list rather
## than four `add_child` calls, so `menu_check.gd` can read what the menu offers without pressing
## anything.
const ENTRIES: Array[Dictionary] = [
	{"entry": PLAY, "key": "ui.menu.play"},
	{"entry": BAG, "key": "ui.menu.bag"},
	{"entry": REPLAYS, "key": "ui.menu.replays"},
	{"entry": QUIT, "key": "ui.menu.quit"},
]

const TITLE_SIZE := 64
const GAP := 18


func _init() -> void:
	name = "MainMenu"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP


func _ready() -> void:
	_build()


## What this menu offers, as entry names. Exists for `tests/menu_check.gd`, which compares it
## against what the engine and the server say is available -- the same shape of check
## `bag_check.gd` makes against the starter pool.
func entries() -> PackedStringArray:
	var names := PackedStringArray()
	for record in ENTRIES:
		names.append(str(record["entry"]))
	return names


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Palette.GROUND)


func _build() -> void:
	var column := VBoxContainer.new()
	column.alignment = BoxContainer.ALIGNMENT_CENTER
	column.add_theme_constant_override("separation", GAP)
	column.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(column)

	var title := Label.new()
	title.text = tr("ui.menu.title")
	title.add_theme_font_size_override("font_size", TITLE_SIZE)
	title.add_theme_color_override("font_color", Palette.INK)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(title)

	# `Pill` rather than `StepChip`: a StepChip is a place in a TURN and wears a pip that says "the
	# turn is here", which is a game state a menu button does not have. See the note on `Pill`.
	for record in ENTRIES:
		var row := HBoxContainer.new()
		row.alignment = BoxContainer.ALIGNMENT_CENTER
		column.add_child(row)
		row.add_child(Pill.button(tr(str(record["key"])),
			chosen.emit.bind(str(record["entry"]))))

	# The contract version, in the corner. A playtester reporting a bug is reporting it against a
	# version, and this is the only number that identifies one.
	var version := Label.new()
	version.text = "protocol %s" % Protocol.PROTOCOL_VERSION
	version.add_theme_font_size_override("font_size", 15)
	version.add_theme_color_override("font_color", Palette.INK_FAINT)
	version.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(version)
