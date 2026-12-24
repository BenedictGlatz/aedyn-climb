## Run the two readings a WATCHER depends on over real states, and print what they found, as JSON.
##
##     godot --headless --path client --script res://tests/watching_check.gd -- <case.json>
##
## Driven from `engine/tests/test_watching.py`, the same arrangement as `market_check.gd`: the
## states come out of a real `game.spectate`, so a change to what a recording carries reaches this
## file the way it reaches a client.
##
## **A replay frame is a god document, and a god document is nobody's seat.** Both readings under
## test used to fall off that cliff and show nothing at all:
##
##   1. `ZoneView._price` read `state.prices`, which a spectator document is FORBIDDEN to carry --
##      a price is a fact about a buyer. Since protocol 2.10 it falls back to `active_prices`,
##      what the player now to move would pay, so a recorded Observation prints six numbers
##      instead of six blanks.
##   2. `RootMeter.show_root` returned early unless `perspective` was a seat. It now shows the
##      ACTIVE player's Root, tinted with that seat's colour, because in a recording the meter
##      changes hands every turn and a number that silently swaps owner is worse than no number.
##
## Neither is a rule being restated in GDScript (hard rule 1). The prices are the engine's
## arithmetic either way -- this only picks whichever field the document brought -- and Root is
## read straight off `players[seat].root`, a number that is public at a physical table anyway.
##
## What is checked here is the SWITCH, not the numbers: that a spectator document is read at all,
## that it is read for the right seat, and that a player's own view is still read the old way.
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

		# The six Observation slots, in the order the flank lays them out.
		var prices: Array = []
		for row in [0, 1]:
			var of_row: Array = []
			for slot in [0, 1, 2]:
				of_row.append(ZoneView._price(state, row, slot))
			prices.append(of_row)

		# `show_root` is the whole of the meter's reading; the drawing is a screenshot's business.
		# Instantiated bare rather than parented, which is enough -- it holds no children and asks
		# the tree for nothing.
		var meter := RootMeter.new()
		meter.show_root(state, [], [])
		answers.append({
			"prices": prices,
			"root": meter._amount,
			"root_known": meter._known,
			# Reported as the seat it names rather than as a colour, so the expectation in the
			# Python test stays readable when the palette is re-tuned. -1 is the amber a player
			# sees for their own Root.
			"root_seat": _seat_of(meter._colour),
		})
		meter.free()

	print(JSON.stringify({"answers": answers}))
	quit(0)


## Which seat a drawn amount belongs to, or -1 for the amber a player's own Root is drawn in.
func _seat_of(colour: Color) -> int:
	for seat in CardPiece.SIDE_COLOUR:
		if CardPiece.SIDE_COLOUR[seat] == colour:
			return int(seat)
	return -1
