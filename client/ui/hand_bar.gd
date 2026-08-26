## The seat's own hand, along the bottom of the frame.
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

const GAP := 8

## How far a selected card lifts out of the row, as a fraction of its own height. The lift is what
## says "this one", because dimming already means something else here.
const LIFT := 0.14

const DIMMED := Color(0.45, 0.45, 0.5, 1.0)

var _selected: String = ""


func _init() -> void:
	name = "HandBar"
	add_theme_constant_override("separation", GAP)
	alignment = BoxContainer.ALIGNMENT_CENTER
	set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	grow_vertical = Control.GROW_DIRECTION_BEGIN
	# The strip itself passes clicks through to the board; only the cards in it stop them.
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## Rebuild from a state. `hand` is a list of instance ids for the seat's own hand and a
## `{hidden, count}` dictionary for anyone else's -- the second is not this bar's business, since a
## client only ever shows its own.
func show_hand(state: Dictionary, legal: Array) -> void:
	var perspective: Variant = state.get("perspective")
	if not (perspective is float or perspective is int):
		return  # a "god" view is nobody's seat and has no hand of its own
	var player: Dictionary = state.get("players", [])[int(perspective)]
	var hand: Variant = player.get("hand", [])
	if not (hand is Array):
		return

	var actors := Targets.actors(legal)
	if not hand.has(_selected):
		_selected = ""

	for child in get_children():
		child.queue_free()
	for iid in hand:
		var inst: Dictionary = state.get("instances", {}).get(iid, {})
		add_child(_slot(str(iid), inst, actors.has(iid)))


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
	return get_viewport_rect().size.y * HEIGHT_FRACTION


func _on_pressed(iid: String) -> void:
	select("" if iid == _selected else iid)
	card_picked.emit(_selected)
