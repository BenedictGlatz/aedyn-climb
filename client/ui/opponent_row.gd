## The row of chips that says who you are playing.
##
## Split out of `play_menu.gd`, which had reached the 300-line cap with two jobs in it: choosing a
## game, and drawing one control. This is the control. It knows nothing about a game -- it is handed
## the names to draw and reports which was pressed.
##
## **A policy this server does not have is not drawn at all** rather than drawn broken: there is
## nothing to say about a name nobody sent. Before SERVER_INFO arrives a single dead chip says so,
## which is "not yet" about the bots rather than about the whole choice; the player modes are the
## client's own and are offered immediately, because they never depended on the answer.
##
## **That chip is also where a wait that has run out is admitted.** "Not yet" is only true for a
## few seconds; after that it is a lie about a server that is not coming, and the caller passes the
## sentence that replaced it. The chip stays dead either way -- there is still nothing to press --
## but it stops describing a state the screen is no longer in.
class_name OpponentRow
extends HFlowContainer

## A chip was pressed. `mode` is a policy name or one of `PlayMenu`'s human modes.
signal chosen(mode: String)

var _pills: Dictionary = {}
var _mode: String = ""


func _init() -> void:
	name = "OpponentRow"
	add_theme_constant_override("h_separation", 8)
	add_theme_constant_override("v_separation", 8)


## Which chip is lit, if any.
func mode() -> String:
	return _mode


## Draw the bots this server advertised, then the ways the other seat is a person.
##
## `unavailable` names modes this build cannot offer -- hosting in a browser, which cannot spawn a
## server. They are drawn dead rather than dropped: a mode that vanished from the list would be a
## menu that is silently different on the web, and `menu_check.gd` asserts on what is offered.
func show_opponents(policies: PackedStringArray, human_modes: Array,
		unavailable: PackedStringArray = PackedStringArray(), waiting: String = "") -> void:
	for child in get_children():
		child.queue_free()
	_pills = {}
	if policies.is_empty():
		var chip := Pill.button(waiting if waiting != "" else tr("ui.play.connecting"),
			func() -> void: pass, false, Pill.MUTED)
		chip.live = false
		add_child(chip)
	for policy in policies:
		_add(str(policy), tr("ui.policy.%s" % policy), unavailable)
	for record in human_modes:
		_add(str((record as Dictionary)["mode"]), tr(str((record as Dictionary)["key"])),
			unavailable)
	# Nothing is chosen until there is something to choose. A bot is the first thing offered, so it
	# is what an unchosen screen settles on -- never a mode this build cannot deliver.
	if (_mode == "" or _mode in unavailable) and not policies.is_empty():
		_mode = str(policies[0])
	_light()


func _add(mode: String, text: String, unavailable: PackedStringArray) -> void:
	var pill := Pill.button(text, _choose.bind(mode), mode == _mode)
	if mode in unavailable:
		pill.live = false
		pill.tone = Pill.MUTED
	add_child(pill)
	_pills[mode] = pill


func _choose(mode: String) -> void:
	_mode = mode
	_light()
	chosen.emit(mode)


func _light() -> void:
	for held in _pills:
		(_pills[held] as Pill).on = held == _mode
