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

## How far the camera stands back, and how high.
##
## **Where the eye is decides how the board reads; where it looks decides what else is in frame.**
## Those are separate, and conflating them is what made the first two attempts at this fail. Depth
## on the table compresses by sin(angle-of-eye), so the ~52 degrees these two make keeps 79% of
## true depth -- a row stays countable, which on a thirty-tile board where positioning is the skill
## is the thing that must not be traded away.
##
## Aiming is then free. Looking at the board's centre fills the whole frame with board and leaves
## nowhere for a background to be; looking ABOVE it drops the board into the lower frame and brings
## the horizon in, at no cost to the foreshortening at all. That is how Master Duel frames its
## field, and it is why this camera can be steep and still have a sky in it.
##
## The standoff is what pays for the aim: with the view tilted up, the bottom of the frame rises,
## and the board falls out of it unless the camera backs off and the lens widens. Distance, aim and
## FOV are **one setting in three parts** -- moving any one alone will crop the board or shrink it.
## The binding constraint is that the NEAR TILE ROW must be fully in frame, because it is played
## on; the plinth edge in front of it is allowed to crop, which is where the HUD goes anyway.
##
## One thing that cannot be fixed by tuning, so it is written down rather than rediscovered: with
## the view tilted down, the window past the far edge of the board is inherently **wide and short**
## -- its aspect comes from the FOV and the tilt, and moving the backdrop nearer or further does
## not change it. A 3:2 painting can therefore never fill the background here; only a band of it is
## ever visible, and the backdrop is placed to choose which band that is.
const CAMERA_DISTANCE := 7.0
const CAMERA_HEIGHT := 9.0

## Where the camera looks, relative to the board plane. Raising it tilts the view up: more sky, and
## the board sits LOWER in frame. It changes nothing about how the board itself reads.
##
## Negative, because the board has to sit clear of the bottom edge. The frame below it is where the
## player's hand goes, and a board pushed against the bottom leaves nowhere to put one. What fills
## that gap is the dark water below the arena, which is the right thing to have under a hand of
## cards -- it is the one region of the frame that carries no information.
const CAMERA_AIM_HEIGHT := -0.9

## Vertical field of view. See the note above: this is the third part of the framing.
const CAMERA_FOV := 38.0

## How far a card sits above the slab it lies on. Small: it is lying on the board, not standing on
## it. Enough to stop it z-fighting with the slab's top face and no more.
const PIECE_RISE := 0.014

## Cards on the board are shrunk to fit inside a tile. The printed card is taller than a tile is
## deep, so at full size a card would overhang into the row in front of it and the grid would stop
## reading as a grid.
const BOARD_CARD_SCALE := 0.86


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
	var aim := Vector3(0.0, CAMERA_AIM_HEIGHT, 0.0)
	return Transform3D(Basis(), eye).looking_at(aim, Vector3.UP)


## How a card on the board is laid out, from **its own facing** rather than from who is looking.
##
## This is the point of laying cards flat instead of standing them up. Facing is a rule here --
## attack and summon patterns are printed card-local, so which way a card points decides what it
## can hit -- and a flat card states it the way the physical game does, by which way round it lies.
## A card tilted up towards the viewer has to say it in a glyph instead, which is a worse way to
## show the thing this game is mostly about.
##
## `facing` is the state's own "N" or "S". Board +y runs toward player 1 and maps to world -z, so
## N lies the same way round as a card belonging to the player at +z.
static func facing_basis(facing: String) -> Basis:
	return flat_basis(0 if facing == "N" else 1)


## How a card lying in a pile beside the board is oriented: flat on the table, with its top edge
## pointing AWAY from the player who owns it -- which is how a card sits in front of you at a table
## and is therefore the way round that player can read it.
##
## The two seats face opposite ways, so a pile belongs to a reading as much as to a player. A
## player who wants to read across the table -- and cross-buying means they will -- leans over,
## exactly as they would at the real one.
static func flat_basis(seat: int) -> Basis:
	var yaw := Basis(Vector3.UP, 0.0 if seat == 0 else PI)
	return yaw * Basis(Vector3.RIGHT, -PI / 2.0)


## A card turned a quarter turn: flat on the table with its top edge pointing away from the board.
##
## For the shared market this is the fair orientation rather than a compromise. Those cards belong
## to no reading -- both players buy from both rows, since cross-buying is legal -- so facing them
## at one player would put them upside down for the other. Turned sideways they are equally
## readable, or equally awkward, from both ends, which is the same thing here.
static func sideways_basis(mirrored: bool = false) -> Basis:
	var quarter := -PI / 2.0 if mirrored else PI / 2.0
	return Basis(Vector3.UP, quarter) * Basis(Vector3.RIGHT, -PI / 2.0)
