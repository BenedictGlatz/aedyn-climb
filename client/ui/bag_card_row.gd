## One card in the Starter Bag screen: its face, and the two buttons that change how many of it are
## packed.
##
## Split out of `bag_builder.gd` when Save/Load pushed that file past the 300-line limit. The cut is
## by KIND rather than by size, which is what makes it worth having: the builder owns the BAG --
## what is in it, whether it is legal, what is sent -- and this owns one row of a picture. It counts
## nothing and decides nothing; it is handed a number and reports a press.
class_name BagCardRow
extends HBoxContainer

## The player pressed + or -, by this much. The builder does the arithmetic, because the total is
## the thing a rule is about and a row cannot see the total.
signal changed(card_id: String, by: int)

var _card_id: String
var _count: Label


func _init(card_id: String, gap: int, card_height: float) -> void:
	name = "BagCardRow_%s" % card_id
	_card_id = card_id
	add_theme_constant_override("separation", gap)

	var face := TextureRect.new()
	face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
	# **`EXPAND_IGNORE_SIZE` or the card is drawn at the TEXTURE's size.** A TextureRect's minimum
	# size is its texture's by default, and the detail bake is 1024 px tall -- which silently
	# overrode `custom_minimum_size` and pushed the buttons off the bottom of the screen.
	face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	face.custom_minimum_size = Vector2(card_height * CardLayout.ASPECT, card_height)
	add_child(face)
	_fill_face(face)

	var stepper := VBoxContainer.new()
	stepper.alignment = BoxContainer.ALIGNMENT_CENTER
	stepper.add_theme_constant_override("separation", gap)
	add_child(stepper)

	_chip(stepper, tr("ui.bag.more"), 1)
	_count = Label.new()
	_count.add_theme_font_size_override("font_size", 30)
	_count.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	stepper.add_child(_count)
	_chip(stepper, tr("ui.bag.less"), -1)


## How many of this card are packed. Pushed in by the builder rather than counted here, so there is
## one tally and the row is only ever showing it.
func show_count(count: int) -> void:
	_count.text = str(count)


## The renderer the board and the inspector use (Q54: one implementation), at the detail size --
## this is a screen a card is read on.
func _fill_face(face: TextureRect) -> void:
	var texture: Texture2D = await CardTextures.face(_card_id, {},
		CardLayout.DETAIL_TEXTURE_HEIGHT)
	if is_instance_valid(face) and texture != null:
		face.texture = texture


## Always pressable. The engine gates the BAG, not the buttons, and a stepper that greyed itself
## out would be the client deciding a rule.
func _chip(parent: Control, text: String, by: int) -> void:
	parent.add_child(StepChip.button(text, func() -> void: changed.emit(_card_id, by)))
