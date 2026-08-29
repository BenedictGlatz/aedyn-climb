## What the menu offers, and the NEW_GAME frame pressing Deal would send. Prints JSON.
##
##     godot --headless --path client --script res://tests/menu_check.gd
##
## Driven from `engine/tests/test_menu_client.py`, the same arrangement as `bag_check.gd`. Three
## claims, and all three are the same claim in different places -- **the menu offers what the
## ENGINE says exists, never a list somebody typed here**:
##
## * the Harvesters are `setup.playable_harvesters`, so the four `*_root_induced` forms -- real
##   cards a Harvester transforms into mid-game -- are not on the menu as opponents;
## * the human modes are this client's own and are named here on purpose, because "one screen, a
##   second window, another machine" is a fact about the CLIENT and the server cannot tell them
##   apart;
## * the NEW_GAME frame validates against `message.json`, envelope and all.
##
## The bot names are deliberately NOT checked here: they arrive in SERVER_INFO, and a check that
## needed a running server would be testing the socket rather than the screen. `test_bot_seat.py`
## pins that they are `bots.POLICIES`.
##
## **The autoloads do not exist under `--script`.** A SceneTree script replaces the main loop
## before they are added, which is why the card database is instantiated by hand and `reload()`ed
## -- a node parented in `_initialize()` is never sent `_ready`.
extends SceneTree


func _initialize() -> void:
	var cards: Node = load("res://cards/card_db.gd").new()
	cards.reload()

	var modes := PackedStringArray()
	for record in PlayMenu.HUMAN_MODES:
		modes.append(str(record["mode"]))

	var harvesters: PackedStringArray = cards.harvesters()
	var opponent := {"kind": "bot", "policy": "greedy", "seat": 1}

	print(JSON.stringify({
		"entries": Array(MainMenu.ENTRIES.map(func(record): return str(record["entry"]))),
		"human_modes": Array(modes),
		"harvesters": Array(harvesters),
		"frame": Envelope.wrap(Envelope.new_game_message(
			PackedStringArray([harvesters[0], harvesters[1]]), 0, 0, opponent)),
		"seeded_frame": Envelope.wrap(Envelope.new_game_message(
			PackedStringArray([harvesters[0], harvesters[1]]), 1, 31, {"kind": "human"})),
		# Protocol 2.9. Built through `Protocol.MessageType.SET_LOADOUT`, so this script does not
		# parse at all until the registry change and the regenerated `protocol.gd` land together --
		# which is hard rule 5's GDScript half.
		"loadout_frame": Envelope.wrap(Envelope.set_loadout_message(
			harvesters[0], cards.default_bag(str(cards.card(harvesters[0]).get("faction", ""))))),
		# The seat a hotseat client names for its second player. Ignored by the server unless the
		# connection actually holds that seat, which is why it grants nothing.
		"hotseat_loadout_frame": Envelope.wrap(Envelope.set_loadout_message(
			harvesters[1], cards.default_bag(str(cards.card(harvesters[1]).get("faction", ""))), 1)),
		# The words a lobby reads a SEATS message with. Named through the generated enum for the
		# same reason.
		"seat_words": Array(Protocol.SEAT_OCCUPANT_NAMES),
	}))
	quit()
