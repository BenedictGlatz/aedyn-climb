## A card standing on a tile.
##
## Two layers, and the split is the point:
##
## * the **printed face** is `CardFace`, baked once per card id into a texture by
##   `card_textures.gd`. Everything on it is card data -- name, cost, printed stats, patterns,
##   rows -- and none of it changes during a game.
## * the **live state** is drawn on top of it here: who controls the card, whether it is
##   exhausted, and how much damage it has taken. Facing is not in that list because facing is
##   the piece's ROTATION (see `BoardSpace.facing_basis`) -- and now that the face carries the
##   card's own attack chevrons, rotating the card points them the way the card really hits.
##
## **The stats a piece prints are the LIVE ones**, and that is protocol 2.5 rather than a change of
## mind about hard rule 1. The client still does no arithmetic: `instance.effective` arrives on the
## wire already summed -- base stats, every modifier, every aura, damage taken off -- because it is
## exactly the sum the client may not do. Before it existed the piece printed the card's printed
## stats and the raw `damage` beside them, which said nothing at all about a creature standing
## under a +2/+0 aura.
##
## The face is baked with those numbers on it rather than having them drawn over the top, so there
## is still ONE card renderer (Q54) and a live badge sits exactly where the printed one did. What
## stays an overlay is what is not a number on the card: exhaustion dims the whole face.
class_name CardPiece
extends Node3D

const SIZE := Vector2(0.82, 1.02)

## Controller, not owner. This is what the ASCII renderer's leading digit prints, and a creature
## taken over by the opponent has to read as theirs. Now a rim around the face rather than the
## whole face: the face is the card, and the colour says whose it is.
const SIDE_COLOUR := {
	0: Color(0.22, 0.52, 0.86),
	1: Color(0.84, 0.31, 0.28),
}

## Face down (Q56): nothing about it is public, so it gets a blank back and no overlay.
const BACK_COLOUR := Color(0.18, 0.16, 0.22)

## The halo a card wears when the engine offered an action against it -- a strike target, or a
## Consumer for a Fruit in hand.
##
## It has to be on the CARD and not only on the tile, and that is what the first targeting render
## showed: a card covers its own tile almost entirely, so lighting the square underneath a strike
## target lit nothing a player could see.
##
## **Green for your own cards, red for the opponent's.** Both are legal -- the Consumer of a Fruit
## may be your opponent's card, and a strike target always is -- but they are opposite intentions,
## and one colour for both makes feeding the enemy Harvester look like feeding your own. The
## controller is on the wire, so this is reading the state, not judging it: `SIDE_COLOUR` above
## already says whose a card is, and this says the same thing at a moment when it matters more.
const OFFERED_COLOUR := {
	true: Color(0.40, 1.0, 0.55),   ## yours
	false: Color(1.0, 0.42, 0.38),  ## theirs
}
const HALO := 1.22

## The halo of a target a RULE is withholding -- slate rather than green or red, because it is
## neither yours to help nor theirs to hit right now. The card is dimmed with it (see
## `set_withheld`), which is the same grey the market uses for a card you cannot buy: one
## vocabulary for "the engine did not offer this", wherever it appears.
const WITHHELD_COLOUR := Color(0.62, 0.65, 0.72)

## How much of a card is left when it is dimmed. Used for a market card the engine did not offer
## -- the same statement the hand makes by dimming a card with nothing to do, and read off `legal`
## by whoever calls it rather than decided here.
const DIMMED := Color(0.42, 0.44, 0.50)

var _face: MeshInstance3D
var _rim: MeshInstance3D
var _halo: MeshInstance3D
var _flags: Label3D
var _dimmed := false


## Takes the orientation rather than a seat, because where a card lies is the caller's business:
## standing on a tile, flat in a player's pile, or turned sideways in the shared market. `scale_by`
## shrinks it -- a card beside the board is reference, not a combatant.
func _init(orientation: Basis, scale_by: float = 1.0) -> void:
	basis = orientation.scaled(Vector3.ONE * scale_by)


func _ready() -> void:
	# Behind the rim and wider still, so an offered card grows a second edge OUTSIDE the one that
	# says whose it is. Two rings rather than a recoloured one: whose card it is stays true while
	# it is being aimed at, which for a strike target is the half that matters.
	_halo = _make_quad(SIZE * HALO, -0.002)
	_halo.visible = false
	# The rim sits a hair behind the face and a hair wider, so it reads as a coloured edge around
	# the card rather than as a tint over the artwork.
	_rim = _make_quad(SIZE * 1.06, 0.0)
	_face = _make_quad(SIZE, 0.004)

	_flags = Label3D.new()
	# A big font at a small pixel_size rather than the reverse: Label3D rasterises at font_size, so
	# this is what keeps the overlay crisp when the camera is close and the card is scaled down.
	_flags.font_size = 85
	_flags.pixel_size = 0.0012
	_flags.position = Vector3(0.0, -SIZE.y * 0.5 + 0.06, 0.012)
	_flags.modulate = Color.WHITE
	_flags.outline_size = 16
	_flags.outline_modulate = Color(0.0, 0.0, 0.0, 0.9)
	_flags.no_depth_test = false
	# Label3D casts a shadow by default, which lands on the table as a black smear beside the
	# card. Text is not a physical object on this board; it should not throw one.
	_flags.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_flags.width = SIZE.x / _flags.pixel_size
	_flags.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(_flags)


