# Aedyn Climb

A digital prototype of **Aedyn Climb**, a tactical deckbuilding board game played on a grid five
columns wide and six rows deep. Two players each control a **Harvester** and summon **Creatures**
to reduce the opponent's Harvester to 0 HP.

It exists to **refine and balance the physical game**, not to ship as a product. Two things
consume one engine: a client for human playtesting, and a self-play setup for automated balance
testing.

**To learn the game, read [`shared/docs/rules_overview.md`](shared/docs/rules_overview.md)** — it
is enough to play a full game and you should not need anything else. This file only tells you how
to *run* the thing.

---

## What works today

| | how | state |
|---|---|---|
| Play a full game against the greedy bot, in the terminal | `engine/tools/play.py` | **works** |
| Watch a bot game, turn by turn | `engine/tools/watch_game.py` | **works** |
| Move, summon, strike and feed Fruit in Godot, by dragging | server + client | **works** |
| Answer a chain: respond to a Strike, pick a target or a tile | server + client | **works** |
| Buy from the Observation, in Godot | server + client | **works** |
| Exhaust a card for Root, or use a once-per-turn effect | server + client | **works** |
| Spend the refresh valve, in Godot | server + client | **works** |
| Play in a browser | web export | **works** |
| Play across two machines | network | not yet (Phase 5, step 13) |

The Godot client draws the board and your hand, lights the tiles the engine offered for whatever
you are pointing at, and **acts**: pick a card up and drop it where you want it, or click it and
click there. The phase bar across the top says which of the three Steps is open, which are spent,
and lets you end either a Step or your turn.

Everything a turn needs is in, including the refresh valve: a market slot you may spend it on
wears a **Refresh** chip beside it, for as long as the engine offers one. Next is the browser --
see [`project_management/ROADMAP.md`](project_management/ROADMAP.md).

---

## Prerequisites, in order

Run everything from the repo root. Each step has the check that it worked.

**If you use a virtualenv, activate it first and run steps 2, 3 and 4 inside it.** Each of them
installs into whichever interpreter you invoke, so a venv that has had only some of them run
against it fails in a different way each time: `ModuleNotFoundError: No module named
'aedyn_climb'` from `engine.server.app` is step 2 against another interpreter, a pytest run that
*errors during collection* is step 3, and a server that starts and then cannot import
`websockets` is step 4. `aedyn_climb` is a source tree, so `conftest.py` puts it on the path for
pytest and nothing puts it there for anything else -- which is why the tests can pass in a venv
that cannot start the server.

**1. Python 3.12 or newer**

```
python --version
```

**2. The engine, installed so it can be imported**

```
python -m pip install -e ./engine
python -c "import aedyn_climb; print('ok')"
```

The engine is a source tree rather than a published package, and this is what puts it on the
import path. Without it nothing below works.

**3. The test dependencies**

```
python -m pip install --group engine/pyproject.toml:dev
python -m pytest -q
```

`engine/pyproject.toml` declares that group, so this installs whatever the suite currently needs
rather than a list copied into this file that then falls behind it. Today that is
`pytest jsonschema openpyxl pillow`; if your pip is older than 25.1 it has no `--group`, so
install those four by name and check back here when a test starts erroring on an import.

494 tests, and a green run should report **no skips**. Two things cause a skip and neither is
optional: **Godot not on PATH** (step 5) skips the GDScript-side checks, and **Pillow missing**
skips `test_frame_art.py`, which is the guard that re-derives the card frame's geometry from the
PNG. A missing test dependency does not fail — it disappears, which is why the "no skips" line is
here.

**That is everything you need for the terminal game.** The rest is only for the Godot client.

**4. `websockets`, for the client's server**

```
python -m pip install --group engine/pyproject.toml:server
python -m engine.server.app --help
```

Same reasoning as step 3; by name it is `websockets>=13`.

**5. Godot 4.7 — the standard build, not .NET**

The .NET build cannot export to web at all, which is the whole reason the client is GDScript.
Put it on your PATH:

```
godot --version
```

**6. Web export templates** — *only* needed for step 12 of Phase 5. Skip this until then; it is a
slow download and nothing else uses it. *Editor → Manage Export Templates.*

---

## Play it in the terminal

The fastest path from a fresh clone to an actual game. Needs no Godot and no `websockets`.

```
python engine/tools/play.py --seat 0 --harvesters ember tharo
```

