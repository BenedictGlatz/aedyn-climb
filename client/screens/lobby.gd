## Waiting for somebody to join, with the address to send them.
##
## **It sits over a live table rather than instead of one.** The game is already dealt by the time
## this appears -- the host's own loadout has been sent and the board is behind this panel -- so
## nothing about the start sequence is reordered to make room for a lobby. When the other seat
## fills, this goes away and the board is simply there.
##
## **Presence is a fact the SERVER states**, not one this screen works out. A board looks identical
## whether the other seat is empty or merely thinking, which is why `SEATS` exists at all
## (protocol 2.9). Nothing here polls and nothing here guesses.
class_name Lobby
extends Control

## Somebody took the other seat. `main.gd` frees this screen; the board is already underneath it.
signal opponent_arrived()

## Give up hosting and go back to the menu.
signal cancelled()

const TITLE_SIZE := 34
const HEADING_SIZE := 15
const NOTE_SIZE := 16

var _addresses: PackedStringArray
var _warn_stale: bool
var _resolved := false


func _init(addresses: PackedStringArray, warn_stale: bool = false) -> void:
	name = "Lobby"
	_addresses = addresses
	_warn_stale = warn_stale
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP


func _ready() -> void:
	_build()
	# **The cache first, then the signal.** SEATS arrives when the socket opens, which is before
	# this screen exists -- so a lobby that only listened would wait forever for a message that has
	# already been delivered. Both go through one handler, so a presence that arrived early takes
	# exactly the path a later one does.
	_consider(Net.seats)
	Net.seats_changed.connect(_consider)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Palette.GROUND)


## Has the other seat filled? Emitted once: a lobby that came back when an opponent dropped would
## cover a live board mid-game, and `Table` already holds that an empty seat is a normal state the
## game outlives.
func _consider(occupancy: PackedStringArray) -> void:
	if _resolved or not SeatPresence.someone_in(occupancy, SeatPresence.HOST_AWAITS):
		return
	_resolved = true
	opponent_arrived.emit()


func _build() -> void:
	var margin := MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_%s" % side, int(Palette.PAD) * 2)
	add_child(margin)

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", int(Palette.PAD))
	margin.add_child(column)

	column.add_child(_label(tr("ui.lobby.title"), TITLE_SIZE, Palette.INK))
	column.add_child(_label(tr("ui.lobby.waiting"), NOTE_SIZE, Palette.INK_DIM))

	if _addresses.is_empty():
		# Said out loud rather than drawn as an empty box: no address is a real answer, and it is
		# the one a player most needs an explanation for.
		column.add_child(_label(tr("ui.lobby.no_address"), NOTE_SIZE, Palette.INK_DIM))
	else:
		column.add_child(_label(tr("ui.lobby.share").to_upper(), HEADING_SIZE, Palette.INK_FAINT))
		for address in _addresses:
			column.add_child(_address_row(str(address)))

	# The firewall prompt on a first wide bind is the single commonest reason a host is unreachable,
	# and declining it looks exactly like everything working until nobody can connect.
	column.add_child(_label(tr("ui.lobby.firewall"), NOTE_SIZE, Palette.INK_FAINT))
	if _warn_stale:
		column.add_child(_label(tr("ui.lobby.stale_server"), NOTE_SIZE, Palette.INK_FAINT))

	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", int(Palette.GAP))
	column.add_child(buttons)
	buttons.add_child(Pill.button(tr("ui.lobby.cancel"), cancelled.emit, false, Pill.MUTED))


## One address, selectable so it can be read off and copied so it need not be.
func _address_row(address: String) -> Control:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", int(Palette.GAP))

	var field := LineEdit.new()
	field.text = address
	field.editable = false
	field.custom_minimum_size.x = 380
	row.add_child(field)

	var copied := _label("", NOTE_SIZE, Palette.INK_FAINT)
	row.add_child(Pill.button(tr("ui.lobby.copy"), func() -> void:
		DisplayServer.clipboard_set(address)
		copied.text = tr("ui.lobby.copied"), false, Pill.MUTED))
	row.add_child(copied)
	return row


func _label(text: String, size: int, colour: Color) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", colour)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return label
