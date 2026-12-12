"""verso.core.scans.sheets — many cuts of an album on one image."""
from __future__ import annotations

import pytest

pytest.importorskip("PIL")

from PIL import Image

from verso.core.scans.sheets import GAP, LABEL, contact_sheet, fit_width, strips_sheet


def test_a_contact_sheet_stacks_its_strips_a_gap_apart():
    strips = [Image.new("RGB", (100, 10), "black"), Image.new("RGB", (100, 20), "black")]
    sheet = contact_sheet(strips, 100)
    assert sheet.size == (100, 38)
    assert sheet.getpixel((5, 12)) == (255, 255, 255)         # the gap
    assert sheet.getpixel((5, 15)) == (0, 0, 0)


def test_fit_width_keeps_the_proportions():
    assert fit_width(Image.new("RGB", (200, 50)), 760).size == (760, 190)


def test_columns_lie_side_by_side_and_lines_stack():
    tall, wide = Image.new("RGB", (20, 100)), Image.new("RGB", (100, 20))
    assert strips_sheet([("a", tall), ("b", tall)], True, 200).size == (60 * 2 + GAP, 200 + LABEL)
    assert strips_sheet([("a", wide), ("b", wide)], False, 300).size == (300, 2 * (60 + LABEL) + GAP)


def test_grid_sheets(monkeypatch: pytest.MonkeyPatch):
    """30 images of mixed shapes, each in a 380 px cell under its name, 4 a row: paged so no sheet is over 1568 px
    a side, every name drawn once and on one sheet."""
    from PIL import ImageDraw

    from verso.core.scans.sheets import grid_sheets

    drawn: list[str] = []
    text = ImageDraw.ImageDraw.text

    def record(self: ImageDraw.ImageDraw, xy: object, label: str, *args: object, **kwargs: object) -> None:
        drawn.append(label)
        text(self, xy, label, *args, **kwargs)  # pyright: ignore[reportArgumentType]

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", record)
    shapes = [(2400, 300), (300, 2000), (500, 500), (40, 30), (1100, 1500)]
    images = [(f"q{i:02d}-01-{i}ob.jpg", Image.new("L" if i % 2 else "RGB", shapes[i % len(shapes)], 128))
              for i in range(30)]
    sheets = grid_sheets(images)
    assert len(sheets) > 1
    assert all(max(sheet.size) <= 1568 for sheet in sheets)
    assert sorted(drawn) == sorted(name for name, _ in images)
    assert sheets[0].width <= 4 * 380 + 3 * GAP


def test_grid_sheets_of_a_few_is_as_wide_as_they_are():
    from verso.core.scans.sheets import grid_sheets

    sheets = grid_sheets([("a", Image.new("RGB", (100, 50))), ("b", Image.new("RGB", (50, 100)))])
    assert len(sheets) == 1
    assert sheets[0].size == (2 * 380 + GAP, LABEL + 380)
    assert grid_sheets([]) == []


def test_grid_sheets_refuses_a_cell_the_sheet_cannot_hold():
    from verso.core.scans.sheets import grid_sheets

    with pytest.raises(ValueError):
        grid_sheets([("a", Image.new("RGB", (10, 10)))], cell=1560, limit=1568)
