## Everything the client takes from a terminal: the arguments, and the screenshot that ends a run.
##
## Lifted out of `main.gd` at step 10, for the reason the roadmap gave -- `main.gd` is the file that
## is meant to be thin, and all of its growth had been command-line handling. The split is by KIND
## rather than by size: this file knows what an argument is called and how to read one, `gestures.gd`
## knows what a gesture DOES, and `main.gd` keeps only the wiring and the WHEN.
##
## Every option is passed after a bare `--`, which is what puts it in `OS.get_cmdline_user_args()`
## rather than in Godot's own:
##
##     godot --path client                  # the menu: play, pack a bag, watch a game back
##     godot --path client -- --seat=1
##     godot --path client -- --server=ws://127.0.0.1:8766
##     godot --path client -- --bag            # the Starter Bag screen (B in a running game)
##     godot --path client -- --replay=replays/seed_7_seat_0.json
##     godot --path client -- --replay=replays/seed_7_seat_0.json --frame=40 --shot=shots/t.png
##     godot --path client -- --fixture=position.json --shot=shots/board.png
##     godot --path client -- --shot=shots/board.png
##     godot --path client -- --select=p0_harvester --shot=shots/board.png
##     godot --path client -- --press=movement --shot=shots/board.png
##     godot --path client -- --drag=2,0:2,1 --shot=shots/board.png
##     godot --path client -- --drag-hand=0:2,0 --shot=shots/board.png
##     godot --path client -- --tap=2,0 --tap=2,1 --shot=shots/board.png
##     godot --path client -- --tap-market=0,0 --shot=shots/board.png
##     godot --path client -- --point=2,0 --shot=shots/board.png
##     godot --path client -- --point-market=0,1 --shot=shots/board.png
##     godot --path client -- --pile=drained,0 --shot=shots/board.png
##     godot --path client -- --select=p0_beetle --activate=0 --shot=shots/board.png
##     godot --path client -- --refresh=1 --shot=shots/board.png
##     godot --path client -- --fixture=fixtures/strike.json --answer=Pass --shot=shots/board.png
##     godot --path client -- --fixture=fixtures/triggers.json --order=1,0 --shot=shots/board.png
##     godot --path client -- --gallery --page=1 --shot=shots/cards.png
##     godot --path client -- --gallery --card=coral_koi_dragon --shot=shots/one.png
##     godot --path client -- --plain-cards
##     godot --path client -- --menu --shot=shots/menu.png
##     godot --path client -- --menu=play --shot=shots/play.png
##     godot --path client -- --menu=bag --shot=shots/bag.png
##     godot --path client -- --menu=replays --shot=shots/replays.png
##     godot --path client -- --play=greedy --shot=shots/game.png
##     godot --path client -- --menu=off              # straight to a server, as before the menu
##
## **The menu is what happens when no flag said otherwise.** `--server=`, `--seat=` and `--shot=`
## each mean the run already knows which game it wants, so any of them goes straight to the board
## exactly as it did before there was a menu -- which is what keeps every recipe above and every
## headless check working. `--menu` forces it up anyway (a screenshot cannot press Play), `--menu=`
## opens one screen directly, and `--menu=off` is the explicit opposite.
##
## `--play=greedy` deals a game with the Play screen's own defaults and no menu, which is the only
## way a whole game against the bot can be started from a terminal -- pressing Deal needs a mouse.
## It is the same handle as `--bag` and `--select`, for the same reason.
##
## **In a browser there is no command line, so the query string is one** -- `?seat=1` is `--seat=1`
## and `?seat=1&server=ws://10.0.0.4:8766` is both. See `arguments()`.
##
## `--shot` exists because a rendering step cannot be checked by a test that never draws anything,
## and every remaining Phase 5 step is a rendering step. `--gallery` is step 7's version of that: it
## draws the whole card set and talks to no socket at all. `--plain-cards` strips the frame's
## decoration, which is also F2 at runtime.
class_name Cli
extends RefCounted

## How long to let the board settle before `--shot` captures it. The first state has to arrive over
## a socket, so this is a network wait rather than a rendering one.
const SHOT_SETTLE_SECONDS := 1.5


## A bare switch: `--gallery`, `--plain-cards`.
static func flag(name: String) -> bool:
	return name in arguments()


## A `--prefix=value` argument, or `fallback` when it was not given. First one wins; the gestures
## are the only arguments that may repeat, and they are read in order by `Gestures.drive`.
static func option(prefix: String, fallback: String) -> String:
	for argument in arguments():
		if argument.begins_with(prefix):
			return argument.trim_prefix(prefix)
	return fallback


## Everything this run was given, whatever it was given it by.
##
## **In a browser the query string IS the command line.** A web build has no argv at all, so
## `--seat=1` -- the argument the second player in a hotseat needs, and the one step 13 needs to
## point a client at another machine -- had nowhere to be typed. `?seat=1&server=ws://host:8766`
## becomes `--seat=1 --server=ws://host:8766` and everything downstream is unchanged.
##
## This is configuration rather than rules: which seat to ask the server for and which server to
## ask are facts about this connection, not about the game (hard rule 1 is untouched -- the answer
## still comes back from the engine, and a seat the server will not give is refused there).
##
## A real command line still wins where there is one, so `--shot` and the rest are unaffected on
## desktop; the two are concatenated rather than one replacing the other so that a `godot --path
## client` run behaves identically to before.
static func arguments() -> PackedStringArray:
	var given := OS.get_cmdline_user_args()
	if not OS.has_feature("web"):
		return given
	var found := PackedStringArray()
	found.append_array(given)
	found.append_array(_from_query())
	return found


## The browser's `?a=1&b=2`, as `--a=1 --b=2`. A bare `?gallery` becomes the flag `--gallery`, so
## the switches work too.
##
## `JavaScriptBridge` only exists on the web, which is why the caller checks the feature rather
## than this catching an error: on desktop there is no browser to have a location.
static func _from_query() -> PackedStringArray:
	var query := str(JavaScriptBridge.eval("window.location.search.substring(1)", true))
	var built := PackedStringArray()
	for pair in query.split("&", false):
		var at := pair.find("=")
		# Decoded, because a `--server=ws://host:8766` in a URL arrives percent-encoded.
		if at < 0:
			built.append("--%s" % pair.uri_decode())
		else:
			built.append("--%s=%s" % [pair.substr(0, at).uri_decode(),
				pair.substr(at + 1).uri_decode()])
	return built


## Render one frame to a PNG and quit.
##
## The wait is why this is not simply `save_png`: the picture is only worth taking once the state
## it is a picture OF has arrived, and `--fixture` aside, that means a round trip to a server.
## `frame_post_draw` then guarantees the viewport holds a finished frame rather than a half-drawn
## one, which is the difference between a flaky screenshot and a check.
static func capture(node: Node, path: String) -> void:
	await node.get_tree().create_timer(SHOT_SETTLE_SECONDS).timeout
	await RenderingServer.frame_post_draw
	var saved: Error = node.get_viewport().get_texture().get_image().save_png(path)
	if saved != OK:
		push_error("could not write %s: %d" % [path, saved])
	else:
		print("shot: %s" % path)
	node.get_tree().quit()
