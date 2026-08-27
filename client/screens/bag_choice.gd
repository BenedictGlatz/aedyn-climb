## One seat's Starter Bag on the Play screen: which kept bag, and what is actually in it.
##
## **The contents are the point, not the name.** A dropdown of bag names says nothing about the
## choice being made -- 7/3 against 5/5 is the whole space today (Q26) and the names a player gave
## them are their own shorthand, so a row that only printed "Standard Mountain" left them guessing
## at what they were about to be dealt. The summary spells it out: `3x Chomper · 7x Provisions`.
##
## **Nothing here decides what a bag may hold.** The kept bags come from `BagPresets`, and the
## "usual" one is `Cards.default_bag`, which the ENGINE computed (`setup.starter_bag`) and shipped
## in the card bundle -- so the day Q26's ratio is tuned, this row says the new one without being
## touched. A copy of 7/3 in GDScript is exactly the second answer that would not.
class_name BagChoice
extends HBoxContainer

var _faction: String = ""
var _kept: OptionButton
var _summary: Label


func _init(gap: int, colour: Color) -> void:
	name = "BagChoice"
	add_theme_constant_override("separation", gap)
	_kept = OptionButton.new()
	_kept.custom_minimum_size.x = 240
	_kept.item_selected.connect(func(_index: int) -> void: _show_contents())
	add_child(_kept)
	_summary = Label.new()
	_summary.add_theme_font_size_override("font_size", 16)
	_summary.add_theme_color_override("font_color", colour)
	add_child(_summary)


## Offer the bags kept for this faction. Re-read every time the Harvester changes, because a Valley
## bag cannot be packed by a Mountain Harvester and offering one across would be offering a bag the
## engine is certain to refuse.
func show_faction(faction: String) -> void:
	if faction == _faction and _kept.item_count > 0:
		return
	_faction = faction
	_kept.clear()
	_kept.add_item(tr("ui.play.bag_default"))
	for label in BagPresets.of_faction(_faction):
		_kept.add_item(str(label))
	_kept.selected = 0
	_show_contents()


## The bag to send, or empty for "whatever the faction's default is" -- which is what the engine
## does when no SET_BAG arrives, so the empty case sends nothing at all rather than sending a
## default this client would have had to know.
func bag() -> PackedStringArray:
	if _kept.selected <= 0:
		return PackedStringArray()
	return PackedStringArray(BagPresets.of_faction(_faction).get(
		_kept.get_item_text(_kept.selected), []))


## What is in the bag as chosen, counted. The default is shown too -- it is the one every player
## sees first, and "the usual seven and three" is not a list of cards.
func _show_contents() -> void:
	var chosen := bag()
	if chosen.is_empty():
		chosen = Cards.default_bag(_faction)
	_summary.text = _counted(chosen)


## `3x Chomper · 7x Provisions`, in pool order so two bags of the same cards read the same way
## round. Names come from each card's own `name_key`, never from anything written here.
func _counted(bag_cards: PackedStringArray) -> String:
	var counts := {}
	var order := PackedStringArray()
	for card_id in bag_cards:
		if not counts.has(card_id):
			counts[card_id] = 0
			order.append(card_id)
		counts[card_id] = int(counts[card_id]) + 1
	var parts := PackedStringArray()
	for card_id in order:
		parts.append(tr("ui.play.bag_entry").format({
			"count": int(counts[card_id]),
			"card": tr(str(Cards.card(card_id).get("name_key", card_id))),
		}))
	return " · ".join(parts)
