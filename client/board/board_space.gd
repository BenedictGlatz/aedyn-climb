## Where a tile is drawn. Pure arithmetic, no rules.
##
## This is the file most likely to be misread as game logic, so: it computes **no legality and no
## rule**. Given a tile the engine has already decided about, it says where that tile sits in the
## world and where the camera stands to look at it. Nothing here can make a move legal or illegal.
##
## **The grid never moves.** Tile (x, y) has one fixed world position for the whole game, and the
## seat decides only where the CAMERA stands. That is the reason this client is 3D: a 2D board has
## to mirror the grid for seat 1, and writing that flip where a 180-degree rotation belongs is
## invisible on a near-symmetric opening position. Here there is no second coordinate system to
## disagree with the first -- if a seat looks wrong, the camera is wrong, and the board is still
## right.
##
## Board axes, from rules_overview.md: x is 0..4 across, y is 0..5 deep, and y grows toward
## player 1 (the same convention engine/src/aedyn_climb/board.py uses). World-space maps y onto
## -z, so player 0's home row ends up nearest a camera standing at +z.
class_name BoardSpace
extends RefCounted

const TILE_SIZE := 1.0

## How far the camera stands back, and how high. The angle these make -- about 49 degrees above
## the table -- is a **legibility rule, not a taste**. A shallower, more cinematic tilt is the
## Master Duel look, but Master Duel has ten zones in two rows and position barely matters there.
## This board is thirty tiles and positioning is meant to be the skill, so the camera stays high
## enough that a player can still count tiles between two cards.
const CAMERA_DISTANCE := 5.0
const CAMERA_HEIGHT := 5.8

## How far a card piece leans back from the table, in degrees. Flat on the table is authentic to
## the physical game, but across six rows the far ones foreshorten into nothing; upright reads
## well and stops feeling like a table. This is the compromise.
const PIECE_LEAN_DEGREES := 65.0

## Height of a piece's centre above the table, so it stands on the tile rather than through it.
const PIECE_RISE := 0.45


## The centre of tile (x, y), on the table plane.
static func world_of(x: int, y: int) -> Vector3:
	var across := (float(x) - (Protocol.BOARD_WIDTH - 1) * 0.5) * TILE_SIZE
	var deep := ((Protocol.BOARD_HEIGHT - 1) * 0.5 - float(y)) * TILE_SIZE
	return Vector3(across, 0.0, deep)


## The inverse, for picking a tile out of a click. Step 9 needs it; it lives here so that the two
## directions of one mapping cannot drift apart.
static func tile_of(world: Vector3) -> Vector2i:
	var x := roundi(world.x / TILE_SIZE + (Protocol.BOARD_WIDTH - 1) * 0.5)
	var y := roundi((Protocol.BOARD_HEIGHT - 1) * 0.5 - world.z / TILE_SIZE)
	return Vector2i(x, y)


static func on_board(tile: Vector2i) -> bool:
	return tile.x >= 0 and tile.x < Protocol.BOARD_WIDTH \
		and tile.y >= 0 and tile.y < Protocol.BOARD_HEIGHT


## Where the camera stands for a seat, looking at the middle of the board. Seat 0 sits at +z and
## seat 1 at -z, so each player's own home row is the one nearest them -- which is the whole of
## what "drawn from the player's end of the table" means.
static func camera_transform(seat: int) -> Transform3D:
	var side := 1.0 if seat == 0 else -1.0
	var eye := Vector3(0.0, CAMERA_HEIGHT, CAMERA_DISTANCE * side)
	return Transform3D(Basis(), eye).looking_at(Vector3.ZERO, Vector3.UP)


## How a card piece is oriented for a seat: leaned back off the table and turned to face whichever
## end the camera is at, so the art and the labels read the right way up for the player looking.
static func piece_basis(seat: int) -> Basis:
	var yaw := Basis(Vector3.UP, 0.0 if seat == 0 else PI)
	var lean := Basis(Vector3.RIGHT, -deg_to_rad(90.0 - PIECE_LEAN_DEGREES))
	return yaw * lean
