## Bags a player kept, on this machine.
##
## Split from `bag_builder.gd` because it is storage rather than screen: the builder decides what a
## bag IS and this decides where it sleeps, and neither needs to know how the other works. It also
## kept the builder under the 300-line limit, which is the rule that asked the question.
##
## **`user://` rather than the project.** A kept bag is one player's preference on one machine: it
## has to survive an export, it must never be packed into a build handed to somebody else, and it
## is not something the repo should carry. Godot puts that in the platform's app-data directory.
##
## **Kept per faction**, because a Valley bag cannot be packed by a Mountain Harvester -- offering
## one across would be offering a bag the engine is certain to refuse. Nothing here validates
## anything else: a stored bag is checked by the engine when it is sent, like any other.
class_name BagPresets
extends RefCounted

const PATH := "user://bag_presets.json"


## Every kept bag of one faction, as `{name: [card ids]}`. Empty when there is no file, which is
## the ordinary case on a first run rather than an error.
static func of_faction(faction: String) -> Dictionary:
	return _all().get(faction, {})


## Keep this bag under this name, replacing one of the same name. Returns whether it was written --
## a full disk is worth a warning at the call site rather than a silent loss.
static func keep(faction: String, label: String, bag: PackedStringArray) -> bool:
	var all := _all()
	var mine: Dictionary = all.get(faction, {})
	mine[label] = Array(bag)
	all[faction] = mine
	var file := FileAccess.open(PATH, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(JSON.stringify(all))
	file.close()
	return true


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
