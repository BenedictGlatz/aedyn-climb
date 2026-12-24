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

## The keyword kinds a player reads as a NAMED ABILITY -- the words that belong in the
## glossary. Everything else in the registry's `kind` vocabulary is an action the card
## performs, and the printed frame writes those as ordinary verbs.
const NAMED_KINDS := ["static", "combat", "trigger", "movement"]

## The one piece of markup a locale string may carry: `Gain [root]2[/root].` prints the green Root
## symbol with the 2 inside it. Documented in effect-model.md, and a translator keeps the token where
## the amount goes in their own word order.
const TOKEN_OPEN := "[root]"
const TOKEN_CLOSE := "[/root]"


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

	# The card's own keywords come FIRST -- `SWIFT, LIE IN WAIT: DIVE (0).` -- which is how the
	# printed Timid Megalodon reads. Always in caps: a declared keyword IS the named ability, so
	# the rule below about which words get capitalised does not need consulting for these.
	if is_first_permanent:
		for keyword in keywords:
			parts.append(db.keyword_name(keyword).to_upper())

	var clause := _localised(str(row.get("text_key", "")))
	if clause != "":
		parts.append(clause)

	return ", ".join(parts)


## The same, for a Harvester's DNA row. It has no keywords to carry and no `quick` to print --
## it is not an effect, only a statement of when the card becomes its other form.
static func transformation_text(row: Dictionary) -> String:
	return _localised(str(row.get("text_key", "")))


## `tr()` is a method on Object and these are static helpers, so the lookup goes through the
## server directly. Same table, same result -- `tr()` is a thin wrapper over exactly this.
static func _localised(key: String) -> String:
	return "" if key == "" else TranslationServer.translate(key)


## Break a sentence at its `[root]N[/root]` tokens, into the pieces a row prints one after another.
##
## Returns `[{"text": "Gain "}, {"root": "2"}, {"text": "."}]` -- text parts and symbol parts in the
## order they read. `card_rows.gd` appends the text and drops a chip in for each symbol.
##
## **A token, not a pattern match on the words.** `Gain 2 Root.` prints as the green Root symbol with
## the 2 inside it, and finding that clause by searching the sentence for "Root" would also find
## `Root-Induced State`, `Root Bat` and the glossary's own explanation of what Root is -- and would
## stop finding anything at all the moment a locale worded it differently. The locale marks the
## amount and the frame draws it; that is the whole contract (effect-model.md).
static func split_tokens(text: String) -> Array:
	var parts: Array = []
	var rest := text
	while true:
		var open := rest.find(TOKEN_OPEN)
		if open < 0:
			break
		var close := rest.find(TOKEN_CLOSE, open)
		if close < 0:
			break
		if open > 0:
			parts.append({"text": rest.substr(0, open)})
		var from := open + TOKEN_OPEN.length()
		parts.append({"root": rest.substr(from, close - from)})
		rest = rest.substr(close + TOKEN_CLOSE.length())
	if rest != "":
		parts.append({"text": rest})
	return parts


## The same sentence for somewhere that cannot draw a symbol -- a plain Button, a tooltip, a log
## line. `Gain [root]2[/root].` becomes `Gain 2 Root.`
##
## The word comes back because the symbol is gone. The token exists so the frame does not print
## both (`Gain 2 Root` beside a green 2 says it twice), so anywhere the green 2 cannot be drawn is
## exactly where the word is needed again. `ui.label.root` rather than a literal, for the same
## reason nothing else here is a literal.
static func plain(text: String) -> String:
	var out := ""
	for part in split_tokens(text):
		if part.has("root"):
			out += "%s %s" % [str(part["root"]), TranslationServer.translate("ui.label.root")]
		else:
			out += str(part["text"])
	return out


## Set the keywords a player is meant to look up in bold CAPS, and leave every other word alone.
##
## **Not every keyword qualifies.** The printed card sets a NAMED ABILITY in caps -- `LIE IN WAIT`,
## `BREAKTHROUGH`, `SWIFT`, `FRENZY` -- and writes a plain action verb as authored: `decay`,
## `drain`, `Trigger`. Two things separate them, and both are needed:
##
## * the keyword's `kind` is one of NAMED_KINDS, so it is an ability rather than an action; or
## * it carries a parenthesised parameter right after it -- `DRAW (X)`, `DIVE (0)`, `SCOUT (3)` --
##   which is the form an action takes when the card is naming it rather than using it as a verb.
##
## A keyword that meets neither is left completely untouched: not capitalised and not bolded. That
## is what the printed cards do, and bolding it lowercase would emphasise the wrong half.
##
## Cosmetic, and deliberately forgiving: cards inflect what they print, locales word things
## differently, and a name that fails to match simply stays plain. Nothing about the card's meaning
## depends on the match -- the engine reads `keywords` and the effect atoms, never this string.
static func emphasise(text: String, keywords: Array) -> String:
	if text == "":
		return text
	var marked := text
	for entry in keywords:
		var display := str(entry.get("name", ""))
		if display == "" or not marked.containsn(display):
			continue
		marked = _mark_occurrences(marked, display, str(entry.get("kind", "")))
	return marked


## Mark each whole-word occurrence of `needle` that qualifies, and pass the rest through as
## authored. Matched case-insensitively, because a card may capitalise a keyword at the start of a
## sentence where the glossary does not.
static func _mark_occurrences(text: String, needle: String, kind: String) -> String:
	var named := kind in NAMED_KINDS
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
		if whole and (named or _parameterised(rest, after_index)):
			out += rest.substr(0, at) + "[b]%s[/b]" % found.to_upper()
		else:
			out += rest.substr(0, at) + found
		rest = rest.substr(after_index)
	return out


## Is this occurrence followed by a parenthesised parameter? `DRAW (X)` and `DIVE (0)` are the
## card naming an action with its value; `decay` on its own is the card using the word as a verb.
static func _parameterised(text: String, from: int) -> bool:
	var index := from
	while index < text.length() and text[index] == " ":
		index += 1
	return index < text.length() and text[index] == "("


static func _is_word_character(character: String) -> bool:
	if character == "":
		return false
	# A letter is the one thing whose upper and lower case differ; a digit is not, so both are
	# asked about separately. Good enough for a word boundary in either target locale.
	return character.to_lower() != character.to_upper() or character.is_valid_int()
