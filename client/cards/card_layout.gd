## Where everything sits on a card, and what colour it is.
##
## All geometry is a FRACTION of the card's own size, never a pixel count, because the same face
## is drawn at several sizes: large in a gallery or an inspector, small when it is baked into the
## texture a board piece wears. One layout, scaled, rather than a layout per size.
##
## The proportions come off the printed frame -- the owner's own artwork -- so the drawn version
## lands in the same places as the card on the table. Step 7 draws it procedurally on purpose: a
## balance change to a cost or a stat shows up in the client the moment the JSON changes, with no
## art pass in between. Swapping these for composited layers later is a change to the drawing, not
## to the layout.
class_name CardLayout
extends RefCounted

## The printed card's proportions, 5:7. Everything below is a fraction of this box.
const ASPECT := 744.0 / 1038.0

## What the face is rendered at when it is baked into a board texture. Big enough to read a stat
## when the camera comes down close, small enough that seventy-three of them are not a texture
## budget -- and only the cards actually seen are ever rendered (see `card_textures.gd`).
const TEXTURE_HEIGHT := 512

## What the face is rendered at for the INSPECTOR, which is the one place a card is read rather
## than glanced at.
##
## **A second resolution, not a second renderer.** The panel draws the same bake the board wears,
## and on a 4K display it draws it at roughly a thousand physical pixels: `HEIGHT_FRACTION` is 0.46
## of the viewport, the project stretches `canvas_items` from a 1080-tall design, so 0.46 x 2160 is
## ~994 px out of a 512 px texture. Just under a 2x upscale, and it looks it.
##
## The board is left at 512 deliberately. A creature is read at 49 degrees across a table and a
## market card sideways at three quarter scale, so nothing out there resolves the extra detail --
## and a face costs four times the VRAM at twice the height, which the single-threaded WebGL2 web
## build is the wrong place to spend on cards nobody is looking at. Only the card under the pointer
## is ever baked at this size.
##
## A constant rather than a measurement of the actual window: `CardTextures` keys its cache by
## height, so a computed one would re-bake every face on every window resize to chase a sharpness
## nobody asked for. 1024 covers a 4K panel, which is the display this was reported on.
const DETAIL_TEXTURE_HEIGHT := 1024

## --- the frame's design space --------------------------------------------------------------------
##
## `assets/art/frame/frame.png` IS the border -- the owner's own artwork, pasted rather than redrawn
## (see `card_frame.gd`). Everything about it was measured off the file, and the measurements are
## written below as the literal pixel numbers they are.
##
## **They have to be, because the frame's features are absolute distances, not fractions.** The gap
## between two arrow slots is ~94.5 px on the short edge AND on the long one; a corner chamfer's legs
## are 87 px both ways. A fraction of the card's width and a fraction of its height are two different
## lengths, so no pair of fractions can say that -- which is why every earlier attempt to nudge the
## arrows into place with fractions landed near it and never on it.
##
## So the frame's geometry lives in the artwork's own 744x1039 pixel space and `at()` maps it onto
## whatever size the card is being drawn at.
const DESIGN := Vector2(744.0, 1039.0)


## A point in the frame artwork's pixel space, placed on a card of `card_size`.
static func at(point: Vector2, card_size: Vector2) -> Vector2:
	return point / DESIGN * card_size


## --- geometry -------------------------------------------------------------------------------------

## How thick the printed border is, in design pixels. Measured: the transparent window in `frame.png`
## opens 38-40 px in on every side. Everything on the card sits inside this.
const WINDOW := 39.0

## The three arrow slots the frame reserves on each of N/E/S/W, and the chamfer it reserves at each
## corner. The card does not choose WHERE these are -- the artwork already decided -- it only chooses
## which of them get colour. That is what makes the border readable across a table: a player checks
## whether a fixed position is filled, not whether a mark happens to be near it.
##
## One slot is a house-shaped pentagon: an apex almost at the card's edge, shoulders where the zigzag
## bottoms out between two teeth, and a flat foot on the border's inner edge. Depths are measured from
## the card's edge inward.
## **The tooth is the shape the frame already draws, read straight off the PNG.** Walking the middle
## left-edge tooth pixel by pixel: it starts as a point on the card's outer edge and widens by 2.5 px
## a side per px inward, until at depth 18.9 it is half a pitch wide and meets its two neighbours --
## past which the whole band is one shade and there is no tooth left to measure. So a tooth is a very
## WIDE and very SHALLOW triangle, 94.5 across and 18.9 deep, and not the deep spike that reaching to
## the border's inner edge would give. Drawing it that deep was the arrows' whole problem.
const SLOT_APEX := 7.0           ## the tooth's point, 2 px off the card's edge
const SLOT_BASE := 33.9          ## and its base, where the frame's teeth meet each other
const SLOT_FOOT := 39.0          ## the border's inner edge -- deeper than any tooth goes
const SLOT_HALF := 57.25         ## half a tooth at its base: half the pitch, since they meet
const SLOT_PITCH := 94.5         ## centre to centre, measured on BOTH axes -- see DESIGN

