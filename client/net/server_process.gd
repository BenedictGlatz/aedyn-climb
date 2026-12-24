## Start the engine's own server, so playing is one command instead of two.
##
## **This is the only part of the client that knows Python exists**, and it deliberately knows
## nothing else about it: it spawns `python -m engine.server.app`, waits for the socket to open, and
## kills the process on the way out. No rule, no game, no protocol -- `socket.gd` still does all the
## talking, and this file only decides when there is something to talk to.
##
## **Not on the web.** A browser cannot spawn a process, so there the Play screen asks for an
## address instead, which is what `?server=` has always been. `available()` is the check, and every
## caller is expected to make it rather than to discover the failure.
##
## A launched server is a CHILD of this session in every sense: it is killed when the client quits
## or leaves the game, because a menu that left a server behind on every game would make the second
## one fail on a port that is already taken -- and that failure would look like a broken client.
class_name ServerProcess
extends Node

## The server is up and the socket is open.
signal ready_at(url: String)

## It did not start, or did not answer. `command` is the exact line that was run, because the
## thing a player needs when this fails is what to type themselves.
signal failed(command: String)

## Where a launched server listens. The engine's own default, so a client that launched one and a
## client that was pointed at one by hand are talking to the same address.
const HOST := "127.0.0.1"

## What to bind when somebody else has to be able to reach it. **Never the default**: the server
## has no authentication, so anything that can reach the port can claim the free seat. That is fine
## for a LAN playtest somebody deliberately started and wrong for every ordinary game, which is why
## it is asked for per game rather than configured once.
const ANY_HOST := "0.0.0.0"
const PORT := 8765

## How long to wait for the socket after the process starts. Generous: the first run imports the
## whole engine and reads the card set off disk.
const WAIT_SECONDS := 12.0

## How long to give a server that is supposed to be up ALREADY -- one the owner is running in a
## terminal, or one this session started for an earlier game. Short: it is a loopback connection to
## a process that is either listening or is not.
const KNOCK_SECONDS := 1.0

const POLL_SECONDS := 0.25

var _pid: int = -1
var _command: String = ""
## Whether the server this object started is reachable from other machines. Remembered because the
## knock below cannot ask a listening socket how it bound.
var _bound_all := false
## A server was already answering that this client did not start, so how it bound is unknowable.
## The lobby says so, because "nobody can reach me" has no other evidence.
var _found_a_stranger := false


func _init() -> void:
	name = "ServerProcess"


## Can this build launch a server at all? False on the web, where there is no process to create.
static func available() -> bool:
	return not OS.has_feature("web")


## The URL a launched server listens on, and the one the client connects back to.
static func url() -> String:
	return "ws://%s:%d" % [HOST, PORT]


## Start a server for this game and open a socket to it.
##
## `harvesters` and `opponent` are passed on the command line as well as being sent later in a
## NEW_GAME, which is not a duplicate worth removing: the process has to be told SOMETHING to deal
## before anybody connects, and telling it the game that is about to be asked for means the first
## state a player sees is already the right one.
func start(harvesters: PackedStringArray, opponent: Dictionary,
		bind_all: bool = false) -> void:
	if not available():
		failed.emit("")
		return
	# **A narrow server cannot be widened, so it is replaced.** One left over from an earlier bot
	# game in this session is listening on loopback only; reusing it for a hosted game would give
	# the host a lobby, an address, and nobody able to reach it -- with no evidence anywhere.
	if bind_all and _pid > 0 and not _bound_all:
		stop()
	# **Knock before building.** A server may already be listening -- one the owner runs in a
	# terminal, or one left from an earlier game in this session -- and spawning a second would
	# start a process that fails to take the port and dies, while the client connects to the first
	# anyway. The result works and the log is a lie, which is worse than either.
	if await _opens_within(KNOCK_SECONDS):
		print("server: already listening on %s" % url())
		# A server this client did not start cannot be inspected, so hosting against it is a guess.
		# Warned rather than killed: it may be one the owner is running in a terminal on purpose.
		_found_a_stranger = bind_all and _pid <= 0
		if _found_a_stranger:
			push_warning("hosting against a server this client did not start; "
				+ "if nobody can reach you, stop it and press Deal again")
		ready_at.emit(url())
		return

	# **An absolute path to a launcher script, not `-m engine.server.app`.** `OS.create_process`
	# inherits Godot's working directory, which is the PROJECT folder rather than the repo, and the
	# module form only resolves from the repo root -- `engine` is a namespace package. So the
	# server that was started could never be reached, and the only evidence was a socket that never
	# opened. `serve.py` puts both paths on `sys.path` itself and takes the same arguments.
	_bound_all = bind_all
	var arguments := PackedStringArray([_launcher(),
		"--host", ANY_HOST if bind_all else HOST, "--port", str(PORT)])
	if harvesters.size() == 2:
		arguments.append_array(PackedStringArray(["--harvesters", harvesters[0], harvesters[1]]))
	if str(opponent.get("kind", "human")) == "bot":
		arguments.append_array(PackedStringArray(["--opponent", str(opponent.get("policy", ""))]))
		arguments.append_array(PackedStringArray(["--opponent-seat",
			str(int(opponent.get("seat", 1)))]))

	var python := _python()
	_command = "%s %s" % [python, " ".join(arguments)]
	# `open_console` false: a second window appearing on Windows every time somebody presses Play
	# is the kind of thing that reads as a virus.
	_pid = OS.create_process(python, arguments, false)
	if _pid <= 0:
		push_error("could not start a server: %s" % _command)
		failed.emit(_command)
		return
	print("server: started pid %d -- %s" % [_pid, _command])
	# Awaited, so a caller that says `await start(...)` really does have a server when it returns.
	await _wait_for_socket()


