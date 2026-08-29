## The colours every SCREEN is drawn in -- the menu, the play screen, the bag builder.
##
## **Not the card's palette.** `CardLayout` owns what a printed card looks like and this owns what
## the furniture around one looks like; the two are different jobs and the card's must not drift to
## match a menu. The one place they meet is `CardLayout.FACTION_COLOUR`, which this looks up rather
## than restates, because a faction's colour is the card's answer and there is only one of it.
##
## Written because nineteen files were each declaring their own near-black and their own dim grey,
## and three of them had already drifted apart. A screen that wants a colour asks here.
##
## A Theme resource would be the Godot-shaped way to do this, and is where these belong the day the
## screens stop drawing themselves. Today most of these controls paint in `_draw`, which a Theme
## cannot reach -- so this is the constant table that a Theme would be built out of, kept in one
## file so that day is a move rather than a rewrite.
class_name Palette
extends RefCounted

## The page. Nearly black, faintly blue -- the cards are dark-framed and a neutral grey ground
## makes every card edge look brown.
const GROUND := Color(0.055, 0.055, 0.075)

## A pane laid on the ground: the filter column, the bag column, a card tile.
const PANEL := Color(0.086, 0.086, 0.114)

## A pane laid on a pane -- a selected row, a tile under the pointer.
const RAISED := Color(0.129, 0.129, 0.169)

## The hairline between two panes. Never a second grey: one line colour, everywhere.
const LINE := Color(0.180, 0.184, 0.235)

## The one accent. Used for what is CHOSEN and for nothing else -- a selected filter, the seat's
## own bag, the count that is being changed. Spending it on decoration is what makes a selection
## stop reading as one.
const ACCENT := Color(0.549, 0.478, 0.949)

## How much of an accent goes inside a chosen chip. A constant rather than a colour, because the
## bag screen's accent is whichever landscape the Harvester belongs to and the wash has to follow
## it -- `Color(accent, Palette.WASH_ALPHA)`.
const WASH_ALPHA := 0.14
const ACCENT_WASH := Color(0.549, 0.478, 0.949, WASH_ALPHA)

## Body text, a label, and text that is present but not being read.
const INK := Color(0.902, 0.914, 0.949)
const INK_DIM := Color(0.549, 0.580, 0.678)
const INK_FAINT := Color(0.380, 0.408, 0.498)

## **Not viable for play.** The one warning colour: a card that a Harvester of this faction may not
## pack, and the count line while a bag holds one. Red is reserved for that and for nothing else,
## so a red mark on this screen always means the same sentence.
const DANGER := Color(0.878, 0.310, 0.353)
const DANGER_WASH := Color(0.878, 0.310, 0.353, 0.16)

## The geometry the screens share, so two panes do not round their corners differently.
const CORNER := 8
const GAP := 12
const PAD := 18.0


## A faction's colour, taken from the CARD's table rather than restated here. Falls back to the
## dim ink for a faction nobody has a colour for, which is a data question rather than a crash.
static func faction(name: String) -> Color:
	return CardLayout.FACTION_COLOUR.get(name, INK_DIM)


## A landscape's colour as SCREEN chrome: the same hue, lifted until it reads as a chosen colour on
## a near-black ground.
##
## **The card's colours are printing inks and the screen's are lights.** `CardLayout.FACTION_COLOUR`
## is tuned to sit under artwork on a light name bar, so Mountain there is a muted brick -- which on
## this ground is not "Mountain", it is a dull red one seat away from `DANGER`, and red on the bag
## screen has one meaning. Lifting the value and the saturation keeps the hue (a player still learns
## one colour per landscape) and separates it from the warning.
##
## Not a second table. A table would be a second answer that drifts the day a landscape's ink is
## re-tuned; this is one function of the one answer.
static func lit(name: String) -> Color:
	var ink := faction(name)
	return Color.from_hsv(ink.h, minf(ink.s * 0.86, 0.62), clampf(ink.v * 1.45, 0.82, 1.0))


## A filled, rounded box -- the shape every pane and every chip on these screens is drawn as.
## Handed to `draw_style_box`, so a control that paints itself still gets the shared geometry.
static func box(fill: Color, rim: Color = Color(0, 0, 0, 0), width: int = 0,
		corner: int = CORNER) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = rim
	style.set_border_width_all(width)
	style.set_corner_radius_all(corner)
	return style
