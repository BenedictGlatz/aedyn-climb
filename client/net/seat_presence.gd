## Reading a SEATS message: is anybody in that seat?
##
## One line of logic, in its own file, because of what it must NOT depend on. The lobby is a
## `Control` that talks to the `Net` autoload, and an autoload does not exist under `--script` --
## so a rule living inside the lobby could only ever be checked by running the whole client with a
## socket. Here it is a static function over a list of words, which `lobby_check.gd` can ask
## directly.
##
## **It is not a rule about the game** (hard rule 1). It reads a word the server already decided
## and says which of two screens to draw.
class_name SeatPresence
extends RefCounted

## The seat a host is waiting on. A host always deals the game and takes seat 0, so the question is
## always about the other one.
const HOST_AWAITS := 1


## Is somebody -- a person or a policy -- sitting in this seat?
##
## "Nobody is there yet" and "the server is playing that seat" are different sentences to a host
## who is waiting, and only the first is worth waiting through: a bot seat means the game is on.
## So this asks whether the seat is EMPTY rather than whether it holds a player.
##
## An occupancy too short to contain the seat reads as empty. A malformed SEATS should leave a
## host waiting on a screen that still works, not take the screen down.
static func someone_in(occupancy: PackedStringArray, seat: int) -> bool:
	if seat < 0 or seat >= occupancy.size():
		return false
	return occupancy[seat] != Protocol.SEAT_OCCUPANT_NAMES[Protocol.SeatOccupant.EMPTY]
