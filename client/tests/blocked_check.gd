## Run the client's reading of `blocked` over real states and print what it found, as JSON.
##
##     godot --headless --path client --script res://tests/blocked_check.gd -- <case.json>
##
## Driven from `engine/tests/test_blocked_ui.py`, the same arrangement as `market_check.gd` and
## `targets_check.gd`: the states, `legal` and `blocked` all come out of a real `Session`, so a
## change to what the engine withholds reaches this file the way it reaches a client.
##
## Two sentences are under test, and they are the two halves of hard rule 1.
##
## **Which squares are marked withheld is transcription.** A client that worked out what an
## attacker "could otherwise reach" would be doing geometry, and geometry is a rule -- so the
## tiles must come from `blocked` and from nowhere else. The pairing is the property worth
## checking: a target is offered or withheld, never both, because the engine builds both lists
## from one reachable set.
##
## **The sentence is a lookup, not prose from the server.** The keyword arrives as an id and
## resolves through `keyword.*.name`, which is what will make it German the day there is a German
## locale. `Blocked` is deliberately free of the `Cards` autoload so this file can call it at all:
## a `--script` run has no autoloads, and the half worth checking had to be the half without one.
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
		var state: Dictionary = case["state"]
		var actor := str(case["actor"])
		var withheld: Dictionary = Targets.withheld(case["blocked"], state, actor)
		var offered: Dictionary = Targets.for_actor(case["legal"], state, actor)

		var marked: Array = []
		for tile in withheld:
			marked.append("%d,%d" % [tile.x, tile.y])
		marked.sort()
		var lit: Array = []
		for tile in offered:
			lit.append("%d,%d" % [tile.x, tile.y])
		lit.sort()

		# One line per withheld tile, in the same order, so a mislabelled square is visible rather
		# than merely a wrong count. The card names are passed in: resolving an instance id needs
		# the bundle, which is exactly what this run does not have.
		var lines: Array = []
		for key in marked:
			var parts := (key as String).split(",")
			var tile := Vector2i(int(parts[0]), int(parts[1]))
			var entry: Dictionary = (withheld[tile] as Array)[0]
			lines.append(Blocked.line(entry.get("reason", {}), case["source_names"]))

		answers.append({"withheld": marked, "offered": lit, "lines": lines})

	print(JSON.stringify({"answers": answers}))
	quit(0)
