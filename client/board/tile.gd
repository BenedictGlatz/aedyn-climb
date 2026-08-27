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
## `legal` from the engine, read by `targets.gd`. Nothing here decides anything.
##
## It carries **no collision shape**, and that is step 9's answer rather than an omission. Picking
## a tile out of a click is a ray against the flat plane the board lies in, which `board.gd` does
## with arithmetic that `BoardSpace.tile_of` already had to exist for. Thirty Area3Ds would have
## been a second, physics-shaped copy of a mapping this project deliberately keeps in one place.
class_name BoardTile
extends Node3D

const FRAME_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;

uniform vec4 tint : source_color = vec4(0.35, 0.75, 0.95, 1.0);
uniform float thickness = 0.09;
uniform float fill = 0.03;
// Stripes per tile across the rim. 0 is a solid rim; anything else hatches it, which is how the
// withheld state differs in FORM rather than only in colour.
uniform float dash = 0.0;

void fragment() {
	// Distance to the tile edge in UV space: 0 at the centre, 1 at the border.
	vec2 d = abs(UV - 0.5) * 2.0;
	float edge = max(d.x, d.y);
	float border = smoothstep(1.0 - thickness - 0.04, 1.0 - thickness, edge);
	// Diagonal, so the hatching crosses every side of the square rather than running along two of
	// them and disappearing on the other two.
	float stripe = step(0.5, fract((UV.x + UV.y) * max(dash, 1.0)));
	float hatched = mix(1.0, stripe, step(0.001, dash));
	ALBEDO = tint.rgb * (border * hatched + fill);
}
"""

## How much of the tile the slab covers, leaving a groove between neighbours for the light to
## find. Without the gap the thirty slabs merge into one surface and the thickness is wasted.
const SLAB_INSET := 0.92
const SLAB_DEPTH := 0.12

const SLAB_COLOUR := Color(0.10, 0.14, 0.18)

## Four states, and they have to be told apart across a table: the ordinary grid, the tile the
## selected card is standing on, and a tile the ENGINE offered for it -- green when it is yours or
## empty, red when the opponent's card is standing on it.
##
## **Colour alone is not enough, and finding that out is what the first version was for.** Idle
## blue and offered green differ on paper, but a tile is a thin rim seen from 52 degrees away, and
## at that size two mid-brightness hues read as the same tile -- the first render had to be
## difference-checked against an unselected one to prove the highlight was there at all. So the
## states differ in how MUCH of the tile is lit as well: idle is a rim, offered floods the whole
## square. That difference survives the distance, the angle, and a colourblind player.
##
## **The green/red split is a different question, and it is about intent rather than legibility.**
## The Consumer of a Fruit may be the opponent's card and a strike target always is -- both legal,
## both offered by the engine, and opposite intentions. One colour for the pair makes feeding the
## enemy Harvester look like feeding your own. An empty offered square is green: no card is
## standing on it, so there is no side for it to take.
## The fifth state, and the newest: a tile the geometry reached that a RULE is withholding -- a
## Taunt card nearby takes every other target an attacker had. It is the size of an offered tile,
## because that is the point of it (this square WOULD be a target), hatched and unfilled and grey,
## because it is not one. Hollow-and-hatched against offered's flood is a difference of form; the
## grey only agrees with it.
##
## Drawn from `blocked`, which the engine sends beside `legal` for exactly this. The client is not
## working out what would otherwise be reachable -- that is geometry, and geometry is a rule.
const IDLE := {"tint": Color(0.33, 0.62, 0.78, 1.0), "thickness": 0.09, "fill": 0.03, "dash": 0.0}
const SELECTED := {"tint": Color(1.0, 0.78, 0.25, 1.0), "thickness": 0.16, "fill": 0.14, "dash": 0.0}
const OFFERED := {"tint": Color(0.40, 1.0, 0.55, 1.0), "thickness": 0.22, "fill": 0.30, "dash": 0.0}
const OFFERED_ENEMY := {"tint": Color(1.0, 0.42, 0.38, 1.0), "thickness": 0.22, "fill": 0.30, "dash": 0.0}
const WITHHELD := {"tint": Color(0.70, 0.72, 0.78, 1.0), "thickness": 0.22, "fill": 0.0, "dash": 14.0}

enum Lit {IDLE, SELECTED, OFFERED, OFFERED_ENEMY, WITHHELD}

const LOOK := {
	Lit.IDLE: IDLE,
	Lit.SELECTED: SELECTED,
	Lit.OFFERED: OFFERED,
	Lit.OFFERED_ENEMY: OFFERED_ENEMY,
	Lit.WITHHELD: WITHHELD,
}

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
	set_lit(Lit.IDLE)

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


func set_lit(how: Lit) -> void:
	# The look is a table of shader parameters rather than three lines each setting `tint`, because
	# the states differ in more than colour and a fourth state should be a row, not a branch.
	var look: Dictionary = LOOK[how]
	for parameter in look:
		_material.set_shader_parameter(parameter, look[parameter])
