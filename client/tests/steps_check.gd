## Run `Steps` over real states and print what the bar would show, as JSON.
##
##     godot --headless --path client --script res://tests/steps_check.gd -- <case.json>
##
## Driven from `engine/tests/test_steps.py`, which supplies the cases and checks the answers. Same
## arrangement as `targets_check.gd`, and for the same reason: the states and `legal` lists come
## out of a real `Session`, so a change to what the engine offers reaches this file the way it
## reaches a client rather than being hand-written into agreement.
##
## `steps.gd` is the one part of the bar that is data rather than a picture, which makes it the
## one part a test can hold. Whether a chip is drawn amber is a screenshot's business.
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

	var answers: Array = []
	for case in (raw as Dictionary)["cases"]:
		var reading := Steps.read(case["state"], case["legal"])
		# The `legal` entries themselves are not compared -- the test checks WHICH actions the bar
		# found, and that they are the engine's own is true by construction.
		answers.append({
			"turn": reading["turn"],
			"phase": reading["phase"],
			"yours": reading["yours"],
			"acting": reading["acting"],
			"steps": reading["steps"],
			"begin_step": (reading["begin_step"] as Dictionary).keys(),
			"end_turn": not (reading["end_turn"] as Dictionary).is_empty(),
		})

	# stdout, because that is what a subprocess can read. Nothing else is printed.
	print(JSON.stringify({"answers": answers}))
	quit(0)
