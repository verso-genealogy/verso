"""A crop window in fractions of the leaf — what every window of the scan tools is, whatever the book.

A fraction, not a pixel: the frames of one дело drift by a few pixels in size, and a window measured on one leaf
lands on the next only in fractions.
"""
from __future__ import annotations

from dataclasses import dataclass

__all__ = ["FULL_WIDTH", "SPILL", "Box", "within"]

FULL_WIDTH = (0.0, 1.0)

# How far past its leaf a window may run across, in fractions of the leaf's width: a page of a spread is shown with a
# strip of the facing leaf by the gutter (`verso.core.scans.image.SPREAD_SHOWN`, about 0.094 of a leaf), and a window
# drawn over that strip lies below 0 (a right-hand page) or above 1 (a left-hand one). The range is checked either side
# and on any page, which knows no gutter; what a window takes where there is no strip is paper white. Height has none.
SPILL = 0.1


def within(x0: float, y0: float, x1: float, y1: float) -> bool:
    """Whether a window is one a page can hold: x0 < x1 and y0 < y1, y within [0, 1], x within [-SPILL, 1 + SPILL]."""
    return -SPILL <= x0 < x1 <= 1 + SPILL and 0 <= y0 < y1 <= 1


@dataclass(frozen=True)
class Box:
    """A crop window in leaf fractions, x0 < x1 and y0 < y1: y within [0, 1], x within [0, 1] or running `SPILL`
    past it onto the strip a page of a spread is shown with (`within`)."""
    x0: float
    y0: float
    x1: float
    y1: float

    def pixels(self, width: int, height: int) -> tuple[int, int, int, int]:
        return (int(width * self.x0), int(height * self.y0),
                int(width * self.x1), int(height * self.y1))

    def turned(self, turn: int) -> Box:
        """This window on its sheet turned `turn` degrees counter-clockwise, a multiple of 90."""
        box = self
        for _ in range((turn % 360) // 90):
            box = Box(box.y0, 1 - box.x1, box.y1, 1 - box.x0)
        return box

    def __str__(self) -> str:
        return f"x {self.x0:g}–{self.x1:g}, y {self.y0:g}–{self.y1:g}"
