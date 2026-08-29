## Which of this machine's addresses another machine could actually reach.
##
## A separate file because it is not the menu's job and not the socket's: it answers one question
## about the host it is running on, and answers it without touching anything. `shareable` takes the
## list rather than fetching it, so it can be checked headlessly on a machine with no network at
## all -- which is what the test does.
##
## **Nothing here decides whether hosting works.** A firewall can still refuse the connection, and
## no list of addresses can know that. This only avoids handing somebody an address that could
## never have worked.
class_name LanAddress
extends RefCounted


## The addresses worth showing somebody, best first.
##
## Loopback is dropped because it is the one address that is guaranteed NOT to reach this machine
## from anywhere else -- handing it over is the failure this whole screen exists to prevent.
## Link-local is dropped because it is what a machine gives itself when DHCP failed: real, routable
## nowhere, and indistinguishable from a working address to anyone reading it off a screen.
##
## IPv6 is set aside rather than removed. A bracketed IPv6 URL is a paper cut nobody needs on a
## LAN, so it comes last -- but if it is all there is, an address somebody can try beats an empty
## screen and a shrug.
static func shareable(addresses: PackedStringArray) -> PackedStringArray:
	var fours := PackedStringArray()
	var sixes := PackedStringArray()
	for address in addresses:
		var one := str(address)
		if one == "" or one.begins_with("127.") or one == "::1":
			continue
		if one.begins_with("169.254.") or one.to_lower().begins_with("fe80:"):
			continue
		if one.contains(":"):
			sixes.append(one)
		else:
			fours.append(one)
	var out := fours
	out.append_array(sixes)
	return out


## The same list, as URLs somebody can be sent. An IPv6 address is bracketed, which is what a URL
## requires and what makes it obvious that this one is different.
##
## The port is passed in rather than read off `ServerProcess`, which would drag the `Net` autoload
## into a file that answers one question about this machine -- and autoloads do not exist under
## `--script`, which is how the checks run.
static func urls(port: int) -> PackedStringArray:
	var out := PackedStringArray()
	for address in shareable(IP.get_local_addresses()):
		var host := "[%s]" % address if str(address).contains(":") else str(address)
		out.append("ws://%s:%d" % [host, port])
	return out
