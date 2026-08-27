## Choose a game: who you are playing, as whom, with which bag.
##
## **Nothing here is a rule.** The Harvesters come from the generated card bundle, which the ENGINE
## computed (`setup.playable_harvesters`); the opponents come from `SERVER_INFO`, which the server
## read off `bots.POLICIES`; the bags come from `BagPresets`. So what may be chosen is always
## somebody else's answer, looked up -- which is what makes the Phase 6 agent appear here by being
## registered, and Q27's wider starter pool appear without this file changing.
##
## The seed is deliberately not on screen: a player picking a number is picking nothing they can
## reason about, and the server writes down whichever one it used, so a game stays reproducible
## (hard rule 3) without asking anybody to care.
class_name PlayMenu
extends Control

## Everything a game needs, as `{harvesters, seat, seats, opponent, bags, server}`. `main.gd` takes
## it to the socket; this screen never sends anything itself.
signal start_chosen(setup: Dictionary)
signal cancelled()

## The three ways the other seat is a person. They are modes of THIS client rather than of the
## server, which has never been able to tell them apart -- a seat is a connection either way.
const SHARED := "shared"
const HOST := "host"
const JOIN := "join"

const HUMAN_MODES: Array[Dictionary] = [
	{"mode": SHARED, "key": "ui.play.shared"},
	{"mode": HOST, "key": "ui.play.host"},
	{"mode": JOIN, "key": "ui.play.join"},
]

const BACKDROP := Color(0.03, 0.05, 0.07, 1.0)
const LABEL := Color(0.70, 0.80, 0.88)
const GAP := 16

## How wide every row's label is, so the controls line up down the screen rather than each row
## being centred on its own.
const LABEL_WIDTH := 200.0

var _policies := PackedStringArray()
var _mode: String = ""
var _rows: VBoxContainer
var _bots: HBoxContainer
var _humans: HBoxContainer
var _harvesters: Array[HarvesterPicker] = []
var _bags: Array[BagChoice] = []
var _bag_labels: Array[Label] = []
var _address: LineEdit
var _address_row: HBoxContainer
var _status: Label


func _init() -> void:
	name = "PlayMenu"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP


func _ready() -> void:
	# **What the socket was already told, before listening for what it will be told.** SERVER_INFO
	# arrives once, when the connection opens -- so a screen built afterwards (this one, reopened
	# after a game) waits forever for a message that has already been delivered. `Net.policies` is
	# the answer it kept; the signal covers the case where the server is still starting.
	_policies = Net.policies
	_build()
	Net.server_info.connect(_learn_policies)
	_refresh()


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), BACKDROP)


## What this screen currently offers as an opponent, in the order it draws them. For
## `tests/menu_check.gd`, which compares it against `bots.POLICIES` plus the three human modes.
func opponents() -> PackedStringArray:
	var names := PackedStringArray()
	for policy in _policies:
		names.append(policy)
	for record in HUMAN_MODES:
		names.append(str(record["mode"]))
	return names


## The Harvesters this screen offers, which is the engine's own list looked up.
func harvesters() -> PackedStringArray:
	return Cards.harvesters()


## Told which policies this server has. Until this arrives the bot entries are drawn locked rather
## than hidden, so a player can see that an opponent exists and is not available yet.
func _learn_policies(policies: PackedStringArray) -> void:
	_policies = policies
	_build_opponents()
	_refresh()


func _build() -> void:
	_rows = VBoxContainer.new()
	_rows.alignment = BoxContainer.ALIGNMENT_CENTER
	_rows.add_theme_constant_override("separation", GAP)
	_rows.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_rows)

	var title := Label.new()
	title.text = tr("ui.play.title")
	title.add_theme_font_size_override("font_size", 42)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_rows.add_child(title)

	# **Two rows, because a bot and a person are two different questions.** One row put the
	# placeholder that says the engine has not answered yet in the same line as the real choices,
	# where it read as an opponent called "asking the engine" -- which is exactly how it was read.
	_bots = _row("ui.play.against_bot")
	_humans = _row("ui.play.against_player")
	_build_opponents()

	for seat in 2:
		var picker := HarvesterPicker.new("ui.play.harvester_%d" % seat, GAP, LABEL, LABEL_WIDTH)
		# Two different Harvesters by default, so the opening is not a mirror match nobody chose.
		picker.select_index(seat)
		picker.chosen.connect(_on_harvester_changed)
		# Centred like every other row. A VBoxContainer stretches its children to the full width,
		# so a bare HBox lands hard against the left edge instead of lining up with the rest.
		_centred(picker)
		_harvesters.append(picker)

	for seat in 2:
		var row := _row("ui.play.bag_%d" % seat)
		var choice := BagChoice.new(GAP, LABEL)
		row.add_child(choice)
		_bags.append(choice)
		_bag_labels.append(row.get_child(0) as Label)

	_address_row = _row("ui.play.address")
	_address = LineEdit.new()
	_address.text = Net.DEFAULT_URL
	_address.custom_minimum_size.x = 380
	_address_row.add_child(_address)

	_status = Label.new()
	_status.add_theme_font_size_override("font_size", 16)
	_status.add_theme_color_override("font_color", LABEL)
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_rows.add_child(_status)
	var buttons := HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_CENTER
	buttons.add_theme_constant_override("separation", GAP)
	_rows.add_child(buttons)
	_chip(buttons, tr("ui.play.start"), _start)
	_chip(buttons, tr("ui.play.back"), cancelled.emit)


