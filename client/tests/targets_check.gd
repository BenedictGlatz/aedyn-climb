## Run `Targets` over a real `legal` list and print what it lit, as JSON.
##
##     godot --headless --path client --script res://tests/targets_check.gd -- <case.json>
##
## Driven from `engine/tests/test_targeting.py`, which supplies the case and checks the answer.
## The point is that the check is done against the ENGINE's own output: the fixture is a state and
## a `legal` list produced by `Session`, not a hand-written one, so a change to what the engine
## offers reaches this file the way it reaches a client.
##
## A SceneTree script rather than a scene, because nothing here draws: `targets.gd` is the one part
## of step 9 that is pure data, and it is worth testing exactly because everything else about
## targeting can only be checked by looking at a picture.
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

	var answer := {"actors": Targets.actors(legal).keys()}
	for iid in case["selections"]:
		var tiles: Array = []
		var offered := Targets.for_actor(legal, state, str(iid))
		for tile in offered:
			# `n` is how many distinguishable actions land on that square. One is a release that
			# sends; more is a release that has to ASK, which is step 9b's whole open question.
			tiles.append({"x": tile.x, "y": tile.y, "n": (offered[tile] as Array).size()})
		answer[iid] = tiles

	# stdout, because that is what a subprocess can read. Nothing else is printed.
	print(JSON.stringify(answer))
	quit(0)
