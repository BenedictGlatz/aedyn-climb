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
##     godot --path client -- --seat=1
##     godot --path client -- --server=ws://127.0.0.1:8766
##     godot --path client -- --fixture=position.json --shot=board.png
##     godot --path client -- --shot=board.png
##     godot --path client -- --select=p0_harvester --shot=board.png
##     godot --path client -- --press=movement --shot=board.png
##     godot --path client -- --drag=2,0:2,1 --shot=board.png
##     godot --path client -- --drag-hand=0:2,0 --shot=board.png
##     godot --path client -- --tap=2,0 --tap=2,1 --shot=board.png
##     godot --path client -- --tap-market=0,0 --shot=board.png
##     godot --path client -- --point=2,0 --shot=board.png
##     godot --path client -- --point-market=0,1 --shot=board.png
##     godot --path client -- --pile=drained,0 --shot=board.png
##     godot --path client -- --select=p0_beetle --activate=0 --shot=board.png
##     godot --path client -- --refresh=1 --shot=board.png
##     godot --path client -- --fixture=fixtures/strike.json --answer=Pass --shot=board.png
##     godot --path client -- --fixture=fixtures/triggers.json --order=1,0 --shot=board.png
##     godot --path client -- --gallery --page=1 --shot=cards.png
##     godot --path client -- --gallery --card=coral_koi_dragon --shot=one.png
##     godot --path client -- --plain-cards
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
	return name in OS.get_cmdline_user_args()


## A `--prefix=value` argument, or `fallback` when it was not given. First one wins; the gestures
## are the only arguments that may repeat, and they are read in order by `Gestures.drive`.
static func option(prefix: String, fallback: String) -> String:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with(prefix):
			return argument.trim_prefix(prefix)
	return fallback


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
