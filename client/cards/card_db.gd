## The printed card set, as the client reads it.
##
## `res://cards/card_data.json` is a GENERATED build product -- `engine/tools/gen_card_data.py`
## writes it out of `shared/cards/`, and `engine/tests/test_client_data.py` fails if it is stale.
## Godot cannot import a file outside its own project folder, which is why the card set is copied
## in at all rather than read where it lives.
##
## **This is presentation data, not state.** Everything here is what a card has printed on it and
## never changes during a game: name, cost, printed stats, the two patterns, the rows. What a card
## is doing right now -- damage, exhaustion, modifiers -- arrives on the wire and is drawn over the
## top. Keeping the two apart is what lets the client draw a whole card without breaking hard
## rule 1: nothing here is decided, it is looked up.
##
## The frame ROW an effect prints in is looked up too. Q54 forbids deriving it a second time in
## GDScript, so the bundle carries the answer `aedyn_climb.frame.frame_row` produced.
##
## Autoloaded as `Cards`. The class name exists so the card scene can TYPE the singleton it is
## handed rather than passing a bare Node around.
class_name CardDatabase
extends Node

const DATA_PATH := "res://cards/card_data.json"

## The bundle shape this script understands. `gen_card_data.py` bumps its own BUNDLE_VERSION when
## the shape changes, so an old client says which half is stale instead of quietly missing a field.
const EXPECTED_VERSION := 5

var _cards: Dictionary = {}
var _keywords: Dictionary = {}
var _row_order: PackedStringArray = PackedStringArray()
var _starter_pools: Dictionary = {}
var _bag_size: int = 0
var _harvesters: PackedStringArray = PackedStringArray()
var _default_bags: Dictionary = {}


func _ready() -> void:
	reload()


## Read the bundle now. `_ready` calls it, so a running client never needs to -- but a headless
## `--script` check does: a SceneTree script replaces the main loop before the autoloads are added,
## and a node parented by hand in `_initialize()` is never sent `_ready`. Public for that reason
## alone, and it is the same load either way, so what a check sees is what the game sees.
func reload() -> void:
	_load()


## Every card by id, as the bundle wrote them. Empty when the bundle is missing, which is a
## degraded client rather than a broken one -- the same choice `arena.gd` makes about the backdrop.
func _load() -> void:
	if not FileAccess.file_exists(DATA_PATH):
		push_warning("cards: no bundle at %s; run python engine/tools/gen_card_data.py"
			% DATA_PATH)
		return

	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(DATA_PATH))
	if typeof(parsed) != TYPE_DICTIONARY:
		push_warning("cards: %s is not a JSON object" % DATA_PATH)
		return

	var bundle: Dictionary = parsed
	var version: int = int(bundle.get("version", 0))
	if version != EXPECTED_VERSION:
		push_warning("cards: bundle version %d, expected %d -- regenerate it or update card_db.gd"
			% [version, EXPECTED_VERSION])

	_cards = bundle.get("cards", {})
	_keywords = bundle.get("keywords", {})
	_row_order = PackedStringArray(bundle.get("row_order", []))
	_starter_pools = bundle.get("starter_pools", {})
	_bag_size = int(bundle.get("bag_size", 0))
	_harvesters = PackedStringArray(bundle.get("harvesters", []))
	_default_bags = bundle.get("default_bags", {})


## One card's printed record, or an empty dictionary if the id is unknown. Callers check with
## `has()`; a missing card is a data problem worth seeing, not worth crashing a scene over.
func card(card_id: String) -> Dictionary:
	return _cards.get(card_id, {})


func has(card_id: String) -> bool:
	return _cards.has(card_id)


## Every card id in the set, sorted. The gallery renders these; nothing in a game iterates them.
func ids() -> PackedStringArray:
	var out: PackedStringArray = PackedStringArray(_cards.keys())
	out.sort()
	return out


## The display name of a declared keyword, localised. Resolved through the registry's own key so
## the glossary and the card cannot drift -- the same reason effect text never repeats a keyword.
func keyword_name(keyword: String) -> String:
	if not _keywords.has(keyword):
		# The bundle is generated from the same registry the cards validate against, so this can
		# only mean a stale bundle. Show the id rather than nothing: it is at least diagnosable.
		push_warning("cards: no display name for keyword %s" % keyword)
		return keyword
	return tr(str(_keywords[keyword].get("name_key", "")))


