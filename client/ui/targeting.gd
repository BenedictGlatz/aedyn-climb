## What is selected, what it is aimed at, and the action that comes out of releasing the button.
##
## The one piece of state a client is allowed to hold: **which card the player is pointing at, and
## where.** That is a fact about this person's mouse, not about the game, and it exists nowhere in
## the state because the engine has no opinion about it. Everything downstream of it -- which tiles
## light, which cards in hand are pickable, what a release sends -- is read straight out of `legal`
## by `targets.gd`.
##
## **Clicking and dragging are one gesture, not two code paths.** A press picks a card up; a
## release over a lit tile acts on it. Press and release on the same card is therefore a click that
## selects, press on a card and release on a tile is a drag, and clicking a lit tile while
## something is already selected is the click-then-click path -- all three fall out of the same
## three handlers, which is why neither can work while the other is broken.
##
## Step 9's rule that a click sends nothing is over, and it is the engine that ended it: a
## destination now carries one action per distinguishable move (`movement.offered_paths`), so
## releasing on a tile usually has exactly one answer and the client picks nothing. Where two
## remain, `route_view.gd` draws both and the player picks -- see there for why that is not the
## client deciding.
class_name Targeting
extends Node

## An action the player chose. The payload is the engine's own `legal` entry, unaltered --
## `main.gd` hands it to `Net.act`, so the client chooses BETWEEN documents the engine wrote.
signal action_chosen(entry: Dictionary)

## An instance to select as soon as a state arrives, from `--select=`. A dev handle, and the same
## kind as `--shot`: step 9 is a rendering step, so it has to be possible to render the thing being
## checked without a hand on the mouse.
var preselect: String = ""

var _board: Board
var _hand: HandBar
var _routes: RouteView

var _state: Dictionary = {}
var _legal: Array = []
## The selected instance, board or hand, or "" for none.
var _selected: String = ""
## Whether the mouse button is down and a gesture is under way.
var _aiming := false


func _init(board: Board, hand: HandBar, routes: RouteView) -> void:
	name = "Targeting"
	_board = board
	_hand = hand
	_routes = routes


func _ready() -> void:
	_hand.card_picked.connect(_on_card_picked)
	_routes.route_chosen.connect(_send)
	Net.state_received.connect(_on_state_received)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and _aiming:
		_aim_at(_board.tile_under(event.position))
		return
	if not (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT):
		return
	if event.pressed:
		_press(event.position)
	else:
		_release(event.position)
	get_viewport().set_input_as_handled()


## A press either acts or selects, and which one it is depends only on what the engine offered.
##
## If something is selected and this tile is lit for it, the press begins an act -- even when a
## card is standing there, because a lit enemy card is one you are about to strike rather than one
## you are about to inspect. Otherwise the press selects whatever is on the tile, and a press on
## nothing clears the selection.
func _press(position: Vector2) -> void:
	if _aiming:
		# A gesture is already under way, so this is not a new one. It is the press that started
		# it, arriving here as well as at the card in hand that already handled it -- and taken at
		# face value it would read as a press on empty space and CLEAR the selection the hand just
		# made, which is a drag from the hand that silently does nothing.
		return
	if _routes.is_choosing():
		# A press anywhere outside a chip abandons the question. Nothing is sent, and the card
		# stays selected so the player can aim again.
		_routes.clear()
		return
	var tile := _board.tile_under(position)
	if tile == Board.OFF_BOARD:
		_select("")
		return
	if _selected != "" and _offered().has(tile):
		_aiming = true
		_aim_at(tile)
		return
	var iid: String = _board.occupant_ids(_state).get(tile, "")
	_select("" if iid == _selected else iid)
	# Picking a card up and dragging straight out to a tile is one gesture, so the aim begins here
	# rather than waiting for a second press.
	_aiming = _selected != ""


## Release over a lit tile acts on it; release anywhere else cancels with nothing sent, which is
## what makes a drag abandonable by letting go somewhere harmless.
func _release(position: Vector2) -> void:
	if not _aiming:
		return
	_aiming = false
	_hand.set_pass_through(false)
	var tile := _board.tile_under(position)
	var candidates: Array = _offered().get(tile, [])
	if candidates.is_empty():
		_routes.clear()
	elif candidates.size() == 1:
		_send(candidates[0])
	else:
		# More than one distinguishable action lands here. The client must not pick.
		_routes.choose(candidates, _state)


func _aim_at(tile: Vector2i) -> void:
	var candidates: Array = _offered().get(tile, [])
	# One route is drawn while aiming. Several is a question, and a question is not asked until the
	# player has committed by letting go.
	_routes.preview(candidates[0] if candidates.size() == 1 else {}, _state)


func _send(entry: Dictionary) -> void:
	_routes.clear()
	action_chosen.emit(entry)


## The tiles offered for the selection, as `Vector2i -> Array` of legal entries.
func _offered() -> Dictionary:
	if _selected == "":
		return {}
	return Targets.for_actor(_legal, _state, _selected)


## A new state means a new `legal`, and the old selection may no longer be anybody's -- the card
## was drained, or the turn passed. Kept when the instance is still there, because losing the
## selection on every state would clear it each time the opponent moved.
func _on_state_received(state: Dictionary, legal: Array) -> void:
	_state = state
	_legal = legal
	_routes.clear()
	if not _state.get("instances", {}).has(_selected):
		_selected = ""
	_hand.show_hand(state, legal)
	if preselect != "":
		_selected = preselect
		_hand.select(preselect)
	_refresh()


## A card in hand was pressed. The hand stops taking the mouse for the length of the gesture, so
## that a release out over the board is heard here rather than by whatever card the pointer is
## back over.
func _on_card_picked(iid: String) -> void:
	_select(iid)
	_aiming = _selected != ""
	_hand.set_pass_through(_aiming)


func _select(iid: String) -> void:
	_selected = iid
	_routes.clear()
	# The hand draws the lift itself, so it is told even when the pick came from the board -- that
	# is what clears the lift when the player selects a creature instead.
	_hand.select(iid)
	_refresh()


func _refresh() -> void:
	if _selected == "":
		_board.light({})
		return
	_board.light(_offered(), Targets.tile_of_instance(_state, _selected))
