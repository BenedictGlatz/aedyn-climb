## The game itself: every control that renders a position, wired to the socket.
##
## **Lifted out of `main.gd` when the menu landed**, which is the thinning steps 10 and 17 both
## asked for. The split is by KIND, the same cut `cli.gd` was made along: `main.gd` decides WHICH
## screen a run is, this file decides what a game LOOKS like, and neither knows the other's job.
##
## It owns no rule and no state of its own -- it wires the socket to the board and logs what
## arrives, and that is all. Step 9's selection lives in `targeting.gd`, the hand in `hand_bar.gd`,
## step 9a's phase bar in `steps_bar.gd` and step 10's chain in `chain_view.gd` and
## `decision_bar.gd` -- all built here and none reached into afterwards.
class_name TableView
extends Node

## Which seats this client is sitting in. One for an ordinary game; both for a shared screen,
## which is two JOINs down one socket rather than a mode (`app.py` has never been able to tell the
## difference, and this is the client half of that).
var seats: PackedInt32Array = PackedInt32Array([0])

var _board: Board
## The JOINs for this client's seats have gone out. **Awaited rather than assumed**: `Net._send`
## drops anything sent before the socket is open, so anything that has to speak after being seated
## -- a joiner's own loadout -- would otherwise be relying on its signal handler happening to be
## connected second.
signal seated()

var _hud: CanvasLayer
var _hand: HandBar = null
## The other seat's hand -- empty at a real table, drawn in a replay. See `_build`.
var _other_hand: HandBar = null
var _steps: StepsBar = null
var _root_meter: RootMeter = null
var _inspector: Inspector = null
var _piles: PileView = null
var _chain: ChainView = null
var _decision: DecisionBar = null
var _outcome: Outcome = null
var _valve: RefreshValve = null
var _notice: Notice = null
var _bag: BagBuilder = null
var _handover: Handover = null


func _init(board: Board, hud: CanvasLayer, sitting: PackedInt32Array) -> void:
	name = "TableView"
	_board = board
	_hud = hud
	seats = sitting


func _ready() -> void:
	_build()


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
## this one. Both notifications, because the web platform is not the one that decides which of them
## a returning TAB counts as -- and asking twice costs one extra frame, while missing it costs the
## game.
func _notification(what: int) -> void:
	if what != NOTIFICATION_APPLICATION_FOCUS_IN and what != NOTIFICATION_WM_WINDOW_FOCUS_IN:
		return
	if Net.is_open():
		for seat in seats:
			Net.join(seat)


## B packs a Starter Bag; F2 flips the card frame's decoration on and off.
##
## Keys rather than chips in the phase bar, because neither is part of a turn: the server refuses
## a bag the moment anybody has acted, so a permanent button would spend almost the whole game
## being refused, and F2 is a dev convenience so a balance pass can read twenty faces without the
## chrome and put it back without restarting.
func _unhandled_key_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed):
		return
	if event.keycode == KEY_B and _bag != null:
		_bag.open()
		get_viewport().set_input_as_handled()
	elif event.keycode == KEY_F2:
		CardFace.chrome = not CardFace.chrome
		CardTextures.clear()
		_board.redraw()
		get_viewport().set_input_as_handled()


## Put a position on the board with no server at all: `{state, legal, blocked}`, the three parts of
## a STATE message, which is what makes a fixture the same thing the socket would have delivered.
func show_fixture(path: String) -> void:
	var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (raw is Dictionary):
		push_error("could not read a position from %s" % path)
		return
	var fixture: Dictionary = raw
	# One frame, so the board and the HUD have been sized before anything is drawn into them.
	await get_tree().process_frame
	Net.feed(fixture.get("state", {}), fixture.get("legal", []), fixture.get("blocked", []))


## Open the socket and take our seats. Separate from `_build` because a replay and a fixture want
## everything above and no connection at all.
func connect_to(url: String) -> void:
	Net.opened.connect(_on_opened)
	Net.closed.connect(_on_closed)
	Net.server_error.connect(_on_server_error)
	Net.protocol_mismatch.connect(_on_protocol_mismatch)
	if not Net.is_open():
		Net.open(url)
	else:
		_on_opened()


