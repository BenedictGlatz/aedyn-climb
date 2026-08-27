## A card face, baked once into a texture the board can wear.
##
## The board draws a card as a quad, and a quad needs a texture. Rather than build a second, 3D
## version of the card layout, the 2D face is rendered into a `SubViewport` and the result is
## kept -- so the board, the market piles and any later hand UI all show the SAME renderer's
## output, which was the point of Q54 choosing one implementation over two.
##
## **Caching is safe because a face is decided entirely by what it is asked for.** Almost all of a
## card is printed matter -- name, cost, patterns, rows -- and never changes during a game, so one
## bake per card id lasts the session. The exception is a card on the BOARD, which since protocol
## 2.5 prints what it is actually at rather than what it printed at the printers, so the key is the
## card id AND those numbers. A creature that is buffed, hit, and healed back costs three bakes and
## then never another, which is the shape of thing this cache is for. Exhaustion is still drawn
## over the top by `card_piece.gd` and never reaches here: it dims the whole card rather than
## changing anything on it.
##
## Only the cards actually seen are ever baked -- a game shows a couple of dozen of the
## seventy-three -- which is what keeps this from being a texture budget.
##
## **A face can be baked at more than one size, and the size is part of the key.** The inspector
## draws a card at about twice the board's size and was upscaling a 512 px bake to do it; it now
## asks for `CardLayout.DETAIL_TEXTURE_HEIGHT` instead. That is a second resolution and not a second
## renderer -- the same `CardFace` draws both, so a change to the layout still cannot make the panel
## and the board disagree, which was Q54's whole point. The board keeps the smaller bake because a
## card at 49 degrees across a table cannot show the difference and a face costs four times the
## VRAM at twice the height.
class_name CardTextures
extends RefCounted

static var _cache: Dictionary = {}
static var _host: Node = null


## The face for one card, rendering it first if this is the first time it has been asked for.
##
## Returns null when the card is unknown, which is a stale bundle rather than a reason to stop:
## the caller falls back to a blank face.
static func face(card_id: String, live: Dictionary = {},
		height: int = CardLayout.TEXTURE_HEIGHT) -> Texture2D:
	# The whole key, so a damaged copy and a healthy one are two entries and never each other's --
	# and so are the same card at two sizes, since a cache that ignored the height would hand the
	# inspector whichever bake the board happened to ask for first.
	# JSON rather than a hand-built string: the dictionary comes off the wire and its shape is the
	# protocol's business, so anything that gets added to it keys itself.
	var key := "%d|%s" % [height, card_id]
	if not live.is_empty():
		key += "|" + JSON.stringify(live)
	if _cache.has(key):
		return _cache[key]
	if not Cards.has(card_id):
		return null

	var texture := await _render(card_id, live, height)
	_cache[key] = texture
	return texture


## Drop every baked face. Called when `CardFace.chrome` flips, because that is the one thing that
## changes what a printed card looks like without the card changing.
static func clear() -> void:
	_cache.clear()


static func _render(card_id: String, live: Dictionary = {},
		height: int = CardLayout.TEXTURE_HEIGHT) -> Texture2D:
	var tree := Engine.get_main_loop() as SceneTree
	var stage := _stage(tree)
	# The stage is parented with `call_deferred`, so on the very first bake it is not in the tree
	# yet -- and a SubViewport outside the tree has no tree to await a frame on.
	if not stage.is_inside_tree():
		await tree.process_frame
	# The Root chips a row prints inline have to exist before the face is built. Returns at once
	# once they have been baked, so only the first face on the board pays for it.
	await CardChip.warm()

	var viewport := SubViewport.new()
	viewport.size = Vector2i(int(round(height * CardLayout.ASPECT)), height)
	# Transparent, so the chevron cuts at the corners show the tile underneath rather than black.
	viewport.transparent_bg = true
	# One frame, then stop: the face is static, so leaving the viewport rendering every frame would
	# cost seventy-three redraws a frame for a picture that never changes.
	viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
	viewport.disable_3d = true

	var face := CardFace.new()
	face.size = Vector2(viewport.size)
	viewport.add_child(face)
	stage.add_child(viewport)
	face.show_card(card_id, live)

	# Two frames: one for the layout to settle -- the row text only measures itself once the
	# container has given it a width -- and one for the settled face to actually be drawn.
	await tree.process_frame
	viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
	await RenderingServer.frame_post_draw

	# A copy, not the viewport's own texture: the SubViewport is freed on the next line, and its
	# texture goes with it.
	var image := viewport.get_texture().get_image()
	viewport.queue_free()
	return ImageTexture.create_from_image(image)


## Somewhere off-screen to parent the SubViewports to. A SubViewport only renders inside the tree,
## and the scene that asked for a face may be freed before the bake finishes.
static func _stage(tree: SceneTree) -> Node:
	if is_instance_valid(_host):
		return _host
	_host = Node.new()
	_host.name = "CardTextureStage"
	# Deferred: the first bake is usually asked for from inside someone's `_ready()`, and the root
	# is busy adding children at that point.
	tree.root.add_child.call_deferred(_host)
	return _host
