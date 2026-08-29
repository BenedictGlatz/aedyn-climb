## The recorded games on this machine, as a searchable list.
##
## `make_replay.py` has written these since step 17 and `--replay=` has read them; what was missing
## was a way to find one without typing a path -- and, once there were more than a handful, a way to
## find the one you meant.
##
## **A shelf of replays is only useful if it can be asked a question, and the question is a
## MATCHUP.** So the matchup leads every row and the search box matches on it: `ember` narrows to
## every game that Harvester played, either side. Everything shown is read from the header
## `make_replay.py` wrote rather than out of the frames, because a replay is megabytes of states
## and there may be dozens of them.
##
## **`#4213 of 10000` is a position in a sweep, not a measure of strength**, and the row says "game"
## rather than anything that sounds like progress for that reason: in a greedy-versus-greedy sweep
## the first game and the last are played by the same policy. It becomes a progress axis only when
## the two seats play different policies and one is being trained, which is Phase 6 -- `policies`
## is the field with room for that, and this screen already prints it per seat when the two differ.
class_name ReplayMenu
extends Control

## The path of the replay to open.
signal replay_chosen(path: String)
signal cancelled()

## Where replays are looked for, in order. `res://` is what `make_replay.py` writes into and what
## an export packs; `user://` is where a playtester's own recordings can be dropped, since a web
## build cannot be written into.
const DIRECTORIES := ["res://replays", "user://replays"]

const BACKDROP := Color(0.03, 0.05, 0.07, 1.0)
const LABEL := Color(0.70, 0.80, 0.88)
const GAP := 10

var _list: VBoxContainer
var _search: LineEdit
var _summary: Label
var _replays: Array[Dictionary] = []


func _init() -> void:
	name = "ReplayMenu"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP


func _ready() -> void:
	_replays = found()
	_build()
	_fill("")


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), BACKDROP)


## Every replay found, newest matchup first. Public because it is also what `tests/menu_check.gd`
## could read, and because a screen that can be asked what it found is one a bug report can quote.
##
## Sorted by **matchup then seed** rather than by filename or date: two recordings of the same pair
## belong next to each other, which is the comparison this screen exists to make possible.
func found() -> Array[Dictionary]:
	var replays: Array[Dictionary] = []
	for directory in DIRECTORIES:
		var listing := DirAccess.open(directory)
		if listing == null:
			continue
		for file_name in listing.get_files():
			if file_name.ends_with(".json"):
				var header := _header("%s/%s" % [directory, file_name])
				if not header.is_empty():
					replays.append(header)
	replays.sort_custom(func(a, b):
		if a["matchup"] != b["matchup"]:
			return a["matchup"] < b["matchup"]
		return int(a["seed"]) < int(b["seed"]))
	return replays


## The top-level fields of one replay, without parsing the frames. Empty for anything that is not a
## replay document, so a stray JSON file in the folder is skipped rather than listed as a game with
## no positions in it.
func _header(path: String) -> Dictionary:
	var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (raw is Dictionary):
		return {}
	var document: Dictionary = raw
	if not (document.get("frames") is Array):
		return {}
	var setup: Dictionary = document.get("setup", {})
	var harvesters: Array = setup.get("harvesters", [])
	var policies: Array = document.get("policies", [])
	return {
		"path": path,
		"harvesters": harvesters,
		"matchup": _matchup(harvesters),
		"policies": policies if not policies.is_empty() else [document.get("bot", "")],
		"source": document.get("source"),
		"seed": int(setup.get("seed", 0)),
		# **Null, and left null, for a recording of the whole game.** `--hidden` is what a per-seat
		# recording opts into, so `seat` is the field that says which of the two kinds this is --
		# and `int(null)` is not a cast in GDScript, it is a crash that took the row down with it.
		"seat": document.get("seat"),
		"outcome": str(document.get("outcome", "")),
		"winner": document.get("winner"),
		"frames": (document["frames"] as Array).size(),
	}


## "Ember vs Tharo", in the player's language. The Harvesters are named by their own cards' name
## keys rather than by anything written here, which is the i18n rule -- and the id is kept beside
## it in the search haystack, so typing either finds the game.
func _matchup(harvesters: Array) -> String:
	if harvesters.size() != 2:
		return "?"
	return tr("ui.replays.matchup").format({
		"first": _harvester_name(str(harvesters[0])),
		"second": _harvester_name(str(harvesters[1])),
	})


func _harvester_name(card_id: String) -> String:
	var card := Cards.card(card_id)
	return tr(str(card.get("name_key", card_id))) if not card.is_empty() else card_id


