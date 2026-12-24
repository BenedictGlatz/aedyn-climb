## Choose a game: who you are playing, and what each seat starts with.
##
## **Nothing here is a rule.** The Harvesters come from the generated card bundle, which the ENGINE
## computed (`setup.playable_harvesters`); the opponents come from `SERVER_INFO`, which the server
## read off `bots.POLICIES`; the bags come from `BagPresets` and `Cards.default_bag`. So what may be
## chosen is always somebody else's answer, looked up -- which is what makes the Phase 6 agent
## appear here by being registered, and Q27's wider starter pool appear without this file changing.
##
## **A seat is one column, not four rows.** This screen used to ask its questions as a stack of
## labelled lines -- opponent, your Harvester, their Harvester, your bag, their bag -- which put the
## two halves of one seat's start at opposite ends of the screen and let a player set a Mountain
## Harvester against a Valley bag. `BagChoice` is now the whole of one seat's start.
##
## The seed is deliberately not on screen: a player picking a number is picking nothing they can
## reason about, and the server writes down whichever one it used (hard rule 3).
class_name PlayMenu
extends Control

## Everything a game needs, as `{harvesters, seat, seats, opponent, bags, server}`. `main.gd` takes
## it to the socket; this screen never sends anything itself.
signal start_chosen(setup: Dictionary)
signal cancelled()

## Go and pack a bag for this landscape, then come back here. The bag screen is where bags are
## made, and a play screen that grew its own copy of one would be two editors writing one file.
signal bag_wanted(faction: String)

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

const TITLE_SIZE := 46
const HEADING_SIZE := 15

var _policies := PackedStringArray()
var _opponents: OpponentRow
var _seats: Array[BagChoice] = []
var _their_column: Control
var _footer: PlayFooter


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
	draw_rect(Rect2(Vector2.ZERO, size), Palette.GROUND)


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


## Read the kept bags again. Called by `main.gd` when a player comes back from the bag screen, so a
## bag they have just packed is on the list they were sent away from.
func reload_bags() -> void:
	for seat in _seats:
		seat.reload()


## Told which policies this server has. Until this arrives the bot row says so rather than standing
## empty, because "not yet" is a different thing from "this server has no bots".
func _learn_policies(policies: PackedStringArray) -> void:
	_policies = policies
	_build_opponents()
	_refresh()


# --- the screen -----------------------------------------------------------------------------

func _build() -> void:
	var margin := MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_%s" % side, int(Palette.PAD) * 2)
	add_child(margin)

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", int(Palette.PAD))
	margin.add_child(column)

	column.add_child(_masthead())
	_heading(column, "ui.play.opponent")
	_opponents = OpponentRow.new()
	_opponents.chosen.connect(_choose)
	column.add_child(_opponents)
	_build_opponents()

	var seats := HBoxContainer.new()
	seats.add_theme_constant_override("separation", int(Palette.PAD) * 2)
	seats.size_flags_vertical = Control.SIZE_EXPAND_FILL
	column.add_child(seats)
	seats.add_child(_seat_column(0))
	_their_column = _seat_column(1)
	seats.add_child(_their_column)
	# Two different Harvesters by default, so the opening is not a mirror match nobody chose.
	for index in _seats.size():
		_seats[index].select_index(index)
		_seats[index].chosen.connect(_refresh)

	# The address, the two buttons and the line that says what is happening -- including whether
	# there is an engine at all, which this screen used to assume rather than check.
	_footer = PlayFooter.new()
	_footer.deal_pressed.connect(_start)
	_footer.back_pressed.connect(cancelled.emit)
	# The engine started answering, or stopped: either way the opponent row is drawing the wrong
	# thing, because "no engine" and "not yet" are different rows.
	_footer.engine_changed.connect(func() -> void:
		_build_opponents()
		_refresh())
	column.add_child(_footer)


## The title, and the way to the bag screen. `Manage bags` rather than a `+` on one seat's column,
## because the bag screen is not per-seat: it writes one store that both columns read.
func _masthead() -> Control:
	var row := HBoxContainer.new()
	var stack := VBoxContainer.new()
	stack.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(stack)

	var eyebrow := Label.new()
	eyebrow.text = tr("ui.menu.title").to_upper()
	eyebrow.add_theme_font_size_override("font_size", HEADING_SIZE)
	eyebrow.add_theme_color_override("font_color", Palette.ACCENT)
	stack.add_child(eyebrow)

	var title := Label.new()
	title.text = tr("ui.play.title")
	title.add_theme_font_size_override("font_size", TITLE_SIZE)
	title.add_theme_color_override("font_color", Palette.INK)
	stack.add_child(title)

	row.add_child(Pill.button(tr("ui.play.manage_bags"), _manage, false, Pill.MUTED))
	return row


