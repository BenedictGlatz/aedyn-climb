## Every tile centre, unprojected to the screen and picked back again. Prints the mismatch count.
##
##     godot --headless --path client --script res://tests/pick_check.gd
##
## Driven from `engine/tests/test_targeting.py`. It exists because clicking is the one half of
## step 9 a screenshot cannot check: `--select` proves what a selection LIGHTS, and nothing proves
## that a click on a square selects the card standing on it.
##
## The check is a round trip rather than a table of expected coordinates. `BoardSpace.world_of`
## places a tile and `Board.tile_under` picks one, and the only thing that has to be true is that
## they are inverses -- a sign error in either shows up as a tile that picks back as a different
## tile, which is the shape of the transposed-board bug this project already found once by eye.
##
## Both seats, because the camera moves and the grid does not: if seat 1 ever picked a mirrored
## tile, the grid would have acquired the second coordinate system `BoardSpace` exists to avoid.
extends SceneTree

var _camera: Camera3D
var _done := false


func _initialize() -> void:
	# A real window size, since unprojection is in pixels. Headless still gives the root a size.
	root.size = Vector2i(1920, 1080)
	_camera = Camera3D.new()
	_camera.fov = BoardSpace.CAMERA_FOV
	root.add_child(_camera)


## In `_process` and not `_initialize`: a Camera3D has no global transform until it is inside the
## tree, and it is not inside it until the tree has ticked once.
func _process(_delta: float) -> bool:
	if _done:
		return true
	_done = true

	var bad := 0
	for seat in [0, 1]:
		_camera.transform = BoardSpace.camera_transform(seat)
		for y in Protocol.BOARD_HEIGHT:
			for x in Protocol.BOARD_WIDTH:
				if _picks_back(Vector2i(x, y)) != Vector2i(x, y):
					print("seat %d: %d,%d picked back as %s"
						% [seat, x, y, _picks_back(Vector2i(x, y))])
					bad += 1
	print("mismatches: %d" % bad)
	return true


## The same ray `Board.tile_under` casts, against the plane the cards lie in.
func _picks_back(at: Vector2i) -> Vector2i:
	var world := BoardSpace.world_of(at.x, at.y) + Vector3(0.0, BoardTile.SURFACE, 0.0)
	var screen := _camera.unproject_position(world)
	var from := _camera.project_ray_origin(screen)
	var along := _camera.project_ray_normal(screen)
	return BoardSpace.tile_of(from + along * ((BoardTile.SURFACE - from.y) / along.y))
