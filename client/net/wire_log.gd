## The conversation, printed: every action sent and every state received.
##
## Lifted out of `main.gd`, which is at its 300-line limit and is meant to say only WHEN each
## handle fires. Nothing here is wiring or behaviour -- it is the two `print` lines that make a
## terminal run readable, and they belong together because they are two halves of one transcript:
## with both, a gesture that sends the wrong thing is visible without a debugger, and `--fixture`
## and `--replay` can show what a click did with no socket to watch.
class_name WireLog
extends RefCounted


## One action the client sent.
static func action(entry: Dictionary) -> void:
	print("ACT: ", JSON.stringify(entry.get("action", {})))


## One state the client was told, plus the board's occupancy in the form the ASCII renderer can be
## compared against by eye.
static func state(board: Board, snapshot: Dictionary, legal: Array, blocked: Array) -> void:
	print("STATE: perspective=%s turn=%s instances=%d legal=%d blocked=%d" % [
		str(snapshot.get("perspective")),
		str(snapshot.get("turn")),
		snapshot.get("instances", {}).size(),
		legal.size(),
		blocked.size(),
	])
	for line in board.debug_grid_lines(snapshot):
		print("  ", line)
