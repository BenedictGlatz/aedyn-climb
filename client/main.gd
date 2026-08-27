## The root scene: connect, join, and hand every state to the board.
##
## Thin on purpose. It owns no rule and no state of its own -- it wires the socket to the board and
## logs what arrives, and that is all. Step 9's selection lives in `targeting.gd`, the hand in
## `hand_bar.gd`, step 9a's phase bar in `steps_bar.gd` and step 10's chain in `chain_view.gd` and
## `decision_bar.gd` -- all built here and none reached into afterwards.
##
## **The command line lives in `cli.gd`**, which is where the arguments are documented and where a
## reader looking for "how do I run this" should go. This file says only WHEN each handle fires.
extends Node3D

## Which seat this client sits in. Step 11 turns this into two JOINs down one socket for hotseat;
## until then it is one seat, with a command-line override for looking at the other.
@export var seat: int = 0

@onready var _board: Board = $Board

var _gallery: CardGallery = null
var _page := 0
var _hand: HandBar = null
var _steps: StepsBar = null
var _root_meter: RootMeter = null
var _inspector: Inspector = null
var _piles: PileView = null
var _chain: ChainView = null
var _decision: DecisionBar = null
var _outcome: Outcome = null
var _valve: RefreshValve = null
var _notice: Notice = null


func _ready() -> void:
	seat = int(Cli.option("--seat=", str(seat)))
	CardFace.chrome = not Cli.flag("--plain-cards")

	var shot := Cli.option("--shot=", "")
	if Cli.flag("--gallery"):
		# A gallery renders the card set and nothing else. Opening a socket here would make the
		# one check that needs no server depend on one being up.
		_open_gallery(int(Cli.option("--page=", "1")) - 1)
		if shot != "":
			Cli.capture(self, shot)
		return

	_build_table()

	var fixture := Cli.option("--fixture=", "")
	if fixture != "":
		# A position from a file, with no server at all. `{state, legal, blocked}` -- the three
		# parts of a STATE message, which is what makes it the same thing the socket would have
		# delivered.
		_show_fixture(fixture)
		if shot != "":
			Cli.capture(self, shot)
		return

	Net.opened.connect(_on_opened)
	Net.closed.connect(_on_closed)
	Net.server_error.connect(_on_server_error)
	Net.protocol_mismatch.connect(_on_protocol_mismatch)
	Net.state_received.connect(_on_state_received)
	Net.state_received.connect(_on_first_state, CONNECT_ONE_SHOT)
	# `--server=` so a second server can be run beside a first one. Step 13 is two machines, and
	# in the meantime it is how a test game runs without taking the port off a game in progress.
	Net.open(Cli.option("--server=", Net.DEFAULT_URL))

	if shot != "":
		Cli.capture(self, shot)


