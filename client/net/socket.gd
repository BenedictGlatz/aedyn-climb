## The connection to the engine, as an autoload named `Net`.
##
## Owns the one `WebSocketPeer`, turns received frames into signals, and sends the four messages a
## client may send. That is the whole job. There is **no rule and no game state here** (CLAUDE.md
## hard rule 1): it does not remember whose turn it is, does not decide whether an action is legal,
## and does not queue anything for later -- a queue would be the first piece of client-side state,
## and the moment it exists somebody starts reasoning about it instead of about the engine.
##
## The engine answers every accepted action with a STATE to **both** seats, so a client learns what
## happened by being told the new state, never by predicting it.
##
## No `class_name`: Godot rejects a global class whose name collides with an autoload, and this is
## registered as `Net` in project.godot.
extends Node

## STATE: the seat's own redacted view, the actions that seat may take right now, and the ones a
## rule is withholding. All three arrive together deliberately -- asking separately would let a
## client render one board and offer actions computed against another, and `blocked` joins them
## for the same reason: it is a statement ABOUT this `legal`, and pairing it with an older one
## would mark a target as withheld that is on offer again.
##
## An empty `legal` is information: it means wait. An empty `blocked` is information too: it
## means nothing was taken away, rather than that nobody looked.
signal state_received(state: Dictionary, legal: Array, blocked: Array)

## ERROR: `reason` is a **locale key**, never a sentence. The server owns no prose.
signal server_error(reason: String)

## SERVER_INFO: what this server can be asked for, sent unprompted the moment the socket opens
## and before anything is asked of it. The menu lists these as opponents, so the client offers
## what EXISTS rather than what somebody typed into GDScript -- and a policy registered in Phase 6
## becomes an opponent with no client change at all.
signal server_info(policies: PackedStringArray)

## SEATS: who is sitting where, sent unprompted alongside SERVER_INFO and again whenever the
## answer changes. One word per seat from `Protocol.SEAT_OCCUPANT_NAMES`. This is what lets the
## lobby stop waiting: presence is a fact about the TABLE, and a board looks the same whether the
## other seat is empty or merely thinking.
signal seats_changed(occupancy: PackedStringArray)

signal opened()
signal closed(code: int, reason: String)

## The server speaks a version we do not. Emitted once, and then the socket closes.
signal protocol_mismatch(theirs: String)

const DEFAULT_URL := "ws://127.0.0.1:8765"

## How much unread traffic the peer will hold, in bytes.
##
## **The default is 64 KB and it is a ring shared by every queued packet, not a per-packet cap.**
## What matters is therefore not how big a STATE is (13 KB at its worst, measured over a full
## greedy game) but how many can pile up before anything drains them -- and a browser gives a
## HIDDEN tab no frames at all, so `_process` stops, `poll()` stops with it, and an entire
## opponent's turn queues up. Past the ring's end a packet is dropped, and the dropped one is
## usually the last: the STATE that says it is your turn now. Both tabs then sit on "opponent's
## turn" waiting for each other, which is a deadlock rather than a delay, and only a reload fixes
## it.
##
## 2 MB is far more than a whole game's traffic, so this is not a tuning knob to revisit. It
## narrows the window; `main.gd`'s resync on focus is what actually closes it, because a client
## that never misses a frame is a promise the transport cannot make.
const INBOUND_BUFFER_BYTES := 2 * 1024 * 1024

## How long a handshake may take before it is abandoned and the peer thrown away.
##
## **A `WebSocketPeer` pointed at a port nobody is listening on does not fail promptly on Windows.**
## It sits in `STATE_CONNECTING` for the better part of a dozen seconds while TCP retries the SYN,
## and only then reports the refusal. Everything in the client that waits for a socket asks
## `is_connecting()` before reopening -- deliberately, so that two loops cannot tear down each
## other's handshake (`server_process.gd` documents the deadlock) -- so one hung attempt occupies
## the entire wait, and a server that finished importing the engine a second later is never knocked
## on again. The client then reports no engine against an engine that is running and listening.
##
## That was the bug behind a Play screen stuck on "asking the engine which bots it has": nothing was
## broken except that the first knock arrived a moment too early and there was never a second one.
##
## A loopback handshake takes milliseconds. Past this it is not slow, it is not happening -- so the
## peer is dropped and the next `open()` gets a fresh one. Nothing is emitted: a connection that
## never opened cannot have closed, and `closed` is what tells a table its game went away.
const HANDSHAKE_SECONDS := 1.5

