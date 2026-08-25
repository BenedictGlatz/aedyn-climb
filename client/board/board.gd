## The table: the art plane, the thirty tiles, the lighting, the camera, and the pieces on it.
##
## It listens to `Net.state_received` and redraws. It decides nothing -- every card it shows is one
## the engine put on a tile, and the tiles it lights are the ones step 9 will read out of `legal`.
##
## **The seat comes from `state["perspective"]`, not from a variable set at JOIN.** The state says
## whose view it is, so a hotseat connection holding both seats re-seats the camera for free when
## the turn passes. There is nothing to keep in sync.
class_name Board
extends Node3D

## Where the board art is looked for. Missing is a normal state -- the table falls back to a flat
## colour so the board is usable before any art exists. See engine/tools/sync_assets.py.
const TABLE_ART := "res://assets/art/board/board.png"

const TABLE_COLOUR := Color(0.09, 0.13, 0.12)

var _tiles: Dictionary = {}          ## Vector2i -> BoardTile
var _pieces: Node3D
var _camera: Camera3D
var _seat: int = -1


func _ready() -> void:
	_build_environment()
	_build_table()
	_build_tiles()
	_pieces = Node3D.new()
	_pieces.name = "Pieces"
	add_child(_pieces)
	_seat_camera(0)  # a sensible view before any state has arrived
	Net.state_received.connect(_on_state_received)


func _build_environment() -> void:
	_camera = Camera3D.new()
	_camera.name = "Camera3D"
	_camera.fov = 50.0
	add_child(_camera)

	var environment := Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = Color(0.03, 0.05, 0.07)
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.55, 0.62, 0.72)
	environment.ambient_light_energy = 0.45
	# Fog thins the far end of the board, which is most of what sells depth on a flat table.
	environment.fog_enabled = true
	environment.fog_light_color = Color(0.05, 0.09, 0.13)
	environment.fog_density = 0.015

	var world := WorldEnvironment.new()
	world.environment = environment
	add_child(world)

	# One light. Web export is Compatibility and single-threaded; the shadow under a piece is
	# what makes it read as standing on the tile, and a second light buys nothing for that.
	var key := DirectionalLight3D.new()
	key.name = "KeyLight"
	key.light_energy = 1.15
	key.shadow_enabled = true
	key.rotation_degrees = Vector3(-58.0, -35.0, 0.0)
	add_child(key)


func _build_table() -> void:
	var plane := PlaneMesh.new()
	# A margin past the last tile, so the board art reads as a table rather than as a cut-out.
	plane.size = Vector2(Protocol.BOARD_WIDTH + 1.6, Protocol.BOARD_HEIGHT + 1.6) \
		* BoardSpace.TILE_SIZE

	var material := StandardMaterial3D.new()
	material.albedo_color = TABLE_COLOUR
	material.roughness = 0.85
	if ResourceLoader.exists(TABLE_ART):
		material.albedo_texture = load(TABLE_ART)
		material.albedo_color = Color.WHITE
	else:
		print("board: no art at %s; using a flat table" % TABLE_ART)

	var table := MeshInstance3D.new()
	table.name = "Table"
	table.mesh = plane
	table.material_override = material
	add_child(table)


func _build_tiles() -> void:
	var holder := Node3D.new()
	holder.name = "Tiles"
	add_child(holder)
	# Built from the generated constants, never from a number typed here.
	for y in Protocol.BOARD_HEIGHT:
		for x in Protocol.BOARD_WIDTH:
			var at := Vector2i(x, y)
			var tile := BoardTile.new(at)
			holder.add_child(tile)
			_tiles[at] = tile


func _seat_camera(seat: int) -> void:
	if seat == _seat:
		return
	_seat = seat
	_camera.transform = BoardSpace.camera_transform(seat)


func _on_state_received(state: Dictionary, _legal: Array) -> void:
	var perspective: Variant = state.get("perspective")
	# "god" is possible in a state document but never in a view; ignore it rather than crash.
	if perspective is float or perspective is int:
		_seat_camera(int(perspective))
	_refresh(state)


## Which instance stands on which tile, as Vector2i -> instance.
func _field_occupants(state: Dictionary) -> Dictionary:
	var field_zone := Protocol.ZONE_NAMES[Protocol.Zone.FIELD]
	var occupants: Dictionary = {}
	for iid in state.get("instances", {}):
		var inst: Dictionary = state["instances"][iid]
		if str(inst.get("zone", "")) != field_zone:
			continue
		var tile: Variant = inst.get("tile")
		if not (tile is Dictionary):
			continue
		occupants[Vector2i(int(tile["x"]), int(tile["y"]))] = inst
	return occupants


## Rebuild the pieces from scratch. Thirty tiles and a dozen cards is nothing to redo, and a full
## rebuild cannot drift from the state the way an incremental diff can.
func _refresh(state: Dictionary) -> void:
	for child in _pieces.get_children():
		child.queue_free()
	var occupants := _field_occupants(state)
	for tile in occupants:
		var inst: Dictionary = occupants[tile]
		var piece := CardPiece.new(_seat)
		piece.position = BoardSpace.world_of(tile.x, tile.y) \
			+ Vector3(0.0, BoardSpace.PIECE_RISE, 0.0)
		_pieces.add_child(piece)
		piece.show_instance(inst)


## One line per occupied tile, for comparing against the engine's ASCII renderer.
##
## Because the grid is seat-independent, this is a **direct** comparison for either seat with no
## rotation to undo -- which is the check that the board is right. Whether the right END of it is
## nearest the player is a separate question, and it is about the camera.
func debug_grid_lines(state: Dictionary) -> PackedStringArray:
	var lines: PackedStringArray = []
	var occupants := _field_occupants(state)
	for y in Protocol.BOARD_HEIGHT:
		for x in Protocol.BOARD_WIDTH:
			var at := Vector2i(x, y)
			if not occupants.has(at):
				continue
			var inst: Dictionary = occupants[at]
			lines.append("%d,%d %d %s %s%s" % [
				x, y,
				int(inst.get("controller", 0)),
				str(inst.get("card_id")),
				str(inst.get("facing", "?")),
				" x" if bool(inst.get("exhausted", false)) else "",
			])
	return lines
