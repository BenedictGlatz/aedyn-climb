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
| Buy from the Observation, or exhaust a card for Root, in Godot | server + client | not yet (Phase 5, step 11) |
| Play in a browser | web export | not yet (Phase 5, step 12) |

The Godot client draws the board and your hand, lights the tiles the engine offered for whatever
you are pointing at, and **acts**: pick a card up and drop it where you want it, or click it and
click there. The phase bar across the top says which of the three Steps is open, which are spent,
and lets you end either a Step or your turn.

**What is still missing is everything off the board.** Buying from the Observation, spending the
refresh valve and exhausting a card for Root have no tile to be dropped on and no place on screen
yet, so a game cannot be finished in the client -- that is step 11. To play a whole game right
now, use the terminal. See
[`project_management/ROADMAP.md`](project_management/ROADMAP.md) for what is being built next.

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

475 tests, and a green run should report **no skips**. Two things cause a skip and neither is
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
godot --path client -- --shot=board.png    # render once to a PNG and quit
godot --path client -- --plain-cards       # card frames without the decoration (F2 toggles)
godot --path client -- --select=p0_harvester --shot=t.png   # with a card selected
godot --path client -- --press=movement --shot=t.png        # end a Step, then render
godot --path client -- --drag=2,0:2,1 --shot=t.png          # drag a card from one tile to another
godot --path client -- --drag-hand=1:2,0 --shot=t.png       # drag the 2nd card in hand onto a tile
godot --path client -- --tap=2,0 --tap=2,1 --shot=t.png     # the click path instead of the drag
godot --path client -- --server=ws://127.0.0.1:8766         # a server other than the default
godot --path client -- --fixture=position.json --shot=t.png # a position from a file, no server
```

`--shot` is how a rendering change gets checked without a human looking at a window, and
`--select` is its counterpart for targeting: click a card in hand or on the board and the tiles the
engine offered for it light up, so `--select` renders that without a hand on the mouse. `--press`
is the same handle for the phase bar -- `movement`, `summon`, `strike` or `end_turn` -- and it is
the one that actually sends an action, so it is how the whole round trip gets checked from a
terminal.

`--fixture` takes a `{"state": ..., "legal": ...}` file -- the two halves of a STATE message, so
it is the same document the socket would have delivered. It is how a position a real game would
take twenty turns to reach gets onto the screen, and the Phase 2 examples in
`shared/protocol/examples/` are readable this way.

**What to do with the mouse.**

* **Drag a card where you want it.** Press on a creature and the tiles it may reach light up;
  release on one and it goes. Press on a Fruit in hand and drop it on the card that should eat it.
  Green is your side of a move, red is the opponent's card you are about to strike or feed.
* **Or click twice**, if you prefer: click the card, then click a lit tile. Same actions.
* **Release anywhere unlit to change your mind.** Nothing is sent.
* Occasionally a tile lights that you can reach **two different ways** -- walking there, or
  jumping off one of your own cards. The client will not choose for you: it draws both routes and
  puts a numbered chip above the square, and you press the one you meant.

**What to click.** The bar across the top ends Steps and turns.

* A chip with a **hollow square** is a Step you may begin or skip; a **filled square and an amber
  fill** is the Step you are in the middle of, and while it is open the other two are dark because
  the engine is offering nothing from them. A **struck-through** chip is spent for this turn.
* **Pressing a chip ends that Step** -- there is no action that begins one, since you begin a Step
  by acting. Ending Movement is what lets you Summon.
* **End Phase** ends your turn. The bar then reads *opponent's turn* and everything goes dark,
  which is the same emptiness a board with nothing lit is showing.

Buying, refreshing and exhausting a card for Root are not on screen yet -- step 11.

**Nothing lights when the engine offered nothing.** A dark board and a hand of dimmed cards is the
correct picture for the seat that may not act -- see `client/board/targets.gd`, which reads tiles
out of `legal` and works nothing out for itself.

### The card gallery

Every card in the set, drawn by the same scene the board uses. It talks to no socket, so the
server does not need to be running:

```
godot --path client -- --gallery --shot=cards.png            # cards 1-24
godot --path client -- --gallery --page=2 --shot=cards2.png  # and so on, three pages
godot --path client -- --gallery --card=timid_megalodon --shot=megalodon.png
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
