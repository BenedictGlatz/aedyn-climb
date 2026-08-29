## What the lobby decides, printed as JSON for `engine/tests/test_lobby_client.py`.
##
## Two questions, neither of which needs a network: which of a machine's addresses are worth
## handing somebody, and whether the waiting screen stops waiting when the server says the other
## seat filled.
##
## **The addresses are fed in rather than fetched.** `LanAddress.shareable` takes the list so this
## runs the same on a build machine with no NIC as on a laptop on a LAN -- a test that asked the
## real interfaces would pass or fail depending on where it ran.
##
## **The autoloads do not exist under `--script`.** A SceneTree script replaces the main loop
## before they are added, so nothing reachable from here may mention `Net` -- which is exactly why
## the waiting rule lives in `SeatPresence` rather than inside the `Control` that draws it, and why
## `LanAddress` is handed a port instead of reading one off `ServerProcess`.
extends SceneTree


func _initialize() -> void:
	# A list with one of everything: loopback, IPv4 link-local, IPv6 link-local, a real private
	# address, and a real IPv6 one.
	var fed := PackedStringArray([
		"127.0.0.1", "169.254.13.9", "fe80::1c2d:3e4f:5a6b:7c8d",
		"192.168.1.20", "::1", "2001:db8::42",
	])

	print(JSON.stringify({
		"shareable": Array(LanAddress.shareable(fed)),
		"nothing_but_loopback": Array(LanAddress.shareable(
			PackedStringArray(["127.0.0.1", "::1"]))),
		"resolves_on": _resolves_on(PackedStringArray(["player", "player"])),
		"waits_on": _resolves_on(PackedStringArray(["player", "empty"])),
		"waits_on_short": _resolves_on(PackedStringArray(["player"])),
		"resolves_on_bot": _resolves_on(PackedStringArray(["player", "bot"])),
	}))
	quit()


## Whether a lobby handed this occupancy would stop waiting. This is the same call the lobby makes
## and the only rule in it -- the screen around it is a panel and a copy button.
func _resolves_on(occupancy: PackedStringArray) -> bool:
	return SeatPresence.someone_in(occupancy, SeatPresence.HOST_AWAITS)