## Ask for the current state again whenever this window is given focus back.
##
## **A client learns only by being told, so one missed STATE is a game that stops.** The frame that
## says *it is your turn now* is exactly the one a hidden tab is likeliest to drop (see
## `INBOUND_BUFFER_BYTES`), and when it goes both seats sit waiting for each other. Nothing in the
## client can notice that: a stale board and an ordinary opponent's turn are the same picture.
##
## So it does not try to notice. Coming back to the window is the cue, because that is when a
## player is about to act on what they can see, and it costs one frame of traffic.
##
## **The resync is a second JOIN, and no protocol change**: `Session._join` records the seat and
## replies with the current state, so joining a seat you already hold is a request to be told where
## things stand. `test_server_session.py` pins that, since it is now something the client depends
## on rather than an accident of the implementation.
##
## Not a poll and not a heartbeat: both would hide the next bug of this kind instead of ending
## this one, and a client that re-asks on a timer stops being a client that is told.
## Both notifications, because the web platform is not the one that decides which of them a
## returning TAB counts as -- and asking twice costs one extra frame, while missing it costs the
## game. `Net.is_open()` is what makes it safe to be called at startup and while disconnected.
func _notification(what: int) -> void:
	if what != NOTIFICATION_APPLICATION_FOCUS_IN and what != NOTIFICATION_WM_WINDOW_FOCUS_IN:
		return
	if Net.is_open():
		Net.join(seat)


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
## **The only places the client speaks to the server are the `action_chosen` lines below.** Each
## carries a `legal` entry the engine itself wrote, so `Net.act` forwards a document rather than
## composing one -- which is what keeps hard rule 1 true of a client that sends actions.
func _build_table() -> void:
	_hand = HandBar.new()
	$HUD.add_child(_hand)
	# **The order these are added is the order they draw in, and the pile browser dims everything
	# added before it.** So the hand goes under -- it is behind the modal and should read that way
	# -- and the things that stay TRUE while a pile is open go over it: your Root, the card you are
	# pointing at, which Step is open, and what is on the chain. A browser that greyed out the card
	# it was opened in order to read would be hiding its own reason for existing.
	_piles = PileView.new()
	$HUD.add_child(_piles)
	_root_meter = RootMeter.new()
	$HUD.add_child(_root_meter)
	Net.state_received.connect(_root_meter.show_root)
	_inspector = Inspector.new()
	$HUD.add_child(_inspector)
	_steps = StepsBar.new()
	# `--press=movement` alongside `--shot`, so what a spent Step looks like -- and that pressing
	# a chip really does send -- can be checked from a terminal. `--press=end_turn` ends the turn.
	_steps.press_on_arrival = Cli.option("--press=", "")
	$HUD.add_child(_steps)
	Net.state_received.connect(_steps.show_turn)
	_steps.action_chosen.connect(Net.act)
	_steps.action_chosen.connect(_log_action)
	# Step 10's two halves. The chain is a picture and listens to the socket itself; the decision
	# bar is driven by `targeting.gd` instead, because what lights on the board depends on what is
	# being asked and the two must not disagree for a frame.
	_chain = ChainView.new()
	# `--order=0,1` alongside `--shot`, so that ordering two simultaneous triggers -- the one
	# question answered by clicking a list rather than a chip -- can be driven from a terminal.
	_chain.pick_on_arrival = Cli.option("--order=", "")
	$HUD.add_child(_chain)
	Net.state_received.connect(_chain.show_chain)
	_chain.action_chosen.connect(Net.act)
	_chain.action_chosen.connect(_log_action)
	_decision = DecisionBar.new()
	# `--answer=Pass`, or `--answer=0` for the first chip in the row. The decision bar's half of
	# `--press`, and the only way to photograph what a chain looks like after a response.
	_decision.press_on_arrival = Cli.option("--answer=", "")
	$HUD.add_child(_decision)
	_decision.action_chosen.connect(Net.act)
	_decision.action_chosen.connect(_log_action)
	# Over everything, and last of the pictures: a game that has ended says so above the board it
	# ended on, which stays visible underneath because that is what a player wants to look at.
	_outcome = Outcome.new()
	$HUD.add_child(_outcome)
	Net.state_received.connect(_outcome.show_outcome)
	# The route overlay is added last so its lines draw over the hand rather than under it, and it
	# is handed to the targeting layer rather than found: nothing in this file reaches into it.
	var routes := RouteView.new(_board)
	$HUD.add_child(routes)
	# The chips a card is activated from. Over the board like the routes, and driven by the
	# targeting layer, because what they offer depends on what is selected.
	var activations := Activations.new(_board)
	# `--select=<iid> --activate=0` alongside `--shot`: an ACTIVATE is the one action with no tile
	# to aim a gesture at, so pressing its chip is the only way to drive it from a terminal.
	activations.press_on_arrival = Cli.option("--activate=", "")
	$HUD.add_child(activations)
	activations.action_chosen.connect(Net.act)
	activations.action_chosen.connect(_log_action)
	# The refresh valve's chips, beside the market they act on. Driven by the socket rather than by
	# the targeting layer, because a REFRESH depends on nothing the player has selected.
	# `--refresh=1` alongside `--shot`, for the same reason `--activate=` exists.
	_valve = RefreshValve.new(_board)
	_valve.press_on_arrival = Cli.option("--refresh=", "")
	$HUD.add_child(_valve)
	Net.state_received.connect(_valve.show_valve)
	_valve.action_chosen.connect(Net.act)
	_valve.action_chosen.connect(_log_action)
	# The browser keeps this much clear on either side, so it stays centred AND stays off the card
	# being read. Asked for rather than assumed: the inspector owns its own size.
	_piles.reserved_right = _inspector.reserved_width()
	# One transient line, for when the player tries something a rule is withholding. Added after
	# the browser so a refusal is readable while a pile is open, and before the routes so an aimed
	# move draws over it rather than under.
	_notice = Notice.new()
	$HUD.add_child(_notice)
	var targeting := Targeting.new(_board, _hand, routes, _inspector, _piles, _decision,
		activations, _notice)
	# `--select=p0_harvester` alongside `--shot`, so what a selection lights can be looked at from
	# a terminal. Without it the only way to photograph a highlight is to click one by hand.
	targeting.preselect = Cli.option("--select=", "")
	targeting.action_chosen.connect(Net.act)
	targeting.action_chosen.connect(_log_action)
	add_child(targeting)


## Every action the client sends, printed. The counterpart of the STATE line below: with both, a
## terminal run reads as the conversation it is, and a gesture that sends the wrong thing is
## visible without a debugger. It is also the only way `--fixture` can show what a click did,
## there being no socket to watch.
func _log_action(entry: Dictionary) -> void:
	print("ACT: ", JSON.stringify(entry.get("action", {})))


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
	var one := Cli.option("--card=", "")
	if one != "":
		_gallery.show_one(one)
	else:
		_gallery.show_page(_page)


## Drive the command-line gestures once the board has something on it. Which arguments do what is
## `Gestures.drive`, with the events themselves beside it -- this file only says WHEN.
##
## One shot, on the FIRST state: a gesture that fired on every state would act, be told the new
## board, and act again.
func _on_first_state(_state: Dictionary, _legal: Array, _blocked: Array) -> void:
	Gestures.drive(_board, _hand)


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
	Net.feed(fixture.get("state", {}), fixture.get("legal", []),
		fixture.get("blocked", []))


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


func _on_state_received(state: Dictionary, legal: Array, blocked: Array) -> void:
	print("STATE: perspective=%s turn=%s instances=%d legal=%d blocked=%d" % [
		str(state.get("perspective")),
		str(state.get("turn")),
		state.get("instances", {}).size(),
		legal.size(),
		blocked.size(),
	])
	# The board's occupancy, in the form the ASCII renderer can be compared against by eye.
	for line in _board.debug_grid_lines(state):
		print("  ", line)