## What KIND of keyword this is -- `static`, `combat`, `trigger`, `movement`, `activated` and the
## rest of the registry's vocabulary.
##
## The frame reads it for one reason: typography. A named ability is set in caps on the printed
## card and a plain action verb is not, and that split is exactly this field. Empty string for an
## unknown keyword, which reads as "not a named ability" and so changes nothing.
func keyword_kind(keyword: String) -> String:
	if not _keywords.has(keyword):
		return ""
	return str(_keywords[keyword].get("kind", ""))


## Every keyword id the registry declares. The frame uses these to find keyword names inside
## effect text and mark them up -- cosmetic, and it never changes what a card means.
func keyword_ids() -> PackedStringArray:
	return PackedStringArray(_keywords.keys())


## Where a row sits on the frame, top to bottom. Q30's table, carried in the bundle rather than
## restated here -- a card's effects are not listed in this order, so the frame does the sorting.
func row_rank(row: String) -> int:
	var at := _row_order.find(row)
	# An unknown row name sorts last rather than first: whatever it is, it is not one of the three
	# the frame was designed around, and burying it is better than putting it at the top.
	return _row_order.size() if at < 0 else at


func loaded() -> bool:
	return not _cards.is_empty()


## The starter cards a bag of this faction may hold, by id -- **the engine's answer, looked up**.
##
## "The starter cards of my faction" is `setup.starter_pool`, which is a rule, so the client is not
## allowed to work it out from `source` and `faction` (hard rule 1). It is generated into the
## bundle instead, which means Q27 widening the pool moves this without a line of GDScript
## changing. Empty for an unknown faction, like every other lookup here.
func starter_pool(faction: String) -> PackedStringArray:
	return PackedStringArray(_starter_pools.get(faction, []))


## How many cards a Starter Bag holds. Also the engine's, and also a rule: both bags are shuffled
## off one seeded generator, so a bag of another size would change the opponent's deal.
func bag_size() -> int:
	return _bag_size


## The Harvesters a game may be dealt with, by id -- **the engine's answer again, looked up**.
##
## Not "every card whose type is harvester": the four `*_root_induced` forms are Harvesters too,
## and they are states a Harvester transforms into rather than ones anybody sits down as. Filtering
## by type in GDScript would offer those on the menu, which is the second-copy-of-a-rule mistake
## `starter_pool` above exists to avoid. `setup.playable_harvesters` decides; this looks it up.
func harvesters() -> PackedStringArray:
	return _harvesters


## The bag a seat of this faction is dealt when it packs none -- **the engine's own default**,
## looked up. `setup.starter_bag` decides the ratio (7/3 today, Q26), and a copy of that number in
## GDScript would keep answering 7/3 the day it is tuned. Used to show what "the usual" actually
## holds, and to open the bag screen on a bag that is really the default rather than merely legal.
func default_bag(faction: String) -> PackedStringArray:
	return PackedStringArray(_default_bags.get(faction, []))


## Every starter card in the set, whatever biome it belongs to -- **the union of the engine's own
## pools**, sorted, and never a filter on `source == "starter"`.
##
## The bag screen needs this because it shows the WHOLE starter shelf and marks the cards this
## Harvester may not pack, rather than hiding them. Hiding them was the old screen, and it left a
## player unable to see that the restriction existed at all -- so the biome rule read as "there are
## only two starter cards" instead of "these are yours and those are somebody else's".
##
## Derived from `_starter_pools` alone, so it is still the engine's answer: a card the engine stops
## putting in any pool leaves this list on the next `gen_card_data.py`, and Q27 widening a pool
## widens this without a line of GDScript changing.
func starter_cards() -> PackedStringArray:
	var seen := {}
	for faction in _starter_pools:
		for card_id in _starter_pools[faction]:
			seen[str(card_id)] = true
	var out := PackedStringArray(seen.keys())
	out.sort()
	return out


## Whether a Harvester of this faction may pack this card -- **looked up, not worked out**.
##
## This is the biome rule as the screen shows it. The client is not allowed to decide it (hard rule
## 1), and it does not: the answer is membership of `setup.starter_pool`, which the engine computed.
## A false here is what draws a card red and what refuses the Deal, and both are the same lookup.
func in_starter_pool(faction: String, card_id: String) -> bool:
	return card_id in starter_pool(faction)


## How many copies of one card a bag may hold. The bag size, because no card has a tighter limit
## today -- a legal bag of ten Provisions exists. Named rather than inlined so the day a per-card
## limit is a rule, it arrives in the bundle and lands here instead of in three screens.
func max_copies(_card_id: String) -> int:
	return _bag_size
