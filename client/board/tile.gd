## One of the thirty tiles: a glowing frame laid on the table, and a box to click on later.
##
## Built in code rather than as a .tscn because there is no art to lay out yet and the count comes
## from Protocol.BOARD_WIDTH * Protocol.BOARD_HEIGHT -- a hand-placed grid in the editor could
## silently disagree with the generated constants, which is the one mistake here that would be
## invisible on screen.
##
## The frame is drawn with an **additive** shader rather than by the Environment's glow, because
## glow support in the Compatibility renderer cannot be relied on and Compatibility is what web
## export requires. Additive blending looks like glow on any renderer and costs nothing.
##
## The tile knows how to *look* highlighted. It does not know **when** to be: that arrives with
## `legal` from the engine at step 9. Nothing here decides anything.
class_name BoardTile
extends Node3D

const FRAME_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;

uniform vec4 tint : source_color = vec4(0.35, 0.75, 0.95, 1.0);
uniform float thickness = 0.07;
uniform float fill = 0.05;

void fragment() {
	// Distance to the tile edge in UV space: 0 at the centre, 1 at the border.
	vec2 d = abs(UV - 0.5) * 2.0;
	float edge = max(d.x, d.y);
	float border = smoothstep(1.0 - thickness - 0.03, 1.0 - thickness, edge);
	ALBEDO = tint.rgb * (border + fill);
}
"""

## Slightly above the table so the frame does not fight the board art for the same depth.
const HOVER := 0.012

const IDLE_TINT := Color(0.33, 0.62, 0.78, 1.0)
const HIGHLIGHT_TINT := Color(0.55, 1.0, 0.72, 1.0)

var tile: Vector2i

var _material: ShaderMaterial


func _init(at: Vector2i) -> void:
	tile = at
	position = BoardSpace.world_of(at.x, at.y) + Vector3(0.0, HOVER, 0.0)
	name = "Tile_%d_%d" % [at.x, at.y]


func _ready() -> void:
	var shader := Shader.new()
	shader.code = FRAME_SHADER
	_material = ShaderMaterial.new()
	_material.shader = shader
	_material.set_shader_parameter("tint", IDLE_TINT)

	var quad := QuadMesh.new()
	quad.size = Vector2(BoardSpace.TILE_SIZE, BoardSpace.TILE_SIZE) * 0.94

	var frame := MeshInstance3D.new()
	frame.mesh = quad
	frame.material_override = _material
	frame.rotate_x(-PI / 2.0)  # a QuadMesh stands upright by default; lay it on the table
	add_child(frame)

	_add_click_target()


## An Area3D so that step 9 can pick a tile from a click without raycasting the board art. It is
## here now because the tile is the only thing that knows its own coordinates.
func _add_click_target() -> void:
	var box := BoxShape3D.new()
	box.size = Vector3(BoardSpace.TILE_SIZE, 0.2, BoardSpace.TILE_SIZE)

	var shape := CollisionShape3D.new()
	shape.shape = box

	var area := Area3D.new()
	area.input_ray_pickable = true
	area.add_child(shape)
	add_child(area)


func set_highlighted(on: bool) -> void:
	_material.set_shader_parameter("tint", HIGHLIGHT_TINT if on else IDLE_TINT)
