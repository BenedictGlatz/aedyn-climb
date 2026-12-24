"""Write `client/export_presets.cfg` -- the web export preset, as a build product.

    python engine/tools/make_export_preset.py
    python engine/tools/make_export_preset.py --check

**The file this writes is gitignored, and that is why this exists.** `export_presets.cfg` can hold
signing credentials for Android and macOS, so CLAUDE.md ignores it outright, and the blanket rule
is the right one -- carving a web-shaped exception into it would mean the next person to add an
Android preset has to notice. But an untracked file is also the *only* record of how a build was
made, which for a step whose done-condition is "the exported build plays a full game in a browser"
is nowhere. So the settings live here, in the repo, and the file stays a local build product --
the same arrangement as `card_data.json`, `strings.csv` and `make_fixture.py`.

`--check` reports whether the file on disk still matches what this would write, without touching
it. That is for the day an export behaves oddly: the answer is either "the preset drifted, run
this" or "the preset is fine, look elsewhere", and the Godot editor rewriting the file the moment
somebody opens the export dialog is exactly how it drifts.

**Two settings are decisions rather than defaults**, and both are about where a playtester's
browser gets the build from:

* `variant/thread_support=false`. Godot's threaded web build needs `SharedArrayBuffer`, which the
  HOST has to enable by sending cross-origin isolation headers (COOP/COEP). itch.io has a checkbox
  for it; GitHub Pages cannot send them at all, and neither can `python -m http.server`. Off means
  the build runs from any static host and from a plain local server, which is what makes step 12
  checkable without first picking a host.
* The Compatibility renderer is NOT set here, because it is already the project's own
  (`renderer/rendering_method="gl_compatibility"` in `project.godot`). Godot 4 web export supports
  no other renderer, so it belongs to the project rather than to one preset -- saying it twice
  would let the two disagree.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PRESET_PATH = REPO_ROOT / "client" / "export_presets.cfg"

#: Where the exported build lands, relative to the Godot project. **Outside it**, so that the
#: html, wasm and pck of a build are not sitting in the tree Godot scans for resources -- and so
#: `build/` is one line in the root .gitignore rather than a rule per file type.
EXPORT_PATH = "../build/web/index.html"

PRESET_NAME = "Web"

#: The `[preset.0.options]` block. Written out in full rather than trusting the exporter's
#: defaults for the keys we do not care about: a preset that omits a key gets whatever that
#: version of Godot happens to default to, which is a build that changes under you on an upgrade.
OPTIONS: dict[str, object] = {
    "custom_template/debug": "",
    "custom_template/release": "",
    "variant/extensions_support": False,
    "variant/thread_support": False,
    "vram_texture_compression/for_desktop": True,
    "vram_texture_compression/for_mobile": False,
    "html/export_icon": True,
    "html/custom_html_shell": "",
    "html/head_include": "",
    "html/canvas_resize_policy": 2,
    "html/focus_canvas_on_start": True,
    "html/experimental_virtual_keyboard": False,
    "progressive_web_app/enabled": False,
    "progressive_web_app/ensure_cross_origin_isolation_headers": True,
    "progressive_web_app/offline_page": "",
    "progressive_web_app/display": 1,
    "progressive_web_app/orientation": 0,
    "progressive_web_app/icon_144x144": "",
    "progressive_web_app/icon_180x180": "",
    "progressive_web_app/icon_512x512": "",
    "progressive_web_app/background_color": "Color(0, 0, 0, 1)",
}

#: The `[preset.0]` block: what is being exported and how, as against how it runs.
PRESET: dict[str, object] = {
    "name": PRESET_NAME,
    "platform": "Web",
    "runnable": True,
    "advanced_options": False,
    "dedicated_server": False,
    "custom_features": "",
    "export_filter": "all_resources",
    "include_filter": "",
    # The headless `--script` checks in `client/tests/` are development tooling and were being
    # packed into the build a playtester downloads. Nothing loads them at runtime.
    "exclude_filter": "tests/*",
    "export_path": EXPORT_PATH,
    "patches": "PackedStringArray()",
    "encryption_include_filters": "",
    "encryption_exclude_filters": "",
    "seed": 0,
    "encrypt_pck": False,
    "encrypt_directory": False,
    "script_export_mode": 2,
}


def _value(raw: object) -> str:
    """One value in Godot's config format. Strings are quoted; the two `PackedStringArray()` and
    `Color(...)` entries are already Godot expressions and go through untouched."""
    if isinstance(raw, bool):
        return "true" if raw else "false"
    if isinstance(raw, int):
        return str(raw)
    text = str(raw)
    if text.endswith(")") and ("(" in text):
        return text
    return f'"{text}"'


def _block(header: str, values: dict[str, object]) -> str:
    lines = [f"[{header}]", ""]
    lines += [f"{key}={_value(value)}" for key, value in values.items()]
    return "\n".join(lines) + "\n"


def contents() -> str:
    """The whole file. Godot writes a `[preset.N]` and a `[preset.N.options]` pair per preset;
    there is one here, and a second would be numbered rather than nested."""
    header = (
        "; Generated by engine/tools/make_export_preset.py -- do not hand-edit.\n"
        "; This file is gitignored (it can hold signing credentials for other platforms), so the\n"
        "; settings live in that tool. If the Godot editor rewrites this, regenerate rather than\n"
        "; reconstructing it by hand.\n\n"
    )
    return header + _block("preset.0", PRESET) + "\n" + _block("preset.0.options", OPTIONS)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="report whether the file matches, and change nothing")
    args = parser.parse_args(argv)

    wanted = contents()
    if args.check:
        if not PRESET_PATH.exists():
            print(f"{PRESET_PATH}: missing")
            return 1
        found = PRESET_PATH.read_text(encoding="utf-8")
        same = found == wanted
        print(f"{PRESET_PATH}: {'matches' if same else 'DRIFTED -- rerun without --check'}")
        return 0 if same else 1

    PRESET_PATH.write_text(wanted, encoding="utf-8")
    print(f"wrote {PRESET_PATH}: preset {PRESET_NAME!r} -> {EXPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
