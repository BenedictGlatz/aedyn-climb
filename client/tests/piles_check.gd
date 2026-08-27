## Ask the client which piles it can open, and what it would show in them. Prints JSON.
##
##     godot --headless --path client --script res://tests/piles_check.gd -- <case.json>
##
## Driven from `engine/tests/test_piles.py`, the same arrangement as `steps_check.gd` and
## `market_check.gd`: the states come out of a real `Session` view, so the redaction under test is
## the engine's own rather than one written into the case by hand.
##
## The claim is a **redaction** one and that is why it is worth a check of its own: a pile browser
## is the first thing in this client that could show a card the seat may not see. It cannot, and
## the reason is structural rather than careful -- `Targets.pile_contents` returns what the state
## sent, a hidden pile arrives as `{hidden, count}` with no ids in it, and the instances behind it
## are not in the map either. There is no list of forbidden zone names anywhere to get wrong.
extends SceneTree

const ZONES := ["drained", "decay", "observation_decay", "deck", "hand"]


func _initialize() -> void:
	var path := ""
	for argument in OS.get_cmdline_user_args():
		path = argument
	var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (raw is Dictionary):
		push_error("could not read a case from %s" % path)
		quit(1)
		return

	var answers: Array = []
	for case in (raw as Dictionary)["cases"]:
		var found: Dictionary = {}
		for seat in [0, 1]:
			for zone in ZONES:
				# The ids, so the test can compare them against the wire rather than only
				# counting them -- a browser showing the right NUMBER of wrong cards would pass a
				# count.
				found["%s:%d" % [zone, seat]] = Targets.pile_contents(case["state"], zone, seat)
		answers.append(found)

	print(JSON.stringify({"answers": answers}))
	quit(0)