## The corner chamfer: a right-isoceles triangle whose right angle is 14 px in from the card's corner
## on both axes, with 86 px legs and its hypotenuse facing the artwork. Both numbers are the slot the
## ARTWORK reserves, measured off the PNG -- not the size the colour is drawn at. `CHAMFER_FILL` in
## `card_frame.gd` is what shrinks the fill so the frame's grey still shows all the way round it, and
## these two must not do that job a second time or the arrow drifts off the slot it is filling.
const CHAMFER_INSET := 14.0
const CHAMFER_LEG := 86.0

## Which way each edge faces, and which corner each diagonal owns (0 = left/top, 1 = right/bottom).
## Split into two tables because the two are genuinely different shapes, and the old single table of
## eight anchors spent half its code asking which kind it was holding.
const EDGE_OUT := {"N": Vector2(0, -1), "E": Vector2(1, 0), "S": Vector2(0, 1), "W": Vector2(-1, 0)}
const CORNER_AT := {"NW": Vector2(0, 0), "NE": Vector2(1, 0), "SE": Vector2(1, 1), "SW": Vector2(0, 1)}

## The thin dark rule under the name bar, in design pixels. **There is no light line round the
## picture**: the printed frame runs its artwork straight up to the dark border, and drawing a grey
## rule inside the owner's own border made it read as twice as thick as it is.
const HAIRLINE := 4.0
const ART_BOTTOM := 0.575        ## where the art panel ends and the name bar begins
const NAME_BAR_BOTTOM := 0.678   ## and where the name bar ends and the rows begin
const GLYPH_COLUMN := 0.132      ## the left-hand column of the text box, in fractions of the WIDTH

const MARGIN := 0.045            ## the breathing room inside a panel, fractions of the WIDTH
const ROW_GAP := 0.004           ## the gap between two printed rows, fractions of the HEIGHT

## --- type sizes, as fractions of the card's HEIGHT ------------------------------------------------

const NAME_SIZE := 0.044
const SUBTITLE_SIZE := 0.026

## How far a name may shrink to fit the bar before it is clipped instead. Four cards in the
## set need it -- `Thunderstorm Behemoth`, `Trunkswinging Prowler` and two others -- and a name
## that has lost its tail is a card you cannot identify at a glance.
const NAME_SIZE_FLOOR := 0.72
const ROW_TEXT_SIZE := 0.029

## The smallest the row text is allowed to shrink to when a card has more to say than its box
## holds. Below this it stops being readable, and a card that overruns is better seen than hidden.
const ROW_TEXT_FLOOR := 0.66

## The buy cost, in the frame's design pixels -- the plate's side and where its centre sits.
##
## Tucked just inside the window's top-right corner, so it CLEARS the NE chamfer instead of sitting
## on top of it. Only the plate's rounded top-right shoulder reaches the chamfer at all, and the
## frame is drawn over the cost, so what little overlaps resolves in the arrow's favour. Sized off
## the card's height and pinned to the corner it used to hang half off the edge of.
const COST_PLATE := 78.0
const COST_CENTRE := Vector2(658.0, 80.0)

## How much of the plate the Root symbol fills.
const COST_SYMBOL := 0.80

## A stat badge, as a fraction of the NAME BAR's height, and the gap between two of them.
##
## Big, and the pitch tightened to pay for it. A stat badge is a coloured shape with a white digit in
## it, and at the size these were the digit was the first thing to go -- movement worst, because its
## chevron is hollow and the number was landing on the open part of an arrowhead.
const STAT_BADGE := 0.72
const STAT_PITCH := 1.16

## --- colour ---------------------------------------------------------------------------------------

