"""The inspector reads a card at its own bake size, and the cache tells the two apart.

**Why this is a source-level check and not a render one.** The claim is about a texture's
resolution, and there is no way to measure that without a GPU: the other GDScript-side checks in
this suite (`piles_check.gd`, `targets_check.gd`) run under `--headless`, which is exactly the mode
that has no renderer to bake a `SubViewport` with. A test that asked for a real bake would either
need a display -- so it would be skipped everywhere, and `README.md` says a green run has no skips
-- or it would pass on a blank image and prove nothing.

So this pins the three things that can actually go wrong, and
`test_client_data.py::test_godot_compiles_the_card_scene` covers the fourth (that it compiles):

* the detail bake is **bigger** than the board's, which is the entire point of it existing;
* the inspector **asks for** it, since a panel that quietly kept the default is the regression;
* the cache **keys by height**, because a cache that did not would hand the inspector whichever
  size the board asked for first -- and that failure looks exactly like the bug being fixed, with
  the panel soft again for reasons no one would think to look at the cache for.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIENT = REPO_ROOT / "client"


def _constant(source: Path, name: str) -> int:
    """One `const NAME := <int>` out of a GDScript file."""
    found = re.search(rf"^const {name} := (\d+)$", source.read_text(encoding="utf-8"), re.MULTILINE)
    assert found is not None, f"{source.name} no longer declares {name}"
    return int(found.group(1))


def test_the_detail_bake_is_larger_than_the_board_s() -> None:
    """Equal heights would mean the panel is upscaling again, and nothing would look wrong until
    somebody put it on a 4K display."""
    layout = CLIENT / "cards" / "card_layout.gd"
    board = _constant(layout, "TEXTURE_HEIGHT")
    detail = _constant(layout, "DETAIL_TEXTURE_HEIGHT")
    assert detail > board, "the inspector's bake must be bigger than the board's or it is pointless"
    # The panel is 0.46 of a 1080-tall design stretched to the window, so ~994 physical pixels on a
    # 4K display. Under that and it is still upscaling, which is the reported bug.
    assert detail >= 994, "the detail bake no longer covers a 4K panel"


def test_the_inspector_asks_for_the_detail_bake() -> None:
    """The board, the hand, the chain and the piles all glance at a card; only this one is read."""
    source = (CLIENT / "ui" / "inspector.gd").read_text(encoding="utf-8")
    assert "CardLayout.DETAIL_TEXTURE_HEIGHT" in source, \
        "the inspector went back to the board's bake size"


def test_the_face_cache_keys_by_height() -> None:
    """Two sizes of one card are two entries. A key without the height returns the first bake
    asked for, which is usually the board's -- the bug, wearing the fix's clothes."""
    source = (CLIENT / "cards" / "card_textures.gd").read_text(encoding="utf-8")
    signature = re.search(r"static func face\((.*?)\) -> Texture2D:", source, re.DOTALL)
    assert signature is not None, "CardTextures.face changed shape"
    assert "height" in signature.group(1), "face() no longer takes a height"
    key_line = re.search(r"^\tvar key := (.+)$", source, re.MULTILINE)
    assert key_line is not None, "the cache key is no longer built in one place"
    assert "height" in key_line.group(1), "the cache key ignores the height"
