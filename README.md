# Aedyn Climb

A digital prototype of **Aedyn Climb**, a tactical deckbuilding board game on a 5×6 grid. Two
players each control a **Harvester** and summon **Creatures** to bring the opponent's Harvester to
0 HP.

Built to refine and balance the physical game, not to ship as a product. One engine, two
consumers: a client for human playtesting, and a self-play setup for automated balance testing.

This file covers how to **run** it. Everything else has its own doc:

| To | Read |
|---|---|
| learn the game | [`shared/docs/rules_overview.md`](shared/docs/rules_overview.md) |
| play it on a screen | [`shared/docs/using_the_client.md`](shared/docs/using_the_client.md) |
| change the code | [`CLAUDE.md`](CLAUDE.md) |

---

## Prerequisites

Run everything from the repo root. If you use a virtualenv, activate it before steps 2–4.

1. **Python 3.12+** — `python --version`

2. **The engine, installed as an editable package**
   ```
   python -m pip install -e ./engine
   python -c "import aedyn_climb; print('ok')"
   ```

3. **Test dependencies**
   ```
   python -m pip install --group engine/pyproject.toml:dev
   python -m pytest -q
   ```
   (Older pip without `--group`? Install `pytest jsonschema openpyxl pillow` by hand.)

4. **`websockets`, for the server**
   ```
   python -m pip install --group engine/pyproject.toml:server
   python engine/tools/serve.py --help
   ```