## Q17 overturned Q6: the landscape word is the faction's NAME, and the colour is only how the
## frame shows it. So this table is presentation, and the engine never reads it.
const FACTION_COLOUR := {
	"forest": Color(0.36, 0.55, 0.33),
	"water": Color(0.27, 0.47, 0.66),
	"mountain": Color(0.63, 0.31, 0.28),
	"valley": Color(0.72, 0.62, 0.28),
}

## **One dark grey, used for everything that is not artwork**: the border, the notches, the
## outline round a symbol or a number, the wedge behind a row's glyph, and the plate under the buy
## cost. Anything lighter reads as a second, weaker grey and the card stops looking like one
## object -- which is exactly what a slightly-lighter outline did.
const FRAME := Color(0.16, 0.16, 0.17)

## The art runs the whole height of the card, and the name bar and the text box are GLAZES over
## it rather than panels that cover it -- which is what the printed frame does, and why its name
## bar is beige on Adamant Pear's pond and green on Nobb's forest. So both of these are
## translucent, and the artwork has to stay legible under the text at these alphas.
## The printed rows sit on LIGHT bands with dark text, one per row, each with a dark wedge on its
## left holding the glyph. So the text box is not a panel the frame draws -- every row draws its
## own, and what is between them is the dimmed artwork.
const ROW_BAND := Color(0.87, 0.88, 0.89, 0.88)

## Laid over the artwork behind the rows, so the gap BETWEEN two bands reads as a dark seam rather
## than a stripe of whatever the illustration happens to be doing there.
const ROWS_DIM := Color(0.16, 0.16, 0.17, 0.62)
const ROW_INK := Color(0.13, 0.13, 0.15)
const GLYPH_WEDGE := 0.62                       ## how far the wedge's foot cuts back, 0..1

const NAME_BAR_ALPHA := 0.88                    ## how much of the faction colour the bar carries
const ART_DIM := Color(0.0, 0.0, 0.0, 0.28)     ## takes the art down under the lower two thirds
const RULE := Color(1.0, 1.0, 1.0, 0.14)        ## the hairline between two rows
const INK := Color(0.96, 0.96, 0.94)            ## effect text, on the dark text box
const INK_DIM := Color(0.96, 0.96, 0.94, 0.72)

## The name bar is light, so the name on it is DARK -- the same grey as the border, which is what
## ties the two together. The subtitle is the same colour carrying less weight.
const NAME_INK := Color(0.13, 0.13, 0.15)
const NAME_INK_DIM := Color(0.13, 0.13, 0.15, 0.66)

## The outline round a symbol or a number is the same dark grey as the border. See FRAME.
const OUTLINE := FRAME

## How much white goes into the faction colour on the name bar. The bar has to stay light enough
## for dark text, whatever the art behind it is doing.
const NAME_BAR_LIFT := 0.14

## Attack reads warm and summon reads cool, so the two are never told apart by position -- which
## matters most on the board, where a card is small and seen at an angle. The salmon is taken off
## the printed frame rather than picked.
const ATTACK := Color(0.91, 0.53, 0.47)
const SUMMON := Color(0.36, 0.78, 0.74)

## Root is always green (effect-model.md). The buy cost sits in the top-right corner and is the
## only green thing on the frame, so it cannot be confused with the white once-per-turn glyph.
const ROOT := Color(0.35, 0.66, 0.36)

const ATTACK_STAT := Color(0.90, 0.38, 0.35)
const HP_STAT := Color(0.85, 0.30, 0.34)
const MOVE_STAT := Color(0.85, 0.72, 0.32)

## The eight directions, card-local, in the order the card JSON writes them. `N` is toward the
## opponent, which on a printed card is toward the top edge -- the engine applies seat orientation
## at render time on the board, so there are no mirrored duplicate cards.
const DIRECTIONS := ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

## How wide the three stat badges are, for a card of `card_size`.
##
## Computed rather than guessed, because two things need to agree about it: the badges draw
## themselves against the right edge of the name bar, and the name is clipped so it stops before
## them. A magic number in each would drift the moment a badge changed size, and the symptom is a
## card name printed underneath its own HP.
static func stat_cluster_width(card_size: Vector2) -> float:
	var bar := card_size.y * (NAME_BAR_BOTTOM - ART_BOTTOM)
	var badge := bar * STAT_BADGE
	return badge * (1.0 + STAT_PITCH * 2.0)


static func faction_colour(faction: String) -> Color:
	return FACTION_COLOUR.get(faction, Color(0.4, 0.4, 0.42))