func _build() -> void:
	var column := VBoxContainer.new()
	column.alignment = BoxContainer.ALIGNMENT_CENTER
	column.add_theme_constant_override("separation", GAP)
	column.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(column)

	var title := Label.new()
	title.text = tr("ui.replays.title")
	title.add_theme_font_size_override("font_size", 42)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(title)

	var search_row := HBoxContainer.new()
	search_row.alignment = BoxContainer.ALIGNMENT_CENTER
	search_row.add_theme_constant_override("separation", GAP)
	column.add_child(search_row)
	_search = LineEdit.new()
	_search.placeholder_text = tr("ui.replays.search")
	_search.custom_minimum_size.x = 520
	_search.text_changed.connect(_fill)
	search_row.add_child(_search)

	_summary = Label.new()
	_summary.add_theme_font_size_override("font_size", 16)
	_summary.add_theme_color_override("font_color", LABEL)
	_summary.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(_summary)

	# Scrolling, because a sweep produces as many replays as somebody cared to record and a list
	# that ran off the bottom of the screen would hide the newest ones.
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(760, 440)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	var centred := HBoxContainer.new()
	centred.alignment = BoxContainer.ALIGNMENT_CENTER
	centred.add_child(scroll)
	column.add_child(centred)

	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", GAP)
	scroll.add_child(_list)

	var buttons := HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_CENTER
	column.add_child(buttons)
	buttons.add_child(StepChip.button(tr("ui.replays.back"), cancelled.emit))


## Redraw the list for a search. Every term has to match, so `ember greedy` narrows twice -- which
## is what makes a shelf of ten thousand answerable rather than merely scrollable.
func _fill(query: String) -> void:
	for child in _list.get_children():
		child.queue_free()

	var shown := 0
	for replay in _replays:
		if not _matches(replay, query):
			continue
		_list.add_child(_row(replay))
		shown += 1

	if _replays.is_empty():
		# Says where to get one rather than only that there are none: on the web there is no
		# filesystem to drop a file into, and `?replay=` is the route that still works there.
		_list.add_child(_note(tr("ui.replays.none")))
	elif shown == 0:
		_list.add_child(_note(tr("ui.replays.no_match")))
	_summary.text = tr("ui.replays.showing").format({"shown": shown, "total": _replays.size()})


## Everything about a replay a search may match: the matchup as printed, the Harvester ids, the
## policies, and the seed. Ids as well as names, because `ember` should find the game whether the
## reader is thinking in card names or in the ids the tools print.
func _matches(replay: Dictionary, query: String) -> bool:
	var haystack := " ".join([
		str(replay["matchup"]),
		" ".join(PackedStringArray(replay["harvesters"])),
		" ".join(PackedStringArray(replay["policies"])),
		"seed %d" % int(replay["seed"]),
		_seen_of(replay),
	]).to_lower()
	for term in query.strip_edges().to_lower().split(" ", false):
		if not haystack.contains(term):
			return false
	return true


func _note(text: String) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_color_override("font_color", LABEL)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.custom_minimum_size.x = 720
	return label


func _row(replay: Dictionary) -> Control:
	var chip := StepChip.button(tr("ui.replays.row").format({
		"matchup": replay["matchup"],
		"policy": _policy_of(replay),
		"seed": replay["seed"],
		"where": _where_of(replay),
		"outcome": _outcome_of(replay),
		# The viewpoint, because the two views of one game are two files with everything else
		# identical -- two rows the reader could not tell apart is worse than no rows at all.
		"seen": _seen_of(replay),
	}), replay_chosen.emit.bind(str(replay["path"])))
	return chip


## Whose view was recorded: one seat's, or the whole game with nothing hidden. The same sentence
## `ReplayView` prints on the terminal, and it is a sentence rather than a number because a full
## recording has no seat -- printing "player 0" for one would name a viewpoint it does not have.
func _seen_of(replay: Dictionary) -> String:
	var seat: Variant = replay["seat"]
	if not (seat is float or seat is int):
		return tr("ui.replays.seen_whole")
	return tr("ui.replays.seen_seat").format({"seat": int(seat)})


## Which policy played. One name while both seats are the same policy, which is every recording
## today; two, seat 0 first, the moment they differ -- which is what Phase 6 will produce.
func _policy_of(replay: Dictionary) -> String:
	var policies: Array = replay["policies"]
	var named := PackedStringArray()
	for policy in policies:
		named.append(_policy_name(str(policy)))
	if named.size() == 2 and named[0] == named[1]:
		return named[0]
	return " / ".join(named)


func _policy_name(policy: String) -> String:
	var key := "ui.policy.%s" % policy
	var printed := tr(key)
	# An untranslated key comes back as itself, which is what a policy registered but not yet named
	# looks like -- so it shows its raw name rather than `ui.policy.whatever`.
	return policy if printed == key else printed


## Which game of which sweep, when the recording came out of one. Blank for a game made on the
## spot, because there is no run it is the nth game of -- and a `#1 of 1` would suggest otherwise.
func _where_of(replay: Dictionary) -> String:
	var source: Variant = replay["source"]
	if not (source is Dictionary):
		return ""
	var record: Dictionary = source
	return tr("ui.replays.where").format({
		"run": str(record.get("run", "")),
		"index": int(record.get("index", 0)),
		"total": int(record.get("total", 0)),
	})


## Who won, in words. A game that hit the turn cap has no winner and says so, because "player null"
## on a row is the kind of thing a reader takes for a bug.
func _outcome_of(replay: Dictionary) -> String:
	if replay["winner"] == null:
		return tr("ui.replays.unfinished")
	return tr("ui.replays.won").format({"seat": int(replay["winner"])})
