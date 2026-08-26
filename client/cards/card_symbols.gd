## The owner's frame symbols, loaded by name.
##
## `assets/art/frame/<name>.png`, synced into the project by `engine/tools/sync_assets.py`. The
## names are the ones the card bundle already uses for a glyph -- `permanent`, `exhaust`,
## `transformation` -- plus the four badges, so nothing has to map one vocabulary onto another.
## A lookup table between "the name the data uses" and "the name the file has" is a place for
## drift, and this project has spent enough on removing those.
##
## **A missing symbol falls back to the drawn version** (`card_glyphs.gd`, `card_badges.gd`)
## rather than leaving a hole. That is the same guard `arena.gd` uses for the backdrop, and it is
## what lets a fresh clone render before anyone has run the asset sync.
class_name CardSymbols
extends RefCounted

const DIRECTORY := "res://assets/art/frame/"

## Tried in order. PackedStringArray rather than a plain array so `extension` is
## typed -- an untyped loop variable makes the path a Variant and GDScript refuses it.
const EXTENSIONS: PackedStringArray = [".png", ".webp", ".svg"]

## The outline's thickness, as a fraction of the symbol's drawn size.
##
## **Thin on purpose, and not tied to the outline on the number inside it.** The symbol already has
## its own silhouette against the name bar; all this does is keep it off a background that happens to
## match. Matched to the number's heavier outline it stopped being an edge and became a dark collar
## round the heart and the movement chevron.
const OUTLINE_WIDTH := 0.045

## Every symbol the frame can ask for. Present here and missing on disk is fine -- that is the
## fallback path -- but a name NOT here is a mistake, because nothing will ever look for it.
const NAMES := [
	# the card's whole border, pasted rather than drawn -- see `card_frame.gd`
	"frame",
	# the glyph column, one per printed row
	"permanent", "once_per_turn", "exhaust", "decay", "transformation", "fruit",
	# the badges: three stats on the name bar, and the buy cost in the corner
	"attack", "hp", "movement", "root",
]

## Resolved once per name and kept. A null entry means "looked and there was nothing there", which
## has to be remembered too -- otherwise every redraw hits the filesystem for the same absent file.
static var _cache: Dictionary = {}


## The texture for one symbol, or null if the artwork is not there yet.
static func texture(name: String) -> Texture2D:
	if _cache.has(name):
		return _cache[name]

	var found: Texture2D = null
	for extension in EXTENSIONS:
		var path := DIRECTORY + name + extension
		if ResourceLoader.exists(path):
			found = load(path)
			break
	_cache[name] = found
	return found


## Draw a symbol centred on `centre`, scaled so its LONGER side is `size` -- so a tall symbol and a
## wide one beside each other read as the same weight, which is what a row of glyphs needs.
static func draw_symbol(canvas: CanvasItem, name: String, centre: Vector2, size: float,
		modulate: Color = Color.WHITE, outline: Color = Color.TRANSPARENT) -> bool:
	var art := texture(name)
	if art == null:
		return false

	var source := Vector2(art.get_size())
	if source.x <= 0.0 or source.y <= 0.0:
		return false
	var scale := size / maxf(source.x, source.y)
	var drawn := source * scale

	# An outline, drawn as the same texture offset in eight directions behind the real one. Crude,
	# and the only way to outline arbitrary artwork without a shader -- and it is what stops a
	# salmon symbol vanishing into a salmon sunset behind it.
	if outline.a > 0.0:
		var step := maxf(1.0, size * OUTLINE_WIDTH)
		for angle in range(8):
			var offset := Vector2(step, 0.0).rotated(TAU * float(angle) / 8.0)
			canvas.draw_texture_rect(art, Rect2(centre - drawn * 0.5 + offset, drawn), false,
				outline)

	canvas.draw_texture_rect(art, Rect2(centre - drawn * 0.5, drawn), false, modulate)
	return true


## Which symbols are missing, for the asset check. Used by `--gallery`, so a run says out loud what
## has not been drawn yet instead of quietly falling back to a placeholder nobody notices.
static func absent() -> PackedStringArray:
	var missing: PackedStringArray = []
	for name in NAMES:
		if texture(name) == null:
			missing.append(name)
	return missing


static func clear() -> void:
	_cache.clear()
