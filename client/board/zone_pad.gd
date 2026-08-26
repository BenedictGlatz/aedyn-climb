## One slot beside the board: a marked-out space, and a count when something is stacked in it.
##
## Deliberately quieter than a BoardTile. A tile is played on and has to draw the eye; a pad is
## reference, so it is a thin outline and a number. Minimal is the point -- these fill both flanks,
## and thirteen of them competing with the playfield would be worse than not drawing them at all.
##
## Holds no state and reads none. `show_count` is told what to say.
class_name ZonePad
extends Node3D

const PAD_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;

uniform vec4 tint : source_color = vec4(0.30, 0.44, 0.56, 1.0);
uniform float thickness = 0.06;

void fragment() {
	vec2 d = abs(UV - 0.5) * 2.0;
	float edge = max(d.x, d.y);
	// Outline only, no fill: a pad marks a space rather than lighting one.
	ALBEDO = tint.rgb * smoothstep(1.0 - thickness - 0.05, 1.0 - thickness, edge);
}
"""

const TINT := Color(0.26, 0.40, 0.52, 1.0)

## The printed cost, on the two states it is read in. Amber for a card the engine offered, grey
## for one it did not -- the same split the card itself gets, so the price and the card agree.
const AFFORDABLE := Color(1.0, 0.88, 0.55)
const UNAFFORDABLE := Color(0.52, 0.54, 0.60)

## Slightly bigger than the card that sits in it, so the outline reads as a space to put something
## in rather than as a border drawn on the card.
const MARGIN := 1.18

var zone: String
var seat: int
var index: int
var sideways: bool
var mirrored: bool

var _count: Label3D
var _cost: Label3D
## The slot's footprint on the table, in world units. Kept so a click can be tested against it --
## the pads are laid out here, so what they cover is answered here too.
var _extent := Vector2.ZERO


func _init(slot: Dictionary) -> void:
	zone = str(slot["zone"])
	seat = int(slot["seat"])
	index = int(slot["index"])
	sideways = bool(slot.get("sideways", false))
	mirrored = bool(slot.get("mirrored", false))
	position = slot["at"]
	name = "Pad_%s_%d_%d" % [zone, seat, index]


func _ready() -> void:
	var card := CardPiece.SIZE * ZoneLayout.CARD_SCALE * MARGIN
	# A turned card is wider than it is tall, and its outline has to turn with it.
	var size := Vector2(card.y, card.x) if sideways else card
	_extent = size * 0.5

	var shader := Shader.new()
	shader.code = PAD_SHADER
	var material := ShaderMaterial.new()
	material.shader = shader
	material.set_shader_parameter("tint", TINT)

	var quad := QuadMesh.new()
	quad.size = size

	var outline := MeshInstance3D.new()
	outline.name = "Outline"
	outline.mesh = quad
	outline.material_override = material
	outline.rotate_x(-PI / 2.0)  # lay it on the table
	outline.position = Vector3(0.0, 0.012, 0.0)
	outline.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(outline)

	_count = Label3D.new()
	_count.name = "Count"
	_count.font_size = 128
	_count.pixel_size = 0.0016
	_count.outline_size = 14
	_count.outline_modulate = Color(0.0, 0.0, 0.0, 0.9)
	_count.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Turned the same way as whatever sits in the slot, so a count never reads at odds with its
	# own pile. The shared column is sideways and belongs to no player; the owned piles face their
	# owner, like the cards in them.
	if sideways:
		_count.basis = BoardSpace.sideways_basis(mirrored)
	else:
		_count.basis = BoardSpace.flat_basis(maxi(seat, 0))
	_count.position = Vector3(0.0, 0.10, 0.0)
	_count.text = ""
	add_child(_count)

	# The price sits at the near CORNER of the slot rather than over the middle of it, so it
	# never lands on the card's own art. Same orientation as the card, for the same reason the
	# count has it.
	_cost = Label3D.new()
	_cost.name = "Cost"
	_cost.font_size = 110
	_cost.pixel_size = 0.0016
	_cost.outline_size = 16
	_cost.outline_modulate = Color(0.0, 0.0, 0.0, 0.95)
	_cost.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_cost.basis = _count.basis
	_cost.position = Vector3(0.0, 0.10, 0.0) + _cost.basis * Vector3(
		-size.x * 0.5 + 0.10, -size.y * 0.5 + 0.10, 0.0)
	_cost.text = ""
	add_child(_cost)


## Whether a point on the table, in world coordinates, falls inside this slot.
func covers(world: Vector3) -> bool:
	var offset := world - position
	return absf(offset.x) <= _extent.x and absf(offset.z) <= _extent.y


## `count` of -1 means "do not say" -- an Observation slot shows its card, not a number.
func show_count(count: int) -> void:
	_count.text = "" if count < 0 else str(count)


## What this seat would pay for the card in this slot, or -1 for a slot that shows no price.
##
## The price, not the printed cost -- and both halves of it come from the engine. The number is
## `state.prices` (protocol 2.4), which already carries the cross-buy surcharge and Q33's
## exemption for a card of your own faction; whether it can be afforded is whether the engine put
## a BUY for this slot in `legal`. The client works out neither, which is what keeps a rule from
## being restated in GDScript.
func show_cost(cost: int, affordable: bool) -> void:
	_cost.text = "" if cost < 0 else str(cost)
	_cost.modulate = AFFORDABLE if affordable else UNAFFORDABLE
