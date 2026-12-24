## Which screen is up, and nothing else.
##
## The client had no screen switching at all until the menu: the mode was chosen once by early
## returns in `main.gd` and never changed again, which is why every use of this program was a
## different command line. This is the smallest thing that ends that.
##
## **It holds no game state and no setup.** A screen is a `Control` it was handed; showing one
## frees the last. What each screen DOES is the screen's own business, and the router never reads
## a field on one -- so a screen can be built, photographed and tested without a router at all.
class_name Router
extends Node

## The screen that is up, or null before the first one. Read rather than reached into: a check
## asks what is showing, and nothing else does.
var current: Control = null

var _hud: CanvasLayer


func _init(hud: CanvasLayer) -> void:
	name = "Router"
	_hud = hud


## Put this screen up, taking the last one down. The screen is added to the HUD rather than to the
## router so it draws in the same layer everything else in this client does.
func show_screen(screen: Control) -> void:
	clear()
	current = screen
	_hud.add_child(screen)


## Take the current screen down and leave nothing up. Used when a screen hands over to the game,
## which is not a screen -- `TableView` builds the whole HUD rather than one Control.
func clear() -> void:
	if current != null and is_instance_valid(current):
		current.queue_free()
	current = null
