"""Many cuts of an album on one image, so one look answers for 20–40 frames at once.

`contact_sheet` stacks strips of equal width top to bottom — the running headers of a run of leaves, to find where
each part begins. `grid_sheets` lays images of any shape in a grid of equal cells, each under its name, paged so no
sheet grows past what one look takes in whole — a proofsheet's crops, seen at once before the page is sent.
`strips_sheet` lays the same region of every frame side by side (a column, left to right) or one above another (a
line, top to bottom), each labelled with the name it is given — «which frame holds двор 45».
A sheet is for FINDING, not reading: the frame it names is read at full size.

Pillow is imported where it is used.
"""
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

__all__ = ["contact_sheet", "fit_width", "grid_sheets", "strips_sheet"]

# px reserved for a strip's label, and between two strips.
LABEL = 28
GAP = 6
# Fonts with Cyrillic, where a system keeps them; Pillow's own when none is there.
_FONTS = ("/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def fit_width(im: Any, width: int) -> Any:
    """`im` scaled to `width`, its proportions kept (LANCZOS)."""
    from PIL import Image
    return im.resize((width, int(im.height * width / im.width)), Image.Resampling.LANCZOS)


def contact_sheet(strips: list[Any], width: int, gap: int = 4) -> Any:
    """`strips` (each `width` wide) one under another on white, `gap` px apart, the last followed by one too."""
    from PIL import Image
    sheet = Image.new("RGB", (width, sum(s.height + gap for s in strips)), "white")
    y = 0
    for strip in strips:
        sheet.paste(strip, (0, y))
        y += strip.height + gap
    return sheet


def label_font() -> Any:
    """A font for the labels: Arial or DejaVu Sans where the system has one, else Pillow's own."""
    from PIL import ImageFont
    for name in _FONTS:
        if Path(name).exists():
            return ImageFont.truetype(name, 20)
    return ImageFont.load_default()


def strips_sheet(strips: list[tuple[str, Any]], column: bool, size: int) -> Any:
    """The labelled strips on one image: a `column` scaled to `size` px high and laid left to right, else each
    scaled to `size` px wide and stacked top to bottom; each label in red above its strip."""
    from PIL import Image, ImageDraw
    f = label_font()
    scaled = []
    for label, im in strips:
        if column:  # equal height, laid left to right
            im = im.resize((max(1, round(im.width * size / im.height)), size))
        else:  # equal width, stacked top to bottom
            im = im.resize((size, max(1, round(im.height * size / im.width))))
        scaled.append((label, im))
    if column:
        width = sum(max(im.width, 60) for _, im in scaled) + GAP * (len(scaled) - 1)
        out = Image.new("RGB", (width, size + LABEL), "white")
        x = 0
        for label, im in scaled:
            ImageDraw.Draw(out).text((x + 2, 2), label, fill="red", font=f)
            out.paste(im, (x, LABEL))
            x += max(im.width, 60) + GAP
    else:
        height = sum(im.height + LABEL for _, im in scaled) + GAP * (len(scaled) - 1)
        out = Image.new("RGB", (size, height), "white")
        y = 0
        for label, im in scaled:
            ImageDraw.Draw(out).text((2, y + 2), label, fill="red", font=f)
            out.paste(im, (0, y + LABEL))
            y += im.height + LABEL + GAP
    return out


def grid_sheets(images: Sequence[tuple[str, Any]], cell: int = 380, columns: int = 4, limit: int = 1568) -> list[Any]:
    """`images` — (name, image) — each fit into a `cell` × `cell` px cell with its name in red above it, `columns`
    to a row, `GAP` px apart, on as many sheets as it takes for none to exceed `limit` px on a side (a wider or taller
    sheet is downsampled past reading by the eye it is for). A sheet is as wide as the row it holds."""
    from PIL import Image, ImageDraw
    if cell < 1 or columns < 1 or cell + LABEL > limit:
        raise ValueError(f"a {cell} px cell under a {LABEL} px label does not fit a {limit} px sheet")
    if not images:
        return []
    f = label_font()
    across = max(1, min(columns, (limit + GAP) // (cell + GAP)))
    down = max(1, (limit + GAP) // (LABEL + cell + GAP))
    per_sheet = across * down
    sheets: list[Any] = []
    for start in range(0, len(images), per_sheet):
        chunk = images[start:start + per_sheet]
        wide = min(across, len(chunk))
        rows = -(-len(chunk) // across)
        sheet = Image.new("RGB", (wide * cell + (wide - 1) * GAP, rows * (LABEL + cell) + (rows - 1) * GAP), "white")
        draw = ImageDraw.Draw(sheet)
        for k, (label, im) in enumerate(chunk):
            x, y = (k % across) * (cell + GAP), (k // across) * (LABEL + cell + GAP)
            fit = min(cell / im.width, cell / im.height)
            size = (max(1, round(im.width * fit)), max(1, round(im.height * fit)))
            thumb = im.resize(size, Image.Resampling.LANCZOS)
            draw.text((x + 2, y + 2), label, fill="red", font=f)
            sheet.paste(thumb, (x, y + LABEL))
        sheets.append(sheet)
    return sheets