You play one seat against the greedy bot. Useful flags: `--seed` (the game is fully deterministic,
so the same seed replays the same game), `--seat 1` to go second, `--bot-seed`, `--turn-cap`.

You are shown **your own view**, never the full state — the opponent's hand is genuinely not on
your screen.

To watch two bots play instead:

```
python engine/tools/watch_game.py --seed 7 --harvesters ember tharo
```

---

## Run the Godot client

Two terminals.

**Terminal 1 — the server.** It holds one match and speaks the protocol over a WebSocket.

```
python -m engine.server.app --seed 31 --harvesters ember tharo
```

It listens on `ws://127.0.0.1:8765`. Run it from the repo root; the module path depends on it.

**Terminal 2 — check the socket before involving Godot.** If this fails, the fault is in the
server or the wire, and there is no point opening the editor:

```
python engine/tools/smoke_client.py --validate
```

It should print a board's worth of JSON and a non-zero legal count. `--seat 1` correctly prints
`legal: 0` — the seat that may not act is sent an empty list, and that emptiness is how a client
knows to wait.

**Then the client.** Open `client/` in Godot and press F5, or from a terminal:

```
godot --path client                        # seat 0
godot --path client -- --seat=1            # the other seat
godot --path client -- --shot=shots/board.png    # render once to a PNG and quit
godot --path client -- --plain-cards       # card frames without the decoration (F2 toggles)
godot --path client -- --select=p0_harvester --shot=shots/t.png   # with a card selected
godot --path client -- --select=p0_beetle --activate=0 --shot=shots/t.png  # press its first effect chip
godot --path client -- --press=movement --shot=shots/t.png        # enter a Step, then render
godot --path client -- --tap-market=0,0 --shot=shots/t.png        # click the first card in your row
godot --path client -- --refresh=0 --shot=shots/t.png             # spend the valve on that slot
godot --path client -- --point=2,0 --shot=shots/t.png             # hover a card, for the inspector
godot --path client -- --point-market=0,1 --shot=shots/t.png      # hover a card in the market
godot --path client -- --pile=drained,0 --shot=shots/t.png        # open a pile beside the board
godot --path client -- --drag=2,0:2,1 --shot=shots/t.png          # drag a card from one tile to another
godot --path client -- --drag-hand=1:2,0 --shot=shots/t.png       # drag the 2nd card in hand onto a tile
godot --path client -- --tap=2,0 --tap=2,1 --shot=shots/t.png     # the click path instead of the drag
godot --path client -- --server=ws://127.0.0.1:8766         # a server other than the default
godot --path client -- --fixture=position.json --shot=shots/t.png # a position from a file, no server
godot --path client -- --fixture=p.json --answer=Pass        # answer the open question
godot --path client -- --fixture=p.json --order=1,0           # order two waiting triggers
```

`--shot` is how a rendering change gets checked without a human looking at a window, and
`--select` is its counterpart for targeting: click a card in hand or on the board and the tiles the
engine offered for it light up, so `--select` renders that without a hand on the mouse. `--press`
is the same handle for the phase bar -- `movement`, `summon`, `strike` or `end_turn` -- and it is
the one that actually sends an action, so it is how the whole round trip gets checked from a
terminal.

`--fixture` takes a `{"state": ..., "legal": ...}` file -- the two halves of a STATE message, so
it is the same document the socket would have delivered. It is how a position a real game would
take twenty turns to reach gets onto the screen. The Phase 2 examples in
`shared/protocol/examples/` are states without a `legal` list, so they are turned into fixtures
first:

```bash
python engine/tools/make_fixture.py shared/protocol/examples/state_strike_response.json
python engine/tools/make_fixture.py shared/protocol/examples/state_order_triggers.json
godot --path client -- --fixture=fixtures/state_strike_response.json
```

It redacts the state to the seat that is being asked and asks the engine what that seat may say,
which is exactly what a STATE message carries. The result lands in `client/fixtures/`, which is
gitignored: it is a build product of an example and the engine, and rebuilding it is one command.
`--answer` is then the round trip -- `Pass`, or the printed word on any chip in the bar -- and
`--order` is the same for a list of waiting triggers.

**What to do with the mouse.**

* **Drag a card where you want it.** Press on a creature and the tiles it may reach light up;
  release on one and it goes. Press on a Fruit in hand and drop it on the card that should eat it.
  Green is your side of a move, red is the opponent's card you are about to strike or feed.
