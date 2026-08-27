## The place the board sits in: the plinth, the frame around the playfield, the backdrop, and the
## lighting. Set dressing only -- it holds no state, reads no state, and is never told about a card.
##
## Split from `board.gd` because "the place" and "the play surface" are different jobs, and because
## the two together were heading past the 300-line rule.
##
## **The backdrop is the sky, and the arena floats in it.** A landscape painting laid flat cannot
## occlude anything, so it reads as a decal however good it is. Standing it up as a wall does not
## work either at this camera angle: looking down at ~49 degrees, a distant wall only ever shows
## its bottom edge, and the horizon never enters frame. Putting it in the sky is what gives the
## camera something to see *past* the board at every angle, which is what actually reads as depth.
##
## It is darkened on purpose. The play surface has to recede so the cards can be the brightest
## thing on screen -- on a thirty-tile board where positioning is the skill, that matters more
## than the art does.
class_name Arena
extends Node3D

const BACKDROP_ART := "res://assets/art/board/board.webp"

## The backdrop wall: a cylinder standing around the whole scene, seen from the inside. A curved
## wall serves both seats at once, where a flat plane behind one end leaves the other looking at
## nothing.
##
## The numbers are chosen so the picture lands where the camera can see it, and so that **neither
## seat ever looks at a seam**.
##
## Two wraps put the two seams 180 degrees apart; turning the cylinder a quarter turn lands them on
## the left and right flanks, outside a ~45-degree half-FOV, and centres one whole copy of the
## painting behind each end of the board. Three wraps cannot do this -- seams every 120 degrees
## against seats 180 apart leaves one staring straight down a join, which is exactly what seat 1
## did. The cost is that each copy is 50 x 22 rather than the source's 3:2, so the picture is
## stretched about half again horizontally. On a distant backdrop that is worth paying.
const BACKDROP_RADIUS := 16.0
const BACKDROP_HEIGHT := 22.0
const BACKDROP_REPEATS := 2.0
const BACKDROP_CENTRE_Y := -1.1
const BACKDROP_TURN_DEGREES := 90.0

## How far the backdrop is knocked back. Full brightness competes with the cards.
const BACKDROP_TINT := Color(0.74, 0.80, 0.88)

## Below the painting's horizon is pale water, and past the sides of the plinth it shows as a grey
## hill sitting behind the board. Fading it into atmosphere instead is what makes the arena read as
## floating rather than as standing in a puddle.
##
## These are **v coordinates on the image, which run downward from its top** -- so the water is at
## a HIGH v, not a low one. Getting that backwards darkens the sky and leaves the water, which
## looks like the fade simply did nothing.
const BACKDROP_FADE_BEGIN := 0.56
const BACKDROP_FADE_END := 0.88
const BACKDROP_DEPTHS := Color(0.07, 0.11, 0.19)

const BACKDROP_SHADER := """
shader_type spatial;
render_mode unshaded, cull_front, depth_draw_never;

uniform sampler2D art : source_color, filter_linear_mipmap;
uniform vec4 tint : source_color = vec4(1.0);
uniform vec4 depths : source_color = vec4(0.09, 0.15, 0.25, 1.0);
uniform float repeats = 3.0;
uniform float fade_begin = 0.66;
uniform float fade_end = 0.80;

void fragment() {
	vec3 painted = texture(art, vec2(UV.x * repeats, UV.y)).rgb * tint.rgb;
	// v runs downward, so a HIGH v is the bottom of the picture: 0 above the horizon, 1 below it.
	float sunk = smoothstep(fade_begin, fade_end, UV.y);
	ALBEDO = mix(painted, depths.rgb, sunk);
}
"""

const STONE_DARK := Color(0.10, 0.13, 0.16)
const STONE_RAIL := Color(0.20, 0.26, 0.31)

## The rails frame the PLAYFIELD; the plinth has to reach around the zone columns on both flanks
## as well, so its size comes from ZoneLayout rather than from a margin on the grid. Keeping the
## rails tight to the grid is what tells a player which part of the table is played on.
const PLINTH_MARGIN := 1.6
const RAIL_MARGIN := 0.15
const RAIL_WIDTH := 0.3
const RAIL_HEIGHT := 0.1
const PLINTH_DEPTH := 1.1


func _ready() -> void:
	_build_lighting()
	_build_plinth()
	_build_rails()
	_build_backdrop()


func _grid_size() -> Vector2:
	return Vector2(Protocol.BOARD_WIDTH, Protocol.BOARD_HEIGHT) * BoardSpace.TILE_SIZE


func _build_lighting() -> void:
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = _sky()

	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.52, 0.60, 0.74)
	# Low. A bright ambient flattens the slabs into the plinth and undoes the thickness they were
	# given; the key and rim lights are what should be doing the shaping.
	environment.ambient_light_energy = 0.28
	# Very light, and only to soften the far end of the board. Enough fog to read as distance was
	# also enough to haze the near tiles into the same pale blue as the sky.
	environment.fog_enabled = true
	environment.fog_light_color = Color(0.34, 0.45, 0.58)
	environment.fog_density = 0.004
	# The sky is at infinite depth, so fog applies to it at FULL strength by default -- it stops
	# being a sky and becomes a flat sheet of fog_light_color. Seen past the open bottom of the
	# backdrop cylinder, that sheet reads as a large pale dome sitting behind the board, and no
	# amount of retuning the sky's own colours touches it. Fog belongs on the geometry only.
	environment.fog_sky_affect = 0.0

	var world := WorldEnvironment.new()
	world.environment = environment
	add_child(world)

	var key := DirectionalLight3D.new()
	key.name = "KeyLight"
	key.light_energy = 1.25
	key.light_color = Color(1.0, 0.94, 0.82)
	key.shadow_enabled = true
	key.rotation_degrees = Vector3(-58.0, -35.0, 0.0)
	add_child(key)

	# The rim light. It casts no shadow and is dim: its whole job is to catch the top edge of the
	# tile slabs and the card edges from behind, which is what stops a piece looking pasted on.
	var rim := DirectionalLight3D.new()
	rim.name = "RimLight"
	rim.light_energy = 0.7
	rim.light_color = Color(0.55, 0.74, 1.0)
	rim.shadow_enabled = false
	rim.rotation_degrees = Vector3(-14.0, 145.0, 0.0)
	add_child(rim)


