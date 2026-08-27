## Run the market's reading of `legal` over real states and print what it found, as JSON.
##
##     godot --headless --path client --script res://tests/market_check.gd -- <case.json>
##
## Driven from `engine/tests/test_market.py`, the same arrangement as `steps_check.gd` and
## `targets_check.gd`: the states and `legal` lists come out of a real `Session`, so a change to
## what the engine offers reaches this file the way it reaches a client.
##
## What is under test is one sentence: **a market card is lit when the engine put a BUY for its
## slot in `legal`, and grey otherwise.** Affordability is a rule -- the cross-buy costs a Root
## more and Q33's faction discount may one day cost less -- so a client that worked it out from
## the printed cost and the Root total would be wrong on the day either changed. Whether the grey
## is dark enough is a screenshot's business; that the right slots are grey is this file's.
##
## The PRICE beside a slot is the engine's too, since protocol 2.4: `state.prices` says what this
## seat pays for each of the six slots, so the client neither adds the cross-buy surcharge nor
## decides whether Q33's faction exemption applies. That leaves nothing here to test that is not
## a dictionary lookup, which is why only the lighting is checked.
##
## The refresh valve is read out beside it, one sentence again: **a slot offers a refresh chip when
## the engine put a REFRESH for it in `legal`.** Once per turn and at a price, both of them the
## engine's -- so a spent valve has to come back as no chips at all, which is the case a client
## that drew a chip per market card would fail.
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
		var offered: Dictionary = Targets.buys(case["legal"])
		var keys: Array = offered.keys()
		keys.sort()
		# The refresh valve, read the same way and for the same reason. It is once per turn and it
		# costs Root, so "may I spend it" is two rules -- a client that worked either one out would
		# offer a chip on a turn the engine would refuse. A slot is refreshable when there is a
		# REFRESH for it in `legal`, and a spent valve is simply an empty list.
		var valve: Dictionary = Targets.refreshes(case["legal"])
		var slots: Array = valve.keys()
		slots.sort()
		answers.append({"buyable": keys, "refreshable": slots})

	print(JSON.stringify({"answers": answers}))
	quit(0)