* **Or click twice**, if you prefer: click the card, then click a lit tile. Same actions.
* **Release anywhere unlit to change your mind.** Nothing is sent.
* Occasionally a tile lights that you can reach **two different ways** -- walking there, or
  jumping off one of your own cards. The client will not choose for you: it draws both routes and
  puts a numbered chip above the square, and you press the one you meant.

**What to click.** The bar across the top is where a turn is driven from.

* **Press a Step to enter it.** Nothing on the board is legal until you do: in the Preparation
  Phase there is no move, no summon and no strike, which is what stops a mis-drag spending a Step
  you did not mean to take.
* A chip with a **hollow square** is a Step you may enter; a **filled square and an amber fill**
  is the Step you are in. A **struck-through** chip is spent -- and a Step is spent the moment it
  is entered, so pressing Strike while you are moving ends the Movement Step for good.
* **End Phase** ends your turn. The bar then reads *opponent's turn* and everything goes dark,
  which is the same emptiness a board with nothing lit is showing.

**The market and your Root.** Your Root total is top left, under the Root symbol; it resets to 0
every Preparation. Each of the six Observation cards shows **what you would pay for it** -- which
is the printed price out of your own row, a Root more across the table, and the printed price
again for a card of your own faction wherever it is. A card is **lit when you can buy it and grey
when you cannot**. Both numbers are the engine's answers rather than the client's. **Click a lit
card to buy it.**

**The refresh valve.** Once a turn, for 1 Root, you may decay one card in your own Observation and
turn over its replacement -- which is what stops a row of three cards you cannot afford freezing
you out of the market. A slot you may spend it on wears a **Refresh** chip beside it; press the
chip, not the card, since pressing the card buys it. The chip goes when the valve is spent, and it
never appears over the opponent's row, because the valve is never anyone else's.

**When a target you expected is not offered.** A card the geometry reaches that a *rule* is
withholding is drawn differently from one that is simply out of range: its square wears a hatched
grey outline and the card itself greys out. Point at it and the panel on the right says why;
press it and the same line appears under the board -- *Not a legal target — Taunt (Chomper)*.

The commonest cause is **Taunt**: while a Taunt card is a legal target for your attacker, it is
the *only* one, and two of them in different directions leave that attacker unable to strike at
all. Both halves of the explanation come from the engine, which is the point -- what a card could
otherwise reach is geometry, and the client is not allowed to work either out.

**Looking into a pile.** Click a **Drained** or **Decay** pile beside the board and it opens: the
cards in it, at a readable size, with the count in the title. Both players' are face up at a
table, so both open -- and hovering a card in there feeds the panel on the right like anything
else. Click anywhere outside, press the pile again, or hit Escape to close it. The **Sproutbag**
and the **Aedyn** do not open, and not because the client refuses: their contents are never sent,
so there is nothing to open.

**Using a card's own effect.** Click one of your cards and any effect the engine will let you use
appears as a chip above it -- `Exhaust: Gain 2 Root.` Press it and it happens. An effect names no
square, so there is nothing on the board to drag it onto; the chip is its place. A card with no
chip has nothing it may do right now, and that is the engine's answer rather than the client's.

**When a game ends** it says so across the middle -- *You win* or *You lose*, and which turn it
was. The board stays where it was underneath, since that is the thing worth looking at.

**The chain.** Down the left, whenever anything is waiting to resolve: one card per link, newest
at the top, because the last thing added is the first to happen. A blue rim is yours and a red one
is the opponent's.

* When something is added, you are asked **Respond?** if you have anything Quick to answer with.
  Feed a Quick Fruit exactly as you would on your own turn -- drag it onto the card that should
  eat it -- or press **Pass**. Nobody is asked when they have nothing that could answer, so a
  window you never see is a window you had no move in.
* Where an effect has to ask you something -- **choose a target**, **choose a tile**, **choose a
  number** -- the question is printed under the phase bar and the answers are lit on the board or
  offered as chips beside it. Clicking one answers. Nothing else on the board is legal until you
  have, which is the engine's doing rather than the client's.
* **Waiting triggers** are the second list. They fired while the chain was resolving and go on
  together afterwards; where two of yours fire at once you click them in the order you want them
  to happen.

