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

## --- geometry, as fractions of the card ---------------------------------------------------------

const BORDER := 0.028            ## the dark edge, in fractions of the card's WIDTH
const CORNER := 0.115            ## how far the corner notch reaches in from each corner
## **Wide and shallow.** An N/E/S/W arrow is a broad triangle sitting on its edge, not a spike --
## roughly three times as wide along the edge as it is deep. That is what the printed frame draws,
## and it is what makes the direction readable at board size: a narrow triangle is a mark, a wide
## one is an arrow. The corner markers are unaffected; they use CORNER and are chamfers.
const TOOTH := 0.170             ## how wide an arrow's base is, along the edge it sits on
const TOOTH_DEPTH := 0.050       ## and how far it stands off the edge
const TOOTH_PITCH := 0.86        ## the gap between two arrows of one direction, as a fraction of
                                 ## TOOTH -- under 1 so a reach of 2 reads as one group

## An EMPTY direction's cut, as a fraction of an arrow. Narrower on purpose: the arrow is wide
## because it has to be read across a table, where the notch only has to say "nothing reaches
## here" -- and at full width the two compete.
const NOTCH := 0.55

## The lighter band just inside the dark border, which the arrows meet. Two frames, not one: the
## outer one is the card's edge and the inner one is the art's, and an arrow spanning between them
## is what makes it look fixed to the card rather than floating on it.
const INNER_BORDER := 0.008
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

## The buy cost badge, as a fraction of the card's height.
const COST_SIZE := 0.062

## A stat badge, as a fraction of the NAME BAR's height, and the gap between two of them.
const STAT_BADGE := 0.55
const STAT_PITCH := 1.32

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

## The light frame around the picture. The ONLY light-grey line on the card, and it sits behind
## everything, so it shows around the art and nowhere else.
const INNER := Color(0.88, 0.89, 0.90, 0.62)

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

## Where each direction's notch sits, as a fraction of the card: the four edge midpoints and the
## four corners. **Eight fixed positions, always cut into the border** -- the pattern decides which
## ones are COLOURED, not which ones exist. That is what makes the border readable at a glance:
## a player checks whether the top-left is filled, not whether a mark happens to be near it.
const DIRECTION_ANCHOR := {
	"N": Vector2(0.5, 0.0), "NE": Vector2(1.0, 0.0), "E": Vector2(1.0, 0.5),
	"SE": Vector2(1.0, 1.0), "S": Vector2(0.5, 1.0), "SW": Vector2(0.0, 1.0),
	"W": Vector2(0.0, 0.5), "NW": Vector2(0.0, 0.0),
}

## Which way a notch points -- inward, toward the middle of the card. Derived from the anchor
## rather than tabulated, so the two can never disagree.
static func inward(direction: String) -> Vector2:
	var anchor: Vector2 = DIRECTION_ANCHOR[direction]
	return (Vector2(0.5, 0.5) - anchor).normalized()


## True for the four corners, false for the four edge midpoints. A corner notch is a chamfer --
## it takes the corner off -- where an edge notch is a tooth cut into a straight run.
static func is_corner(direction: String) -> bool:
	var anchor: Vector2 = DIRECTION_ANCHOR[direction]
	return anchor.x != 0.5 and anchor.y != 0.5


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