5. **Godot 4.7, standard build (not .NET)** — `godot --version`, and make sure it's on your PATH.
   The .NET build can't export to web, which is why the client is pure GDScript.
   To open it in the **editor**, see [Opening the client in the Godot editor](#opening-the-client-in-the-godot-editor)
   -- import `client/project.godot`, never Create.

6. **Web export templates** — only needed to [play online](#play-online-with-someone) with someone
   who hasn't set up the project. *Editor → Manage Export Templates.* Tick both **Web** and
   **Web Single-Threaded**.

A clean `pytest -q` run should report **no skips**. If Godot isn't on PATH, the GDScript checks
skip; if Pillow is missing, `test_frame_art.py` skips. Missing test deps don't fail — they just
silently vanish, so watch for that line.

---

## Just play

```
godot --path client
```

The menu offers **Play**, **Pack a bag**, and **Watch a game back**. Play asks who you're facing
(greedy bot, random bot, or another person) and which Harvesters and bag to use. The client
starts and stops the Python server for you — no second terminal needed.

Prefer no mouse? The terminal game needs neither Godot nor a server:

```
python engine/tools/play.py --seat 0 --harvesters ember tharo
```

You play one seat against the greedy bot and only see your own hand. `--seed` makes it
reproducible; `--seat 1` goes second. To watch two bots play: `python engine/tools/watch_game.py
--seed 7 --harvesters ember tharo`.

---

## Play online with someone

**Same screen** doesn't need any of this — Play → *Someone beside you* uses one client for both
seats, with a curtain between turns.

For a friend on a different machine, there are two cases:

**They already have the project set up** (cloned the repo, Godot installed). Just point them at
your machine directly. The server needs a Harvester for each seat and a seed up front — there's no
way to pick them after connecting, so agree on those with your friend first:
```
python engine/tools/serve.py --host 0.0.0.0 --seed 31 --harvesters ember tharo
```
`--host 0.0.0.0` means "accept connections from other machines" — the default only listens on your
own machine. Find your LAN address with `ipconfig`, and if they're outside your home network, open
the port:
```
netsh advfirewall firewall add rule name="Aedyn Climb" dir=in action=allow protocol=TCP localport=8765
netsh advfirewall firewall delete rule name="Aedyn Climb"   # afterwards
```
They pick **Join a game** and enter `ws://<your-address>:8765`. Both of you need the same build —
card set and locale are generated files, so a mismatched build draws different cards on the same
game state.

**They don't** (the common case — a casual playtester with nothing installed). Send them a link
instead: export the client to a browser build, and use a tunnel so nothing needs port-forwarding.
Same Harvester/seed limitation as above — agree on those first. The first three commands finish on
their own; the last four are servers that must all keep running at once, so give each its own
terminal:
```
winget install --id Cloudflare.cloudflared               # once, ever
python engine/tools/make_export_preset.py
godot --headless --path client --export-release "Web" ../build/web/index.html
```
```
python engine/tools/serve.py --seed 31 --harvesters ember tharo    # terminal 1
```
```
python -m http.server 8000 --directory build/web --bind 127.0.0.1  # terminal 2
```
```
cloudflared tunnel --url http://localhost:8000    # terminal 3 -> https://xxxx.trycloudflare.com
```
```
cloudflared tunnel --url http://localhost:8765    # terminal 4 -> https://yyyy.trycloudflare.com
```
Two tunnels — one serves the download, one carries the game. Send them the second link:

* you: `https://xxxx.trycloudflare.com/?server=wss://yyyy.trycloudflare.com`
* them: `https://xxxx.trycloudflare.com/?seat=1&server=wss://yyyy.trycloudflare.com`

Test it yourself first, in two browser windows. This is built fresh each time — there's no
permanent website sitting around waiting; the links die when you close the tunnels.

If your web build balloons past ~48 MB, newly-imported card art likely bypassed the lossy import
defaults; fix with:
```
rm -rf client/assets client/.godot
python engine/tools/sync_assets.py
godot --headless --path client --import
```

If you'll be doing this often with the same small group, **Tailscale** is worth installing instead
— everyone gets a LAN-like address permanently, no tunnel dance per session.

## Opening the client in the Godot editor

You only need this to *edit* the client -- `godot --path client` runs it without ever opening the
editor. Do it this way, because the project manager's **Create** and **Import** buttons look
alike and picking the wrong one makes a second, empty project inside this one:

1. Launch Godot with no arguments to get the **project manager**.
2. If a stale `Aedyn Climb` row from the old folder path is listed, select it and press
   **Remove** -- the row stores an absolute path, and moving the repo does not update it.
3. Press **Import** (*not* Create, and not Scan).
4. Browse to **`client/project.godot`** -- the file itself, not the folder. Godot fills in the
   project name from it.
5. **Import & Edit.** The first open takes a minute while it reimports the art.

Two things go wrong here:

* **"No main scene has ever been defined. Select one?"** means you are in a different project than
  this one. `client/project.godot` already sets `run/main_scene="res://main.tscn"`, so the real
  client never asks. What normally happened: **Create** was pressed instead of **Import**, with
  `client/` as the parent folder, which leaves an empty project at `client/<name>/`. Close Godot,
  delete that folder, and import `client/project.godot` instead.
* **Picking the folder instead of the file** in the Import dialog. Point at `project.godot`.

If the editor opens but the board looks unskinned, the art has not synced -- it lives outside the
Godot project on purpose:
```
python engine/tools/sync_assets.py
```

---

## Reading the results

Every recorded match lands in **`engine/data/results.db`** (SQLite, gitignored — everything in it
can be regenerated by replaying `(seed, action_log)`).

**See what's in the database:**
```
python engine/tools/balance_report.py --list
```

**Generate a dated report:**
```
python engine/tools/balance_report.py --run greedy-current --md
```
Writes `project_management/balance/<date>_<run-id>.md` — Harvester matrix, mirror diagonal, every
Aedyn card, grouped views. That folder is the history of balance passes; re-running overwrites the
same file rather than piling up duplicates.

Also available: terminal output, or an HTML heatmap:
```
python engine/tools/balance_report.py --run greedy-current
python engine/tools/balance_report.py --run greedy-current --html report.html
python engine/tools/balance_report.py --run agent-v2-det --against greedy-current
```

**Two different rules apply (Q62):** Harvesters and Starter Bags are chosen before the game, so
they should converge toward 50%. The Aedyn is shared and random, so it's judged against a band —
spread is fine, a 90% win rate is not.

`--against` refuses to diff two runs on different card sets (tracked via `card_set_hash`).

**Per-card detail:**
```
python engine/tools/card_report.py --run greedy-current
python engine/tools/card_report.py --run greedy-current --csv cards.csv
python engine/tools/card_report.py --run greedy-current --card inferno_phoenix
```
Read **`vs peers`**, not `win|bought` — the latter tracks cost almost exactly, since a player who
can afford an 8-cost card late was probably already winning. `vs peers` corrects for that. Every
rate carries its 95% interval — a small sample can make a 4-point difference mean nothing.

**Design ladder (no games needed, straight from the card JSON):**
```
python engine/tools/card_complexity.py
python engine/tools/card_complexity.py --rung 3        # reactive cards
python engine/tools/card_complexity.py --headroom      # free to write today
```
See [`shared/docs/design-ladder.md`](shared/docs/design-ladder.md).

**Filling the database:**
```
python engine/tools/selfplay.py --policy greedy --games 10000 --out engine/data/greedy.jsonl
python engine/tools/ingest_run.py engine/data/greedy.jsonl --run-id greedy-current
```
Use `--legacy` for a run from before a rules change, so it's never pooled with a current one. An
agent's games are written directly via `eval_agent.py --db ... --run-id ...`.

**Jump straight to a game the numbers flagged:**
```
python engine/tools/make_replay.py --from-db engine/data/results.db \
    --run-id agent-v2-det --worst --model engine/data/runs/greedy-heavy/final.zip
```
`--worst` picks the longest decided game in the run — a long loss says more about a policy than a
quick win does.

---

## The card gallery, and generated files

```
godot --path client -- --gallery --shot=shots/cards.png
godot --path client -- --gallery --card=timid_megalodon --shot=shots/one.png
```

The card set, locale, and protocol constants reach the client as **generated files** (Godot can't
import across the `shared/` boundary). Regenerate after editing a card, string, or schema:

```
python engine/tools/gen_card_data.py
python engine/tools/gen_translations.py
python engine/tools/gen_protocol_gd.py
```

Art lives in `assets/art/`, outside the Godot project; `python engine/tools/sync_assets.py` copies
it into the gitignored `client/assets/`.

---

## Tests

```
python -m pytest -q
```

Covers the card set, the effect model, protocol schemas, engine rules, the server and bots —
including headless checks against the **real Godot client**, which is how "no game logic in the
client" stays true.

GitHub Actions runs the same suite on every push to `main`, `dev` and `phase-*`
([`tests.yml`](.github/workflows/tests.yml)), and fails if any test was skipped.

Never hand-edit: `client/protocol/protocol.gd`, `client/cards/card_data.json`,
`client/locale/strings.csv`, `shared/docs/keywords.md`. Change the source and regenerate.

---

## Where everything else is

| | |
|---|---|
| [`shared/docs/`](shared/docs/) | The game: rules, edge cases, card encoding, keyword glossary, using the client |
| [`shared/protocol/`](shared/protocol/) | The engine/client contract — schemas |
| [`shared/cards/`](shared/cards/) | The card set (source of truth, not the spreadsheet) |
| [`project_management/`](project_management/) | Roadmap, and every design question open and closed |
| [`CLAUDE.md`](CLAUDE.md) | Architecture, hard rules, and why the stack is what it is |

---

## License and art

The **code is MIT**. The **game is not**: cards, rules text, artwork and design notes are all rights
reserved. [`LICENSE`](LICENSE) lists which folder falls under which.

The card illustrations are **AI-generated placeholders** and will be replaced. The card frame is the
author's own design.