**What a card is at, versus what it prints.** A card on the board shows its LIVE numbers: the
heart is how much HP is left, and a stat that is not what the card printed is ringed -- red below,
green above. So a damaged creature counts down on its own heart, and one standing under a buff
says so where you are already looking. The engine sends those numbers; the client never adds
anything up.

**Reading a card.** Hover anything face up -- a creature, a card in hand, a card in the market --
and it appears full size on the right after a moment. Point somewhere else and it goes, so what is
on the right is always what is under your pointer. It holds still while you are dragging.

The panel is always the card **as printed** -- it is what you check a rule against. For a card in
play, the line under it says what that copy is at: `HP 3/4 · Attack 2 (prints 0) · exhausted`.

**Nothing lights when the engine offered nothing.** A dark board and a hand of dimmed cards is the
correct picture for the seat that may not act -- see `client/board/targets.gd`, which reads tiles
out of `legal` and works nothing out for itself.

### Play it in a browser

The same client, exported to WebAssembly. Two commands, from the repo root:

```
python engine/tools/make_export_preset.py                   # writes client/export_presets.cfg
godot --headless --path client --export-release "Web" ../build/web/index.html
```

Then serve `build/web` over HTTP -- a web build cannot be opened from `file://` -- and point a
browser at it:

```
python -m http.server 8000 --directory build/web --bind 127.0.0.1
```

* Seat 0: `http://localhost:8000/`
* Seat 1: `http://localhost:8000/?seat=1`
* Another server: `http://localhost:8000/?seat=1&server=ws://127.0.0.1:8767`

**The query string is the command line.** A browser has no argv, so `?seat=1` becomes `--seat=1`
and every other option works the same way -- which is what lets two tabs be two seats. See
`Cli.arguments()`.

The export preset is a **build product**: `export_presets.cfg` is gitignored, because it can hold
signing credentials for other platforms, so the settings live in the tool that writes it.
`--check` says whether the file on disk still matches, which is the question to ask when an export
starts behaving oddly -- the Godot editor rewrites that file whenever somebody opens the export
dialog.

**Export templates.** The export needs Godot's web templates: *Editor → Manage Export Templates →
Go Online*, then tick **Web** and **Web Single-Threaded** and download. The build is
single-threaded on purpose -- a threaded web build needs `SharedArrayBuffer`, which the host has to
enable with cross-origin isolation headers, and neither GitHub Pages nor `python -m http.server`
can send them.

### The card gallery

Every card in the set, drawn by the same scene the board uses. It talks to no socket, so the
server does not need to be running:

```
godot --path client -- --gallery --shot=shots/cards.png            # cards 1-24
godot --path client -- --gallery --page=2 --shot=shots/cards2.png  # and so on, three pages
godot --path client -- --gallery --card=timid_megalodon --shot=shots/megalodon.png
```

The card set and the locale reach the client as generated files, because Godot cannot import
across the `shared/` boundary any more than it can for art. Both are tracked and a test fails
if they are stale, so you only run these after editing a card or a string:

```
python engine/tools/gen_card_data.py
python engine/tools/gen_translations.py
```

### Board art

Art lives in `assets/art/`, outside the Godot project, because Godot's directory layout should not
own where the artwork lives. Godot cannot import across that boundary, so copy it in:

```
python engine/tools/sync_assets.py
```

`client/assets/` is a build product and is gitignored; `assets/` is the source of truth. The board
renders on a plain dark table until `assets/art/board/board.png` exists.

---

## Tests

```
python -m pytest -q
```

475 passing, no skips. The suite covers the card set, the effect model, the protocol schemas, the
engine's rules, and the server — including a check that the generated
`client/protocol/protocol.gd` matches the schemas it came from, and a real Godot parse of it.

Two files are **generated and must never be hand-edited**: `client/protocol/protocol.gd` and
`shared/docs/keywords.md`. Change their sources and re-run
`python engine/tools/gen_protocol_gd.py`.

---

## Where everything else is

| | |
|---|---|
| [`shared/docs/`](shared/docs/) | The game: the rules, the edge cases, how a card is encoded, the keyword glossary |
| [`shared/protocol/`](shared/protocol/) | The engine/client contract — card, state, action and message schemas |
| [`shared/cards/`](shared/cards/) | The card set. The JSON is the source of truth, not the spreadsheet |
| [`project_management/`](project_management/) | The roadmap, and every design question open and closed |
| [`CLAUDE.md`](CLAUDE.md) | Architecture, the hard rules, and why the stack is what it is |
