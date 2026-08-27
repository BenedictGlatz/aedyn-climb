## Keeping a bag and loading a kept one: a name field with Save, and a dropdown with Load and
## Delete.
##
## Split from `bag_builder.gd` because it is a different job -- the builder decides what a bag IS,
## this one decides which remembered bag to start from -- and because the builder was over the
## 300-line limit, which is the rule that asked the question. `BagPresets` beside it owns the file.
##
## **A dropdown rather than a chip per bag**, which is what this was first. A chip row is fine for
## two saved bags and unreadable at ten: it grows sideways until it pushes the buttons off the
## panel, every entry is one click from being loaded by accident, and there was nowhere to put
## Delete at all -- so a bag once saved could only be got rid of by editing a file in `user://`.
## A dropdown is a fixed size whatever it holds, and naming the two verbs makes both safe: Load
## replaces what you have packed, Delete throws a bag away, and neither can happen by brushing past.
##
## Nothing here validates a bag. A stored bag is checked by the ENGINE when it is sent, like any
## other, so a preset saved before a card set changed is refused at the table rather than silently
## repaired here.
class_name BagPresetRow
extends HBoxContainer

## Start from this stored bag. The builder counts it back into its steppers.
signal preset_chosen(bag: Array)

## What is currently packed, asked for at the moment Save is pressed. A Callable rather than a
## value the builder pushes in on every change: a copy updated from outside is a copy that can be
## stale, and this needs the answer exactly once.
var current: Callable = func() -> PackedStringArray: return PackedStringArray()

var _faction: String = ""
var _name: LineEdit
var _kept: OptionButton
var _load: StepChip
var _delete: StepChip


func _init(gap: int) -> void:
	name = "BagPresetRow"
	add_theme_constant_override("separation", gap)

	_name = LineEdit.new()
	_name.placeholder_text = tr("ui.bag.preset_name")
	_name.custom_minimum_size = Vector2(200.0, 0.0)
	add_child(_name)
	add_child(StepChip.button(tr("ui.bag.save"), _save))

	_kept = OptionButton.new()
	_kept.custom_minimum_size = Vector2(200.0, 0.0)
	# Which entry is selected decides whether Load and Delete are live, so the buttons cannot be
	# pressed against the "nothing saved" placeholder.
	_kept.item_selected.connect(func(_index: int) -> void: _arm())
	add_child(_kept)
	_load = StepChip.button(tr("ui.bag.load"), _load_selected)
	add_child(_load)
	_delete = StepChip.button(tr("ui.bag.delete"), _delete_selected)
	add_child(_delete)


func show_faction(faction: String) -> void:
	_faction = faction
	_refresh()


func _save() -> void:
	var label := _name.text.strip_edges()
	if label == "" or _faction == "":
		return
	if not BagPresets.keep(_faction, label, current.call()):
		push_warning("could not keep a bag at %s" % BagPresets.PATH)
		return
	_name.text = ""
	_refresh()
	_select(label)


func _load_selected() -> void:
	var label := _selected()
	if label == "":
		return
	preset_chosen.emit(BagPresets.of_faction(_faction).get(label, []))


func _delete_selected() -> void:
	var label := _selected()
	if label == "":
		return
	if not BagPresets.forget(_faction, label):
		push_warning("could not rewrite %s" % BagPresets.PATH)
		return
	_refresh()


## The name of the selected bag, or empty when the dropdown is showing its placeholder. Read off
## the TEXT rather than an index into a list read separately: the store is on disk and could have
## changed under either.
func _selected() -> String:
	if _kept.selected <= 0:
		return ""
	return _kept.get_item_text(_kept.selected)


func _select(label: String) -> void:
	for index in _kept.item_count:
		if _kept.get_item_text(index) == label:
			_kept.selected = index
			break
	_arm()


func _refresh() -> void:
	_kept.clear()
	var kept := BagPresets.of_faction(_faction)
	# The first entry is a placeholder rather than the first saved bag, so a dropdown that has just
	# been opened is not already pointing at something Delete would throw away.
	_kept.add_item(tr("ui.bag.kept_none") if kept.is_empty() else tr("ui.bag.kept_pick"))
	for label in kept:
		_kept.add_item(str(label))
	_kept.selected = 0
	_kept.disabled = kept.is_empty()
	_arm()


## Load and Delete are live only when a bag is actually selected. They are inert rather than hidden
## because a button that appears and disappears under the pointer is worse than one that is there
## and grey.
func _arm() -> void:
	var live := _selected() != ""
	for chip in [_load, _delete]:
		chip.clickable = live
		chip.state = Steps.OFFERED if live else Steps.LOCKED
