## What the client would send to pack a bag, and what it thinks a bag may hold. Prints JSON.
##
##     godot --headless --path client --script res://tests/bag_check.gd
##
## Driven from `engine/tests/test_bag_client.py`, the same arrangement as `piles_check.gd`. Two
## claims, and they are the two halves of hard rule 1 for this screen:
##
## * the **message** the client builds validates against `message.json` -- the envelope, the type
##   word and the shape of the bag, none of which the client is allowed to invent;
## * the **default bag** it shows -- what you are dealt if you pack none -- is the engine's, so the
##   day Q26's 7/3 is tuned the screen says the new ratio rather than the number somebody typed;
## * the **pool** it offers is the engine's. `Cards.starter_pool` reads the generated bundle, and
##   the test compares that against `setup.starter_pool` directly, so a client that started
##   working the pool out from `source` and `faction` would fail here rather than at a table.
## **The `Cards` autoload does not exist under `--script`.** A SceneTree script replaces the main
## loop before the autoloads are added, which is why the other checks in here only ever touch
## static classes. So the card database is instantiated by hand -- it is the same script the
## autoload is, reading the same bundle, so the answers are the autoload's answers.
extends SceneTree


func _initialize() -> void:
	var cards: Node = load("res://cards/card_db.gd").new()
	# `reload()` by hand: a node parented in `_initialize()` is never sent `_ready`, so the bundle
	# would otherwise be unread and every answer below would be an empty one that looks like a
	# rule change.
	cards.reload()

	var pools := {}
	var defaults := {}
	for faction in ["forest", "mountain", "valley", "water"]:
		pools[faction] = Array(cards.starter_pool(faction))
		defaults[faction] = Array(cards.default_bag(faction))

	# A bag built the way the screen builds one: card ids, one per copy, in pool order.
	var pool: PackedStringArray = cards.starter_pool("valley")
	var bag := PackedStringArray()
	for index in range(cards.bag_size()):
		bag.append(pool[0] if index < 4 else pool[1])

	print(JSON.stringify({
		"pools": pools,
		"defaults": defaults,
		"bag_size": cards.bag_size(),
		"frame": Envelope.wrap(Envelope.set_bag_message(bag)),
	}))
	quit()
