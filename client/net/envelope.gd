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
	return {
		"type": Protocol.MESSAGE_TYPE_NAMES[Protocol.MessageType.ACT],
		"action": whole_numbers(action),
	}


## Pack a Starter Bag, before the game begins. A list of card ids, in the order they are packed --
## the order is what the seed shuffles, so it is part of the game rather than a presentation
## detail. The engine decides whether the bag is allowed and the server relays its answer; nothing
## here knows what a bag may hold.
static func set_bag_message(bag: PackedStringArray) -> Dictionary:
	return {
		"type": Protocol.MESSAGE_TYPE_NAMES[Protocol.MessageType.SET_BAG],
		"bag": Array(bag),
	}


## Deal a new game with a setup the player chose. Added with protocol 2.8, because the client grew
## a menu and the setup stopped being a server command line.
##
## `seed` of 0 means "you pick one" and is sent as null, which is the schema's own way of saying
## it -- a client that invented a random number here would be inventing part of the game.
## `opponent` is `{kind, policy, seat}`; nothing here knows what a policy is beyond a name the
## server advertised, which is the whole reason the names travel rather than being listed in
## GDScript.
static func new_game_message(harvesters: PackedStringArray, starting_player: int, seed: int,
		opponent: Dictionary) -> Dictionary:
	var message := {
		"type": Protocol.MESSAGE_TYPE_NAMES[Protocol.MessageType.NEW_GAME],
		"harvesters": Array(harvesters),
		"starting_player": starting_player,
		"opponent": opponent,
	}
	if seed > 0:
		message["seed"] = seed
	return message


## Put the integers back. **Every number Godot parses out of JSON is a float**, and JSON has no
## way to say otherwise -- so an action that arrived from the engine as `"player": 0` is sent back
## as `"player": 0.0` unless something converts it, and the far side then indexes a list with a
## float. That is not a hypothetical: it is what the first action this client ever sent did.
##
## Safe as a blanket rule because **the protocol has no fractional numbers at all** -- seats,
## tiles, costs, indices and counts are whole, and a value with a fraction is left alone anyway.
## It lives here rather than at the call site because every action type is about to need it, and a
## per-action fix is one that step 11 gets to forget about a tile coordinate.
static func whole_numbers(value: Variant) -> Variant:
	if value is float:
		return int(value) if value == floor(value) else value
	if value is Dictionary:
		var out: Dictionary = {}
		for key in value:
			out[key] = whole_numbers(value[key])
		return out
	if value is Array:
		var out: Array = []
		for item in value:
			out.append(whole_numbers(item))
		return out
	return value
