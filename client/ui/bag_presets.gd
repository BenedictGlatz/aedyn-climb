## Bags a player kept, on this machine.
##
## Split from `bag_builder.gd` because it is storage rather than screen: the builder decides what a
## bag IS and this decides where it sleeps, and neither needs to know how the other works.
##
## **`user://` rather than the project.** A kept bag is one player's preference on one machine: it
## has to survive an export, it must never be packed into a build handed to somebody else, and it
## is not something the repo should carry. Godot puts that in the platform's app-data directory.
##
## **Kept per landscape**, because a Valley bag cannot be packed by a Mountain Harvester -- that is
## the biome rule, and offering one across would be offering a bag the engine is certain to refuse.
## A bag also remembers the HARVESTER it was packed for, so the play screen can name it: a bag is
## chosen with a Harvester in mind and "Loam Wall · Butch" is the choice a player actually made,
## while a landscape alone leaves them picking between three bags called Mountain.
##
## Nothing here validates anything. A stored bag is checked by the ENGINE when it is sent, like any
## other, so a preset saved before the pool changed is refused at the table rather than silently
## repaired here -- and a bag holding a card of the wrong landscape is drawn red by the screen
## rather than dropped by the store.
class_name BagPresets
extends RefCounted

const PATH := "user://bag_presets.json"

## The keys inside one stored bag. Named because the file is read by three screens and a typo in a
## string literal is a bag that silently loads empty.
const CARDS := "cards"
const HARVESTER := "harvester"


## Every kept bag of one landscape, as `{name: {harvester, cards}}`. Empty when there is no file,
## which is the ordinary case on a first run rather than an error.
##
## **Both shapes are read.** Bags kept before a bag remembered its Harvester are stored as a bare
## array; they are normalised here, with an empty Harvester, rather than being migrated on disk --
## a rewrite of somebody's saved bags is a worse failure than a missing name.
static func of_faction(faction: String) -> Dictionary:
	var out := {}
	var stored: Dictionary = _all().get(faction, {})
	for label in stored:
		out[str(label)] = _normalised(stored[label])
	return out


## Every kept bag of every landscape, as `[{faction, label, cards, harvester}]`, sorted by name so
## the play screen draws the same list twice running.
##
## **A bag that names no Harvester is left out.** Since a deck carries the Harvester it was built
## for, one without a name is half a choice and there is nothing honest to draw for it -- picking a
## Harvester on the player's behalf would be inventing the half they never made. It stays on disk
## and the bag screen still opens it, so naming a Harvester and saving brings it back.
static func all_decks() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var all := _all()
	for faction in all:
		for label in of_faction(str(faction)):
			var entry: Dictionary = of_faction(str(faction))[label]
			if str(entry.get(HARVESTER, "")) == "":
				continue
			out.append({
				"faction": str(faction),
				"label": str(label),
				"cards": Array(entry.get(CARDS, [])),
				"harvester": str(entry.get(HARVESTER, "")),
			})
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return str(a["label"]) < str(b["label"]))
	return out


## The card ids of one kept bag, or an empty list if there is no bag of that name.
static func cards_of(faction: String, label: String) -> PackedStringArray:
	var entry: Dictionary = of_faction(faction).get(label, {})
	return PackedStringArray(entry.get(CARDS, []))


## Which Harvester a kept bag was packed for, or "" for one kept before bags remembered.
static func harvester_of(faction: String, label: String) -> String:
	var entry: Dictionary = of_faction(faction).get(label, {})
	return str(entry.get(HARVESTER, ""))


## Keep this bag under this name, replacing one of the same name. Returns whether it was written --
## a full disk is worth a warning at the call site rather than a silent loss.
static func keep(faction: String, label: String, bag: PackedStringArray,
		harvester: String = "") -> bool:
	var all := _all()
	var mine: Dictionary = all.get(faction, {})
	mine[label] = {CARDS: Array(bag), HARVESTER: harvester}
	all[faction] = mine
	return _write(all)


## Throw a kept bag away. Returns whether the file was rewritten -- a bag that was not there is
## reported as success, because the caller asked for it to be gone and it is.
##
## The whole store is rewritten rather than the one entry edited, which is what `keep` does too:
## the file is a few hundred bytes of one player's preferences, so there is nothing to be clever
## about, and a partial write is the only way this could lose the bags it is not touching.
static func forget(faction: String, label: String) -> bool:
	var all := _all()
	var mine: Dictionary = all.get(faction, {})
	if not mine.has(label):
		return true
	mine.erase(label)
	all[faction] = mine
	return _write(all)


## One stored entry in today's shape, whichever shape it was written in.
static func _normalised(entry: Variant) -> Dictionary:
	if entry is Array:
		return {CARDS: (entry as Array).duplicate(), HARVESTER: ""}
	if entry is Dictionary:
		return {
			CARDS: Array((entry as Dictionary).get(CARDS, [])),
			HARVESTER: str((entry as Dictionary).get(HARVESTER, "")),
		}
	return {CARDS: [], HARVESTER: ""}


static func _write(all: Dictionary) -> bool:
	var file := FileAccess.open(PATH, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(JSON.stringify(all))
	file.close()
	return true


static func _all() -> Dictionary:
	if not FileAccess.file_exists(PATH):
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	return parsed if parsed is Dictionary else {}
