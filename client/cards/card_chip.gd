## The Root symbol with an amount inside it, for printing inline in a card's effect text.
##
## `Gain 2 Root.` prints as `Gain (2).` with the green Root symbol carrying the number, which is what
## the printed card does -- the symbol IS the word, so writing both says it twice.
##
## **A chip has to be a texture**, because it flows inside a wrapped paragraph: `RichTextLabel` places
## an inline image, and an image is the only thing it will place. So the symbol and the digit are
## composited once, and `card_rows.gd` drops the result into the sentence with `add_image`.
##
## Baked ONCE, for every value at once, into a single strip that the chips are `AtlasTexture` windows
## onto. One `SubViewport` and two frames for the whole set rather than ten of each -- and it has to
## be cheap, because it happens before the first card can be drawn.
class_name CardChip
extends RefCounted

## The amounts a card can print inside a Root symbol. `X` is Root Bat's variable amount, which the
## card explains in the same sentence. A value outside this set prints no chip rather than a wrong
## one; `absent()` says so out loud.
const VALUES := ["1", "2", "3", "4", "5", "6", "7", "8", "9", "X"]

## One chip's height in the strip. Generous: a chip is drawn small in a row but a card face is also
## baked at gallery size, and scaling a texture down looks better than scaling one up.
const CELL := 128

## How much of the cell the symbol fills, leaving room for its outline.
const SYMBOL := 0.95

## The amount's box, and how heavy its outline is. The symbol-to-number ratio is a stat badge's --
## the digit has to sit INSIDE the symbol's solid part, and it stops doing that as soon as it grows
## relative to the shape around it. The outline is the part that changes: a chip prints at about half
## a badge's size, and at the badge's weight the outline closes over the digit.
const NUMBER := 0.90
const NUMBER_OUTLINE := 0.18

static var _sheet: ImageTexture = null
static var _baking := false
static var _cache: Dictionary = {}

## The Root symbol's width over its height. **The cell is the symbol's shape, not a square**: the
## artwork is tall and narrow, so a square cell is mostly empty air either side of it -- and an
## inline image is sized by its box, so that air was making the printed symbol half the size it
## should have been for the space it took up.
static var _aspect := 1.0


## The chip for one amount, or null if it has not been baked -- see `warm()`.
static func root(value: String) -> Texture2D:
	return _cache.get(value, null)


## A chip's width for a given height, so a row can give `add_image` a box the symbol actually fills.
static func width(height: float) -> float:
	return height * _aspect


## Bake the strip, if it has not been baked already. **Await this before building a card face**:
## `card_rows.gd` needs the texture at the moment it assembles a sentence, and a `SubViewport` needs
## two frames, so there is no way to produce one part-way through a layout pass.
static func warm() -> void:
	var tree := Engine.get_main_loop() as SceneTree
	if _sheet != null or tree == null:
		return
	# Two callers can reach here in the same frame -- the gallery and a board bake. The second one
	# waits for the first's strip rather than starting a second one.
	if _baking:
		while _baking:
			await tree.process_frame
		return

	_baking = true
	var art := CardSymbols.texture("root")
	if art != null and art.get_size().y > 0.0:
		_aspect = art.get_size().x / art.get_size().y
	var cell := int(round(float(CELL) * _aspect))

	var viewport := SubViewport.new()
	viewport.size = Vector2i(cell * VALUES.size(), CELL)
	viewport.transparent_bg = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
	viewport.disable_3d = true

	var strip := Strip.new()
	strip.size = Vector2(viewport.size)
	viewport.add_child(strip)
	tree.root.add_child(viewport)

	await tree.process_frame
	viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
	await RenderingServer.frame_post_draw

	# A copy, not the viewport's own texture: the viewport is freed on the next line.
	_sheet = ImageTexture.create_from_image(viewport.get_texture().get_image())
	viewport.queue_free()

	for index in VALUES.size():
		var window := AtlasTexture.new()
		window.atlas = _sheet
		window.region = Rect2(index * cell, 0, cell, CELL)
		_cache[VALUES[index]] = window
	_baking = false


## Every chip, drawn side by side. Its own Control because `CardSymbols` and `CardBadges` draw onto a
## canvas, and a `SubViewport` needs something in it to do the drawing.
class Strip extends Control:
	func _draw() -> void:
		var cell := size.x / float(CardChip.VALUES.size())
		for index in CardChip.VALUES.size():
			var centre := Vector2((float(index) + 0.5) * cell, CardChip.CELL * 0.5)
			CardSymbols.draw_symbol(self, "root", centre, CardChip.CELL * CardChip.SYMBOL,
				CardLayout.ROOT, CardLayout.OUTLINE)
			CardBadges.draw_number(self, centre, CardChip.CELL * CardChip.NUMBER,
				CardChip.VALUES[index], CardChip.NUMBER_OUTLINE)
