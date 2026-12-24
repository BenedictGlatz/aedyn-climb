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
var _inspector: Inspector
var _piles: PileView
var _decision: DecisionBar
var _activations: Activations
var _notice: Notice

var _state: Dictionary = {}
var _legal: Array = []
## The actions a rule is withholding, straight off the wire beside `legal`. Held for the same
## reason `legal` is: what lights depends on it, and it is a statement about THIS `legal`.
var _blocked: Array = []
## The selected instance, board or hand, or "" for none.
var _selected: String = ""
## Whether the mouse button is down and a gesture is under way.
var _aiming := false


func _init(board: Board, hand: HandBar, routes: RouteView, inspector: Inspector,
		piles: PileView, decision: DecisionBar, activations: Activations,
		notice: Notice) -> void:
	name = "Targeting"
	_board = board
	_hand = hand
	_routes = routes
	_inspector = inspector
	_piles = piles
	_decision = decision
	_activations = activations
	_notice = notice


func _ready() -> void:
	_hand.card_picked.connect(_on_card_picked)
	_hand.card_hovered.connect(_inspector.point_at)
	_piles.card_hovered.connect(_inspector.point_at)
	_routes.route_chosen.connect(_send)
	Net.state_received.connect(_on_state_received)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if _aiming:
			_aim_at(_board.tile_under(event.position))
		else:
			# Pointing at nothing leaves the last card up, so this is called on every motion
			# rather than only over a card -- the inspector is what decides to keep it. The
			# instance goes with the id, so a card in play can be shown what it is AT as well as
			# what it prints; a market card answers with an empty dictionary and gets neither.
			_inspector.point_at(_board.card_id_under(event.position),
				_board.instance_under(event.position),
				_reason_at(_board.tile_under(event.position)))
		return
	if not (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT):
		return
	# The panel holds whatever it is showing for the length of a gesture: aiming a move drags the
	# pointer across half the board, and every card it crosses is one nobody is reading.
	_inspector.freeze(event.pressed)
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
	if _decision.owns_board() and _offered().has(tile):
		# A question is open and this square is one of its answers. Nothing is selected and nothing
		# is aimed: the click IS the answer, and whether it completes one is the bar's business.
		_decision.pick_tile(tile)
		return
	if tile == Board.OFF_BOARD:
		if _open_pile(position):
			return
		var bought := _market_entry(position)
		if bought.is_empty():
			_select("")
		else:
			# A card in the Observation the engine offered a BUY for. Nothing is selected and
			# nothing is aimed: buying names no tile and starts no chain, so the press IS the
			# whole action.
			_send(bought)
		return
	if _selected != "" and _offered().has(tile):
		_aiming = true
		_aim_at(tile)
		return
	var refused := _reason_at(tile)
	if refused != "":
		# A press on a target a rule is withholding. Nothing is sent and nothing is selected -- the
		# card standing there is not one you are about to inspect, it is the one you just tried to
		# hit. Saying so beats the silence, which is what a press on empty space looks like too.
		_notice.say(refused)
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


## Open the pile that was pressed, and say whether one was. The Observation is not one of these
## -- its cards are face up on the table already, and a press on one buys it.
##
## **Nothing here decides which piles may be opened.** `PileView.open` shows what the state sent
## and nothing at all when it sent a count, so the deck and the Aedyn refuse without being named
## anywhere. Closing is not here either: an open browser covers the screen and takes the mouse, so
## the next press -- on the pad, on the board, anywhere -- reaches the browser instead of this and
## puts it away.
func _open_pile(position: Vector2) -> bool:
	var slot := _board.zone_under(position)
	if slot.is_empty() or str(slot["zone"]) == ZoneLayout.OBSERVATION:
		return false
	_piles.open(_state, str(slot["zone"]), int(slot["seat"]))
	return _piles.is_open()


## The BUY the engine offered for whatever Observation slot the pointer is over, or an empty
## dictionary -- for an empty slot, an unaffordable card, a pile that is not a market at all, and
## for every card on the table while it is not this seat's turn. All of those are the same
## answer, and the engine gave all of them.
func _market_entry(position: Vector2) -> Dictionary:
	var slot := _board.zone_under(position)
	if slot.is_empty() or str(slot["zone"]) != ZoneLayout.OBSERVATION:
		return {}
	return _board.buy_entry(int(slot["seat"]), int(slot["index"]))


## The tiles a rule is withholding from the current selection, and why one of them is. Both are
## `withheld.gd`; what belongs here is only that a question OUTRANKS them -- while one is open the
## squares belong to its answers, so nothing is being withheld from a selection that does not
## currently mean anything.
func _withheld() -> Dictionary:
	if _decision.owns_board() or _selected == "":
		return {}
	return Withheld.tiles(_blocked, _state, _selected)


func _reason_at(tile: Vector2i) -> String:
	if _decision.owns_board() or _selected == "":
		return ""
	return Withheld.reason_at(_blocked, _state, _selected, tile)


func _aim_at(tile: Vector2i) -> void:
	var candidates: Array = _offered().get(tile, [])
	# One route is drawn while aiming. Several is a question, and a question is not asked until the
	# player has committed by letting go.
	_routes.preview(candidates[0] if candidates.size() == 1 else {}, _state)


func _send(entry: Dictionary) -> void:
	_routes.clear()
	action_chosen.emit(entry)


## The tiles offered right now, as `Vector2i -> Array` of legal entries.
##
## **A question outranks a selection.** While the engine is waiting on an answer that names a card
## or a square, those are the only squares on the table that mean anything -- everything else is
## illegal until it is answered, which is the engine's own doing and not a rule invented here.
func _offered() -> Dictionary:
	if _decision.owns_board():
		return _decision.board_tiles()
	if _selected == "":
		return {}
	return Targets.for_actor(_legal, _state, _selected)


## A new state means a new `legal`, and the old selection may no longer be anybody's -- the card
## was drained, or the turn passed. Kept when the instance is still there, because losing the
## selection on every state would clear it each time the opponent moved.
func _on_state_received(state: Dictionary, legal: Array, blocked: Array) -> void:
	_state = state
	_legal = legal
	_blocked = blocked
	# A new state is a new set of constraints, so whatever the last one explained is no longer
	# necessarily true.
	_notice.clear()
	_routes.clear()
	if not _state.get("instances", {}).has(_selected):
		_selected = ""
	# Told rather than connected to the socket, and told FIRST: what lights depends on whether a
	# question is open, so a bar still holding the last state would light the last question's
	# squares for one frame. The hand is driven from here for the same reason.
	_decision.show_decision(state, legal)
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
	# An ACTIVATE names no tile, so it cannot light one: the chips are where it is clicked, and
	# they belong to whatever is selected. A question outranks a selection here too -- while one is
	# open the engine offers no activations anyway, so clearing them is agreeing with it.
	_activations.show_for("" if _decision.owns_board() else _selected, _legal, _state)
	if _decision.owns_board():
		# No selection while a question is open: the lit squares belong to the question rather
		# than to a card the player picked up, so there is nothing for the ring to mark.
		_board.light(_offered())
		return
	if _selected == "":
		_board.light({})
		return
	_board.light(_offered(), Targets.tile_of_instance(_state, _selected), _withheld())
