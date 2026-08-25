## The wire format, and nothing else.
##
## Every frame in either direction is `{protocol_version, message}` -- the version rides on each
## frame rather than being agreed once at connect, so a server that changes underneath a running
## client is caught on the next message instead of never.
##
## Split out from `socket.gd` so the shape of a frame can be read (and got wrong) in one small
## place that owns no connection and no state. Per CLAUDE.md hard rule 1 there is no rule here:
## this builds and unpacks envelopes, and never looks inside an action or a state.
class_name Envelope
extends RefCounted


## Wrap a message for sending. The version is always ours, because we only ever send what we speak.
static func wrap(message: Dictionary) -> Dictionary:
	return {"protocol_version": Protocol.PROTOCOL_VERSION, "message": message}


## Parse a received frame. Returns an empty Dictionary for anything that is not a well-formed
## envelope, so callers branch on `is_empty()` rather than on three separate null checks.
static func unwrap(text: String) -> Dictionary:
	var parsed: Variant = JSON.parse_string(text)
	if not (parsed is Dictionary):
		return {}  # JSON.parse_string returns null on malformed input
	var frame: Dictionary = parsed
	if not (frame.get("message") is Dictionary):
		return {}
	return frame


## Does this frame claim our protocol version? Checked before anything reads the message, because
## half-decoding a foreign protocol is exactly what the version field exists to prevent.
static func version_matches(frame: Dictionary) -> bool:
	return frame.get("protocol_version") == Protocol.PROTOCOL_VERSION


## What type of message a frame carries, as a wire string. Empty when it says nothing.
static func message_type(frame: Dictionary) -> String:
	var message: Dictionary = frame.get("message", {})
	return str(message.get("type", ""))


static func join_message(seat: int) -> Dictionary:
	return {"type": Protocol.MESSAGE_TYPE_NAMES[Protocol.MessageType.JOIN], "seat": seat}


static func act_message(action: Dictionary) -> Dictionary:
	return {"type": Protocol.MESSAGE_TYPE_NAMES[Protocol.MessageType.ACT], "action": action}
