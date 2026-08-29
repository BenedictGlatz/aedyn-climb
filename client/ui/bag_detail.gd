## The card being looked at, on the left of the bag screen: its face, what it does, and how many of
## it a bag may hold.
##
## **A card is READ here and glanced at on the shelf.** That is the whole reason the column exists:
## the tiles are small enough to compare eight of at once, which is too small to read effect text
## in, and an inspector that only appears on hover cannot be read while the pointer is somewhere
## else. So the shelf points and this stays.
##
## It reads nothing but the printed card. The effect text is each row's own `text_key` -- resolved
## through the locale like every other string (the i18n rule), never a sentence written here -- and
## the ceiling is `Cards.max_copies`. The one thing it says that is not printed on the card is
## whether the chosen Harvester may pack it, which it is told rather than works out.
class_name BagDetail
extends VBoxContainer

const HEADING_SIZE := 15
const NAME_SIZE := 24
const BODY_SIZE := 16

var _face: TextureRect
var _name: Label
var _kind: Label
var _text: Label
var _limit: Label
var _refusal: Label
var _showing: String = ""


func _init(card_height: float) -> void:
	name = "BagDetail"
	add_theme_constant_override("separation", 8)

	var heading := Label.new()
	heading.text = tr("ui.bag.card")
	heading.add_theme_font_size_override("font_size", HEADING_SIZE)
	heading.add_theme_color_override("font_color", Palette.INK_FAINT)
	add_child(heading)

	_face = TextureRect.new()
	# Without `EXPAND_IGNORE_SIZE` the rect takes the 1024 px bake as its own minimum size and
	# pushes everything under it off the screen. Same trap `CardTile` hits.
	_face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_face.custom_minimum_size = Vector2(card_height * CardLayout.ASPECT, card_height)
	add_child(_face)

	_name = _line(NAME_SIZE, Palette.INK)
	_kind = _line(BODY_SIZE, Palette.INK_DIM)
	_text = _line(BODY_SIZE, Palette.INK_DIM)
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_limit = _line(BODY_SIZE, Palette.INK_FAINT)
	_refusal = _line(BODY_SIZE, Palette.DANGER)
	_refusal.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART


## Show this card. `viable` and `harvester` are the biome answer and who gave it -- passed in
## because whether a card may be packed is a fact about the BAG, which this column cannot see.
func show_card(card_id: String, viable: bool, harvester: String) -> void:
	if not Cards.has(card_id):
		return
	var card := Cards.card(card_id)
	_name.text = tr(str(card.get("name_key", card_id)))
	_kind.text = _kind_line(card)
	_text.text = _effect_text(card)
	_limit.text = tr("ui.bag.max_copies").format({"count": Cards.max_copies(card_id)})
	_refusal.text = ("" if viable else tr("ui.bag.refused").format({
		"harvester": tr(str(Cards.card(harvester).get("name_key", harvester))),
		"faction": _faction_name(str(Cards.card(harvester).get("faction", ""))),
	}))
	_refusal.visible = not viable
	# The face is the expensive part and the only one that has to be awaited, so it is skipped when
	# the same card is pointed at twice -- which is every second mouse move across one tile.
	if card_id != _showing:
		_showing = card_id
		_fill_face(card_id)


## `Creature · Mountain`, or `Fruit · Forest`. The two words that place a card, in the order a
## player asks them in.
func _kind_line(card: Dictionary) -> String:
	var kind := str(card.get("type", ""))
	var printed := tr("ui.card.type_%s" % kind)
	return "%s · %s" % [kind if printed.begins_with("ui.") else printed,
		_faction_name(str(card.get("faction", "")))]


func _faction_name(faction: String) -> String:
	var printed := tr("faction.%s.name" % faction)
	return faction if printed.begins_with("faction.") else printed


## Every printed row, in frame order, one per line. `row_rank` is the ENGINE's table (Q30) carried
## in the bundle -- a card's effects are not stored in printing order, and sorting them a second
## way here is exactly the drift Q54 forbids.
func _effect_text(card: Dictionary) -> String:
	var rows: Array = card.get("rows", []).duplicate()
	rows.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return Cards.row_rank(str(a.get("row", ""))) < Cards.row_rank(str(b.get("row", ""))))
	var lines := PackedStringArray()
	for row in rows:
		# `plain` rather than the raw string: a locale string may carry the frame's one piece of
		# markup (`Gain [root]2[/root].`), which the CARD draws as a green chip and a plain Label
		# would print as brackets. `CardText` already owns that translation (Q54: one
		# implementation), so this reads as a sentence rather than as a template.
		lines.append(CardText.plain(tr(str((row as Dictionary).get("text_key", "")))))
	return "\n".join(lines)


func _line(font_size: int, colour: Color) -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", colour)
	add_child(label)
	return label


func _fill_face(card_id: String) -> void:
	var texture: Texture2D = await CardTextures.face(card_id, {},
		CardLayout.DETAIL_TEXTURE_HEIGHT)
	# Checked after the await: the pointer may have moved on to another card while this baked, and
	# the last one asked for is the one that should be on screen.
	if is_instance_valid(_face) and texture != null and card_id == _showing:
		_face.texture = texture