func _make_quad(quad_size: Vector2, lift: float) -> MeshInstance3D:
	var quad := QuadMesh.new()
	quad.size = quad_size
	var instance := MeshInstance3D.new()
	instance.mesh = quad
	instance.position = Vector3(0.0, 0.0, lift)
	add_child(instance)
	return instance


## Wear the offered halo, or stop wearing it. Set from `legal` by `board.gd` and never worked out
## here -- this node knows what it is showing, not what may be done to it. `mine` likewise arrives
## already decided, from the viewing seat and this card's controller.
func set_offered(on: bool, mine: bool = true) -> void:
	_halo.visible = on
	if on:
		_halo.material_override = _flat(OFFERED_COLOUR[mine])


## Wear the withheld halo: a target the geometry reached and a rule took away. Read out of
## `blocked` by `board.gd`, never worked out here.
##
## It **dims the card as well as ringing it**, because a card covers its own tile -- the hatched
## square underneath is invisible behind the very card it is about, which is the lesson step 9
## learned about strike targets and it applies twice as hard to a state that means "not this one".
func set_withheld(on: bool) -> void:
	if on:
		_halo.visible = true
		_halo.material_override = _flat(WITHHELD_COLOUR)
	set_dimmed(on)


## Grey the card out. Set from `legal` by whoever owns the pile it is in -- this node knows what
## it is showing, not what may be done with it.
##
## Applied to the face's material, so it survives the asynchronous bake: `_apply_face` reads the
## flag when the texture finally arrives, which is usually after this has been called.
func set_dimmed(on: bool) -> void:
	if on == _dimmed:
		return
	_dimmed = on
	var material := _face.material_override as StandardMaterial3D
	if material != null and material.albedo_texture != null:
		material.albedo_color = DIMMED if on else Color.WHITE


## Show one instance from the state. `inst` is the raw dictionary off the wire.
func show_instance(inst: Dictionary) -> void:
	var controller: int = int(inst.get("controller", 0))
	var card_id: Variant = inst.get("card_id")

	_rim.material_override = _flat(SIDE_COLOUR.get(controller, Color.DIM_GRAY)
		if card_id != null else BACK_COLOUR)
	_face.material_override = _flat(BACK_COLOUR)
	# A face-down card says nothing. On a pile the count beside it is the information, and a "?"
	# only competes with it; on the field the dark back already says everything that is public.
	_flags.text = "" if card_id == null else _flag_text(inst)

	if card_id != null:
		# `effective` is absent for a card with no stats -- a Fruit set on a Consumer -- and an
		# empty dictionary is what asks for the card exactly as printed.
		_apply_face(str(card_id), bool(inst.get("exhausted", false)),
			inst.get("effective", {}))


## Baking a face is asynchronous -- it renders through a SubViewport -- and a state rebuild frees
## every piece, so the node may be gone by the time the texture is ready. Hence the validity check
## rather than an assumption that `self` survived the await.
func _apply_face(card_id: String, exhausted: bool, live: Dictionary = {}) -> void:
	var texture: Texture2D = await CardTextures.face(card_id, live)
	if not is_instance_valid(self) or texture == null:
		return
	var material := _flat(Color.WHITE)
	material.albedo_texture = texture
	# Exhausted reads as a card turned sideways on the table, which this board cannot do -- the
	# rotation IS the facing here (see BoardSpace.facing_basis). So it dims instead.
	material.albedo_color = (DIMMED if _dimmed
		else (Color(0.55, 0.55, 0.6) if exhausted else Color.WHITE))
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_face.material_override = material


## Unshaded: a card face is information, not scenery. The key light is fixed in world space, so a
## lit face would read bright from seat 0 and dark from seat 1 -- the same card telling the two
## players different things. The card still CASTS a shadow, which is what grounds it on the tile;
## it just does not receive one.
func _flat(colour: Color) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = colour
	return material


## What the wire says about this card that the face cannot show.
##
## `damage` used to be printed here and no longer is: the heart now says how much HP is LEFT,
## which is the same fact told the way a player reads it. Two of them would be one number said
## twice, and a player would have to do the subtraction to check they agreed.
func _flag_text(inst: Dictionary) -> String:
	return tr("ui.label.exhausted") if bool(inst.get("exhausted", false)) else ""