## Which seat this screen is currently a player OF, or -1 for "whatever arrives".
##
## **Only a shared screen ever sets this.** One client holding both seats is sent two STATE frames
## per position -- one per seat -- and whichever is drained last is the one every listener ends up
## drawing. `broadcast()` returns the seats in order, so without this a shared screen would show
## seat 1's view all game, which is nobody's decision. Naming the seat drops the frame addressed to
## the player who is not looking at the screen right now.
##
## This is configuration and not a rule (the same category as `--seat`): it chooses between two
## documents the engine has already written, and evaluates nothing. Every other case leaves it at
## -1, because a client holding one seat is only ever sent one document per position.
var showing: int = -1

## The policy names the current server advertised, kept from its SERVER_INFO.
##
## **Kept because SERVER_INFO arrives exactly once, when the socket opens.** A screen built later --
## the Play menu, reopened after a game -- would otherwise wait forever for a message that has
## already been and gone, and sit on "asking the engine" against a server that answered long before
## it existed. That was a real bug, and a cache is the fix rather than asking again: the answer
## cannot change while one connection is open.
##
## Cleared on `open` and `close`, because it describes THIS server and a different one may not have
## the same bots.
var policies := PackedStringArray()

## The last SEATS heard, kept for the same reason `policies` is: it arrives when the socket opens,
## which is before a lobby screen exists, and a screen built afterwards would otherwise wait
## forever for a message that has already been delivered.
var seats := PackedStringArray()

var _peer: WebSocketPeer = null
var _last_state: int = WebSocketPeer.STATE_CLOSED
## How long the current handshake has been going. Reset whenever the peer is not shaking hands.
var _handshaking := 0.0


func open(url: String = DEFAULT_URL) -> Error:
	close()
	policies = PackedStringArray()  # a different server may not have the same bots
	seats = PackedStringArray()
	_peer = WebSocketPeer.new()
	# Before `connect_to_url`, which is when the buffers are allocated.
	_peer.inbound_buffer_size = INBOUND_BUFFER_BYTES
	var started: Error = _peer.connect_to_url(url)
	if started != OK:
		push_error("could not start a connection to %s: %d" % [url, started])
		_peer = null
		return started
	# OK only means the handshake began; `opened` fires when the peer actually reaches STATE_OPEN.
	_last_state = WebSocketPeer.STATE_CONNECTING
	_handshaking = 0.0
	return OK


func close() -> void:
	if _peer != null:
		_peer.close()
	_peer = null
	policies = PackedStringArray()
	seats = PackedStringArray()
	_last_state = WebSocketPeer.STATE_CLOSED
	_handshaking = 0.0


func is_open() -> bool:
	return _peer != null and _peer.get_ready_state() == WebSocketPeer.STATE_OPEN


## Is a handshake under way? **Asked by anything that retries a connection**, because `open()`
## throws the current peer away: a caller that reopened on a timer without checking this would
## destroy its own handshake every tick and never connect at all, which is exactly what a slow
## server looks like from the outside.
func is_connecting() -> bool:
	return _peer != null and _peer.get_ready_state() == WebSocketPeer.STATE_CONNECTING


func join(seat: int) -> void:
	_send(Envelope.join_message(seat))


func act(action: Dictionary) -> void:
	_send(Envelope.act_message(action))


## Say what this seat is bringing: its Harvester and the bag packed for it. Refused by the server
## once anybody has acted, and refused by the ENGINE for a Harvester it will not deal or a bag that
## is not ten cards of that Harvester's own faction -- so this sends and waits like everything
## else, and learns the answer as a STATE or an ERROR.
func set_loadout(harvester: String, bag: PackedStringArray, seat: int = -1) -> void:
	_send(Envelope.set_loadout_message(harvester, bag, seat))


## Deal a new game. Refused by the server once anybody has acted, exactly as `set_loadout` is, so
## this sends and waits like everything else and learns the answer as a STATE or an ERROR.
func new_game(harvesters: PackedStringArray, starting_player: int, seed: int,
		opponent: Dictionary) -> void:
	_send(Envelope.new_game_message(harvesters, starting_player, seed, opponent))


