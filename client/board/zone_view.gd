## The pads beside the board, and what is stacked on them.
##
## Its own file rather than more of `board.gd`, because the playfield and the piles answer
## different questions -- where a creature stands versus how much is left in a deck -- and one file
## doing both was heading past the 300-line rule.
##
## Reads the state and shows it. Decides nothing: how many cards are in the Observation is the
## engine's answer, and a slot count that disagreed would hide a card somebody may legally buy.
class_name ZoneView
extends Node3D

## What a pile shows on top when it has anything in it. A face-down card, because for the two
## hidden piles that is literally true and for the rest the top card is the only one visible
## anyway -- and the client must not invent which one that is.
const STACKED := {"card_id": null}

var _pads: Dictionary = {}      ## "zone:seat:index" -> ZonePad
var _cards: Node3D
var _view_seat: int = -1
var _offered: Dictionary = {}   ## "row:slot" -> the BUY entry the engine offered for it


func _ready() -> void:
	_cards = Node3D.new()
	_cards.name = "ZoneCards"
	add_child(_cards)
	set_view_seat(0)


## Lay the flanks out for whoever is looking. Rebuilds rather than moves, because it happens at
## most once per client -- every scenario this client supports is one seat per connection.
func set_view_seat(seat: int) -> void:
	if seat == _view_seat:
		return
	_view_seat = seat
	for pad in _pads.values():
		pad.queue_free()
	_pads.clear()
	for slot in ZoneLayout.slots(seat):
		var pad := ZonePad.new(slot)
		add_child(pad)
		_pads[_key(slot["zone"], slot["seat"], slot["index"])] = pad


static func _key(zone: String, seat: int, index: int) -> String:
	return "%s:%d:%d" % [zone, seat, index]


func refresh(state: Dictionary, legal: Array = []) -> void:
	for child in _cards.get_children():
		child.queue_free()

	# `Targets` is where reading `legal` lives, market slots included -- see `buys` there.
	_offered = Targets.buys(legal)
	_show_pile(ZoneLayout.AEDYN, -1, state.get(ZoneLayout.AEDYN, {}))
	for seat in [0, 1]:
		var player: Dictionary = state["players"][seat]
		_show_observation(seat, player.get(ZoneLayout.OBSERVATION, []), state)
		for zone in [ZoneLayout.OBSERVATION_DECAY, ZoneLayout.DECK,
				ZoneLayout.DRAINED, ZoneLayout.DECAY]:
			_show_pile(zone, seat, player.get(zone, []))


## The BUY entry for one Observation slot, or an empty dictionary when the engine offered none.
## What a click on a market card sends -- the engine's own document, unaltered.
func buy_entry(seat: int, index: int) -> Dictionary:
	return _offered.get("%d:%d" % [seat, index], {})


## Where one slot sits on the table, or `Vector3.ZERO` when there is no such pad. The other
## direction of `slot_under`, and it lives beside it for the same reason `Board.project` lives
## beside `tile_under`: one mapping, both ways, in one place.
func slot_position(zone: String, seat: int, index: int) -> Vector3:
	var pad: ZonePad = _pads.get(_key(zone, seat, index))
	return Vector3.ZERO if pad == null else pad.position


## Which slot a point on the table falls in, as `{zone, seat, index}`, or an empty dictionary.
## The flank's answer to `Board.tile_under`, and it lives here for the same reason: the pads were
## laid out here, so what they cover is not worked out twice.
func slot_under(world: Vector3) -> Dictionary:
	for key in _pads:
		var pad: ZonePad = _pads[key]
		if pad.covers(world):
			return {"zone": pad.zone, "seat": pad.seat, "index": pad.index}
	return {}


## A pile is a count and, when it is not empty, one face-down card to give the count something to
## sit on. Hidden zones arrive as `{hidden, count}` and public ones as a list of instance ids; both
## mean the same thing here, which is why this takes either.
func _show_pile(zone: String, seat: int, contents: Variant) -> void:
	var count := 0
	if contents is Array:
		count = contents.size()
	elif contents is Dictionary:
		count = int(contents.get("count", 0))

	var pad: ZonePad = _pads.get(_key(zone, seat, 0))
	if pad == null:
		return
	pad.show_count(count)
	if count > 0:
		_place(pad, {"card_id": null, "controller": maxi(seat, 0)}, seat)


## The Observation is the one flank zone whose cards are face up, because buying from it is a
## choice and a choice needs to be readable. Empty slots show nothing rather than a zero -- a gap
## in the row is already the clearest possible statement that a card has been taken.
func _show_observation(seat: int, contents: Variant, state: Dictionary) -> void:
	if not (contents is Array):
		return
	for index in ZoneLayout.OBSERVATION_SLOTS:
		var pad: ZonePad = _pads.get(_key(ZoneLayout.OBSERVATION, seat, index))
		if pad == null:
			continue
		pad.show_count(-1)
		if index >= contents.size():
			continue
		var inst: Dictionary = state["instances"].get(contents[index], {})
		if inst.is_empty():
			pad.show_cost(-1, false)
			continue
		# Lit when the engine offered a BUY for this slot, dim when it did not. The card still
		# shows its printed price either way: a player has to see what they are saving FOR.
		var offered := not buy_entry(seat, index).is_empty()
		pad.show_cost(_price(state, seat, index), offered)
		_place(pad, inst, seat).set_dimmed(not offered)


## What the reader of this document would pay for a slot, or -1 for a slot with no price.
##
## Read off the state (protocol 2.4), never worked out here. Since Q33 the cross-buy surcharge is
## waived for a card of your own faction, so the number on the card and the number you pay are
## different questions and which applies is a rule -- the client showing printed cost plus one
## would be restating it in GDScript (CLAUDE.md hard rule 1).
##
## **Which field holds the answer depends on who is reading.** A player's view carries `prices`,
## meaning what THEY pay. A replay frame is a god document and carries none, because a watcher is
## nobody's purse -- it carries `active_prices` instead (protocol 2.10), what the player now to
## move would pay. Falling back to it is the whole reason a recorded Observation shows numbers at
## all; before 2.10 every price in a replay was blank. Still not a rule being made here: both
## fields are the engine's arithmetic and this picks whichever one the document brought.
static func _price(state: Dictionary, row: int, slot: int) -> int:
	var prices: Variant = state.get("prices", state.get("active_prices"))
	if not (prices is Array) or row >= (prices as Array).size():
		return -1
	var of_row: Variant = prices[row]
	if not (of_row is Array) or slot >= (of_row as Array).size():
		return -1
	var due: Variant = of_row[slot]
	return int(due) if (due is float or due is int) else -1


func _place(pad: ZonePad, inst: Dictionary, seat: int) -> CardPiece:
	var orientation := BoardSpace.flat_basis(maxi(seat, 0))
	if pad.sideways:
		orientation = BoardSpace.sideways_basis(pad.mirrored)
	var piece := CardPiece.new(orientation, ZoneLayout.CARD_SCALE)
	piece.position = pad.position + Vector3(0.0, 0.02, 0.0)
	_cards.add_child(piece)
	piece.show_instance(inst)
	return piece
