# Aedyn Climb

A digital prototype of **Aedyn Climb**, a tactical deckbuilding board game played on a grid five
columns wide and six rows deep. Two players each control a **Harvester** and summon **Creatures**
to reduce the opponent's Harvester to 0 HP.

It exists to **refine and balance the physical game**, not to ship as a product. Two things
consume one engine: a client for human playtesting, and a self-play setup for automated balance
testing.

This file tells you how to **run** it. Three other documents own everything else:

| To | Read |
|---|---|
| learn the game | [`shared/docs/rules_overview.md`](shared/docs/rules_overview.md) — enough to play a full game |
| play it on a screen | [`shared/docs/using_the_client.md`](shared/docs/using_the_client.md) — the mouse, the colours, the phase bar |
| change the code | [`CLAUDE.md`](CLAUDE.md) — architecture and the hard rules |

---

## Just play

One command, once the [prerequisites](#prerequisites) are in:

```
godot --path client
```

That is the whole thing. The menu offers **Play**, **Pack a bag** and **Watch a game back**; Play
asks who you are facing — the greedy bot, the random bot, or a person on this screen, on your
network, or joining you — and then which Harvesters and which bag. **The client starts the Python
server itself** and stops it when you leave, so there is no second terminal.

If you would rather not use a mouse at all, the terminal game needs neither Godot nor a server:

```
python engine/tools/play.py --seat 0 --harvesters ember tharo
```

You play one seat against the greedy bot, and you are shown **your own view** — the opponent's hand
is genuinely not on your screen. `--seed` makes it reproducible, `--seat 1` goes second. To watch
two bots instead: `python engine/tools/watch_game.py --seed 7 --harvesters ember tharo`.

---

## Prerequisites

Run everything from the repo root. Each step has the check that it worked.

**If you use a virtualenv, activate it first and run steps 2–4 inside it.** Each installs into
whichever interpreter you invoke, and a venv that has had only some of them run against it fails
differently every time: `ModuleNotFoundError: No module named 'aedyn_climb'` is step 2 against
another interpreter, a pytest run that *errors during collection* is step 3, and a server that
starts and then cannot import `websockets` is step 4. `aedyn_climb` is a source tree, so
`conftest.py` puts it on the path for pytest and nothing puts it there for anything else — which
is why the tests can pass in a venv that cannot start the server.

**1. Python 3.12 or newer** — `python --version`

**2. The engine, installed so it can be imported**

```
python -m pip install -e ./engine
python -c "import aedyn_climb; print('ok')"
```

It is a source tree rather than a published package, and this is what puts it on the import path.
Without it nothing below works.

**3. The test dependencies**

```
python -m pip install --group engine/pyproject.toml:dev
python -m pytest -q
```

`engine/pyproject.toml` declares that group, so this installs whatever the suite currently needs
rather than a list here that falls behind it. Today: `pytest jsonschema openpyxl pillow`. If your
pip is older than 25.1 it has no `--group`; install those four by name.

**4. `websockets`, for the server**

```
python -m pip install --group engine/pyproject.toml:server
python engine/tools/serve.py --help
```

By name it is `websockets>=13`.

**5. Godot 4.7 — the standard build, not .NET** — `godot --version`, and it must be on your PATH.
The .NET build cannot export to web at all, which is the whole reason the client is GDScript.

**6. Web export templates** — only for [the browser build](#play-it-in-a-browser). Skip until then;
it is a slow download and nothing else uses it. *Editor → Manage Export Templates.*

**A green test run should report no skips.** Two things cause one and neither is optional: Godot
not on PATH skips the GDScript-side checks, and a missing Pillow skips `test_frame_art.py`. A
missing test dependency does not fail — it disappears, which is why that line is here.

---

## Running the server yourself

The menu starts one for you. You need to do it by hand only to play across machines, to run two
games at once, or to watch what the server is saying:

```
python engine/tools/serve.py --seed 31 --harvesters ember tharo
python engine/tools/serve.py --opponent greedy          # with the bot in seat 1
```

It listens on `ws://127.0.0.1:8765` and holds **one match**; a second pair of players needs a
second `--port`. `--host 0.0.0.0` makes it reachable from other machines. `serve.py` works from any
directory; `python -m engine.server.app` is the same server but only resolves from the repo root.

**Check the wire before involving Godot.** If this fails, the fault is the server, not the client:

```
python engine/tools/smoke_client.py --validate
```

It should print a board's worth of JSON and a non-zero legal count. `--seat 1` correctly prints
`legal: 0` — the seat that may not act is sent an empty list, and that emptiness is how a client
knows to wait.

A client started by hand takes the same options the menu would have chosen for it:

```
godot --path client -- --seat=1                       # the other seat
godot --path client -- --server=ws://192.168.1.20:8765
godot --path client -- --play=greedy                  # skip the menu, deal a bot game
godot --path client -- --menu=off                     # skip the menu, join the default server
```

**Every flag is documented in [`client/cli.gd`](client/cli.gd)**, which is where a reader looking
for one should go — there are about thirty, most of them for driving a screenshot from a terminal,
and a list here would only fall behind the file that defines them. Naming `--server=`, `--seat=` or
`--shot=` skips the menu, because each of them means the run already knows which game it wants.

---

## Playing with someone else

Whichever of these you pick, **a match lives in one process's memory**: whoever runs the server has
to stay on for the whole game. There is no matchmaking and no persistence.

**On one screen.** Play → *Someone beside you*. One client holds both seats and a curtain comes
down between turns, so nobody sees the other's hand; the camera swings round to the seat whose turn
it is. Both players pick their own bag before the game starts.

**On a LAN.** The server must listen on the network rather than only on this machine, and the
firewall must let it through:

```
python engine/tools/serve.py --host 0.0.0.0 --seed 31 --harvesters ember tharo
netsh advfirewall firewall add rule name="Aedyn Climb" dir=in action=allow protocol=TCP localport=8765
netsh advfirewall firewall delete rule name="Aedyn Climb"     # when the session is over
```

Find your address with `ipconfig` — the IPv4 one of the adapter you are actually on. Then one of
you hosts and the other chooses **Join a game** and types `ws://192.168.1.20:8765`, or starts with
`godot --path client -- --seat=1 --server=ws://192.168.1.20:8765`.

Nothing tells a second tab apart from a second machine — a seat is a connection either way. A seat
that disconnects frees itself and can be claimed again, so a closed tab is recoverable by
reloading rather than a lost game.

**Over the internet.** See [below](#playing-with-someone-on-another-network). Do **not** port-forward
8765: it is a prototype server with no authentication and no rate limiting.

**Both ends must be the same build.** The card set and the locale reach the client as generated
files, so a friend running a client generated from a different card JSON will draw a different card
set on top of your engine's state.

**There is no offline build, and that is architecture rather than an omission.** Every rule lives
in the Python engine and the client works nothing out for itself (`CLAUDE.md` hard rule 1), so
somebody is always running the server — the menu just means that somebody is usually your own
machine, without you typing anything.

---

## Play it in a browser

The same client, exported to WebAssembly. **The engine server is still required** — exporting
changes how the client is *delivered*, not where the rules live — and **a browser cannot start one
for you**, so the web build asks for an address instead of launching anything.

```
python engine/tools/make_export_preset.py                   # writes client/export_presets.cfg
mkdir -p build/web                                          # Godot will not create the target
godot --headless --path client --export-release "Web" ../build/web/index.html
```

Then three terminals: the engine, an HTTP server for the build (a web build cannot be opened from
`file://`), and a browser.

```
python engine/tools/serve.py --seed 31 --harvesters ember tharo    # ws://127.0.0.1:8765
python -m http.server 8000 --directory build/web --bind 127.0.0.1  # http://localhost:8000
```

* Seat 0: `http://localhost:8000/`
* Seat 1: `http://localhost:8000/?seat=1`

**The query string is the command line.** A browser has no argv, so `?seat=1` becomes `--seat=1`
and every other option works the same way — which is what lets two tabs be two seats. See
`Cli.arguments()`.

**An empty board with a dead phase bar means no STATE arrived.** Press F12: everything the client
prints to a terminal goes to that console. `net: connected, joining as seat 0` followed by a
`STATE:` line is a working connection; nothing at all means the WebSocket never opened (check the
engine is running and that `netstat -an | findstr 8765` shows it listening); `server refused: …`
means the seat was taken, which is what a second tab opened without `?seat=1` does.

The export preset is a **build product** — `export_presets.cfg` is gitignored because it can hold
signing credentials — so the settings live in the tool that writes it, and `--check` says whether
the file on disk still matches. The Godot editor rewrites it whenever anybody opens the export
dialog, which is the answer when an export starts behaving oddly.

The build is **single-threaded on purpose**: a threaded web build needs `SharedArrayBuffer`, which
the host has to enable with cross-origin isolation headers, and neither GitHub Pages nor
`python -m http.server` can send them. Tick both **Web** and **Web Single-Threaded** when
downloading templates.

**Measured on Godot 4.7.1: 47.9 MB**, of which 37.7 MB is the wasm runtime. It was 124.3 MB before
`client/project.godot` grew an `[importer_defaults]` block importing textures lossy and capping
them at 1536 px — about 80 MB was card art imported losslessly at full resolution. Import defaults
only apply to files Godot has never imported, so changing them again means, with the editor closed:

```
rm -rf client/assets client/.godot        # both gitignored build products
python engine/tools/sync_assets.py
godot --headless --path client --import   # a few minutes, once
godot --path client -- --gallery --shot=shots/cards.png    # eyeball what it cost
```

### Playing with someone on another network

**What you hand a playtester is a link.** Not the repo, not a build, not a zip: their browser
downloads the client from you and connects back to your engine. They need no Godot, no Python and
no clone.

The obstacle is your router — an incoming connection from the internet arrives with no idea which
machine in your house it is for, and is dropped. A tunnel gets around it by having **your** machine
dial out, so nothing is port-forwarded and no firewall rule is written.

```
winget install --id Cloudflare.cloudflared                                      # once, ever
godot --headless --path client --export-release "Web" ../build/web/index.html   # 1. build it
python engine/tools/serve.py --seed 31 --harvesters ember tharo                 # 2. the game
python -m http.server 8000 --directory build/web --bind 127.0.0.1               # 3. the files
cloudflared tunnel --url http://localhost:8000    # 4. -> https://xxxx.trycloudflare.com
cloudflared tunnel --url http://localhost:8765    # 5. -> https://yyyy.trycloudflare.com
```

Two tunnels, because the download and the game are two separate services. Send your opponent the
second link:

* you: `https://xxxx.trycloudflare.com/?server=wss://yyyy.trycloudflare.com`
* them: `https://xxxx.trycloudflare.com/?seat=1&server=wss://yyyy.trycloudflare.com`

**Test it by yourself first** — open both links in two browser windows. If both boards fill and
each acts on its own turn, the pipeline works, and a stranger on the far side of the country
changes nothing about it.

Three things to know. **`wss`, not `ws`**: an HTTPS page may not open an insecure socket, which is
also why plain `ws://` over a LAN is fine but never from a hosted page. **Treat the URLs as
public** — anyone holding one can take the free seat, so generate them for an evening and let them
expire rather than putting them in a document. And **a quick tunnel needs no account**, domain or
signup; a stable address that survives a restart is a *named* tunnel and does want a free account.

Two alternatives, if the tunnel is the wrong shape: **Tailscale** if your players will install
something (everyone joins your tailnet, every machine gets a LAN-like address, nothing is exposed,
and the LAN recipe works unchanged) — right for four friends, wrong for a stranger. And a **static
host plus one tunnel** if the download becomes the problem: put `build/web` on itch.io, GitHub
Pages or Netlify, which have bandwidth you do not, and tunnel only the WebSocket.

---

## Watching a game back

A recorded game, stepped through a position at a time. It talks to no socket, so no server is
needed. Record one, then open it from **Watch a game back** on the menu:

```
python engine/tools/make_replay.py --seed 7 --harvesters ember tharo
python engine/tools/make_replay.py --from-run engine/data/selfplay.jsonl --seed 4213
python engine/tools/make_replay.py --seed 7 --bot random --seat 1
```

The transport is at the bottom left: `|<` and `>|` jump to the ends, `<` and `>` step one action,
**Play** runs and pauses, and the chip beside it cycles the rate. The keyboard does the same —
arrows step, space plays, Home and End jump. Above the buttons is what just happened, in the
engine's own words.

`--from-run` is the useful one after a sweep, because **nothing about a game is stored anywhere and
nothing needs to be**: every line of `selfplay.jsonl` carries the seed and the Harvesters that
produced it, and the bots are seeded off the match seed, so a game that looked odd in the numbers
comes straight back onto the board.

A replay is **one seat's view**, hidden hand and all — what a replay is for is seeing what a policy
did with what it could see. **Stepping backwards costs nothing even though the engine has no undo**,
because a replay is a list of positions the engine already computed and going back is a lookup.
Every frame carries an empty `legal`, so the board is dark and unclickable while you watch.

`client/replays/` is gitignored, like `client/fixtures/`: a replay is a build product of a seed and
the engine, and megabytes of states besides.

---

## Reading the results

Every match ever recorded lands in **`engine/data/results.db`**, a SQLite file. Nothing in it is a
source of truth -- every row can be regenerated by replaying `(seed, action_log)` -- so it is
gitignored along with the rest of `engine/data/`. What it buys is the question a balance pass
actually asks, which is *what changed since the last run*.

**Start here. What is in the database:**

```
python engine/tools/balance_report.py --list
```

```
agent-v2-det        eval         864 matches  greedy-heavy/final vs greedy  cards 14b720236706
greedy-current      selfplay   10000 matches  greedy vs greedy             cards 14b720236706
phase4-greedy       selfplay   10000 matches  greedy vs greedy             cards legacy-unrec
```

### The report, as a dated file

```
python engine/tools/balance_report.py --run greedy-current --md
```

Writes **`project_management/balance/<date>_<run-id>.md`** -- the Harvester matrix, the mirror
diagonal, every Aedyn card in full, and the grouped views, in one Markdown file. That folder is
the **history of the balance passes**: it is tracked in git, it sorts chronologically, and the run
id in the name says what kind of player produced it (`greedy-current`, `agent-v2-det`). The file is
named after the run's own timestamp rather than the moment you generated it, so re-running the
report overwrites the same file instead of littering the folder.

A balance pass is something you come back to. Terminal output is fine while a run is being watched
and useless a day later, and a monospace table has to truncate `crimson_nightstalker` to keep its
columns -- which is not a name anybody can act on.

The same report also prints to the terminal, or writes a heatmap page:

```
python engine/tools/balance_report.py --run greedy-current
python engine/tools/balance_report.py --run greedy-current --html report.html
python engine/tools/balance_report.py --run agent-v2-det --against greedy-current
```

The 12x12 matrix of who beats whom, each Harvester's rate across **both** seats, and the whole
Aedyn distribution. `--html` writes a self-contained page with the matrix as a heatmap, which is
easier to scan than a hundred and forty-four numbers.

**Two rules are printed on the tables because they are different rules (Q62).** A Harvester and a
Starter Bag are chosen before the game, so they carry skill and must **converge** toward 50%. The
Aedyn is shared and random, so it carries variance and is read against a **band** -- spread is
fine, a card that wins ninety per cent of the games it is bought in is not.

`--against` **refuses** to diff two runs played on different card sets. That is what
`card_set_hash` is for, and the Phase 4 sweep is marked `legacy-unrecoverable` because it predates
Q33 variant 1 and its games were played at different prices.

### One row per card

```
python engine/tools/card_report.py --run greedy-current
python engine/tools/card_report.py --run greedy-current --csv cards.csv
python engine/tools/card_report.py --run greedy-current --card inferno_phoenix
```

Seen, buys per match it appeared in, cross-buy share, how often it was somebody's **first** buy,
how often **both** players bought one, median buy turn, and win rate given bought split by early,
mid and late. Grouped views by faction, cost and type underneath, because a whole faction drifting
is a systematic problem rather than a card to nudge. `--csv` writes it for a spreadsheet.

**Read `vs peers`, never `win|bought`.** Win rate given bought tracks COST almost exactly -- 50% at
one Root, 63% at eight -- because a player who can afford an expensive card on turn 40 was already
winning. The purchase is a symptom of the lead, not its cause. `vs peers` recentres each card on
the median of its own printed cost.

**Every rate carries its 95% interval, and it is there to be read.** A rate over 400 games is
worth about five points either way, so two numbers that differ by four points may not differ at
all. This is not a hypothetical caution: four separate explanations were once built on differences
these samples could not carry, and two of them turned out to be nothing.

### Where the cards sit on the design ladder

```
python engine/tools/card_complexity.py
python engine/tools/card_complexity.py --rung 3        # the reactive cards
python engine/tools/card_complexity.py --headroom      # free to write today
```

Straight from `shared/cards/`, no database and no games needed. See
[`shared/docs/design-ladder.md`](shared/docs/design-ladder.md) for what the rungs mean and which
depth is a data edit rather than an engine change.

### Filling the database

```
python engine/tools/selfplay.py --policy greedy --games 10000 --out engine/data/greedy.jsonl
python engine/tools/ingest_run.py engine/data/greedy.jsonl --run-id greedy-current
```

`selfplay.py` still writes JSONL, and `ingest_run.py` is the one-way door into the table. Use
`--legacy` for a run recorded before a rules change: it marks the card set unrecoverable so the
report refuses to pool it with a current one.

An agent's games are written directly by `eval_agent.py --db ... --run-id ...`.

### Watching a game the numbers flagged

```
python engine/tools/make_replay.py --from-db engine/data/results.db \
    --run-id agent-v2-det --worst --model engine/data/runs/greedy-heavy/final.zip
```

`--worst` takes the longest decided game in a run, on the reasoning that a long loss was a game
that stayed playable -- what a policy does in the games it throws away says more than what it does
in the ones it wins. See *Watching a game back* above for the controls.

---

## The card gallery, and generated files

Every card in the set, drawn by the same scene the board uses, talking to no socket:

```
godot --path client -- --gallery --shot=shots/cards.png            # cards 1-24
godot --path client -- --gallery --card=timid_megalodon --shot=shots/one.png
```

The card set, the locale and the protocol constants reach the client as **generated files**,
because Godot cannot import across the `shared/` boundary. All three are tracked and a test fails
if they are stale, so run these after editing a card, a string or a schema:

```
python engine/tools/gen_card_data.py
python engine/tools/gen_translations.py
python engine/tools/gen_protocol_gd.py
```

Art is the same problem solved by copying: it lives in `assets/art/`, outside the Godot project,
and `python engine/tools/sync_assets.py` copies it into the gitignored `client/assets/`.

---

## Tests

```
python -m pytest -q
```

541 passing, no skips. The suite covers the card set, the effect model, the protocol schemas, the
engine's rules, the server and the bots — including checks that run the **real Godot client**
headlessly and compare what it thinks against what the engine says, which is how "no game logic in
the client" stays true rather than merely intended.

Files that are generated and must never be hand-edited: `client/protocol/protocol.gd`,
`client/cards/card_data.json`, `client/locale/strings.csv` and `shared/docs/keywords.md`. Change
their sources and re-run the tool.

---

## Where everything else is

| | |
|---|---|
| [`shared/docs/`](shared/docs/) | The game: the rules, the edge cases, how a card is encoded, the keyword glossary, using the client |
| [`shared/protocol/`](shared/protocol/) | The engine/client contract — card, state, action and message schemas |
| [`shared/cards/`](shared/cards/) | The card set. The JSON is the source of truth, not the spreadsheet |
| [`project_management/`](project_management/) | The roadmap, and every design question open and closed |
| [`CLAUDE.md`](CLAUDE.md) | Architecture, the hard rules, and why the stack is what it is |