## One seat: its heading and its whole start. Kept in `_seats` in seat order, which is the order
## `harvesters` and `bags` travel in on the wire.
func _seat_column(seat: int) -> Control:
	var column := VBoxContainer.new()
	column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	# Takes the height it is given rather than the height its list wants: the deck list scrolls
	# inside `BagChoice`, and a column that grew to fit it pushed the footer off the screen.
	column.size_flags_vertical = Control.SIZE_EXPAND_FILL
	column.add_theme_constant_override("separation", int(Palette.GAP))
	_heading(column, "ui.play.bag_%d" % seat)
	var choice := BagChoice.new()
	column.add_child(choice)
	_seats.append(choice)
	return column


## Redraw the chips. Hosting needs a server this client can start, which a browser cannot do, so
## on the web that mode is offered dead rather than dropped -- see `OpponentRow.show_opponents`.
func _build_opponents() -> void:
	var unavailable := PackedStringArray()
	if not ServerProcess.available():
		unavailable.append(HOST)
	# The dead chip says WHY there are no bots, once there is a why. Before that it says "not yet",
	# which is `OpponentRow`'s own default.
	_opponents.show_opponents(_policies, HUMAN_MODES, unavailable,
		"" if _footer == null else _footer.engine_note())


func _choose(_mode: String) -> void:
	_refresh()


## Which controls make sense for the opponent that is chosen. Only *join* needs an address typed,
## because hosting and a bot are servers this client either launched or was pointed at.
func _refresh() -> void:
	# **Their start is yours to choose only when the other seat is not a stranger.** A bot's bag is
	# a variable of the experiment and a shared screen's is the person sitting beside you, who is
	# choosing it here; somebody on the network picks their own, and offering to pack it for them
	# would be sending a SET_LOADOUT for a seat this client does not hold.
	var mode := _opponents.mode()
	_their_column.visible = mode == SHARED or mode not in [HOST, JOIN]
	_footer.show_address(mode == JOIN)
	# Before anything is chosen the line says what is happening rather than pretending a choice was
	# made -- "playing against asking the engine" is a sentence nobody meant.
	if mode == "":
		_footer.say(tr("ui.play.connecting"))
	elif _their_column.visible:
		_footer.say(tr("ui.play.chosen").format({"opponent": _label_of(mode)}))
	elif mode == HOST:
		# A truer sentence for a host than "their bag comes over the network": the point is that
		# the person who joins brings a whole start, Harvester and all.
		_footer.say(tr("ui.play.host_note"))
	else:
		_footer.say(tr("ui.play.theirs_remote"))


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


func _manage() -> void:
	bag_wanted.emit(_seats[0].faction())


func _start() -> void:
	var mode := _opponents.mode()
	if mode == "":
		# **Say so rather than swallowing the press.** Nothing is chosen only when no bot has been
		# offered yet, which is exactly when a player is most likely to press Deal and conclude the
		# whole screen is broken -- which is what it looked like.
		_footer.say(tr("ui.play.pick_opponent"))
		return
	var human := mode in [SHARED, HOST, JOIN]
	start_chosen.emit({
		"mode": mode,
		"harvesters": PackedStringArray([_seats[0].harvester(), _seats[1].harvester()]),
		# A shared screen holds both seats; every other case holds one, and it is seat 0 unless
		# this client is joining somebody else's game.
		"seats": (PackedInt32Array([0, 1]) if mode == SHARED
			else PackedInt32Array([1]) if mode == JOIN else PackedInt32Array([0])),
		"opponent": ({"kind": "human"} if human
			else {"kind": "bot", "policy": mode, "seat": 1}),
		"bags": [_seats[0].bag(),
			_seats[1].bag() if _their_column.visible else PackedStringArray()],
		"server": _footer.address(),
		"host": mode == HOST,
	})


func _heading(parent: Control, key: String) -> void:
	var label := Label.new()
	label.text = tr(key).to_upper()
	label.add_theme_font_size_override("font_size", HEADING_SIZE)
	label.add_theme_color_override("font_color", Palette.INK_FAINT)
	parent.add_child(label)
