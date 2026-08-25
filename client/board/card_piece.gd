## A card standing on a tile.
##
## A placeholder until step 8 brings real art and step 7 brings the card frame: a coloured quad
## with labels on it. What it shows is deliberately **only what the wire says**.
##
## In particular there is no attack and no remaining HP. The state carries `damage` and
## `modifiers`; turning those into effective stats is `effective.stats()` and
## `effective.remaining_hp()` in the engine -- base stats from the card JSON, plus every modifier,
## minus damage. Summing modifiers here would be game logic in the client, which CLAUDE.md hard
## rule 1 forbids, and it would be wrong the first time an aura changed underneath us. So the
## piece prints raw `damage` and leaves the arithmetic where the rules live.
##
## The name shown is the raw `card_id` (`chomper`, `nobb_apprentice`). That is a stable identifier
## rather than a hardcoded user-facing string, so the i18n rule holds; localized names arrive with
## step 7's translation build.
class_name CardPiece
extends Node3D

const SIZE := Vector2(0.82, 1.02)

## Controller, not owner. This is what the ASCII renderer's leading digit prints, and a creature
## taken over by the opponent has to read as theirs.
const SIDE_COLOUR := {
	0: Color(0.22, 0.52, 0.86),
	1: Color(0.84, 0.31, 0.28),
}

const FACING_GLYPH := {"N": "^", "S": "v"}

var _face: MeshInstance3D
var _label: Label3D
var _flags: Label3D


## Takes the orientation rather than a seat, because where a card lies is the caller's business:
## standing on a tile, flat in a player's pile, or turned sideways in the shared market. `scale_by`
## shrinks it -- a card beside the board is reference, not a combatant.
func _init(orientation: Basis, scale_by: float = 1.0) -> void:
	basis = orientation.scaled(Vector3.ONE * scale_by)


func _ready() -> void:
	var quad := QuadMesh.new()
	quad.size = SIZE

	var face := MeshInstance3D.new()
	face.mesh = quad
	add_child(face)
	_face = face

	_label = _make_label(20, Vector3(0.0, 0.18, 0.012))
	_flags = _make_label(17, Vector3(0.0, -0.30, 0.012))


func _make_label(size: int, offset: Vector3) -> Label3D:
	var label := Label3D.new()
	# A big font at a small pixel_size rather than the reverse: Label3D rasterises at font_size, so
	# this is what keeps a card name crisp when the camera is close and the card is scaled down.
	label.font_size = size * 5
	label.pixel_size = 0.0012
	label.position = offset
	label.modulate = Color.WHITE
	label.outline_size = 12
	label.outline_modulate = Color(0.0, 0.0, 0.0, 0.85)
	# No depth test would make labels float over everything; they belong on the card face.
	label.no_depth_test = false
	# Label3D casts a shadow by default, which lands on the table as a black smear beside the
	# card. Text is not a physical object on this board; it should not throw one.
	label.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Wrap at the card's own width, not wider. SIZE.x / pixel_size is that width in the font's own
	# pixels; anything larger spills off the card, which upright only looks untidy but sideways
	# runs straight into the neighbouring slot.
	label.width = SIZE.x / label.pixel_size
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(label)
	return label


## Show one instance from the state. `inst` is the raw dictionary off the wire.
func show_instance(inst: Dictionary) -> void:
	var controller: int = int(inst.get("controller", 0))
	var card_id: Variant = inst.get("card_id")

	var material := StandardMaterial3D.new()
	# Unshaded: a card face is information, not scenery. The key light is fixed in world space, so
	# a lit face would read bright from seat 0 and dark from seat 1 -- the same card telling the
	# two players different things. The card still CASTS a shadow, which is what grounds it on the
	# tile; it just does not receive one.
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = SIDE_COLOUR.get(controller, Color.DIM_GRAY)
	if card_id == null:
		# Face down (Q56): nothing about it is public, so it gets a blank back and no stats line.
		material.albedo_color = Color(0.18, 0.16, 0.22)
	_face.material_override = material

	# A face-down card says nothing. On a pile the count beside it is the information, and a "?"
	# only competes with it; on the field the dark back already says everything that is public.
	_label.text = "" if card_id == null else str(card_id)
	_flags.text = "" if card_id == null else _flag_text(inst)


func _flag_text(inst: Dictionary) -> String:
	var parts: PackedStringArray = []
	parts.append(FACING_GLYPH.get(str(inst.get("facing", "N")), "?"))
	if bool(inst.get("exhausted", false)):
		parts.append("x")
	var damage: int = int(inst.get("damage", 0))
	if damage > 0:
		parts.append("dmg %d" % damage)
	return " ".join(parts)
