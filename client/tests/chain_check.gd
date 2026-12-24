## Run `Chain` over a real chain position and print what the client would draw and offer, as JSON.
##
##     godot --headless --path client --script res://tests/chain_check.gd -- <case.json>
##
## Driven from `engine/tests/test_chain_ui.py`, which supplies the case and checks the answer.
## Same arrangement as `targets_check.gd`, and for the same reason: the case is a real position out
## of the engine, so what is checked is the client reading the engine's own output rather than the
## client agreeing with a hand-written fixture.
##
## The last block is a **probe** rather than a reading of the case: the accumulation rule for
## multi-card answers has no example in the set as it stands, and a rule that only runs on a card
## nobody has written yet is a rule nobody has tested. The synthetic sets below are the `up_to 2`
## shape the schema allows.
extends SceneTree


func _initialize() -> void:
	var path := ""
	for argument in OS.get_cmdline_user_args():
		path = argument
	var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (raw is Dictionary):
		push_error("could not read a case from %s" % path)
		quit(1)
		return

	var case: Dictionary = raw
	var reading := Chain.read(case["state"], case["legal"])
	var answers: Dictionary = reading["answers"]

	var tiles: Array = []
	for tile in answers["tiles"]:
		tiles.append({"x": tile.x, "y": tile.y})
	var sets: Array = []
	for answer in answers["sets"]:
		sets.append(answer["ids"])
	var numbers: Array = []
	for offered in answers["numbers"]:
		numbers.append(offered["value"])
	var orders: Array = []
	for offered in answers["orders"]:
		orders.append(offered["order"])

	print(JSON.stringify({
		"kind": reading["kind"],
		"asked": reading["asked"],
		"resolving": reading["resolving"],
		"links": _flat(reading["links"]),
		"triggers": _flat(reading["triggers"]),
		"pass": not (answers["pass"] as Dictionary).is_empty(),
		"nothing": not (answers["nothing"] as Dictionary).is_empty(),
		"sets": sets,
		"tiles": tiles,
		"numbers": numbers,
		"orders": orders,
		"probe": _probe(),
	}))
	quit(0)


func _flat(frames: Array) -> Array:
	var out: Array = []
	for frame in frames:
		out.append({"card_id": frame["card_id"], "kind": frame["kind"], "mine": frame["mine"]})
	return out


## The rule that decides whether a click sends or waits, on the one shape the First Set does not
## exercise: an answer of one card that a two-card answer extends.
func _probe() -> Dictionary:
	var sets := [{"ids": ["a"], "entry": {"one": true}}, {"ids": ["a", "b"], "entry": {"two": true}}]
	return {
		"single_matches": not Chain.answer_for(sets, ["a"]).is_empty(),
		"single_extendable": Chain.extendable(sets, ["a"]),
		"pair_matches": not Chain.answer_for(sets, ["b", "a"]).is_empty(),
		"pair_extendable": Chain.extendable(sets, ["a", "b"]),
	}
