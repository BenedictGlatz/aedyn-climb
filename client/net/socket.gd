## The connection to the engine, as an autoload named `Net`.
##
## Owns the one `WebSocketPeer`, turns received frames into signals, and sends the two messages a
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

var _peer: WebSocketPeer = null
var _last_state: int = WebSocketPeer.STATE_CLOSED


func open(url: String = DEFAULT_URL) -> Error:
	close()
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
	return OK


func close() -> void:
	if _peer != null:
		_peer.close()
	_peer = null
	_last_state = WebSocketPeer.STATE_CLOSED


func is_open() -> bool:
	return _peer != null and _peer.get_ready_state() == WebSocketPeer.STATE_OPEN


func join(seat: int) -> void:
	_send(Envelope.join_message(seat))


func act(action: Dictionary) -> void:
	_send(Envelope.act_message(action))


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
func _process(_delta: float) -> void:
	if _peer == null:
		return
	_peer.poll()

	var now: int = _peer.get_ready_state()
	if now != _last_state:
		_on_transition(now)
		_last_state = now

	# Drain EVERY packet, not one per frame. A single accepted action broadcasts to both seats, so
	# a hotseat connection holding both receives two STATE frames back to back; reading one per
	# frame looks fine for a whole game and then quietly falls a state behind.
	while _peer != null and _peer.get_available_packet_count() > 0:
		_receive(_peer.get_packet().get_string_from_utf8())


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
			state_received.emit(message.get("state", {}), message.get("legal", []),
					message.get("blocked", []))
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
