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

const BORDER := 0.017            ## the dark edge, in fractions of the card's WIDTH
const CORNER := 0.085            ## how far the chevron cut reaches in from each corner
const ART_BOTTOM := 0.575        ## where the art panel ends and the name bar begins
const NAME_BAR_BOTTOM := 0.678   ## and where the name bar ends and the rows begin
const GLYPH_COLUMN := 0.155      ## the left-hand column of the text box, in fractions of the WIDTH

const MARGIN := 0.045            ## the breathing room inside a panel, fractions of the WIDTH
const ROW_GAP := 0.006           ## the gap between two printed rows, fractions of the HEIGHT

## --- type sizes, as fractions of the card's HEIGHT ------------------------------------------------

const NAME_SIZE := 0.044
const SUBTITLE_SIZE := 0.026

## How far a name may shrink to fit the bar before it is clipped instead. Four cards in the
## set need it -- `Thunderstorm Behemoth`, `Trunkswinging Prowler` and two others -- and a name
## that has lost its tail is a card you cannot identify at a glance.
const NAME_SIZE_FLOOR := 0.72
const ROW_TEXT_SIZE := 0.027

## The smallest the row text is allowed to shrink to when a card has more to say than its box
## holds. Below this it stops being readable, and a card that overruns is better seen than hidden.
const ROW_TEXT_FLOOR := 0.66

## The buy cost badge, as a fraction of the card's height.
const COST_SIZE := 0.052

## A stat badge, as a fraction of the NAME BAR's height, and the gap between two of them.
const STAT_BADGE := 0.62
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

const FRAME := Color(0.11, 0.11, 0.13)          ## the dark border and the chevron cuts
const PANEL := Color(0.16, 0.17, 0.18, 0.92)    ## the text box behind the printed rows
const RULE := Color(1.0, 1.0, 1.0, 0.14)        ## the hairline between two rows
const INK := Color(0.96, 0.96, 0.94)            ## every printed word
const INK_DIM := Color(0.96, 0.96, 0.94, 0.72)  ## the subtitle, which is quieter than the name

## Attack reads warm and summon reads cool, so the two borders never have to be told apart by
## position -- which matters most on the board, where a card is small and seen at an angle.
const ATTACK := Color(0.93, 0.44, 0.44)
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

## Where each direction's marker sits, as a fraction of the card. `(0.5, 0)` is the top edge's
## midpoint; the corners are pulled slightly inward so a corner never carries two markers that
## touch.
const DIRECTION_ANCHOR := {
	"N": Vector2(0.5, 0.0), "NE": Vector2(0.88, 0.0), "E": Vector2(1.0, 0.5),
	"SE": Vector2(0.88, 1.0), "S": Vector2(0.5, 1.0), "SW": Vector2(0.12, 1.0),
	"W": Vector2(0.0, 0.5), "NW": Vector2(0.12, 0.0),
}

## Which way a direction's chevron points, in radians, measured from "pointing up".
const DIRECTION_ANGLE := {
	"N": 0.0, "NE": PI * 0.25, "E": PI * 0.5, "SE": PI * 0.75,
	"S": PI, "SW": PI * 1.25, "W": PI * 1.5, "NW": PI * 1.75,
}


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