## Stop a server this client started. Safe to call when there is none, which is every case where
## the player was pointed at somebody else's.
func stop() -> void:
	if _pid > 0 and OS.is_process_running(_pid):
		OS.kill(_pid)
		print("server: stopped pid %d" % _pid)
	_pid = -1
	_bound_all = false


## Killed with the client, however the client goes away.
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST or what == NOTIFICATION_PREDELETE:
		stop()


## The launcher script, as an absolute path out of the project folder. `res://..` is the repo root
## because the Godot project is `client/`; an exported build has no repo beside it, which is why
## `available()` is checked before any of this is reached.
func _launcher() -> String:
	return ProjectSettings.globalize_path("res://../engine/tools/serve.py")


## Which Python to run. `AEDYN_PYTHON` first, because a machine with several is the ordinary case
## and the one that matters is whichever the engine was installed into.
func _python() -> String:
	var named := OS.get_environment("AEDYN_PYTHON")
	if named != "":
		return named
	return "python" if OS.has_feature("windows") else "python3"


## Wait for the socket to open, or give up and say what to type.
##
## Polling rather than waiting on a signal, because a process that failed to start emits nothing at
## all -- an engine that is not installed exits immediately and the only evidence is a socket that
## never opens. The timeout is what turns that silence into a sentence a player can act on.
func _wait_for_socket() -> void:
	if await _opens_within(WAIT_SECONDS):
		print("server: listening on %s" % url())
		ready_at.emit(url())
		return
	push_error("no answer from %s after %.0fs -- %s" % [url(), WAIT_SECONDS, _command])
	stop()
	failed.emit(_command)


## Try the connection until it comes up or the time runs out.
##
## **This is the only thing in the client that opens the socket while a game is being started, and
## that is a rule rather than an accident.** `Net` owns exactly one peer and `open()` throws away
## whatever it was doing, so two loops both calling it tear down each other's handshake and neither
## ever finishes -- which is not hypothetical, it is what the first version of this file did and it
## hung forever. Everything that starts a game therefore AWAITS this and connects afterwards, by
## which point the socket is already open and `TableView.connect_to` has nothing left to do but
## join.
func _opens_within(seconds: float) -> bool:
	var waited := 0.0
	while waited < seconds:
		if Net.is_open():
			return true
		# Re-opened only when the last attempt is FINISHED. A refused connection leaves a peer in
		# STATE_CLOSED and that peer will never become anything else, so retrying is the only way
		# to reach a server that is still importing the engine -- but reopening one that is still
		# shaking hands destroys the very attempt that was about to succeed, and a handshake takes
		# longer than a poll interval.
		if not Net.is_connecting():
			Net.open(url())
		await get_tree().create_timer(POLL_SECONDS).timeout
		waited += POLL_SECONDS
	return Net.is_open()


## The command that was run, for a screen that has to tell somebody what failed.
func command() -> String:
	return _command


## Whether a server was already answering that this client did not start, so nothing here knows
## whether it can be reached from another machine. The lobby draws a line about it.
func found_a_stranger() -> bool:
	return _found_a_stranger
