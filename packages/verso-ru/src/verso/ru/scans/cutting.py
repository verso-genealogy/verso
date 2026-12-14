"""The pixel path of a cut: a window of a leaf enlarged and made legible (`zoom`), and the same y-band of a spread's
two leaves laid together (`spread`) — one path, so `verso scans zoom`, `verso scans spread` and a proofsheet's crops
(`verso.ru.proofsheet.cut`) cut the same pixels from the same leaf.

Each takes the page already opened as it is shown (`verso.ru.scans.album.show_page`, the album's quarter turn
applied): a page of a spread with the strip of its facing leaf by the gutter, the leaf marked on it. A window is in
the leaf's fractions and cut from the leaf; one that runs past it (x below 0 or above 1) takes the strip beside it. A
band is the page's whole width, the strip with it. Writing the image is the caller's. Pillow is imported where it is
used.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from verso.core.scans.image import Shown, pil
from verso.core.scans.level import level_crop, turn
from verso.core.scans.look import legible
from verso.core.scans.window import Box

__all__ = ["band_image", "window_image"]

# px of paper between the two leaves of a band.
GAP = 12


def window_image(page: Shown, box: Box, *, angle: float, scale: float, grey: bool, enhance: float) -> Any:
    """The window `box` of `page` — fractions of the leaf turned `angle` degrees counter-clockwise —, enlarged
    `scale` times (LANCZOS) and made legible: greyscale and autocontrast unless `grey` is false, pushed by
    `enhance`. A window within the leaf is cut from the leaf turned whole; one running past it, through the turn's
    matrix from the page as shown (`level_crop`), the strip by the gutter with it."""
    Image, _, _ = pil()
    if 0 <= box.x0 and box.x1 <= 1:
        im = turn(page.leaf(), angle)
        crop = im.crop(box.pixels(im.width, im.height))
    else:
        crop = level_crop(page.image, (box.x0, box.y0, box.x1, box.y1), angle, leaf=(page.left, page.right))
    crop = crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.Resampling.LANCZOS)
    # Greyscale + autocontrast is what makes a faded iron-gall hand legible at this zoom, so it is the DEFAULT of a
    # zoom (unlike `crops`, where the sweep tier keeps colour to tell ink from paper damage).
    return legible(crop, grey=grey, enhance=enhance)


def band_image(pages: Sequence[Shown], y0: float, y1: float, *, scale: float, enhance: float, side: bool,
               grey: bool = True) -> Any:
    """The band `y0`–`y1` (fractions of each leaf's height) of every page of `pages` as shown, its whole width,
    enlarged `scale` times and made legible, stacked top to bottom `GAP` px apart — each followed by its gap — or,
    `side`, laid left to right with `GAP` px between: a row on one is the same record as the row at the same height on
    the other."""
    Image, _, _ = pil()
    halves: list[Any] = []
    for im in (page.image for page in pages):
        crop = im.crop((0, int(im.height * y0), im.width, int(im.height * y1)))
        crop = crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.Resampling.LANCZOS)
        halves.append(legible(crop, grey=grey, enhance=enhance))
    mode = halves[0].mode
    white = 255 if mode == "L" else (255,) * len(mode)
    if side:
        sheet = Image.new(mode, (sum(h.width for h in halves) + GAP * (len(halves) - 1),
                                 max(h.height for h in halves)), white)
        x = 0
        for half in halves:
            sheet.paste(half, (x, 0))
            x += half.width + GAP
        return sheet
    width = max(h.width for h in halves)
    sheet = Image.new(mode, (width, sum(h.height + GAP for h in halves)), white)
    y = 0
    for half in halves:
        sheet.paste(half, (0, y))
        y += half.height + GAP
    return sheet
