## Getting a game started: the server process, the NEW_GAME, and the two bags.
##
## Split out of `main.gd`, which is meant to be routing and nothing else and had grown a second job
## -- the same cut `cli.gd` and `wire_log.gd` were made by. What is left in `main.gd` decides WHICH
## screen this run is; what is here happens once a screen has decided.
##
## **The order matters and is the only sequencing in the client**: the server has to exist, then the
## game has to be dealt, then the bags packed. A NEW_GAME sent before the socket opened is one
## `socket.gd` refuses rather than queues, which would leave a board that never arrives.
class_name GameStart
extends Node

var _server: ServerProcess = null


func _init() -> void:
	name = "GameStart"


## The game `--play=` starts: the play screen's own defaults, with the opponent named. Written here
## rather than by building the screen and pressing its button, because a screen driven by a
## simulated click is a second way in that no player uses.
static func default_setup(opponent: String) -> Dictionary:
	var pool := Cards.harvesters()
	var human := opponent in [PlayMenu.SHARED, PlayMenu.HOST, PlayMenu.JOIN]
	return {
		"mode": opponent,
		"harvesters": PackedStringArray([pool[0], pool[mini(1, pool.size() - 1)]]),
		"seats": PackedInt32Array([0, 1]) if opponent == PlayMenu.SHARED else PackedInt32Array([0]),
		"opponent": ({"kind": "human"} if human
			else {"kind": "bot", "policy": opponent, "seat": 1}),
		"bags": [PackedStringArray(), PackedStringArray()],
		"server": Cli.option("--server=", ""),
		"host": opponent == PlayMenu.HOST,
	}


## Where the board should connect: whatever the screen typed, or the server this client started.
static func address_in(setup: Dictionary) -> String:
	var named := str(setup["server"])
	return named if named != "" else ServerProcess.url()


## Start a server if one is not answering already, and wait for it. One per client: pressing Play
## twice reuses the process rather than leaving the first behind on the port.
##
## `bind_all` is for hosting only. It is not a setting: the server has no authentication, so being
## reachable is a thing one game asks for rather than a mode this client is left in.
func ensure(harvesters: PackedStringArray, opponent: Dictionary,
		bind_all: bool = false) -> void:
	if _server == null:
		_server = ServerProcess.new()
		add_child(_server)
		_server.failed.connect(_on_server_failed)
	await _server.start(harvesters, opponent, bind_all)


## Whether the server answering was one this client did not start, so nothing knows how it bound.
## The lobby draws a line about it rather than leaving a host guessing why nobody arrives.
func warned_stale() -> bool:
	return _server != null and _server.found_a_stranger()


## What this client itself is bringing, as `{harvester, bag}`.
##
## **"My column" is always index 0 on the play screen, whichever seat this client ends up in.** A
## joiner sits in seat 1 but picks in the column labelled `ui.play.bag_0`, because that column is
## "you" rather than "seat zero". Reading `harvesters[1]` for a joiner would send them the start
## their opponent chose.
static func own_choice(setup: Dictionary) -> Dictionary:
	var harvesters: PackedStringArray = setup["harvesters"]
	var bags: Array = setup["bags"]
	return {
		"harvester": harvesters[0] if harvesters.size() > 0 else "",
		"bag": bags[0] if bags.size() > 0 else PackedStringArray(),
	}


## Ask the server for this game, then say what each seat is bringing. Both are refused once anybody
## has acted, which is exactly the window this runs in.
func deal(setup: Dictionary) -> void:
	var harvesters: PackedStringArray = setup["harvesters"]
	Net.new_game(harvesters, 0, 0, setup["opponent"])
	var bags: Array = setup["bags"]
	for index in bags.size():
		var bag: PackedStringArray = bags[index]
		# An empty bag is a seat this client is not choosing for -- the other end of a network game
		# picks its own and sends its own SET_LOADOUT. The NEW_GAME above already named a provisional
		# Harvester for it, so there is nothing to send here and nothing to invent.
		if not bag.is_empty() and index < harvesters.size():
			# The seat is named only when this client holds more than one, which is the shared
			# screen. Anywhere else the connection holds exactly one seat and the server already
			# knows which; naming it would be telling it what it just told us.
			Net.set_loadout(harvesters[index], bag, index if bags.size() > 1 else -1)


## Say what a joining client is bringing. Only its own seat: the game itself was dealt by whoever is
## hosting, and a NEW_GAME from here would pull it out from under them.
func join_with(setup: Dictionary) -> void:
	var mine := own_choice(setup)
	var bag: PackedStringArray = mine["bag"]
	if bag.is_empty():
		return
	Net.set_loadout(str(mine["harvester"]), bag)


## The server did not start. Says what to type, because that is the one thing that helps.
func _on_server_failed(command: String) -> void:
	push_error("could not start the engine. Run it yourself, from the repo root:\n    %s" % command)
