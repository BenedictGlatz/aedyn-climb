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
##   working the pool out from `source` and `faction` would fail here rather than at a table;
## * the **shelf** and the **red mark** are the same rule seen twice. The bag screen draws every
##   starter card there is and marks the ones the chosen Harvester may not pack, so what is marked
##   has to be exactly the complement of that Harvester's own pool -- a client that drew the mark
##   from `faction` equality would agree with the engine today and disagree with it the moment a
##   pool holds a card of another landscape.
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

	# Every starter card there is, and the split the bag screen paints: what this landscape may
	# pack, and what it may only look at.
	var shelf: PackedStringArray = cards.starter_cards()
	var viable := {}
	var marked := {}
	for faction in ["forest", "mountain", "valley", "water"]:
		var mine := []
		var theirs := []
		for card_id in shelf:
			if cards.in_starter_pool(faction, card_id):
				mine.append(card_id)
			else:
				theirs.append(card_id)
		viable[faction] = mine
		marked[faction] = theirs

	print(JSON.stringify({
		"shelf": Array(shelf),
		"viable": viable,
		"marked": marked,
		"max_copies": cards.max_copies("provisions_valley"),
		"pools": pools,
		"defaults": defaults,
		"bag_size": cards.bag_size(),
		"frame": Envelope.wrap(Envelope.set_loadout_message("ember", bag)),
	}))
	quit()
