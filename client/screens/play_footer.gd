## The bottom of the play screen: where the engine is, whether it is answering, and the two buttons.
##
## Split out of `play_menu.gd`, which had reached the 300-line cap holding both the choice and the
## machinery underneath it. What is here is the machinery: an address, a probe, a sentence about
## what is happening, Deal and Back.
##
## **The screen used to assume an engine and never check.** On the desktop `main.gd` starts one as
## the screen opens, so the opponents filled in and nobody noticed the gap; in a browser nothing
## starts a server and nothing ever connected either, so the opponent row sat on "asking the engine
## which bots it has" for as long as the screen was up and no bot could ever be chosen. The same
## dead end swallowed a server that failed to spawn, one a firewall refused, and one that was simply
## not running yet -- three different problems wearing one sentence that blamed none of them.
##
## So this asks, keeps asking, and says which of the three it is. **It is not a rule and holds no
## game state**: it opens a socket and reads whether one is open, and the answer it waits for --
## SERVER_INFO -- is the server's own list (hard rule 1).
class_name PlayFooter
extends VBoxContainer

signal deal_pressed()
signal back_pressed()

## The engine's answer changed: either policies arrived, or the wait ran out. The play screen
## redraws its opponent chips on this, because "no engine" is a different row from "not yet".
signal engine_changed()

## How long to let the desktop path work before saying anything. **Longer than
## `ServerProcess.WAIT_SECONDS`**, so a server that is merely slow to import the engine is never
## called dead -- the first run reads the whole card set off disk.
const GRACE_SECONDS := 15.0

## How often to knock once the grace is over. Slow on purpose: this is a loopback connection to a
## process that is either listening or is not, and a tight loop would only spend frames.
const RETRY_SECONDS := 2.0

const NOTE_SIZE := 16

var _address: LineEdit
var _address_row: HBoxContainer
var _status: Label
var _said: String = ""
var _elapsed := 0.0
var _since_try := 0.0


func _init() -> void:
	name = "PlayFooter"

	_address_row = HBoxContainer.new()
	_address_row.add_theme_constant_override("separation", int(Palette.GAP))
	add_child(_address_row)
	var where := Label.new()
	where.text = tr("ui.play.address")
	where.add_theme_font_size_override("font_size", NOTE_SIZE)
	where.add_theme_color_override("font_color", Palette.INK_DIM)
	_address_row.add_child(where)
	_address = LineEdit.new()
	# `--server=` first, which in a browser is `?server=` -- the one way a hosted build reaches a
	# server on another machine, and the address a playtester was handed in their URL.
	_address.text = Cli.option("--server=", Net.DEFAULT_URL)
	_address.custom_minimum_size.x = 380
	# A typed address is a new server to ask, so the wait starts again rather than carrying over a
	# verdict about the last one.
	_address.text_submitted.connect(func(_text: String) -> void: retry())
	_address_row.add_child(_address)

	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", int(Palette.GAP))
	add_child(buttons)
	buttons.add_child(Pill.button(tr("ui.play.start"), deal_pressed.emit, true))
	buttons.add_child(Pill.button(tr("ui.play.back"), back_pressed.emit, false, Pill.MUTED))
	_status = Label.new()
	_status.add_theme_font_size_override("font_size", NOTE_SIZE)
	_status.add_theme_color_override("font_color", Palette.INK_DIM)
	_status.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	buttons.add_child(_status)


## Where to connect. Whatever was typed, trimmed.
func address() -> String:
	return _address.text.strip_edges()


## Whether the address is the player's to type. Only *join* needs it on the desktop, where a server
## is started for them; in a browser there is no process to start, so it is always the answer.
func show_address(wanted: bool) -> void:
	_address_row.visible = wanted or not ServerProcess.available()


## What the screen wants said, when the engine has nothing to say. **The engine's own note wins**:
## "playing against the greedy bot" is a sentence about a choice that cannot be made if nothing is
## listening, and printing it over the reason would be the old bug with more words.
func say(text: String) -> void:
	_status.text = _said if _said != "" else text


## The engine's verdict, or "" while it is still worth waiting. The opponent row draws this on its
## one dead chip, so the reason is where the choice would have been.
func engine_note() -> String:
	return _said


## Ask again from the start -- a fresh address, or a player who has just started a server by hand.
func retry() -> void:
	_since_try = RETRY_SECONDS  # knock at once; this is a deliberate press, not a poll
	if _said != "":
		# The wait has already run out once, so there is nothing left to be polite about and
		# `ServerProcess` has long since stopped: ask the new address immediately.
		_said = ""
		engine_changed.emit()
		return
	_elapsed = 0.0


## Knock until somebody answers.
##
## **Nothing here opens the socket while `ServerProcess` is working on it.** `Net` owns one peer and
## `open()` throws away whatever it was doing, so two loops calling it tear down each other's
## handshake and neither finishes -- the deadlock `server_process.gd` is written up against. The
## grace period is longer than that file's own timeout for exactly this reason: by the time this
## knocks, the other loop has given up and stopped.
func _process(delta: float) -> void:
	if Net.is_open():
		if _said != "":
			_said = ""
			engine_changed.emit()
		_elapsed = 0.0
		return
	if Net.is_connecting():
		return
	_elapsed += delta
	# In a browser there is no server to start and therefore nothing to wait for politely: the
	# first frame is as good a time to ask as any.
	if ServerProcess.available() and _elapsed < GRACE_SECONDS:
		return
	_since_try += delta
	if _since_try < RETRY_SECONDS:
		return
	_since_try = 0.0
	if _said == "":
		# Named separately so a browser is not told to run a command it cannot run, and a desktop
		# is not told to type an address it should never have needed.
		_said = tr("ui.play.no_engine" if ServerProcess.available() else "ui.play.no_engine_web")
		_status.text = _said
		engine_changed.emit()
	Net.open(address())