## A plain gradient behind everything, so any gap above or past the backdrop wall reads as
## distance rather than as a hole.
##
## **Its ground half must match the backdrop's depths colour.** The backdrop cylinder is open at
## the bottom, so any sightline passing under its lower rim lands on the sky's ground hemisphere
## instead, and the rim itself -- a circle seen from inside -- projects as a smooth curve across
## the frame. Matched, the seam is invisible; unmatched, it reads as a hill nobody modelled.
## `fog_sky_affect` above is the other half of the same fix.
##
## The art is deliberately NOT used as a panorama here. A panorama maps the image's vertical to a
## full 180 degrees of elevation, and a camera looking down at a board spends all of it in the
## ground pole -- which for this picture is the flat pale water. It renders, and it renders as
## nothing. The wall is predictable where the sky is not.
func _sky() -> Sky:
	var sky := Sky.new()
	var plain := ProceduralSkyMaterial.new()
	plain.sky_top_color = Color(0.20, 0.34, 0.52)
	plain.sky_horizon_color = Color(0.55, 0.64, 0.74)
	plain.ground_bottom_color = BACKDROP_DEPTHS
	plain.ground_horizon_color = BACKDROP_DEPTHS
	sky.sky_material = plain
	return sky


func _stone(colour: Color, roughness: float) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = colour
	material.roughness = roughness
	material.metallic = 0.05
	return material


func _slab(size: Vector3, at: Vector3, material: StandardMaterial3D, name_: String) -> void:
	var box := BoxMesh.new()
	box.size = size
	var mesh := MeshInstance3D.new()
	mesh.name = name_
	mesh.mesh = box
	mesh.position = at
	mesh.material_override = material
	add_child(mesh)


## The block the whole board stands on. Its top is exactly y = 0, so tiles and pieces can be
## positioned against the board plane without knowing the plinth exists.
func _build_plinth() -> void:
	var table := ZoneLayout.table_size()
	var grid := _grid_size()
	_slab(Vector3(maxf(table.x, grid.x + PLINTH_MARGIN), PLINTH_DEPTH,
			maxf(table.y, grid.y + PLINTH_MARGIN)),
		Vector3(0.0, -PLINTH_DEPTH * 0.5, 0.0),
		_stone(STONE_DARK, 0.9), "Plinth")


## Four rails enclosing the playfield. The frame is what makes the grid read as a made object
## sitting in a place, rather than lines painted on a floor.
func _build_rails() -> void:
	var grid := _grid_size()
	var half := grid * 0.5
	var offset := RAIL_MARGIN + RAIL_WIDTH * 0.5
	var material := _stone(STONE_RAIL, 0.55)
	var height := RAIL_HEIGHT * 0.5
	var span := grid + Vector2.ONE * (RAIL_MARGIN + RAIL_WIDTH) * 2.0

	for side in [-1.0, 1.0]:
		_slab(Vector3(span.x, RAIL_HEIGHT, RAIL_WIDTH),
			Vector3(0.0, height, (half.y + offset) * side),
			material, "RailZ%d" % int(side))
		_slab(Vector3(RAIL_WIDTH, RAIL_HEIGHT, span.y),
			Vector3((half.x + offset) * side, height, 0.0),
			material, "RailX%d" % int(side))


func _build_backdrop() -> void:
	if not ResourceLoader.exists(BACKDROP_ART):
		print("arena: no backdrop at %s; sky only" % BACKDROP_ART)
		return

	var wall := CylinderMesh.new()
	wall.top_radius = BACKDROP_RADIUS
	wall.bottom_radius = BACKDROP_RADIUS
	wall.height = BACKDROP_HEIGHT
	wall.cap_top = false
	wall.cap_bottom = false
	wall.radial_segments = 96

	# A shader rather than a StandardMaterial3D, only for the fade. Unshaded because it is a
	# painted distance: lighting it would make the sun in the picture argue with the sun in the
	# scene. Seen from inside, so the outward-facing side is the culled one.
	var shader := Shader.new()
	shader.code = BACKDROP_SHADER
	var material := ShaderMaterial.new()
	material.shader = shader
	material.set_shader_parameter("art", load(BACKDROP_ART))
	material.set_shader_parameter("tint", BACKDROP_TINT)
	material.set_shader_parameter("depths", BACKDROP_DEPTHS)
	material.set_shader_parameter("repeats", BACKDROP_REPEATS)
	material.set_shader_parameter("fade_begin", BACKDROP_FADE_BEGIN)
	material.set_shader_parameter("fade_end", BACKDROP_FADE_END)

	var mesh := MeshInstance3D.new()
	mesh.name = "Backdrop"
	mesh.mesh = wall
	mesh.material_override = material
	mesh.position = Vector3(0.0, BACKDROP_CENTRE_Y, 0.0)
	mesh.rotate_y(deg_to_rad(BACKDROP_TURN_DEGREES))
	mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mesh)
