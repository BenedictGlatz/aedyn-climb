"""Copy `assets/art/` into the Godot project so the client can import it.

    python engine/tools/sync_assets.py

**Godot cannot import a file outside its own project folder**, and the project folder is `client/`
while the repo keeps art in `assets/art/` -- deliberately, so that `client/` holds code and
`assets/` holds art, and the art is not hostage to a game engine's directory layout.

So the art is copied in rather than moved. `assets/art/` stays the single source of truth and
`client/assets/` is a build product, gitignored like `.godot/` and `keywords.md`: if the two ever
disagree, the one under `client/` is the wrong one and re-running this fixes it.

Only files that changed are copied, so a re-run does not make Godot re-import an unchanged texture
-- a full re-import is slow and it dirties every `.import` file for nothing.
"""

from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE = REPO_ROOT / "assets" / "art"
DESTINATION = REPO_ROOT / "client" / "assets" / "art"

#: What Godot can actually import. Anything else in `assets/` is a working file -- a layered
#: source, a note -- and copying it in would only make the client's import list confusing.
SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".exr", ".hdr", ".ogg", ".wav"}


def changed(source: Path, destination: Path) -> bool:
    if not destination.exists():
        return True
    # shallow=False: compare contents. A re-exported texture can keep its size and mtime.
    return not filecmp.cmp(source, destination, shallow=False)


def sync(dry_run: bool = False) -> int:
    if not SOURCE.exists():
        print(f"nothing to sync: {SOURCE} does not exist")
        return 0

    copied = 0
    for source in sorted(SOURCE.rglob("*")):
        if not source.is_file() or source.suffix.lower() not in SUFFIXES:
            continue
        destination = DESTINATION / source.relative_to(SOURCE)
        if not changed(source, destination):
            continue
        print(f"{'would copy' if dry_run else 'copy'} {source.relative_to(REPO_ROOT)}"
              f" -> {destination.relative_to(REPO_ROOT)}")
        if not dry_run:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        copied += 1

    print(f"{copied} file(s) {'would be ' if dry_run else ''}synced")
    return copied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    sync(args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
