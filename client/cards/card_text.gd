## Turning a card's locale keys into the sentences the frame prints.
##
## Nothing here decides anything about the game. It resolves keys, joins clauses that share a row,
## and marks up the keywords a player is meant to notice -- presentation, start to finish.
##
## **Declared keywords print in the permanent row.** A card's `keywords` list is rendered from the
## registry's own `keyword.*.name`, never repeated in effect text, so the glossary and the card
## cannot drift (effect-model.md, Q7). That is why they are joined onto the infinity row here
## rather than living in a strip of their own: on the printed frame they read as one line with the
## permanent effect, `Enter: Heal 2. Jump`.
class_name CardText
extends RefCounted


## The text for one printed row: its own clause, plus -- on the permanent row -- the card's
## declared keywords after it.
##
## `quick` is NOT printed here. The three Fruits that are quick say so in their own authored text
## -- `(Quick) Absorb the next damage...` -- so printing the flag as well says it twice. Q54 noted
## the word probably wants a symbol of its own; when the frame gets one, this is where the row's
## `quick` flag starts being used, and the word comes out of the authored strings in the same
## commit.
static func row_text(row: Dictionary, keywords: PackedStringArray, is_first_permanent: bool,
		db: CardDatabase) -> String:
	var parts: PackedStringArray = []
	var clause := _localised(str(row.get("text_key", "")))
	if clause != "":
		parts.append(clause)

	if is_first_permanent and not keywords.is_empty():
		var names: PackedStringArray = []
		for keyword in keywords:
			names.append(db.keyword_name(keyword).to_upper())
		parts.append(", ".join(names))

	return " ".join(parts)


## The same, for a Harvester's DNA row. It has no keywords to carry and no `quick` to print --
## it is not an effect, only a statement of when the card becomes its other form.
static func transformation_text(row: Dictionary) -> String:
	return _localised(str(row.get("text_key", "")))


## `tr()` is a method on Object and these are static helpers, so the lookup goes through the
## server directly. Same table, same result -- `tr()` is a thin wrapper over exactly this.
static func _localised(key: String) -> String:
	return "" if key == "" else TranslationServer.translate(key)


## Wrap every keyword name that appears in `text` in BBCode bold, in CAPS.
##
## Cosmetic, and deliberately forgiving: cards inflect what they print (`Gain Root` becomes `Gain
## 1 Root`), locales word things differently, and a name that fails to match simply stays plain.
## Nothing about the card's meaning depends on the match -- the engine reads `keywords` and the
## effect atoms, never this string.
static func emphasise(text: String, names: PackedStringArray) -> String:
	if text == "":
		return text
	var marked := text
	for display in names:
		if display == "" or not marked.containsn(display):
			continue
		marked = _bold_occurrences(marked, display)
	return marked


## Replace each case-insensitive occurrence of `needle`, keeping the casing that was printed --
## the card says `Teleport`, the glossary says `Teleport`, and a locale may capitalise either.
static func _bold_occurrences(text: String, needle: String) -> String:
	var out := ""
	var rest := text
	while true:
		var at := rest.findn(needle)
		if at < 0:
			return out + rest
		# Only whole words. Without this, `Move` inside `Movement` would be marked up, and worse,
		# a short keyword would light up half the sentence.
		var before := rest[at - 1] if at > 0 else " "
		var after_index := at + needle.length()
		var after := rest[after_index] if after_index < rest.length() else " "
		var whole := not _is_word_character(before) and not _is_word_character(after)
		var found := rest.substr(at, needle.length())
		# Bold AND upper case: the printed frame writes a keyword as SHOOT HIGH, LIE IN WAIT, so a
		# player finds the glossary word without having to parse the sentence around it.
		out += rest.substr(0, at) + ("[b]%s[/b]" % found.to_upper() if whole else found)
		rest = rest.substr(after_index)
	return out


static func _is_word_character(character: String) -> bool:
	if character == "":
		return false
	# A letter is the one thing whose upper and lower case differ; a digit is not, so both are
	# asked about separately. Good enough for a word boundary in either target locale.
	return character.to_lower() != character.to_upper() or character.is_valid_int()
