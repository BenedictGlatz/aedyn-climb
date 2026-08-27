## Who is standing where, read off the state. No nodes, no camera, no scene.
##
## Split out of `board.gd` when that file went past the 300-line rule, and the seam is a real one
## rather than a place to cut: everything here is a **pure reading of the wire**, so it needs no
## board to exist and can be checked headlessly. What is left in `board.gd` is the drawing.
##
## The board itself is derived from the instances every time rather than stored beside them, which
## is the same decision the engine made about `board` in the state: two copies of where a card is
## standing is one copy too many, and the second is the one that goes stale.
class_name Occupancy
extends RefCounted


## Which instance stands on which tile, as `Vector2i -> instance`.
##
## The instance's own id is carried along inside it: the state keys instances by id and does not
## repeat it in the value, and every caller here wants both halves.
static func of(state: Dictionary) -> Dictionary:
	var field_zone := Protocol.ZONE_NAMES[Protocol.Zone.FIELD]
	var occupants: Dictionary = {}
	for iid in state.get("instances", {}):
		var inst: Dictionary = state["instances"][iid]
		if str(inst.get("zone", "")) != field_zone:
			continue
		var tile: Variant = inst.get("tile")
		if not (tile is Dictionary):
			continue
		var carried: Dictionary = inst.duplicate()
		carried["iid"] = iid
		occupants[Vector2i(int(tile["x"]), int(tile["y"]))] = carried
	return occupants


## The same, as `Vector2i -> iid`. What a click on an occupied tile selects.
static func ids(state: Dictionary) -> Dictionary:
	var found: Dictionary = {}
	var occupants := of(state)
	for tile in occupants:
		found[tile] = str(occupants[tile].get("iid", ""))
	return found


## One line per occupied tile, for comparing against the engine's ASCII renderer.
##
## Because the grid is seat-independent, this is a **direct** comparison for either seat with no
## rotation to undo -- which is the check that the board is right. Whether the right END of it is
## nearest the player is a separate question, and it is about the camera.
static func debug_lines(state: Dictionary) -> PackedStringArray:
	var lines: PackedStringArray = []
	var occupants := of(state)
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
