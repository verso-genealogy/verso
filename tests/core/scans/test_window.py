"""verso.core.scans.window — a crop window in fractions of the leaf."""
from __future__ import annotations

from verso.core.scans.window import FULL_WIDTH, Box


def test_a_box_is_pixels_of_any_frame():
    box = Box(0.1, 0.25, 0.5, 0.75)
    assert box.pixels(1000, 800) == (100, 200, 500, 600)
    assert box.pixels(999, 801) == (99, 200, 499, 600)        # truncated, as every cut has always been


def test_a_box_says_itself_in_fractions():
    assert str(Box(0.0, 0.17, 1.0, 1.0)) == "x 0–1, y 0.17–1"


def test_the_full_width_is_the_leaf():
    assert FULL_WIDTH == (0.0, 1.0)


def test_a_window_may_run_past_its_leaf_across_but_not_down():
    from verso.core.scans.window import SPILL, within
    assert within(0.0, 0.0, 1.0, 1.0)
    assert within(-SPILL, 0.2, 0.3, 0.4) and within(0.7, 0.2, 1 + SPILL, 0.4)
    assert not within(-SPILL - 0.01, 0.2, 0.3, 0.4) and not within(0.7, 0.2, 1 + SPILL + 0.01, 0.4)
    assert not within(0.1, -0.01, 0.3, 0.4) and not within(0.1, 0.2, 0.3, 1.01)
    assert not within(0.3, 0.2, 0.1, 0.4) and not within(0.1, 0.4, 0.3, 0.2)


def test_a_window_turns_with_its_sheet():
    box = Box(0.1, 0.2, 0.4, 0.3)
    assert box.turned(0) == box and box.turned(360) == box
    turned = box.turned(90)                                          # counter-clockwise: the top edge goes left
    assert (turned.x0, turned.y0, turned.x1, turned.y1) == (0.2, 0.6, 0.3, 0.9)
    back = turned.turned(-90)
    assert max(abs(a - b) for a, b in zip((back.x0, back.y0, back.x1, back.y1), (0.1, 0.2, 0.4, 0.3), strict=True)) < 1e-9