## The hand, the steps bar, and the thing that decides what is selected. Built together because
## neither is any use without the other: a hand with nothing to light is a picture, and a
## targeting layer with nothing but the board can only ever select a card already in play.
##
## **The only places the client speaks to the server are the `action_chosen` lines below.** Each
## carries a `legal` entry the engine itself wrote, so `Net.act` forwards a document rather than
## composing one -- which is what keeps hard rule 1 true of a client that sends actions.
func _build() -> void:
	Net.state_received.connect(_on_state_received)
	Net.state_received.connect(_on_first_state, CONNECT_ONE_SHOT)

	_hand = HandBar.new()
	_hud.add_child(_hand)
	# The other seat's hand, along the top. It draws something only when the document carries that
	# hand -- which a replay does and a live game never does (`view.py` redacts it to a count), so
	# this is one strip that is simply empty at the table. Driven by the socket rather than by the
	# targeting layer: nothing about somebody else's hand depends on what this player selected.
	_other_hand = HandBar.new(true)
	_hud.add_child(_other_hand)
	Net.state_received.connect(_other_hand.watch)
	# **The order these are added is the order they draw in, and the pile browser dims everything
	# added before it.** So the hand goes under -- it is behind the modal and should read that way
	# -- and the things that stay TRUE while a pile is open go over it: your Root, the card you are
	# pointing at, which Step is open, and what is on the chain. A browser that greyed out the card
	# it was opened in order to read would be hiding its own reason for existing.
	_piles = PileView.new()
	_hud.add_child(_piles)
	_root_meter = RootMeter.new()
	_hud.add_child(_root_meter)
	Net.state_received.connect(_root_meter.show_root)
	_inspector = Inspector.new()
	_hud.add_child(_inspector)
	_steps = StepsBar.new()
	# `--press=movement` alongside `--shot`, so what a spent Step looks like -- and that pressing
	# a chip really does send -- can be checked from a terminal. `--press=end_turn` ends the turn.
	_steps.press_on_arrival = Cli.option("--press=", "")
	_hud.add_child(_steps)
	Net.state_received.connect(_steps.show_turn)
	_wire(_steps)
	# Step 10's two halves. The chain is a picture and listens to the socket itself; the decision
	# bar is driven by `targeting.gd` instead, because what lights on the board depends on what is
	# being asked and the two must not disagree for a frame.
	_chain = ChainView.new()
	# `--order=0,1` alongside `--shot`, so that ordering two simultaneous triggers -- the one
	# question answered by clicking a list rather than a chip -- can be driven from a terminal.
	_chain.pick_on_arrival = Cli.option("--order=", "")
	_hud.add_child(_chain)
	Net.state_received.connect(_chain.show_chain)
	_wire(_chain)
	_decision = DecisionBar.new()
	# `--answer=Pass`, or `--answer=0` for the first chip in the row. The decision bar's half of
	# `--press`, and the only way to photograph what a chain looks like after a response.
	_decision.press_on_arrival = Cli.option("--answer=", "")
	_hud.add_child(_decision)
	_wire(_decision)
	# Over everything, and last of the pictures: a game that has ended says so above the board it
	# ended on, which stays visible underneath because that is what a player wants to look at.
	_outcome = Outcome.new()
	_hud.add_child(_outcome)
	Net.state_received.connect(_outcome.show_outcome)
	# The route overlay is added last so its lines draw over the hand rather than under it, and it
	# is handed to the targeting layer rather than found: nothing in this file reaches into it.
	var routes := RouteView.new(_board)
	_hud.add_child(routes)
	# The chips a card is activated from. Over the board like the routes, and driven by the
	# targeting layer, because what they offer depends on what is selected.
	var activations := Activations.new(_board)
	# `--select=<iid> --activate=0` alongside `--shot`: an ACTIVATE is the one action with no tile
	# to aim a gesture at, so pressing its chip is the only way to drive it from a terminal.
	activations.press_on_arrival = Cli.option("--activate=", "")
	_hud.add_child(activations)
	_wire(activations)
	# The refresh valve's chips, beside the market they act on. Driven by the socket rather than by
	# the targeting layer, because a REFRESH depends on nothing the player has selected.
	# `--refresh=1` alongside `--shot`, for the same reason `--activate=` exists.
	_valve = RefreshValve.new(_board)
	_valve.press_on_arrival = Cli.option("--refresh=", "")
	_hud.add_child(_valve)
	Net.state_received.connect(_valve.show_valve)
	_wire(_valve)
	# The browser keeps this much clear on either side, so it stays centred AND stays off the card
	# being read. Asked for rather than assumed: the inspector owns its own size.
	_piles.reserved_right = _inspector.reserved_width()
	# One transient line, for when the player tries something a rule is withholding. Added after
	# the browser so a refusal is readable while a pile is open, and before the routes so an aimed
	# move draws over it rather than under.
	_notice = Notice.new()
	_hud.add_child(_notice)
	# The Starter Bag screen. Over everything, hidden until asked for, and it reaches the socket
	# through `Net.set_loadout` exactly as every other control reaches it through `Net.act`.
	_bag = BagBuilder.new()
	_hud.add_child(_bag)
	_bag.bag_chosen.connect(Net.set_loadout)
	# It watches the socket for its own sake: which faction it packs for is in the state, and a
	# screen that had to be told would need this file to hold the answer between states.
	Net.state_received.connect(_bag.remember)
	# Over even the bag: on a shared screen nothing may be visible while the device changes hands.
	if seats.size() > 1:
		_handover = Handover.new(_board, seats)
		_hud.add_child(_handover)
		Net.state_received.connect(_handover.show_turn)

	var targeting := Targeting.new(_board, _hand, routes, _inspector, _piles, _decision,
		activations, _notice)
	# `--select=p0_harvester` alongside `--shot`, so what a selection lights can be looked at from
	# a terminal. Without it the only way to photograph a highlight is to click one by hand.
	targeting.preselect = Cli.option("--select=", "")
	_wire(targeting)
	add_child(targeting)


