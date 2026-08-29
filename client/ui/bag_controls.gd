## Under the bag: name it, keep it, deal with it, or leave.
##
## Split from the bag itself (`BagGrid`) because it is a different question. The grid is *what is in
## the bag*; this is *what to do with it*, and the two change for different reasons -- the grid
## redraws on every `+`, and none of these buttons cares.
##
## Only one control here is ever inert: **Deal**, which locks until the bag is one the engine would
## take. Everything else stays pressable, so a player can build an illegal bag, see why it is
## illegal, and fix it -- and Save keeps a half-built bag like any other, because the store is not a
## second place the rules are checked.
class_name BagControls
extends VBoxContainer

signal save_pressed(label: String)
signal preset_chosen(label: String)
signal preset_deleted(label: String)
signal confirm_pressed()
signal leave_pressed()

var _name: LineEdit
var _confirm: Pill
var _buttons: Array[Pill] = []
var _saved: BagSavedList


## `deal` is whether this screen has a game to deal into. Opened from the menu there is none -- a
## SET_BAG down a socket nobody opened would refuse itself -- so the button is not offered at all
## rather than offered and dead.
func _init(gap: int = Palette.GAP, deal: bool = false) -> void:
	name = "BagControls"
	add_theme_constant_override("separation", gap)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", gap)
	add_child(row)

	_name = LineEdit.new()
	_name.placeholder_text = tr("ui.bag.preset_name")
	_name.custom_minimum_size.x = 240
	row.add_child(_name)
	_button(row, tr("ui.bag.save"), _save)
	if deal:
		_confirm = _button(row, tr("ui.bag.confirm"), confirm_pressed.emit)
	_button(row, tr("ui.bag.leave"), leave_pressed.emit, Pill.MUTED)

	_saved = BagSavedList.new(8)
	_saved.preset_chosen.connect(preset_chosen.emit)
	_saved.preset_deleted.connect(preset_deleted.emit)
	add_child(_saved)


## Whether Deal is offered, and what colour every button here wears -- the Harvester's landscape,
## so the screen agrees with itself about which biome is being packed for.
func show_state(legal: bool, accent: Color) -> void:
	for button in _buttons:
		button.accent = accent
	if _confirm != null:
		_confirm.live = legal
		_confirm.on = legal


## The bags kept for this landscape, re-read. Called after a save, a delete and every change of
## Harvester -- a Mountain bag is not offered to a Valley one.
func show_saved(faction: String) -> void:
	_saved.show_faction(faction)


## The name typed for this bag. Read at the moment Save is pressed rather than watched: a copy kept
## up to date from outside is a copy that can be stale.
func bag_name() -> String:
	return _name.text.strip_edges()


func show_name(label: String) -> void:
	_name.text = label


func _save() -> void:
	save_pressed.emit(bag_name())


func _button(parent: Control, text: String, handler: Callable,
		tone: String = Pill.NORMAL) -> Pill:
	var pill := Pill.button(text, handler, false, tone)
	parent.add_child(pill)
	_buttons.append(pill)
	return pill
