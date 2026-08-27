## The root scene: decide which screen this run is, and put it up.
##
## **Thin on purpose, and finally thin.** Everything this file used to do besides deciding has been
## moved out -- the command line to `cli.gd` at step 10, the transcript to `wire_log.gd` at step 15,
## and the whole game to `table_view.gd` with the menu. What is left is routing and nothing else.
##
## **The flags decide, and the menu is what happens when none of them did.** Every existing recipe
## -- `--gallery`, `--replay=`, `--fixture=`, `--server=`, `--seat=`, `--shot=` -- is what the
## headless checks and every screenshot run on, so a run that named one of them behaves exactly as
## it did before. A bare `godot --path client` used to open a socket and hope one was listening; it
## now shows the menu, which is the whole point of the step.
##
## **The command line lives in `cli.gd`**, which is where the arguments are documented and where a
## reader looking for "how do I run this" should go. This file says only WHEN each one applies.
extends Node3D

## Which seat this client sits in when a flag put it straight into a game. The menu decides for
## itself, so this is only the `--seat=` path.
@export var seat: int = 0

@onready var _board: Board = $Board

var _gallery: CardGallery = null
var _page := 0
var _router: Router = null
var _table: TableView = null
var _server: ServerProcess = null


func _ready() -> void:
	seat = int(Cli.option("--seat=", str(seat)))
	CardFace.chrome = not Cli.flag("--plain-cards")

	var shot := Cli.option("--shot=", "")
	if Cli.flag("--gallery"):
		# A gallery renders the card set and nothing else. Opening a socket here would make the
		# one check that needs no server depend on one being up.
		_open_gallery(int(Cli.option("--page=", "1")) - 1)
		if shot != "":
			Cli.capture(self, shot)
		return

	_router = Router.new($HUD)
	add_child(_router)

	# A recorded bot game, stepped through by hand. Before `--fixture=` because both put a state on
	# the board without a server and a replay is the more specific of the two.
	var replay := Cli.option("--replay=", "")
	if replay != "":
		_watch(replay)
		if shot != "":
			Cli.capture(self, shot)
		return

	var fixture := Cli.option("--fixture=", "")
	if fixture != "":
		_open_table(PackedInt32Array([seat])).show_fixture(fixture)
		if shot != "":
			Cli.capture(self, shot)
		return

	# `--play=greedy` alongside `--shot`, the same dev handle as `--bag` and `--select`: a game the
	# menu starts is one no screenshot can reach, because pressing Deal needs a mouse. It takes the
	# screen's own defaults, so what it starts is what pressing Deal would have started.
	var straight := Cli.option("--play=", "")
	if straight != "":
		# Awaited before the picture, unlike every other branch: starting a server takes a second
		# or two, which is longer than `SHOT_SETTLE_SECONDS`, and a screenshot of the empty board
		# that arrives first would be a passing check of nothing.
		await _start_game(_default_setup(straight))
		if shot != "":
			Cli.capture(self, shot)
		return

	# The menu, unless a flag said which game to join. `--server=`, `--seat=` and `--shot=` each
	# mean the run already knows what it wants, so any of them goes straight to a board. `--menu`
	# alone forces the menu up anyway, which is how a screenshot reaches a screen that the very
	# flag taking the picture would otherwise skip.
	var menu := Cli.option("--menu=", "on" if Cli.flag("--menu") else "")
	var went_straight_in := (Cli.option("--server=", "") != "" or Cli.option("--seat=", "") != ""
		or shot != "")
	if menu == "off" or (went_straight_in and menu == ""):
		_open_table(PackedInt32Array([seat])).connect_to(Cli.option("--server=", Net.DEFAULT_URL))
		if shot != "":
			Cli.capture(self, shot)
		return

	match menu:
		"play":
			_open_play()
		"bag":
			_open_bag()
		"replays":
			_open_replays()
		_:
			_open_menu()
	if shot != "":
		Cli.capture(self, shot)


# --- the screens ----------------------------------------------------------------------------

func _open_menu() -> void:
	var screen := MainMenu.new()
	screen.chosen.connect(_on_menu_chosen)
	_router.show_screen(screen)


func _on_menu_chosen(entry: String) -> void:
	match entry:
		MainMenu.PLAY:
			_open_play()
		MainMenu.BAG:
			_open_bag()
		MainMenu.REPLAYS:
			_open_replays()
		MainMenu.QUIT:
			get_tree().quit()


func _open_play() -> void:
	var screen := PlayMenu.new()
	screen.start_chosen.connect(_start_game)
	screen.cancelled.connect(_open_menu)
	_router.show_screen(screen)
	# Started as the screen opens rather than when Play is pressed, so the policies this server can
	# offer have arrived by the time anybody has finished choosing a Harvester. A player who is
	# joining somebody else's game does not want one, and says so by choosing Join.
	if ServerProcess.available() and not Net.is_open():
		# The screen is already up and stays usable while this runs, and fills its opponents in
		# when SERVER_INFO arrives -- which is the one thing that has to happen before anybody can
		# choose a bot.
		await _ensure_server(PackedStringArray(), {})


func _open_replays() -> void:
	var screen := ReplayMenu.new()
	screen.replay_chosen.connect(_watch)
	screen.cancelled.connect(_open_menu)
	_router.show_screen(screen)