## Everything that can send an action sends it the same way, and is transcribed the same way.
func _wire(source: Object) -> void:
	source.action_chosen.connect(Net.act)
	source.action_chosen.connect(WireLog.action)


## Drive the command-line gestures once the board has something on it. Which arguments do what is
## `Gestures.drive`, with the events themselves beside it -- this file only says WHEN.
##
## One shot, on the FIRST state: a gesture that fired on every state would act, be told the new
## board, and act again.
func _on_first_state(state: Dictionary, legal: Array, blocked: Array) -> void:
	# `--bag` alongside `--shot`, the same dev handle as `--select` and `--press`: a screen opened
	# by a key press is one no screenshot can reach.
	#
	# Told the state before being opened on it. This handler is connected long before the bag
	# screen exists, so on the FIRST state it runs before `_bag.remember` does -- and a bag screen
	# opened before it knows which Harvester it is packing for warns and shows nothing, which is
	# what `--bag` did over a fixture.
	if _bag != null and Cli.flag("--bag"):
		_bag.remember(state, legal, blocked)
		_bag.open()
	Gestures.drive(_board, _hand)


func _on_opened() -> void:
	for seat in seats:
		print("net: connected, joining as seat %d" % seat)
		Net.join(seat)
	seated.emit()


func _on_closed(code: int, reason: String) -> void:
	print("net: closed (%d) %s" % [code, reason])


## The reason is a locale key. Step 7 brought the translation build, so it resolves now -- and it
## still goes through `tr()` rather than through a sentence written here, which is the i18n rule.
func _on_server_error(reason: String) -> void:
	push_warning("server refused: %s" % tr(reason))
	if _notice != null:
		_notice.say(tr(reason))


func _on_protocol_mismatch(theirs: String) -> void:
	push_error("protocol mismatch: server speaks %s, client speaks %s"
		% [theirs, Protocol.PROTOCOL_VERSION])


## The transcript. Both halves live in `WireLog`, which says why.
func _on_state_received(state: Dictionary, legal: Array, blocked: Array) -> void:
	WireLog.state(_board, state, legal, blocked)
