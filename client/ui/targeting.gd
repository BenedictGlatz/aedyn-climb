## What is selected, and what the engine offered for it.
##
## The one piece of state a client is allowed to hold: **which card the player is pointing at.**
## That is a fact about this person's mouse, not about the game, and it exists nowhere in the state
## because the engine has no opinion about it. Everything downstream of it -- which tiles light,
## which cards in hand are pickable -- is read straight out of `legal` by `targets.gd`.
##
## Its own file rather than more of `main.gd`, which is deliberately a wiring file with nothing in
## it to get wrong. Step 10's chain window hangs off here too.
##
## What it does NOT do is send an action, and that is not an oversight. A tile can be offered by
## more than one legal entry -- two routes to the same square cost different amounts of movement,
## and `action.json` makes MOVE carry the whole PATH for exactly that reason -- so a click that
## picked one of them would be the client choosing on the player's behalf. Which is a rule. Step 11
## has to ask the question properly; step 9 lights the square and stops there.
class_name Targeting
extends Node

## An instance to select as soon as a state arrives, from `--select=`. A dev handle, and the same
## kind as `--shot`: step 9 is a rendering step, so it has to be possible to render the thing being
## checked without a hand on the mouse.
var preselect: String = ""

var _board: Board
var _hand: HandBar

var _state: Dictionary = {}
var _legal: Array = []
## The selected instance, board or hand, or "" for none.
var _selected: String = ""


func _init(board: Board, hand: HandBar) -> void:
	name = "Targeting"
	_board = board
	_hand = hand


func _ready() -> void:
	_hand.card_picked.connect(_on_card_picked)
	Net.state_received.connect(_on_state_received)


## A click on the board selects whatever stands on that tile, and a click on nothing clears the
## selection. Clicking an already-selected card deselects it, so there is always a way back to a
## dark board without having to find an empty square.
func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventMouseButton and event.pressed
			and event.button_index == MOUSE_BUTTON_LEFT):
		return
	var tile := _board.tile_under(event.position)
	if tile == Board.OFF_BOARD:
		_select("")
	else:
		var iid: String = _board.occupant_ids(_state).get(tile, "")
		_select("" if iid == _selected else iid)
	get_viewport().set_input_as_handled()


## A new state means a new `legal`, and the old selection may no longer be anybody's -- the card
## was drained, or the turn passed. Kept when the instance is still there, because losing the
## selection on every state would clear it each time the opponent moved.
func _on_state_received(state: Dictionary, legal: Array) -> void:
	_state = state
	_legal = legal
	if not _state.get("instances", {}).has(_selected):
		_selected = ""
	_hand.show_hand(state, legal)
	if preselect != "":
		_selected = preselect
		_hand.select(preselect)
	_refresh()


func _on_card_picked(iid: String) -> void:
	_select(iid)


func _select(iid: String) -> void:
	_selected = iid
	# The hand draws the lift itself, so it is told even when the pick came from the board -- that
	# is what clears the lift when the player selects a creature instead.
	_hand.select(iid)
	_refresh()


func _refresh() -> void:
	if _selected == "":
		_board.light({})
		return
	_board.light(
		Targets.for_actor(_legal, _state, _selected),
		Targets.tile_of_instance(_state, _selected))