## Put a control on its own centred line.
func _centred(control: Control) -> void:
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_child(control)
	_rows.add_child(row)


## One labelled line. Returns the row so the caller adds its own control to it.
func _row(key: String) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", GAP)
	_rows.add_child(row)
	var label := Label.new()
	label.text = tr(key)
	label.add_theme_font_size_override("font_size", 20)
	label.add_theme_color_override("font_color", LABEL)
	label.custom_minimum_size.x = LABEL_WIDTH
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	row.add_child(label)
	return row


## The opponent chips: the bots the server advertised on one row, the three ways it is a person on
## the other.
##
## A policy this server does not have is not drawn at all rather than drawn broken -- there is
## nothing to say about a name nobody sent. Before SERVER_INFO arrives the BOT row alone says so,
## which is "not yet" about the bots rather than about the whole choice; the player row is this
## client's own and is offered immediately, because it never depended on the answer.
func _build_opponents() -> void:
	for row in [_bots, _humans]:
		for child in row.get_children():
			if child is StepChip:
				child.queue_free()
	if _policies.is_empty():
		_locked(_bots, tr("ui.play.connecting"))
	for policy in _policies:
		_chip(_bots, tr("ui.policy.%s" % policy), _choose.bind(policy))
	for record in HUMAN_MODES:
		_chip(_humans, tr(str(record["key"])), _choose.bind(str(record["mode"])))
	if _mode == "" and not _policies.is_empty():
		_mode = _policies[0]


func _choose(mode: String) -> void:
	_mode = mode
	_refresh()


## Which controls make sense for the opponent that is chosen. Only *join* needs an address typed,
## because hosting and a bot are servers this client either launched or was pointed at.
func _refresh() -> void:
	# **Their bag is yours to choose only when the other seat is not a stranger.** A bot's bag is
	# a variable of the experiment and a shared screen's is the person sitting beside you, who is
	# choosing it here; somebody on the network picks their own, and offering to pack it for them
	# would be sending a SET_BAG for a seat this client does not hold.
	var theirs := _mode == SHARED or _mode not in [HOST, JOIN]
	_bags[0].show_faction(_faction_of(0))
	if theirs:
		_bags[1].show_faction(_faction_of(1))
	_bags[1].visible = theirs
	_bag_labels[1].visible = theirs
	_address_row.visible = _mode == JOIN or OS.has_feature("web")
	# Before anything is chosen the line says what is happening rather than pretending a choice was
	# made -- "playing against asking the engine" is a sentence nobody meant, and is what a single
	# row of chips produced.
	_status.text = (tr("ui.play.connecting") if _mode == ""
		else tr("ui.play.chosen").format({"opponent": _label_of(_mode)}))


## What to call an opponent. A policy the server named but nobody wrote a string for shows its raw
## name, which is a missing translation rather than a broken menu -- and is exactly what a policy
## looks like on the day it is registered.
func _label_of(mode: String) -> String:
	for record in HUMAN_MODES:
		if str(record["mode"]) == mode:
			return tr(str(record["key"]))
	var key := "ui.policy.%s" % mode
	var printed := tr(key)
	return mode if printed == key else printed


func _faction_of(seat: int) -> String:
	return _harvesters[seat].faction()


func _harvester_of(seat: int) -> String:
	return _harvesters[seat].harvester()


func _on_harvester_changed(_card_id: String) -> void:
	_refresh()


func _start() -> void:
	if _mode == "":
		return
	var human := _mode in [SHARED, HOST, JOIN]
	start_chosen.emit({
		"mode": _mode,
		"harvesters": PackedStringArray([_harvester_of(0), _harvester_of(1)]),
		# A shared screen holds both seats; every other case holds one, and it is seat 0 unless
		# this client is joining somebody else's game.
		"seats": (PackedInt32Array([0, 1]) if _mode == SHARED
			else PackedInt32Array([1]) if _mode == JOIN else PackedInt32Array([0])),
		"opponent": ({"kind": "human"} if human
			else {"kind": "bot", "policy": _mode, "seat": 1}),
		"bags": [_bags[0].bag(),
			_bags[1].bag() if _bags[1].visible else PackedStringArray()],
		"server": _address.text.strip_edges(),
		"host": _mode == HOST,
	})


func _chip(parent: Control, text: String, handler: Callable) -> void:
	parent.add_child(StepChip.button(text, handler))


## A chip that says what is happening rather than offering a choice -- there is nothing to press
## until the server has said which bots it has.
func _locked(parent: Control, text: String) -> void:
	parent.add_child(StepChip.button(text, func() -> void: pass, false))
