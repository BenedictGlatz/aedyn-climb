"""The card frame's artwork and the client's copy of its geometry, checked against each other.

`assets/art/frame/frame.png` IS the card's border -- the client pastes it rather than redrawing it.
What the client still draws is the coloured arrow that fills one of the slots the frame reserves, and
to do that it has to know where those slots are. Those positions live in `client/cards/card_layout.gd`
as design-space pixel measurements taken off the PNG.

**Two files describing one thing is exactly the drift this repo keeps paying for**, so this re-derives
the measurements from the artwork and asserts the constants still agree. Re-export the frame with the
slots anywhere else and this fails, instead of the arrows quietly sliding off them.

There is no Godot in CI, so the GDScript is read as text. That is enough: every value checked here is
a plain `const NAME := <number>` and the point is the number, not the code around it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

PIL = pytest.importorskip("PIL.Image", reason="Pillow is a tool dependency")
from PIL import Image  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
FRAME_PATH = REPO_ROOT / "assets" / "art" / "frame" / "frame.png"
LAYOUT_PATH = REPO_ROOT / "client" / "cards" / "card_layout.gd"

#: How far a measurement may sit from the constant. The frame is antialiased artwork, not a diagram:
#: a slot's edge lands within a pixel or two of where it was drawn, and two of the four corner pieces
#: are three pixels off their nominal inset. Tighter than this is measuring the anti-aliasing.
TOLERANCE = 4.0

#: The frame's two greys. The border proper is the darker one; the slots an arrow can fill are drawn
#: a shade lighter, which is what makes them findable at all.
SLOT_MIN_RED = 30
OPAQUE = 200


@pytest.fixture(scope="module")
def constants() -> dict[str, float]:
    """Every `const NAME := <number>` in `card_layout.gd`."""
    text = LAYOUT_PATH.read_text(encoding="utf-8")
    # A trailing `## ...` is allowed: several of these carry their measurement's note on the line.
    found = re.findall(
        r"^const ([A-Z_]+) := (-?[0-9]+(?:\.[0-9]+)?)\s*(?:##.*)?$", text, re.MULTILINE
    )
    return {name: float(value) for name, value in found}


@pytest.fixture(scope="module")
def design(constants: dict[str, float]) -> tuple[int, int]:
    text = LAYOUT_PATH.read_text(encoding="utf-8")
    match = re.search(r"^const DESIGN := Vector2\(([0-9.]+), ([0-9.]+)\)", text, re.MULTILINE)
    assert match, "card_layout.gd has no DESIGN constant"
    return int(float(match.group(1))), int(float(match.group(2)))


@pytest.fixture(scope="module")
def frame() -> Image.Image:
    return Image.open(FRAME_PATH).convert("RGBA")


def _slots(frame: Image.Image) -> list[tuple[int, int, int, int]]:
    """The frame's lighter-grey regions, as bounding boxes. Four corners and four edge bands."""
    width, height = frame.size
    pixels = frame.load()

    def lit(x: int, y: int) -> bool:
        red, _, _, alpha = pixels[x, y]
        return red >= SLOT_MIN_RED and alpha > OPAQUE

    seen: set[tuple[int, int]] = set()
    boxes = []
    for start_x in range(width):
        for start_y in range(height):
            if (start_x, start_y) in seen or not lit(start_x, start_y):
                continue
            stack = [(start_x, start_y)]
            seen.add((start_x, start_y))
            points = []
            while stack:
                x, y = stack.pop()
                points.append((x, y))
                for step_x, step_y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    near = (x + step_x, y + step_y)
                    if (
                        0 <= near[0] < width
                        and 0 <= near[1] < height
                        and near not in seen
                        and lit(*near)
                    ):
                        seen.add(near)
                        stack.append(near)
            if len(points) < 500:
                continue
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            boxes.append((min(xs), min(ys), max(xs), max(ys)))
    return boxes


def test_frame_matches_the_design_space(frame: Image.Image, design: tuple[int, int]) -> None:
    """The artwork is what DESIGN says it is. Everything below is measured in its pixels."""
    assert frame.size == design