## The bag screen, reached from the menu rather than from inside a game.
##
## **The board is hidden while it is up.** Reached from a game the board is what the panel sits over
## and should stay; reached from the menu it holds either nothing or the game that was played last,
## and closing the panel left a player stranded on it with no way off. That was the bug.
##
## It opens on the first playable Harvester's faction, because there is no state to read one off.
func _open_bag() -> void:
	var builder := BagBuilder.new()
	_board.visible = false
	# Dealing is not offered here -- there is no game to deal into -- so every way out leads back.
	builder.closed.connect(_leave_bag)
	builder.bag_chosen.connect(func(_bag: PackedStringArray) -> void: _leave_bag())
	_router.show_screen(builder)
	var pool := Cards.harvesters()
	builder.open_for(str(Cards.card(pool[0] if not pool.is_empty() else "").get("faction", "")))


func _leave_bag() -> void:
	_board.visible = true
	_open_menu()


# --- starting a game ------------------------------------------------------------------------

## The game `--play=` starts: the Play screen's own defaults, with the opponent named. Written here
## rather than by building the screen and pressing its button, because a screen driven by a
## simulated click is a second way in that no player uses.
func _default_setup(opponent: String) -> Dictionary:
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

## What the Play screen chose. The order matters and is the only sequencing in this file: the
## server has to exist, then the game has to be dealt, then the bags packed, then the board built.
func _start_game(setup: Dictionary) -> void:
	_router.clear()
	var seats: PackedInt32Array = setup["seats"]
	var table := _open_table(seats)
	# A shared screen holds both seats, so it is sent both views of every position and has to say
	# which one is on the screen. See `Net.showing`.
	Net.showing = seats[0] if seats.size() > 1 else -1

	if setup["mode"] == PlayMenu.JOIN:
		table.connect_to(str(setup["server"]))
		return
	# The server first, and awaited: a NEW_GAME sent before the socket opened is one `socket.gd`
	# refuses rather than queues, which would leave a board that never arrives.
	if ServerProcess.available():
		await _ensure_server(setup["harvesters"], setup["opponent"])
	# `connect_to` finds the socket already open and simply takes its seats. Nothing here waits on
	# it a second time: two things polling one peer is the deadlock `ServerProcess._opens_within`
	# is written up against.
	table.connect_to(_address_in(setup))
	_deal(setup)


func _address_in(setup: Dictionary) -> String:
	var named := str(setup["server"])
	return named if named != "" else ServerProcess.url()


## Ask the server for this game, then for the bags. Both are refused once anybody has acted, which
## is exactly the window this runs in.
func _deal(setup: Dictionary) -> void:
	Net.new_game(setup["harvesters"], 0, 0, setup["opponent"])
	var bags: Array = setup["bags"]
	for index in bags.size():
		var bag: PackedStringArray = bags[index]
		# An empty bag means "whatever the faction's default is", which is what the engine does
		# when no SET_BAG arrives -- so the empty case sends nothing rather than sending a default
		# this client would have had to know.
		if not bag.is_empty():
			Net.set_bag(bag)


## Start a server if one is not answering already, and wait for it. One per client: pressing Play
## twice reuses the process rather than leaving the first behind on the port.
func _ensure_server(harvesters: PackedStringArray, opponent: Dictionary) -> void:
	if _server == null:
		_server = ServerProcess.new()
		add_child(_server)
		_server.failed.connect(_on_server_failed)
	await _server.start(harvesters, opponent)


## The server did not start. Says what to type, because that is the one thing that helps.
func _on_server_failed(command: String) -> void:
	push_error("could not start the engine. Run it yourself, from the repo root:\n    %s" % command)


func _open_table(seats: PackedInt32Array) -> TableView:
	_router.clear()
	_table = TableView.new(_board, $HUD, seats)
	add_child(_table)
	return _table


## Watch a recorded game. `ReplayView` owns the document and the index, which is state this file
## deliberately does not hold.
func _watch(path: String) -> void:
	var table := _open_table(PackedInt32Array([seat]))
	var view := ReplayView.new(path, $HUD, int(Cli.option("--frame=", "0")))
	view.left.connect(_leave_replay)
	table.add_child(view)


## Back to the list of recordings, which is where a replay was opened from. **The whole HUD is
## rebuilt rather than hidden**: `TableView` fills the HUD with a game's worth of controls, all of
## them wired to the socket, and leaving one of those behind under a menu is how a screen ends up
## drawing over the next one.
func _leave_replay() -> void:
	for child in $HUD.get_children():
		child.queue_free()
	if _table != null and is_instance_valid(_table):
		_table.queue_free()
		_table = null
	_board.visible = true
	_open_replays()


func _open_gallery(page: int) -> void:
	_page = maxi(0, page)
	_board.visible = false
	_gallery = CardGallery.new()
	$HUD.add_child(_gallery)
	# One frame, so the Control has been given the viewport's size before it lays cards out
	# against it.
	await get_tree().process_frame
	# The Root chips have to exist before a row can put one in a sentence, and baking them needs a
	# couple of frames of its own. Cheap and once per run -- see `CardChip.warm()`.
	await CardChip.warm()
	var one := Cli.option("--card=", "")
	if one != "":
		_gallery.show_one(one)
	else:
		_gallery.show_page(_page)


## F2 flips the card frame's decoration on and off while the gallery is up. In a game the same key
## is `TableView`'s, which owns the board it has to redraw.
func _unhandled_key_input(event: InputEvent) -> void:
	if _gallery == null:
		return
	if event is InputEventKey and event.pressed and event.keycode == KEY_F2:
		CardFace.chrome = not CardFace.chrome
		CardTextures.clear()
		_gallery.show_page(_page)
		get_viewport().set_input_as_handled()
