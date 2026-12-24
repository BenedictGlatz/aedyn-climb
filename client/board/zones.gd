## Where the off-board zones sit, as plain data.
##
## The playfield is the 5x6 grid; everything else a player owns is a pile beside it, and this is
## the only place that says where. Pure statics, no rule: it turns a zone name into a spot on the
## table and nothing more.
##
## The arrangement mirrors the physical table:
##
##     LEFT flank                RIGHT flank
##     obs_decay                 deck       <- outermost, nearest player 0
##     observation 2             drained
##     observation 1             decay
##     observation 0
##     THE AEDYN (shared)  ...   (nothing shared on the right)
##     observation 0
##     ...                       decay
##     obs_decay                 deck       <- nearest player 1
##
## The Aedyn is in the middle because it feeds **both** Observations -- it is the one pile neither
## player owns, so it sits where neither player's side begins.
##
## The right column runs deck nearest the player, then Drained, then Decay furthest in. That is the
## owner's reading order, and it is theirs alone; the left column belongs to both.
class_name ZoneLayout
extends RefCounted

## Zone names are the state's own words, so a filler can look a slot straight up in the state
## rather than translating through a second vocabulary.
const AEDYN := "aedyn"
const OBSERVATION := "observation"
const OBSERVATION_DECAY := "observation_decay"
const DECK := "deck"
const DRAINED := "drained"
const DECAY := "decay"

## How many cards a player's Observation shows. Not invented here -- the engine deals exactly this
## many, and a slot count that disagreed would silently hide a card that is legally buyable.
const OBSERVATION_SLOTS := 3

const LEFT_X := -4.0
const RIGHT_X := 4.0

## Cards in a pile are smaller than cards in play. They are reference, not combatants, and the
## flanks have to hold four of them per player within the depth of the board.
const CARD_SCALE := 0.75

## The left column's cards are turned sideways, so they take less room along the table than the
## upright ones on the right and can sit closer together.
const LEFT_PITCH := 0.72
const RIGHT_PITCH := 0.85

## Where each player's column starts, measured out from the middle of the table.
const LEFT_START := 0.75
const RIGHT_START := 1.2


## Which way is "towards player `seat`" along z. Seat 0 sits at +z, seat 1 at -z -- the same
## convention BoardSpace uses, and the only thing either file needs to agree on.
static func side_of(seat: int) -> float:
	return 1.0 if seat == 0 else -1.0


## Every slot on the table, as `{zone, seat, index, at, sideways}`. `seat` is -1 for the shared
## Aedyn; `view_seat` is who is looking.
##
## **The flanks mirror for the viewer, and the board does not.** Each player gets the market on
## their left and their own piles on their right, whichever end they sit at -- which a fixed table
## cannot give both of them at once. It is safe here for a reason that would not hold one metre to
## the right: the zones carry no geometry in the rules. Observation is a list index, and every
## spatial predicate reads board tiles, so nothing about a card's legality knows which side its
## market was drawn on. Mirroring the GRID would be the bug this project already found once.
##
## The price is scenario 4: a single screen shared by two players cannot turn round gracefully,
## because the world itself changes rather than the camera. That is a deliberate trade -- see the
## roadmap.
##
## Returned as one flat list rather than per-player accessors because every caller wants to walk
## the lot -- building pads, filling them, and later hit-testing them.
static func slots(view_seat: int = 0) -> Array:
	var mirrored := view_seat == 1
	var built := _slots_fixed()
	if not mirrored:
		return built
	for slot in built:
		var at: Vector3 = slot["at"]
		slot["at"] = Vector3(-at.x, at.y, at.z)
		slot["mirrored"] = true
	return built


static func _slots_fixed() -> Array:
	var all: Array = [{
		"zone": AEDYN, "seat": -1, "index": 0,
		"at": Vector3(LEFT_X, 0.0, 0.0), "sideways": true, "mirrored": false,
	}]
	for seat in [0, 1]:
		all.append_array(_left_column(seat))
		all.append_array(_right_column(seat))
	return all


## The market side: the cards a player may buy, then the pile they are refreshed into.
static func _left_column(seat: int) -> Array:
	var side := side_of(seat)
	var column: Array = []
	for index in OBSERVATION_SLOTS:
		column.append({
			"zone": OBSERVATION, "seat": seat, "index": index,
			"at": Vector3(LEFT_X, 0.0, side * (LEFT_START + index * LEFT_PITCH)),
			"sideways": true, "mirrored": false,
		})
	column.append({
		"zone": OBSERVATION_DECAY, "seat": seat, "index": 0,
		"at": Vector3(LEFT_X, 0.0, side * (LEFT_START + OBSERVATION_SLOTS * LEFT_PITCH)),
		"sideways": true, "mirrored": false,
	})
	return column


## The player's own three piles, in the order a card travels: drawn from the deck, drained when
## spent, decayed when destroyed.
static func _right_column(seat: int) -> Array:
	var side := side_of(seat)
	var column: Array = []
	# Furthest in to nearest the player, so that the player reads deck, Drained, Decay outward.
	var order := [DECAY, DRAINED, DECK]
	for index in order.size():
		column.append({
			"zone": order[index], "seat": seat, "index": 0,
			"at": Vector3(RIGHT_X, 0.0, side * (RIGHT_START + index * RIGHT_PITCH)),
			"sideways": false, "mirrored": false,
		})
	return column


## How far the arena has to reach to hold all of this, as (width, depth).
static func table_size() -> Vector2:
	var reach := maxf(LEFT_START + OBSERVATION_SLOTS * LEFT_PITCH,
		RIGHT_START + 2 * RIGHT_PITCH)
	return Vector2(abs(LEFT_X) + abs(RIGHT_X) + 1.7, (reach + 0.75) * 2.0)
