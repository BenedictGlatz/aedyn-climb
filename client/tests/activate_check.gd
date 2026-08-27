## Print the chips a selected card would offer, as JSON -- the labels, without drawing them.
##
##     godot --headless --path client --script res://tests/activate_check.gd -- <case.json>
##
## Driven from `engine/tests/test_activations.py`. It reads `offered_effects.gd` and never
## `activations.gd`, which is the whole reason the two are separate files: the picture names the
## `Cards` autoload, and a script naming an autoload cannot be LOADED by a `--script` run at all.
##
## An ACTIVATE is the one action that names no
## square, so there is nothing for `targets.gd` to light and nothing a tile-based check can hold;
## what CAN go wrong is the label, and it can go wrong silently. `effect_index` numbers the card's
## effects and the bundle's `rows` are written in that order, so a chip quoting the wrong row is a
## player exhausting a card for something it does not do.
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
	var state: Dictionary = case["state"]
	var legal: Array = case["legal"]
	# The bundle is read here rather than through the `Cards` autoload, which a `--script` run does
	# not load. That is also why `label` takes rows: a label is a function of data, and only
	# PLACING a chip needs a board.
	var bundle: Dictionary = JSON.parse_string(
		FileAccess.get_file_as_string("res://cards/card_data.json"))

	var answer: Dictionary = {}
	for iid in case["cards"]:
		var card_id := str((state["instances"][iid] as Dictionary).get("card_id", ""))
		var rows: Array = (bundle["cards"][card_id] as Dictionary).get("rows", [])
		var labels: Array = []
		for entry in OfferedEffects.for_card(str(iid), legal):
			var index := int(entry["action"]["effect_index"])
			labels.append({"effect_index": index, "label": OfferedEffects.label(rows, index)})
		answer[iid] = labels

	print(JSON.stringify(answer))
	quit(0)
