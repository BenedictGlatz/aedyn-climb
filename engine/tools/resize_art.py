"""Bring `assets/art/` down to the sizes the game can actually use.

    python engine/tools/resize_art.py            # report what would change
    python engine/tools/resize_art.py --apply

Source art comes out of an image generator at whatever it feels like -- 3584x5376, 10375x9605 --
and none of that reaches a screen. **This is not repo hygiene, it is two hard limits:**

  * **Web export.** WebGL2 guarantees only 2048px textures, and mobile GPUs commonly cap at 4096.
    A card whose art is 5376 tall may simply fail to load on the target the whole GDScript-over-C#
    decision was made for (CLAUDE.md, stack decisions).
  * **VRAM.** Godot's Compatibility renderer holds 2D textures uncompressed. 3584x5376 is 77 MB
    *each* in video memory; two dozen cards on the board is 1.8 GB, for art the largest of which
    is drawn at 366x512.

`MAX_EDGE` is set above what anything renders at, not at it: a card shown full height on a 3840
x2160 display is about 1900px tall, so 2048 leaves headroom and is a power of two.

**WebP, and lossy.** A card background is a photograph-like illustration, which is what lossy
compression is good at; the set drops from ~520 MB to a few tens of MB with no visible difference
at any size the game draws. Frame symbols keep their alpha and are written lossless, because they
are flat graphics with hard edges where lossy artefacts show.

Aspect is never changed. The card frame cover-crops whatever it is given, so squeezing art to fit
would distort every illustration to fix a framing question the renderer already answers.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
ART_DIR = REPO_ROOT / "assets" / "art"

#: The longest side any art file may have. See the module docstring for where the number is from.
MAX_EDGE = 2048

#: Quality for the lossy pass. 88 is comfortably past the point where a downscaled illustration
#: stops changing to the eye, and well short of the size a near-lossless setting costs.
QUALITY = 88

#: Directories whose contents are flat graphics with hard edges and alpha -- written lossless, and
#: kept small because they are icons drawn a few dozen pixels across.
LOSSLESS_DIRS = {"frame"}
LOSSLESS_MAX_EDGE = 512

SOURCE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def target_edge(path: Path) -> int:
    return LOSSLESS_MAX_EDGE if _is_lossless(path) else MAX_EDGE


def _is_lossless(path: Path) -> bool:
    return any(part in LOSSLESS_DIRS for part in path.relative_to(ART_DIR).parts[:-1])


def convert(path: Path, apply: bool) -> tuple[int, int] | None:
    """Resize and rewrite one file as WebP. Returns (before, after) bytes, or None if skipped."""
    before = path.stat().st_size
    with Image.open(path) as image:
        image.load()
        width, height = image.size
        limit = target_edge(path)
        longest = max(width, height)

        destination = path.with_suffix(".webp")
        # Already small enough AND already WebP: nothing to gain by rewriting it, and rewriting
        # would re-compress an image that has been compressed once already.
        if longest <= limit and path.suffix.lower() == ".webp":
            return None

        if longest > limit:
            scale = limit / longest
            image = image.resize(
                (max(1, round(width * scale)), max(1, round(height * scale))),
                Image.LANCZOS)

        if not apply:
            return before, -1

        lossless = _is_lossless(path)
        image = image.convert("RGBA" if lossless or "A" in image.getbands() else "RGB")
        image.save(destination, "WEBP", lossless=lossless,
                   quality=100 if lossless else QUALITY, method=6)

    if destination != path:
        path.unlink()
    return before, destination.stat().st_size


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true",
                        help="rewrite the files; without it, only report")
    args = parser.parse_args()

    if not ART_DIR.exists():
        print(f"nothing to do: {ART_DIR} does not exist")
        return 0

    before_total = after_total = touched = 0
    for path in sorted(ART_DIR.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        result = convert(path, args.apply)
        if result is None:
            continue
        before, after = result
        touched += 1
        before_total += before
        after_total += max(after, 0)
        shown = path.relative_to(REPO_ROOT)
        if args.apply:
            print(f"  {shown}  {before // 1024} KB -> {after // 1024} KB")
        else:
            print(f"  would convert {shown}  ({before // 1024} KB)")

    verb = "converted" if args.apply else "would convert"
    print(f"\n{verb} {touched} file(s)")
    if args.apply:
        print(f"{before_total / 1048576:.1f} MB -> {after_total / 1048576:.1f} MB")
        print("card `art` fields still name the old extension -- update them and regenerate "
              "client/cards/card_data.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
