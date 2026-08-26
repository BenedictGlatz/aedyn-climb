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
| See the board in Godot, and what you may do with a card | server + client | **renders**, barely playable |
| Play in a browser | web export | not yet (Phase 5, step 12) |

The Godot client **draws** the board and the hand, selecting a card lights the tiles the engine
offered for it, and the phase bar across the top says which of the three Steps is open and which
are spent. That bar is also the only thing that **sends** yet: it can end a Step and end the turn.
Clicking a lit tile still sends nothing, because two routes to one square cost different movement
and choosing between them for you would be a rule in the client. That is step 11. To actually play
right now, use the terminal. See
[`project_management/ROADMAP.md`](project_management/ROADMAP.md) for what is being built next.

---

## Prerequisites, in order

Run everything from the repo root. Each step has the check that it worked.

**If you use a virtualenv, activate it first and install into it.** `aedyn_climb` is a source tree,
so `conftest.py` puts it on the path for pytest and nothing puts it there for anything else --
which means the tests can pass in a venv that cannot start the server. `ModuleNotFoundError: No
module named 'aedyn_climb'` from `engine.server.app` is step 2 having been run against a different
interpreter.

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
python -m pip install pytest jsonschema openpyxl
python -m pytest -q
```

471 tests, and a green run should report **no skips**. A skip means Godot is not on PATH — see
step 5.

**That is everything you need for the terminal game.** The rest is only for the Godot client.

**4. `websockets`, for the client's server**

```
python -m pip install "websockets>=13"
python -m engine.server.app --help
```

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
```

`--shot` is how a rendering change gets checked without a human looking at a window, and
`--select` is its counterpart for targeting: click a card in hand or on the board and the tiles the
engine offered for it light up, so `--select` renders that without a hand on the mouse. `--press`
is the same handle for the phase bar -- `movement`, `summon`, `strike` or `end_turn` -- and it is
the one that actually sends an action, so it is how the whole round trip gets checked from a
terminal.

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

471 passing, no skips. The suite covers the card set, the effect model, the protocol schemas, the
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