def test_border_is_as_thick_as_the_window_says(
    frame: Image.Image, constants: dict[str, float]
) -> None:
    """`WINDOW` is how far in the transparent middle opens, and the card's contents sit inside it."""
    width, height = frame.size
    alpha = frame.split()[3].load()

    def depth_from_top(x: int) -> int:
        return next((y for y in range(height) if alpha[x, y] == 0), height)

    def depth_from_left(y: int) -> int:
        return next((x for x in range(width) if alpha[x, y] == 0), width)

    # Sampled at the middles of the two runs the corner pieces do not reach into.
    assert depth_from_top(width // 4) == pytest.approx(constants["WINDOW"], abs=TOLERANCE)
    assert depth_from_left(height // 4) == pytest.approx(constants["WINDOW"], abs=TOLERANCE)


def test_the_frame_reserves_four_corners_and_four_edge_bands(frame: Image.Image) -> None:
    boxes = _slots(frame)
    square = [b for b in boxes if abs((b[2] - b[0]) - (b[3] - b[1])) <= TOLERANCE]
    assert len(square) == 4, "expected one chamfer per corner"
    assert len(boxes) - len(square) == 4, "expected one arrow band per edge"


def test_corner_chamfers_sit_where_the_constants_say(
    frame: Image.Image, constants: dict[str, float]
) -> None:
    width, height = frame.size
    inset = constants["CHAMFER_INSET"]
    leg = constants["CHAMFER_LEG"]
    square = [b for b in _slots(frame) if abs((b[2] - b[0]) - (b[3] - b[1])) <= TOLERANCE]

    for x0, y0, x1, y1 in square:
        assert (x1 - x0) == pytest.approx(leg, abs=TOLERANCE)
        assert (y1 - y0) == pytest.approx(leg, abs=TOLERANCE)
        # However the corner is oriented, its right angle is `inset` in from the card on both axes.
        assert min(x0, width - 1 - x1) == pytest.approx(inset, abs=TOLERANCE)
        assert min(y0, height - 1 - y1) == pytest.approx(inset, abs=TOLERANCE)


@pytest.mark.parametrize("edge", ["N", "S", "E", "W"])
def test_each_edge_carries_three_slots_at_the_stated_pitch(
    frame: Image.Image, constants: dict[str, float], edge: str
) -> None:
    """Three teeth per edge, evenly spaced and centred on the edge's own midpoint.

    This is the measurement the client cannot get from a fraction of the card's width or height: the
    pitch is the same number of pixels on the short edge and the long one.
    """
    width, height = frame.size
    pixels = frame.load()
    horizontal = edge in ("N", "S")
    span = width if horizontal else height
    depth = int(constants["SLOT_FOOT"]) + TOLERANCE

    def apex(along: int) -> int | None:
        """How far the slot reaches toward the card's edge at this point along it, if at all."""
        best = None
        for into in range(int(depth)):
            x, y = (along, into) if horizontal else (into, along)
            if edge == "S":
                y = height - 1 - y
            if edge == "E":
                x = width - 1 - x
            red, _, _, alpha = pixels[x, y]
            if red >= SLOT_MIN_RED and alpha > OPAQUE:
                best = into if best is None else min(best, into)
        return best

    # The teeth live BETWEEN the corners, so the scan stops where a chamfer starts. Without this the
    # bottom-left chamfer reads as a fourth tooth on the W edge: it is drawn in the same grey, and its
    # right angle sits close enough to the card's edge to clear the apex threshold below by a pixel.
    corner = int(constants["CHAMFER_INSET"] + constants["CHAMFER_LEG"] + TOLERANCE)
    reach = {along: apex(along) for along in range(corner, span - corner)}
    # A tooth's point is where the slot comes closest to the card's edge. The zigzag tapers away to
    # the border line at both ends of the band, so the points are the only places it reaches this far.
    points = [
        along
        for along, into in sorted(reach.items())
        if into is not None and into <= constants["SLOT_APEX"] + TOLERANCE
    ]
    assert points, f"no arrow slots found on the {edge} edge"

    # Group the runs of pixels that make up one point, and take each run's middle.
    apexes = []
    run = [points[0]]
    for along in points[1:]:
        if along - run[-1] <= TOLERANCE:
            run.append(along)
        else:
            apexes.append(sum(run) / len(run))
            run = [along]
    apexes.append(sum(run) / len(run))

    assert len(apexes) == 3, f"the {edge} edge has {len(apexes)} slots, not 3"
    assert apexes[1] == pytest.approx(span / 2.0, abs=TOLERANCE), "the middle slot is off centre"
    assert apexes[1] - apexes[0] == pytest.approx(constants["SLOT_PITCH"], abs=TOLERANCE)
    assert apexes[2] - apexes[1] == pytest.approx(constants["SLOT_PITCH"], abs=TOLERANCE)