## Announce a state that did not come off the wire. **The one way in that is not a socket**, and
## it exists so a position can be put on screen without a server: `--fixture=` renders the Phase 2
## examples, and a position a real game would take twenty turns to reach.
##
## It is here rather than in `main.gd` so that everything downstream -- the board, the hand, the
## steps bar, targeting -- is reached by exactly the path a real STATE takes. A fixture that
## arrived by some other route would be checking a second wiring that no player ever uses.
func feed(state: Dictionary, legal: Array, blocked: Array = []) -> void:
	state_received.emit(state, legal, blocked)


## `WebSocketPeer` is driven by hand -- nothing arrives until `poll()` is called -- so this runs
## every frame rather than on a Timer. A timer would only add latency and a second clock to reason
## about, and `_process` is what the single-threaded web export wants anyway.
func _process(delta: float) -> void:
	if _peer == null:
		return
	_peer.poll()

	var now: int = _peer.get_ready_state()
	if now != _last_state:
		_on_transition(now)
		_last_state = now
	# Checked after the transition, so a handshake that succeeded on this very frame is never
	# thrown away for having taken too long to do it.
	if _peer != null and _abandon_stale_handshake(delta):
		return

	# Drain EVERY packet, not one per frame. A single accepted action broadcasts to both seats, so
	# a hotseat connection holding both receives two STATE frames back to back; reading one per
	# frame looks fine for a whole game and then quietly falls a state behind.
	while _peer != null and _peer.get_available_packet_count() > 0:
		_receive(_peer.get_packet().get_string_from_utf8())


## Drop a handshake that is not going to finish. See `HANDSHAKE_SECONDS`. Returns whether the peer
## was thrown away, because the caller must not go on to read packets off it.
func _abandon_stale_handshake(delta: float) -> bool:
	if _peer.get_ready_state() != WebSocketPeer.STATE_CONNECTING:
		_handshaking = 0.0
		return false
	_handshaking += delta
	if _handshaking < HANDSHAKE_SECONDS:
		return false
	_peer.close()
	_peer = null
	_last_state = WebSocketPeer.STATE_CLOSED
	_handshaking = 0.0
	return true


func _on_transition(now: int) -> void:
	match now:
		WebSocketPeer.STATE_OPEN:
			opened.emit()
		WebSocketPeer.STATE_CLOSED:
			var code: int = _peer.get_close_code()
			var reason: String = _peer.get_close_reason()
			_peer = null
			closed.emit(code, reason)


func _receive(text: String) -> void:
	var frame: Dictionary = Envelope.unwrap(text)
	if frame.is_empty():
		push_warning("dropped a frame that is not a protocol envelope")
		return
	if not Envelope.version_matches(frame):
		var theirs: String = str(frame.get("protocol_version", ""))
		protocol_mismatch.emit(theirs)
		close()
		return
	_dispatch(frame.get("message", {}))


func _dispatch(message: Dictionary) -> void:
	var kind: String = str(message.get("type", ""))
	# Compared against the generated names, never a "STATE" literal: protocol.gd exists so that
	# the wire words live in exactly one place.
	match kind:
		Protocol.MESSAGE_TYPE_NAMES[Protocol.MessageType.STATE]:
			var state: Dictionary = message.get("state", {})
			if showing >= 0 and int(state.get("perspective", showing)) != showing:
				return  # the same position, told to the seat that is not at the screen
			state_received.emit(state, message.get("legal", []), message.get("blocked", []))
		Protocol.MESSAGE_TYPE_NAMES[Protocol.MessageType.SERVER_INFO]:
			var names := PackedStringArray()
			for policy in message.get("policies", []):
				names.append(str(policy))
			policies = names
			server_info.emit(names)
		Protocol.MESSAGE_TYPE_NAMES[Protocol.MessageType.SEATS]:
			var occupancy := PackedStringArray()
			for word in message.get("seats", []):
				occupancy.append(str(word))
			seats = occupancy
			seats_changed.emit(occupancy)
		Protocol.MESSAGE_TYPE_NAMES[Protocol.MessageType.ERROR]:
			server_error.emit(str(message.get("reason", "")))
		_:
			push_warning("unexpected message type from the server: %s" % kind)


func _send(message: Dictionary) -> void:
	# Refuse loudly rather than queueing. See the class docstring.
	if not is_open():
		push_warning("not connected; dropped a %s" % message.get("type", "?"))
		return
	_peer.send_text(JSON.stringify(Envelope.wrap(message)))
