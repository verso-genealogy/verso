"""`zoom` in two steps (`verso.ru.scans.cli.zoom.locate`, `cut`): what a caller with a window of its own — the review
page's `verso-scans zoom --record` — hands `cut` is cut, written and said as `--box` is, and at the turn it gives."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import pytest

pytest.importorskip("PIL")

from tests.scans_album import draw_album
from verso.core.scans.level import turn
from verso.ru.scans.album import open_page
from verso.ru.scans.cli import zoom

BOX = [0.1, 0.2, 0.6, 0.5]


def _args(directory: Path, *flags: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    zoom.add_arguments(parser)
    return parser.parse_args([str(directory), "--scale", "2", *flags])


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    draw_album(tmp_path)
    monkeypatch.chdir(tmp_path)          # the faded album's stanza names its village relative, as an export writes it
    return tmp_path


def test_a_window_handed_to_cut_is_cut_as_box_is(root: Path, capsys: pytest.CaptureFixture[str]):
    album = root / "faded"
    assert zoom.run(_args(album, "--folio", "1об", "--box", *map(str, BOX), "--out", str(root / "box.jpg"))) == 0
    said_box = capsys.readouterr().out
    args = _args(album, "--folio", "1об", "--out", str(root / "cut.jpg"))
    target = zoom.locate(args)
    assert (target.page.label, target.title, target.enhance, target.from_stanza) == ("1об", "Собакевичи 1901", 1.7, True)
    window = zoom.cut(args, target, box=BOX)
    assert (window.x0, window.y0, window.x1, window.y1) == tuple(BOX)
    assert _sha(root / "cut.jpg") == _sha(root / "box.jpg")
    assert capsys.readouterr().out == said_box.replace(str(root / "box.jpg"), str(root / "cut.jpg"))


def test_a_window_handed_to_cut_wins_over_box_and_is_cut_at_its_turn(root: Path):
    from PIL import Image
    album = root / "album"
    args = _args(album, "--folio", "1", "--box", "0.0", "0.0", "1.0", "1.0", "--colour", "--out", str(root / "t.jpg"))
    target = zoom.locate(args)
    zoom.cut(args, target, box=BOX, angle=3.0)
    page = turn(open_page(album, target.page, 180), 3.0)            # the album's stanza turns its leaf 1 by 180
    w, h = page.size
    with Image.open(root / "t.jpg") as cut:
        expected = (round((int(w * 0.6) - int(w * 0.1)) * 2), round((int(h * 0.5) - int(h * 0.2)) * 2))
        assert abs(cut.width - expected[0]) <= 2 and abs(cut.height - expected[1]) <= 2


def test_locate_says_how_a_page_is_written(root: Path):
    with pytest.raises(SystemExit, match="An об page is written"):
        zoom.locate(_args(root / "album", "--folio", "9"))


def test_a_window_past_the_leaf_of_a_spread_takes_the_strip_by_its_gutter(root: Path):
    """л. 3 is the right page of the spread `0005_(2об-3).jpg`: a window from x -0.08 runs past its leaf onto the facing
    leaf's strip, which the page is shown with; inside the leaf it is the same window as ever."""
    from PIL import Image

    from verso.ru.scans.album import show_page
    album = root / "album"
    inside, past = root / "inside.jpg", root / "past.jpg"
    for out, box in ((inside, ["0.0", "0.2", "0.5", "0.4"]), (past, ["-0.08", "0.2", "0.5", "0.4"])):
        assert zoom.run(_args(album, "--folio", "3", "--scale", "1", "--colour", "--box", *box, "--out", str(out))) == 0
    target = zoom.locate(_args(album, "--folio", "3"))
    shown = show_page(album, target.page)
    leaf = open_page(album, target.page)
    assert shown.left > int(leaf.width * 0.08)                     # the strip is there to take
    with Image.open(inside) as a, Image.open(past) as b:
        assert a.width == int(leaf.width * 0.5)
        assert b.width == int(leaf.width * 0.5) - int(leaf.width * -0.08)
        assert b.height == a.height


def test_a_window_inside_the_leaf_cuts_the_old_bytes_and_one_past_it_the_frame_s_own_strip(root: Path):
    """`window_image` on the page as shown: a window inside the leaf is the leaf's window turned whole, byte for byte
    what it was cut from `open_page`; one past it is the frame's own pixels beside the leaf."""
    from verso.core.scans.look import legible
    from verso.core.scans.window import Box
    from verso.ru.scans import cutting
    from verso.ru.scans.album import show_page
    album = root / "album"
    page = zoom.locate(_args(album, "--folio", "3")).page
    shown, leaf = show_page(album, page), open_page(album, page)
    for box in (Box(0.1, 0.2, 0.6, 0.5), Box(0.0, 0.2, 1.0, 0.5)):
        for angle in (0.0, 2.0):
            turned = turn(leaf, angle)
            old = turned.crop(box.pixels(*turned.size))       # the window as it was cut from `open_page`
            now = cutting.window_image(shown, box, angle=angle, scale=1.0, grey=False, enhance=1.0)
            assert now.tobytes() == legible(old, grey=False, enhance=1.0).tobytes()
    strip = cutting.window_image(shown, Box(-0.05, 0.2, 0.3, 0.5), angle=0.0, scale=1.0, grey=False, enhance=1.0)
    x = shown.left + int(leaf.width * -0.05)
    frame_strip = shown.image.crop((x, int(leaf.height * 0.2), x + 4, int(leaf.height * 0.5)))
    assert strip.crop((0, 0, 4, strip.height)).tobytes() == frame_strip.tobytes()


def test_a_slanted_window_past_the_leaf_keeps_its_strip(root: Path, capsys: pytest.CaptureFixture[str]):
    album = root / "album"
    assert zoom.run(_args(album, "--folio", "3", "--box", "-0.08", "0.2", "0.5", "0.4", "--angle", "1",
                          "--out", str(root / "s.jpg"))) == 0
    said = capsys.readouterr().out
    assert "x -0.0" in said, said


def leaf_only(leaf: object) -> object:
    """The leaf alone as a page as shown: no strip on either side."""
    from verso.core.scans.image import Shown
    return Shown(leaf, 0, leaf.width)  # type: ignore[attr-defined]
