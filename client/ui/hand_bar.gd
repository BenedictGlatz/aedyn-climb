## A hand of cards along an edge of the frame: the seat's own at the bottom, and in a replay the
## other seat's along the top.
##
## Step 9 is about selecting a card and seeing what the engine offered for it, and half the cards a
## player selects are in hand -- a Fruit to eat, a creature to summon. Until now the hand was in
## the state and nowhere on screen, so this is the missing half of "selecting a card" rather than
## an extra.
##
## It is a 2D HUD strip and not cards laid on the table, for a reason that is about the camera
## rather than about taste: the board is viewed from ~52 degrees above, and anything laid flat in
## the near foreground is foreshortened worst exactly where the player has to READ it. The dark
## water under the arena is the empty band `CAMERA_AIM_HEIGHT` left for this.
##
## No rule here. A card is pickable when the engine named it in `legal` and dim when it did not --
## the dimming is transcription, not a judgement about what the card could do.
##
## **The top strip is a spectator's, and exists because a REPLAY hides nothing.** A recording is
## the god document (`view.spectate`), so both hands are on the wire and there is no reason to make
## somebody watch the same game twice to see them. In a live game the opponent's hand arrives as
## `{hidden, count}` and this strip simply draws nothing -- the redaction, not a check here, is
## what keeps a player from seeing it, which is the right place for that to be decided.
class_name HandBar
extends HBoxContainer

## A card in hand was selected, or deselected -- in which case `iid` is "".
signal card_picked(iid: String)

## The pointer came to rest over a card in hand. The CARD id, not the instance: what this feeds is
## the inspector, and the inspector shows a printed face. Cards in hand are Controls and eat the
## mouse, so the motion never reaches the board's handler -- the bar has to say so itself.
signal card_hovered(card_id: String)

## How tall a card in hand is, as a fraction of the viewport, so the hand keeps its proportion when
## the window is resized.
const HEIGHT_FRACTION := 0.19

## The other seat's cards are drawn smaller. They are there to be READ rather than played, and the
## top of the frame is the board's far rows rather than the empty band the bottom strip sits in.
const OTHER_HEIGHT_FRACTION := 0.13

## How far below the top edge the other seat's strip hangs, leaving `StepsBar` its own room.
const OTHER_MARGIN_TOP := 70.0

const GAP := 8

## How far a selected card lifts out of the row, as a fraction of its own height. The lift is what
## says "this one", because dimming already means something else here.
const LIFT := 0.14

const DIMMED := Color(0.45, 0.45, 0.5, 1.0)

var _selected: String = ""

## Whether this strip shows the OTHER seat's hand. Set once, at construction: a bar does not change
## sides, and a live game and a replay build the same two bars either way.
var _other: bool = false


func _init(other_side: bool = false) -> void:
	_other = other_side
	name = "OtherHandBar" if _other else "HandBar"
	add_theme_constant_override("separation", GAP)
	alignment = BoxContainer.ALIGNMENT_CENTER
	if _other:
		set_anchors_preset(Control.PRESET_TOP_WIDE)
		offset_top = OTHER_MARGIN_TOP
		grow_vertical = Control.GROW_DIRECTION_END
	else:
		set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
		grow_vertical = Control.GROW_DIRECTION_BEGIN
	# The strip itself passes clicks through to the board; only the cards in it stop them.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## The socket's three-argument door, for a strip driven by states rather than by the targeting
## layer. The other seat's is: nothing about it depends on what this player has selected.
func watch(state: Dictionary, legal: Array, _blocked: Array) -> void:
	show_hand(state, legal)


## Rebuild from a state. `hand` is a list of instance ids when this document may show it, and a
## `{hidden, count}` dictionary when it may not -- in which case the strip empties, because a
## count is the board's business and not a hand's.
func show_hand(state: Dictionary, legal: Array) -> void:
	var seat := _whose(state)
	var players: Array = state.get("players", [])
	if seat < 0 or seat >= players.size():
		return
	var player: Dictionary = players[seat]
	var hand: Variant = player.get("hand", [])
	if not (hand is Array):
		_clear()
		return

	var actors := Targets.actors(legal)
	if not hand.has(_selected):
		_selected = ""

	_clear()
	for iid in hand:
		var inst: Dictionary = state.get("instances", {}).get(iid, {})
		add_child(_slot(str(iid), inst, actors.has(iid)))


