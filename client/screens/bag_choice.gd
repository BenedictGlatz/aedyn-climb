## One seat's start on the play screen: which deck.
##
## **A Harvester is never picked on its own.** A deck is built for a Harvester and names it, so
## choosing the deck chooses both. This used to be two controls -- a row of Harvester pills above a
## list of that landscape's bags -- which made a Harvester look like a thing you could hold without
## a deck. It is not: the starter creatures and Fruits a Harvester brings are part of what packing
## a bag for it means, so a Harvester without its deck is half a choice and a deck without its
## Harvester is the other half.
##
## The list is therefore flat and spans every landscape. Each Harvester's standard deck comes first,
## then everything kept, and the biome rule enforces itself -- a deck's cards were packed against
## its own Harvester's faction, so there is no way left to point a Mountain Harvester at a Valley
## bag.
##
## **Nothing here decides what a deck may hold.** The Harvesters are `Cards.harvesters()`
## (`setup.playable_harvesters`), the standard cards are `Cards.default_bag`, which the ENGINE
## computed (`setup.starter_bag`) and shipped in the card bundle, and the kept decks come from
## `BagPresets` -- so the day Q26's ratio is tuned, this column says the new one without being
## touched.
class_name BagChoice
extends VBoxContainer

## The deck changed, and with it this seat's Harvester. The play screen listens so its own status
## line can be brought up to date.
signal chosen()

const SUBTITLE_SIZE := 15

## How little of the deck list may be left when the window is short. Below this the column stops
## giving ground and the list scrolls inside itself instead, because a list squeezed to one row is
## not a choice a player can make.
const MIN_LIST_HEIGHT := 180.0

## Every deck on offer, in the order they are drawn: `[{label, cards, harvester}]`. The standard
## decks first, one per playable Harvester, then everything kept.
var _offered: Array[Dictionary] = []
var _picked: int = 0

var _subtitle: Label
var _rows: VBoxContainer


func _init(gap: int = Palette.GAP) -> void:
	name = "BagChoice"
	add_theme_constant_override("separation", gap)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL

	_subtitle = Label.new()
	_subtitle.add_theme_font_size_override("font_size", SUBTITLE_SIZE)
	_subtitle.add_theme_color_override("font_color", Palette.INK_DIM)
	_subtitle.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(_subtitle)

	# **The list scrolls, and it has to.** A deck per playable Harvester plus everything kept is
	# already more than a window's worth, and an unbounded column does not simply crop: a
	# `VBoxContainer` asks for the full height of its rows, so the column grew past the bottom of
	# the screen and took the address field, the status line and Deal itself with it. The decks
	# nobody could reach were the smaller half of that bug.
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.custom_minimum_size.y = MIN_LIST_HEIGHT
	add_child(scroll)

	_rows = VBoxContainer.new()
	# Fills the viewport's width, or every row would shrink to its own minimum and the list would
	# read as a ragged column rather than as a list.
	_rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_rows.add_theme_constant_override("separation", 8)
	scroll.add_child(_rows)


func _ready() -> void:
	# Only if nothing has chosen yet: the play screen calls `select_index` while it is still
	# building, which is before this runs, and reloading here would throw that choice away and
	# leave both seats on the same deck.
	if _offered.is_empty():
		_reload()


## Start on the nth deck. Used for a default that gives the two seats different Harvesters rather
## than a mirror match nobody asked for -- which works because the standard decks lead the list, one
## per Harvester, in the engine's own order.
func select_index(index: int) -> void:
	if _offered.is_empty():
		_reload()
	if _offered.is_empty():
		return
	_pick(clampi(index, 0, _offered.size() - 1))


## The Harvester this seat is playing, which is the one its chosen deck was built for.
func harvester() -> String:
	if _picked < 0 or _picked >= _offered.size():
		return ""
	return str(_offered[_picked]["harvester"])


func faction() -> String:
	return str(Cards.card(harvester()).get("faction", ""))


## The ten cards to send. Always the real list, never empty: a deck travels with its Harvester now,
## so there is no "whatever the default is" case left for the engine to fill in.
func bag() -> PackedStringArray:
	if _picked < 0 or _picked >= _offered.size():
		return PackedStringArray()
	return PackedStringArray(_offered[_picked]["cards"])


## Read the kept decks again. The store is on disk and the bag screen writes to it, so a player who
## goes off to build a deck and comes back must find it here.
func reload() -> void:
	var held := harvester()
	var label := "" if _picked >= _offered.size() else str(_offered[_picked].get("label", ""))
	_reload()
	# Chosen again by name rather than by index: the list has just been rebuilt and a deck saved
	# under a name that sorts earlier would otherwise move the selection to somebody else's deck.
	for at in _offered.size():
		if str(_offered[at]["label"]) == label and str(_offered[at]["harvester"]) == held:
			_pick(at)
			return


## The decks on offer: every Harvester's standard deck, then everything kept.
func _reload() -> void:
	_offered = []
	for card_id in Cards.harvesters():
		var faction_of := str(Cards.card(card_id).get("faction", ""))
		_offered.append({
			"label": tr("ui.play.deck_standard").format(
				{"harvester": tr(str(Cards.card(card_id).get("name_key", card_id)))}),
			"cards": Array(Cards.default_bag(faction_of)),
			"harvester": str(card_id),
		})
	for deck in BagPresets.all_decks():
		_offered.append({
			"label": str(deck["label"]),
			"cards": Array(deck["cards"]),
			"harvester": str(deck["harvester"]),
		})
	_picked = mini(_picked, maxi(0, _offered.size() - 1))
	_draw_rows()
	_describe()
	chosen.emit()


func _draw_rows() -> void:
	for child in _rows.get_children():
		child.queue_free()
	for index in _offered.size():
		var record := _offered[index]
		var row := BagRow.new(str(record["label"]), PackedStringArray(record["cards"]))
		row.on = index == _picked
		row.picked.connect(_pick.bind(index))
		_rows.add_child(row)


func _pick(index: int) -> void:
	_picked = index
	for at in _rows.get_child_count():
		(_rows.get_child(at) as BagRow).on = at == _picked
	_describe()
	chosen.emit()


## The Harvester's own printed line -- what it does, in one sentence -- so a player choosing between
## a dozen decks is choosing on something more than a name.
func _describe() -> void:
	var card := Cards.card(harvester())
	var subtitle := str(card.get("subtitle_key", ""))
	_subtitle.text = ("" if subtitle == "" else "%s — %s"
		% [tr(str(card.get("name_key", harvester()))), tr(subtitle)])
	_subtitle.visible = _subtitle.text != ""
