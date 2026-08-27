## What to say about a target a rule is withholding. A reader, not a rule.
##
## The data half of the withheld state, split off for the reason `offered_effects.gd` was: nothing
## here touches a node, a board or the `Cards` autoload, so a headless `--script` check can read
## every sentence the client would print with no project loaded.
##
## **Nothing is decided here.** The engine sends `blocked` beside `legal`, each entry carrying the
## keyword that withheld it and the cards doing the withholding; this turns that into words. Which
## targets were taken away and why are both answers, not questions -- a client working out either
## would be holding a rule (CLAUDE.md hard rule 1).
class_name Blocked
extends RefCounted


## The reason a keyword's NAME lives under a predictable key.
##
## `keywords.json` gives every keyword a `name_key` of exactly this shape, and the locale files
## carry it, so the id on the wire is enough to find the word without the wire carrying prose. The
## server owning no sentences is the same rule `ERROR.reason` follows -- and it is what lets this
## come out in German the day there is a German locale.
static func keyword_name(keyword: String) -> String:
	return _tr("keyword.%s.name" % keyword.to_lower())


## One line: what took the target away, and which cards did it.
##
## `source_names` arrives already resolved, because turning an instance id into a card's printed
## name needs the card bundle and the bundle is an autoload. Same split as `OfferedEffects.label`,
## and it is what keeps this file checkable on its own.
##
## Several sources is not a rare case to be tidied away: two Taunt cards in different directions
## lock an attacker entirely, and neither of them alone is the reason (Q38).
static func line(reason: Dictionary, source_names: Array) -> String:
	var keyword := str(reason.get("keyword", ""))
	if keyword == "":
		return ""
	return _tr("ui.blocked.line").format({
		"keyword": keyword_name(keyword),
		"cards": ", ".join(PackedStringArray(source_names)),
	})


## `tr()` is a Node method and nothing here is a Node, so keys resolve through the server -- the
## same route `card_text.gd` and `offered_effects.gd` take.
static func _tr(key: String) -> String:
	return "" if key == "" else TranslationServer.translate(key)
