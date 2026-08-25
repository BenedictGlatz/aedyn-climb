## One of the thirty tiles: a raised stone slab with a glowing rim on top of it.
##
## The slab is a **solid box, not a flat quad**, and that is the single thing that makes the grid
## read as objects rather than as lines painted on the floor: a box has a top edge for the key and
## rim lights to catch, and it casts a shadow onto the plinth. A quad has neither.
##
## The glow on top is an **additive** shader rather than the Environment's glow, because glow
## support in the Compatibility renderer cannot be relied on and Compatibility is what web export
## requires. Additive blending looks like glow on any renderer and costs nothing.
##
## Built in code rather than as a .tscn because the count comes from Protocol.BOARD_WIDTH *
## Protocol.BOARD_HEIGHT -- a hand-placed grid in the editor could silently disagree with the
## generated constants, which is the one mistake here that would be invisible on screen.
##
## The tile knows how to *look* highlighted. It does not know **when** to be: that arrives with
## `legal` from the engine at step 9. Nothing here decides anything.
class_name BoardTile
extends Node3D

const FRAME_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;

uniform vec4 tint : source_color = vec4(0.35, 0.75, 0.95, 1.0);
uniform float thickness = 0.09;
uniform float fill = 0.03;

void fragment() {
	// Distance to the tile edge in UV space: 0 at the centre, 1 at the border.
	vec2 d = abs(UV - 0.5) * 2.0;
	float edge = max(d.x, d.y);
	float border = smoothstep(1.0 - thickness - 0.04, 1.0 - thickness, edge);
	ALBEDO = tint.rgb * (border + fill);
}
"""

## How much of the tile the slab covers, leaving a groove between neighbours for the light to
## find. Without the gap the thirty slabs merge into one surface and the thickness is wasted.
const SLAB_INSET := 0.92
const SLAB_DEPTH := 0.12

const SLAB_COLOUR := Color(0.10, 0.14, 0.18)

const IDLE_TINT := Color(0.33, 0.62, 0.78, 1.0)
const HIGHLIGHT_TINT := Color(0.55, 1.0, 0.72, 1.0)

## The top face of a slab, in world units above the board plane. Pieces stand on this.
const SURFACE := SLAB_DEPTH * 0.5

var tile: Vector2i

var _material: ShaderMaterial


func _init(at: Vector2i) -> void:
	tile = at
	position = BoardSpace.world_of(at.x, at.y)
	name = "Tile_%d_%d" % [at.x, at.y]


func _ready() -> void:
	_build_slab()
	_build_glow()
	_add_click_target()


func _build_slab() -> void:
	var box := BoxMesh.new()
	box.size = Vector3(BoardSpace.TILE_SIZE * SLAB_INSET, SLAB_DEPTH,
		BoardSpace.TILE_SIZE * SLAB_INSET)

	var material := StandardMaterial3D.new()
	material.albedo_color = SLAB_COLOUR
	material.roughness = 0.65
	material.metallic = 0.1

	var slab := MeshInstance3D.new()
	slab.name = "Slab"
	slab.mesh = box
	slab.material_override = material
	add_child(slab)


func _build_glow() -> void:
	var shader := Shader.new()
	shader.code = FRAME_SHADER
	_material = ShaderMaterial.new()
	_material.shader = shader
	_material.set_shader_parameter("tint", IDLE_TINT)

	var quad := QuadMesh.new()
	quad.size = Vector2(BoardSpace.TILE_SIZE, BoardSpace.TILE_SIZE) * SLAB_INSET

	var glow := MeshInstance3D.new()
	glow.name = "Glow"
	glow.mesh = quad
	glow.material_override = _material
	glow.rotate_x(-PI / 2.0)  # a QuadMesh stands upright by default; lay it on the slab
	glow.position = Vector3(0.0, SURFACE + 0.004, 0.0)
	glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(glow)


## An Area3D so that step 9 can pick a tile from a click without raycasting the board art. It is
## here now because the tile is the only thing that knows its own coordinates.
func _add_click_target() -> void:
	var box := BoxShape3D.new()
	box.size = Vector3(BoardSpace.TILE_SIZE, 0.3, BoardSpace.TILE_SIZE)

	var shape := CollisionShape3D.new()
	shape.shape = box

	var area := Area3D.new()
	area.input_ray_pickable = true
	area.add_child(shape)
	add_child(area)


func set_highlighted(on: bool) -> void:
	_material.set_shader_parameter("tint", HIGHLIGHT_TINT if on else IDLE_TINT)
