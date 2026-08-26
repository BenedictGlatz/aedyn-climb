## The play surface: the camera, the thirty tiles, and the pieces standing on them.
##
## The *place* -- plinth, frame, backdrop, lighting -- is `arena.gd`, hung underneath this one.
## Splitting them keeps set dressing out of the file that reads state, so nothing decorative can
## end up depending on a card.
##
## It listens to `Net.state_received` and redraws. It decides nothing -- every card it shows is one
## the engine put on a tile, and the tiles it lights are the ones `targets.gd` read out of `legal`.
## Which card is selected is not its business either; `targeting.gd` owns that and calls `light()`.
##
## **The seat comes from `state["perspective"]`, not from a variable set at JOIN.** The state says
## whose view it is, so a hotseat connection holding both seats re-seats the camera for free when
## the turn passes. There is nothing to keep in sync.
class_name Board
extends Node3D

## What `tile_under` returns for a click that hit no tile.
const OFF_BOARD := Vector2i(-1, -1)

var _tiles: Dictionary = {}          ## Vector2i -> BoardTile
var _piece_at: Dictionary = {}       ## Vector2i -> CardPiece, rebuilt with the pieces
var _controller_at: Dictionary = {}  ## Vector2i -> int, the controller of the card standing there
var _pieces: Node3D
var _zones: ZoneView
var _camera: Camera3D
var _seat: int = -1
var _last_state: Dictionary = {}


func _ready() -> void:
	_build_arena()
	_build_camera()
	_build_tiles()
	_pieces = Node3D.new()
	_pieces.name = "Pieces"
	add_child(_pieces)
	_zones = ZoneView.new()
	_zones.name = "Zones"
	add_child(_zones)
	_seat_camera(0)  # a sensible view before any state has arrived
	Net.state_received.connect(_on_state_received)


func _build_arena() -> void:
	var arena := Arena.new()
	arena.name = "Arena"
	add_child(arena)


func _build_camera() -> void:
	_camera = Camera3D.new()
	_camera.name = "Camera3D"
	# Wide, and not for style: the tilted-up aim needs the vertical window to still reach the
	# near edge of the plinth. See BoardSpace's camera notes.
	_camera.fov = BoardSpace.CAMERA_FOV
	add_child(_camera)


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
	# The flanks mirror with the viewer so the market is always on their left; the grid does not.
	_zones.set_view_seat(seat)


func _on_state_received(state: Dictionary, _legal: Array) -> void:
	var perspective: Variant = state.get("perspective")
	# "god" is possible in a state document but never in a view; ignore it rather than crash.
	if perspective is float or perspective is int:
		_seat_camera(int(perspective))
	_last_state = state
	_refresh(state)


## Redraw the pieces from the state already on screen. Only the card-frame dev toggle needs this:
## every other redraw is driven by a state arriving, and waiting for one would leave the board
## showing the old faces until the opponent moved.
func redraw() -> void:
	if not _last_state.is_empty():
		_refresh(_last_state)


## Which tile is being pointed at, in board coordinates, or `OFF_BOARD` when the ray misses.
##
## A ray against the flat plane the cards lie in, rather than physics against thirty collision
## boxes. `BoardSpace.tile_of` is the inverse of the mapping that placed the tiles in the first
## place, so a click and a card cannot land on different squares -- which they could if picking
## went through a second set of shapes somebody had to keep in step.
func tile_under(screen: Vector2) -> Vector2i:
	var from := _camera.project_ray_origin(screen)
	var along := _camera.project_ray_normal(screen)
	# Looking along the table, or away from it: no crossing to find.
	if absf(along.y) < 0.0001:
		return OFF_BOARD
	var distance := (BoardTile.SURFACE - from.y) / along.y
	if distance < 0.0:
		return OFF_BOARD
	var tile := BoardSpace.tile_of(from + along * distance)
	return tile if BoardSpace.on_board(tile) else OFF_BOARD


## Where a tile's centre lands on screen. The other direction of `tile_under`, and it lives beside
## it for the same reason `BoardSpace.tile_of` lives beside `world_of`: one mapping, both ways, in
## one place. Step 9b draws a card's route over the board and needs to know where a tile IS in the
## picture, and the camera it has to ask is private.
func project(tile: Vector2i) -> Vector2:
	var world := BoardSpace.world_of(tile.x, tile.y)
	world.y = BoardTile.SURFACE + BoardSpace.PIECE_RISE
	return _camera.unproject_position(world)


## Which instance id stands on which tile, as Vector2i -> iid. What a click on an occupied tile
## selects, and the only thing the board is asked about the state that is not drawing.
func occupant_ids(state: Dictionary) -> Dictionary:
	var ids: Dictionary = {}
	var occupants := _field_occupants(state)
	for tile in occupants:
		ids[tile] = str(occupants[tile].get("iid", ""))
	return ids


## Light the grid: `offered` is the set of tiles the engine put on the table for the selected card,
## and `selected` is where that card is standing. Every other tile goes back to idle. Passing an
## empty `offered` is how nothing lights -- which is the state a seat that may not act is in.
##
## A card standing on an offered tile is lit too, because it covers its own tile: a strike target
## whose square glows behind it is a highlight nobody can see. See `CardPiece.set_offered`.
##
## Offered splits green/red by whose card is standing there. That is read off `controller` in the
## state against the viewing seat, not decided here -- the engine offered both, and the colour only
## says which one you are about to do.
func light(offered: Dictionary, selected: Variant = null) -> void:
	for at in _tiles:
		var how := BoardTile.Lit.IDLE
		if offered.has(at):
			how = BoardTile.Lit.OFFERED if _is_mine(at) else BoardTile.Lit.OFFERED_ENEMY
		elif selected != null and at == selected:
			how = BoardTile.Lit.SELECTED
		_tiles[at].set_lit(how)
	for at in _piece_at:
		_piece_at[at].set_offered(offered.has(at), _is_mine(at))


## Whether the card on this tile is the viewing seat's. An empty tile counts as yours: there is no
## card to belong to anyone, and a move destination is always somewhere you are going.
func _is_mine(at: Vector2i) -> bool:
	return int(_controller_at.get(at, _seat)) == _seat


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
		# The id is carried along inside the instance: the state keys instances by id but does not
		# repeat it in the value, and every caller here wants both.
		var carried: Dictionary = inst.duplicate()
		carried["iid"] = iid
		occupants[Vector2i(int(tile["x"]), int(tile["y"]))] = carried
	return occupants


## Rebuild the pieces from scratch. Thirty tiles and a dozen cards is nothing to redo, and a full
## rebuild cannot drift from the state the way an incremental diff can.
func _refresh(state: Dictionary) -> void:
	for child in _pieces.get_children():
		child.queue_free()
	_piece_at.clear()
	_controller_at.clear()
	var occupants := _field_occupants(state)
	for tile in occupants:
		var inst: Dictionary = occupants[tile]
		# Laid out by the card's OWN facing, not by who is looking -- see BoardSpace.facing_basis.
		var piece := CardPiece.new(
			BoardSpace.facing_basis(str(inst.get("facing", "N"))),
			BoardSpace.BOARD_CARD_SCALE)
		# Lying on the slab's top face, not on the board plane the slab sits in.
		piece.position = BoardSpace.world_of(tile.x, tile.y) \
			+ Vector3(0.0, BoardTile.SURFACE + BoardSpace.PIECE_RISE, 0.0)
		_pieces.add_child(piece)
		piece.show_instance(inst)
		_piece_at[tile] = piece
		_controller_at[tile] = int(inst.get("controller", _seat))
	_zones.refresh(state)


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