## Which seat's hand this strip draws, or -1 for none.
##
## A view names its own seat in `perspective`, and the other strip takes the seat that is not it. A
## god document -- a replay -- names nobody, so the bottom strip is seat 0 and the top is seat 1,
## which is also the side the camera defaults to when it is given no seat (`board.gd`).
func _whose(state: Dictionary) -> int:
	var perspective: Variant = state.get("perspective")
	var mine := int(perspective) if (perspective is float or perspective is int) else 0
	return (1 - mine) if _other else mine


func _clear() -> void:
	for child in get_children():
		child.queue_free()


## Which card is selected, or "" for none. Read by `targeting.gd` rather than kept there, because
## the bar has to know anyway to draw the lift.
func selected() -> String:
	return _selected


func select(iid: String) -> void:
	if iid == _selected:
		return
	_selected = iid
	for slot in get_children():
		_place(slot)


## One card, in a fixed-size slot of its own.
##
## The slot exists because an HBoxContainer owns its children's positions, so a card that lifts
## cannot be a direct child of one -- the container would put it straight back. The slot is what
## the container arranges; the card moves freely inside it.
func _slot(iid: String, inst: Dictionary, offered: bool) -> Control:
	var card_height := _card_height()
	var slot := Control.new()
	slot.name = iid
	slot.custom_minimum_size = Vector2(card_height * CardLayout.ASPECT, card_height * (1.0 + LIFT))
	slot.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var button := TextureButton.new()
	button.size = Vector2(card_height * CardLayout.ASPECT, card_height)
	button.ignore_texture_size = true
	button.stretch_mode = TextureButton.STRETCH_SCALE
	# Dim says "the engine offered nothing for this card", which is also true of every card in hand
	# when it is not this seat's turn -- the same emptiness the board shows by lighting nothing.
	button.modulate = Color.WHITE if offered else DIMMED
	# `button_down`, not `pressed`: a drag begins the moment the button goes DOWN, and `pressed`
	# only fires when it comes back up inside the control -- which is never, for a card dragged
	# out onto the board.
	# The other seat's cards can be pointed at and read, but not picked up: selecting one would
	# mean aiming an action with a card that is not this player's to play.
	if not _other:
		button.button_down.connect(_on_pressed.bind(iid))
	button.mouse_entered.connect(card_hovered.emit.bind(str(inst.get("card_id", ""))))
	slot.add_child(button)
	_place(slot)
	_fill(button, str(inst.get("card_id", "")))
	return slot


func _place(slot: Node) -> void:
	var control := slot as Control
	if control == null or control.get_child_count() == 0:
		return
	var button := control.get_child(0) as Control
	# The unselected row sits at the bottom of its slot; selecting a card moves it up by the slack.
	button.position.y = 0.0 if control.name == _selected else _card_height() * LIFT


## The face, baked by the same renderer the board uses. Asynchronous, and a state rebuild frees
## these buttons, so the node is checked for validity after the await -- the same care
## `card_piece.gd` takes for the same reason.
func _fill(button: TextureButton, card_id: String) -> void:
	if card_id == "":
		return
	var texture: Texture2D = await CardTextures.face(card_id)
	if is_instance_valid(button) and texture != null:
		button.texture_normal = texture


## Let the mouse through, or take it again.
##
## A card dragged out of the hand is released somewhere else entirely, and the release has to
## reach the board's input handler rather than being eaten by whichever card in hand the pointer
## happens to be back over. So for the length of a drag the whole bar stops taking the mouse; it
## is turned back on when the button comes up.
func set_pass_through(passing: bool) -> void:
	var how := Control.MOUSE_FILTER_IGNORE if passing else Control.MOUSE_FILTER_STOP
	for slot in get_children():
		for button in slot.get_children():
			(button as Control).mouse_filter = how


func _card_height() -> float:
	var fraction := OTHER_HEIGHT_FRACTION if _other else HEIGHT_FRACTION
	return get_viewport_rect().size.y * fraction


func _on_pressed(iid: String) -> void:
	select("" if iid == _selected else iid)
	card_picked.emit(_selected)
