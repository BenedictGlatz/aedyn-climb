## The bag being packed: who it is for, what is in it, and whether the engine would take it.
##
## Split from `bag_builder.gd`, which was a screen and a bag in one file and over the 300-line
## limit. The cut is by KIND rather than by size, which is what makes it worth having: the builder
## owns three columns of controls, and this owns the counts they are showing. Nothing here draws.
##
## **Every rule in it is the ENGINE's, looked up** (hard rule 1): the shelf is `Cards.starter_cards`,
## the ceiling `Cards.max_copies`, the size `Cards.bag_size`, the default `Cards.default_bag`, and
## the biome rule -- whether a Harvester of this landscape may pack a given card -- is membership of
## `Cards.starter_pool`. This file decides only what to do with a false: it counts the card anyway
## and reports it as a stray, so the screen can mark it and refuse the Deal with a reason, rather
## than the card being unavailable and the rule being invisible.
class_name BagDocument
extends RefCounted

## Which Harvester this bag is packed for, and its landscape. The landscape is derived from the
## Harvester rather than set beside it, so the two can never disagree.
var harvester: String = ""
var faction: String = ""

## Every starter card there is, in a stable order. The order is part of the game -- it is what the
## seed shuffles -- so `cards()` walks it rather than walking a dictionary.
var shelf: PackedStringArray = PackedStringArray()

var _counts: Dictionary = {}


## Pack for this Harvester, starting from the bag the engine would have dealt.
##
## **The bag starts again, always.** A Valley bag is not a Mountain one with the cards swapped, so
## carrying counts across a change of Harvester would carry a bag that is illegal by construction.
func start_for(card_id: String) -> void:
	harvester = card_id
	faction = str(Cards.card(card_id).get("faction", ""))
	shelf = Cards.starter_cards()
	_counts = {}
	for packed_card in Cards.default_bag(faction):
		_counts[packed_card] = int(_counts.get(packed_card, 0)) + 1


func ready() -> bool:
	return faction != "" and not shelf.is_empty()


## Pack this many more of a card, or fewer. Clamped to the BAG's own ceiling, not the card's: the
## total is what the engine checks. A card of the wrong landscape is still countable -- see the
## note at the top.
func change(card_id: String, by: int) -> void:
	_counts[card_id] = clampi(int(_counts.get(card_id, 0)) + by, 0, Cards.max_copies(card_id))


func count(card_id: String) -> int:
	return int(_counts.get(card_id, 0))


func packed() -> int:
	var total := 0
	for card_id in _counts:
		total += int(_counts[card_id])
	return total


## Whether a Harvester of this landscape may pack that card -- **the biome rule, looked up**.
##
## A card that is not on the starter shelf at all is not subject to it: the shelf column also holds
## the Harvesters, and a Harvester is chosen rather than packed, so asking whether one "belongs in
## the bag" is asking the wrong question. Answering it with the pool test would paint eleven of the
## twelve Harvesters red for a rule none of them is breaking.
func viable(card_id: String) -> bool:
	if not (card_id in shelf):
		return true
	return Cards.in_starter_pool(faction, card_id)


## Everything the shelf column shows: the Harvesters first, then the starter cards. **A Harvester is
## a card**, so it is chosen the way a card is chosen -- dragged out of here and onto its own slot.
func catalogue() -> PackedStringArray:
	var out := PackedStringArray(Cards.harvesters())
	out.append_array(shelf)
	return out


## The landscape's own colour, which is what the whole bag screen is drawn in once a Harvester has
## been dropped. Presentation, and the CARD's table (`CardLayout.FACTION_COLOUR`) rather than a
## second one -- so a chip and the card's name bar agree.
func accent() -> Color:
	return Palette.ACCENT if faction == "" else Palette.lit(faction)


## The cards in the bag that this Harvester may not pack. Empty is a legal bag as far as the
## landscape goes; anything in it is what the red marks and what refuses the Deal.
func strays() -> PackedStringArray:
	var out := PackedStringArray()
	for card_id in shelf:
		if count(card_id) > 0 and not viable(card_id):
			out.append(card_id)
	return out


## Whether this bag is one the engine would take: the right size, and nothing from another
## landscape in it. Both halves are checked again by the ENGINE when the bag is sent -- this only
## saves a refusal the player can see coming.
func legal() -> bool:
	return packed() == Cards.bag_size() and strays().is_empty()


## The bag as the wire wants it: card ids, one per copy, in shelf order -- built the same way every
## time, never from whatever order a dictionary happened to iterate in.
func cards() -> PackedStringArray:
	var bag := PackedStringArray()
	for card_id in shelf:
		for _copy in range(count(card_id)):
			bag.append(card_id)
	return bag


## Keep this bag under a name, beside the Harvester it was packed for. An illegal bag is kept like
## any other: the store is not a second place the rules are checked, and a half-built bag a player
## wants to come back to is worth keeping.
##
## **A Harvester is required, unlike the cards.** A deck is what the play screen offers and it
## offers it BY its Harvester, so one saved without a name could never be picked -- it would be work
## that vanished rather than work in progress. See `BagChoice`.
func keep(label: String) -> bool:
	return (label != "" and faction != "" and harvester != ""
		and BagPresets.keep(faction, label, cards(), harvester))


## Count a kept bag back in. A card the shelf no longer has is dropped rather than rejected -- a
## preset that has gone stale should leave a player something to fix rather than nothing to look at.
func load_preset(label: String) -> void:
	_counts = {}
	for card_id in BagPresets.cards_of(faction, label):
		if card_id in shelf:
			_counts[card_id] = int(_counts.get(card_id, 0)) + 1


func forget(label: String) -> bool:
	return BagPresets.forget(faction, label)
