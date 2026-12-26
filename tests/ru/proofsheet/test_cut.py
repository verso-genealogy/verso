"""Cutting a proofsheet's crops and building its page (`verso.ru.proofsheet.cut`, `verso scans proofsheet build`):
every crop through the scan tools' own pixel path (`verso.ru.scans.cutting`), the R9 width cap, the page's marks,
the files of the build and the rule that a rebuild clears only its own directory — all on invented albums."""
from __future__ import annotations

import argparse
import re
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("PIL")

from PIL import Image, ImageChops, ImageStat

from tests.ru.proofsheet.fixture import SOB_ALBUM, SOB_BIRTHS, World, sob_world
from verso.core.proofsheet.spec import Crop, Spec, parse_spec
from verso.core.scans import stanza
from verso.core.scans.cli import main
from verso.core.scans.image import show_half
from verso.core.scans.level import carry
from verso.core.scans.look import legible
from verso.core.scans.window import Box
from verso.ru.proofsheet import cut as cutmod
from verso.ru.proofsheet.cut import MARKER, OutRefused, build, cut, file_name
from verso.ru.proofsheet.kinds import CROP_KINDS
from verso.ru.proofsheet.plan import Context, CropPlan, plan
from verso.ru.proofsheet.records import RecordIndex
from verso.ru.scans import cutting
from verso.ru.scans.cli import zoom

REMEMBER_HINT = "remember '{album}' {folio} ч{part} №{record}{gender} [{box}]"
WINDOW_M3 = f'''[[album."{SOB_ALBUM}".box]]
folio = "2об"
part = 1
record = 3
gender = "м"
box = [0.05, 0.4, 0.95, 0.55]
'''
RECORDS = {f"{SOB_BIRTHS}/m3": "2об", f"{SOB_BIRTHS}/m5": "2об"}


def spec_text(crops: str, *, notes: str = "", facts: str = "", rev: int = 1) -> str:
    return f'''
schema = "proofsheet-v1"
id = "toy-1901"
rev = {rev}
title = "t"
date = "2026-12-08"
{notes}
[[question]]
id = "q1"
kind = "fold"
title = "t"
ask = "a"
pro = "p"
none_found = true
{facts}
{crops}
'''


def spec_of(crops: str, **kwargs: Any) -> Spec:
    spec, findings = parse_spec(tomllib.loads(spec_text(crops, **kwargs)), CROP_KINDS)
    assert spec is not None, findings
    return spec


def source_of(tmp: Path, spec: Spec) -> Path:
    """The spec's file, as `build` copies it: the TOML it was parsed from, rewritten by its raw values."""
    import json
    path = tmp / "spec-source.toml"
    path.write_text(json.dumps(spec.raw, ensure_ascii=False), encoding="utf-8")   # any bytes do: they are copied
    return path


def ctx_of(world: World) -> Context:
    return Context(village=world.village, stanzas=stanza.load(world.village / "scans.toml"), frames=world.frames,
                   records=RecordIndex.load(world.records, world.village.name), remember_hint=REMEMBER_HINT)


def one_plan(spec: Spec, ctx: Context) -> CropPlan:
    [one], refusals, _ = plan(spec, ctx)
    assert refusals == []
    return one


def test_box_crop_equals_zoom_box(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A `box` crop at zoom 2 and `verso scans zoom --box … --scale 2` on the same leaf are the same pixels: both
    cut through `cutting.window_image`, with the enhance the village's durable stanza declares."""
    world = sob_world(tmp_path, "enhance = 1.7\n", records=RECORDS)       # still the album's table: its enhance
    box = [0.1, 0.2, 0.6, 0.5]
    spec = spec_of(f'[[question.crop]]\nkind = "box"\nalbum = "{SOB_ALBUM}"\nfolio = "1об"\nbox = {box}\nzoom = 2\n'
                   'caption = "c"\n')
    ours = cut(one_plan(spec, ctx_of(world)), ctx_of(world))

    seen: list[tuple[Any, dict[str, Any]]] = []
    real: Callable[..., Any] = cutting.window_image

    def spy(*args: Any, **kwargs: Any) -> Any:
        image = real(*args, **kwargs)
        seen.append((image, kwargs))
        return image

    monkeypatch.setattr(cutting, "window_image", spy)
    parser = argparse.ArgumentParser()
    zoom.add_arguments(parser)
    zoom.run(parser.parse_args([str(world.frames / SOB_ALBUM), "--folio", "1об", "--box", *map(str, box),
                                "--scale", "2", "--village", str(world.village), "--out", str(tmp_path / "z.jpg")]))
    [(theirs, kwargs)] = seen
    assert kwargs["enhance"] == 1.7
    assert (ours.mode, ours.size) == (theirs.mode, theirs.size)
    assert ours.tobytes() == theirs.tobytes()


def _plan(owner: str, index: int, folios: tuple[str, ...]) -> CropPlan:
    return CropPlan(owner=owner, index=index, crop=Crop(kind="record", caption="c"), album=SOB_ALBUM, folios=folios,
                    box=Box(0, 0, 1, 1), angle=0.0, source="remembered", scale=2.5)


def test_file_names_are_ascii():
    assert file_name(_plan("q2", 3, ("41об",))) == "q02-03-41ob.jpg"
    assert file_name(_plan("n1", 1, ("кадр7",))) == "n01-01-frame7.jpg"
    assert file_name(_plan("q1", 2, ("2об", "3"))) == "q01-02-2ob-3.jpg"
    assert file_name(_plan("q7", 1, ("12 об", "13а"))) == "q07-01-12ob-13.jpg"
    # the question's place in the spec, not its id; a `more` block's images go on after the question's own
    assert file_name(_plan("q12", 1, ("41об",)), place=3) == "q03-01-41ob.jpg"
    assert file_name(_plan("q1.more1", 1, ("41об",)), place=1, before=2) == "q01-03-41ob.jpg"


def test_width_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    world = sob_world(tmp_path, records=RECORDS)
    spec = spec_of(f'[[question.crop]]\nkind = "box"\nalbum = "{SOB_ALBUM}"\nfolio = "2"\nbox = [0, 0, 1, 1]\n'
                   'zoom = 9\ncaption = "c"\n')
    plan_ = one_plan(spec, ctx_of(world))
    assert cut(plan_, ctx_of(world)).width == 2400
    seen: list[float] = []
    real: Callable[..., Any] = cutting.window_image

    def spy(*args: Any, **kwargs: Any) -> Any:
        seen.append(kwargs["scale"])
        image = real(*args, **kwargs)
        assert image.width <= 2400                                          # no giant cut scaled down after
        return image

    monkeypatch.setattr(cutting, "window_image", spy)
    result = build(spec, ctx_of(world), tmp_path / "out", source=source_of(tmp_path, spec))
    assert seen and all(scale < 9 for scale in seen)
    [crop] = (tmp_path / "out" / "crops").iterdir()
    with Image.open(crop) as im:
        assert im.width == 2400
    assert "5400" in result.manifest and "2400" in result.manifest


def test_marks_drawn_in_role_colours(tmp_path: Path):
    world = sob_world(tmp_path, WINDOW_M3, records=RECORDS)
    spec = spec_of(f'''[[question.crop]]
kind = "page"
album = "{SOB_ALBUM}"
folio = "2об"
caption = "c"
marks = [{{ box = [0.1, 0.2, 0.9, 0.3], role = "current" }}, {{ record = "{SOB_BIRTHS}/m3", role = "proposed" }}]
''')
    plan_ = one_plan(spec, ctx_of(world))
    page = cut(plan_, ctx_of(world))
    assert page.width == 1100 and page.mode == "RGB"

    def near(pixel: tuple[int, ...], colour: tuple[int, int, int]) -> bool:
        return all(abs(a - b) <= 40 for a, b in zip(pixel, colour, strict=True))

    w, h = page.size
    assert near(page.getpixel((w // 2, int(h * 0.2) + 1)), (0xC0, 0x1E, 0x1E))
    assert near(page.getpixel((w // 2, int(h * 0.4) + 1)), (0x14, 0x8C, 0x28))
    build(spec, ctx_of(world), tmp_path / "out", source=source_of(tmp_path, spec))
    with Image.open(tmp_path / "out" / "crops" / "q01-01-2ob.jpg") as saved:
        assert near(saved.convert("RGB").getpixel((w // 2, int(h * 0.2) + 1)), (0xC0, 0x1E, 0x1E))  # type: ignore[arg-type]


EVERYTHING = f'''
[[question.crop]]
kind = "record"
record = "{SOB_BIRTHS}/m3"
caption = "№ 3"
[[question.crop]]
kind = "record"
record = "{SOB_BIRTHS}/m5"
row = [2, 4]
caption = "№ 5"
[[question.crop]]
kind = "spread"
record = "{SOB_BIRTHS}/m3"
layout = "side"
caption = "разворот"
[[question.crop]]
kind = "column"
album = "{SOB_ALBUM}"
folio = "1об"
part = 1
col = "name"
caption = "колонка"
collapsed = true
[[question.more]]
summary = "ещё"
[[question.more.crop]]
kind = "box"
album = "{SOB_ALBUM}"
folio = "1"
box = [0.1, 0.1, 0.5, 0.3]
caption = "лист 1"
'''
NOTE = f'''
[[note]]
title = "n"
text = "t"
[[note.crop]]
kind = "page"
album = "{SOB_ALBUM}"
folio = "2"
caption = "лист 2"
'''
FACTS = f'''
[[question.fact]]
label = "Записи"
quote = ["{SOB_BIRTHS}/m3"]
'''


def write_spec(world: World, crops: str, **kwargs: Any) -> Path:
    path = world.village / "proofsheets" / "toy-1901" / "spec.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(spec_text(crops, **kwargs), encoding="utf-8")
    return path


def run_build(world: World, spec: Path, out: Path) -> int:
    return main(["proofsheet", "build", str(spec), "--frames", str(world.frames), "--out", str(out),
                 "--remember-hint", REMEMBER_HINT])


def test_build_writes_everything(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    world = sob_world(tmp_path, WINDOW_M3, records=RECORDS)
    spec = write_spec(world, EVERYTHING, notes=NOTE, facts=FACTS)
    out = tmp_path / "out"
    assert run_build(world, spec, out) == 0
    printed = capsys.readouterr().out

    assert {p.name for p in out.iterdir()} >= {"index.html", "spec.toml", MARKER, "manifest.txt", "crops",
                                                "contact-1.jpg"}
    assert (out / "spec.toml").read_bytes() == spec.read_bytes()
    crops = sorted(p.name for p in (out / "crops").iterdir())
    assert crops == ["n01-01-2.jpg", "q01-01-2ob.jpg", "q01-02-2ob.jpg", "q01-03-2ob-3.jpg", "q01-04-1ob.jpg",
                     "q01-05-1.jpg"]
    manifest = (out / "manifest.txt").read_text(encoding="utf-8")
    assert all(name in manifest for name in crops)
    assert re.search(rf"^q1  #1  record  {re.escape(SOB_BIRTHS)}/m3  «{SOB_ALBUM}»  л\. 2об  remembered piece 1  "
                     r"\d+×\d+  q01-01-2ob\.jpg$", manifest, re.MULTILINE), manifest
    assert re.search(r"^q1  #2  record  .*/m5  .*  row-guess  \d+×\d+  q01-02-2ob\.jpg\n    .*"
                     + re.escape(f"remember '{SOB_ALBUM}' 2об ч1 №5м"), manifest, re.MULTILINE), manifest
    assert re.search(r"^q1\.more1  #5  box  —  .*  q01-05-1\.jpg$", manifest, re.MULTILINE), manifest
    assert manifest in printed
    assert f"{out / 'index.html'}" in printed

    contacts = sorted(out.glob("contact-*.jpg"))
    for sheet in contacts:
        with Image.open(sheet) as im:
            assert max(im.size) <= 1568
            assert f"{sheet}: {im.width}×{im.height}" in printed

    page = (out / "index.html").read_text(encoding="utf-8")
    assert sorted(set(re.findall(r'src="crops/([^"]+)"', page))) == crops
    assert "№ 3" in page and "Рождение 1901" in page


def test_rebuild_clears_only_its_own_directory(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    world = sob_world(tmp_path, WINDOW_M3, records=RECORDS)
    out = tmp_path / "out"
    spec = write_spec(world, EVERYTHING, notes=NOTE)
    assert run_build(world, spec, out) == 0
    assert (out / "crops" / "n01-01-2.jpg").exists()
    (out / "contact-9.jpg").write_bytes(b"old")
    spec.write_text(spec_text(EVERYTHING, rev=2), encoding="utf-8")         # the note gone
    assert run_build(world, spec, out) == 0
    assert not (out / "crops" / "n01-01-2.jpg").exists()
    assert not (out / "contact-9.jpg").exists()
    assert (out / "crops" / "q01-01-2ob.jpg").exists()
    assert (out / "spec.toml").read_bytes() == spec.read_bytes()

    foreign = tmp_path / "foreign"
    foreign.mkdir()
    (foreign / "keep.txt").write_text("mine", encoding="utf-8")
    capsys.readouterr()
    assert run_build(world, spec, foreign) == 1
    assert str(foreign) in capsys.readouterr().err
    assert sorted(p.name for p in foreign.iterdir()) == ["keep.txt"]
    assert (foreign / "keep.txt").read_text(encoding="utf-8") == "mine"
    with pytest.raises(OutRefused):
        build(spec_of(EVERYTHING), ctx_of(world), foreign, source=spec)

    empty = tmp_path / "empty"
    empty.mkdir()
    assert run_build(world, spec, empty) == 0


def test_build_refuses_on_check_refusals(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    world = sob_world(tmp_path, records=RECORDS)                          # no window of № 3: C5
    spec = write_spec(world, f'[[question.crop]]\nkind = "record"\nrecord = "{SOB_BIRTHS}/m3"\ncaption = "c"\n')
    out = tmp_path / "out"
    assert run_build(world, spec, out) == 1
    assert "C5 q1.crop[1]: " in capsys.readouterr().out
    assert not out.exists()


def test_manifest_names_the_piece_of_each_window(tmp_path: Path):
    second = WINDOW_M3.replace('folio = "2об"', 'folio = "3"').replace("0.4, 0.95, 0.55", "0.1, 0.95, 0.2")
    world = sob_world(tmp_path, WINDOW_M3 + "\n" + second, records=RECORDS)
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{SOB_BIRTHS}/m3"\ncaption = "c"\n')
    result = build(spec, ctx_of(world), tmp_path / "out", source=source_of(tmp_path, spec))
    assert "remembered piece 1" in result.manifest and "remembered piece 2" in result.manifest
    assert [i.file for i in result.images["q1"]] == ["crops/q01-01-2ob.jpg", "crops/q01-02-3.jpg"]
    assert cutmod.QUALITY == 88


ANGLED = f'''[[album."{SOB_ALBUM}".box]]
folio = "2об"
part = 1
record = 3
gender = "м"
angle = 6.0
box = [0.1, 0.3, 0.9, 0.45]
'''


def test_an_angled_window_s_mark_is_carried_onto_the_leaf(tmp_path: Path):
    """A window remembered at a turn is fractions of the turned leaf: its mark is drawn where `carry` takes it on
    the leaf as it lies, not at the same fractions."""
    world = sob_world(tmp_path, ANGLED, records=RECORDS)
    spec = spec_of(f'[[question.crop]]\nkind = "page"\nalbum = "{SOB_ALBUM}"\nfolio = "2об"\ncaption = "c"\n'
                   f'marks = [{{ record = "{SOB_BIRTHS}/m3", role = "current" }}]\n')
    plan_ = one_plan(spec, ctx_of(world))
    assert plan_.marks == ((Box(0.1, 0.3, 0.9, 0.45), "current", 6.0, ""),)
    leaf = plan_.pages[0]
    from verso.ru.scans.album import open_page
    w0, h0 = open_page(world.frames / SOB_ALBUM, leaf).size
    x0, y0, x1, _ = carry((0.1, 0.3, 0.9, 0.45), w0, h0, 6.0, 0.0)
    assert abs(y0 - 0.3) > 0.005                                            # the turn moves it
    page = cut(plan_, ctx_of(world))
    w, h = page.size
    red = (0xC0, 0x1E, 0x1E)
    mid = int(w * (x0 + x1) / 2)
    assert all(abs(a - b) <= 40 for a, b in zip(page.getpixel((mid, int(h * y0) + 1)), red, strict=True))
    assert not all(abs(a - b) <= 40 for a, b in zip(page.getpixel((mid, int(h * 0.3) + 1)), red, strict=True))


def test_a_frame_that_does_not_read_leaves_the_build_as_it_was(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    world = sob_world(tmp_path, WINDOW_M3, records=RECORDS)
    spec = write_spec(world, EVERYTHING, notes=NOTE)
    out = tmp_path / "out"
    assert run_build(world, spec, out) == 0
    before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    (world.frames / SOB_ALBUM / "0002_1.jpg").write_bytes(b"not a jpeg")    # leaf 1: the `more` box
    spec.write_text(spec_text(EVERYTHING, rev=2), encoding="utf-8")
    capsys.readouterr()
    assert run_build(world, spec, out) == 2
    assert "q1.more[1].crop[1]" in capsys.readouterr().err
    assert {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()} == before


def test_an_unknown_source_is_refused(tmp_path: Path):
    from dataclasses import replace

    world = sob_world(tmp_path, records=RECORDS)
    spec = spec_of(f'[[question.crop]]\nkind = "box"\nalbum = "{SOB_ALBUM}"\nfolio = "2"\nbox = [0, 0, 1, 1]\n'
                   'caption = "c"\n')
    plan_ = one_plan(spec, ctx_of(world))
    with pytest.raises(ValueError, match="unknown source"):
        cut(replace(plan_, source="file"), ctx_of(world))


def test_a_build_of_the_builds_own_spec_toml_is_taken(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    world = sob_world(tmp_path, WINDOW_M3, records=RECORDS)
    spec = write_spec(world, EVERYTHING, notes=NOTE)
    out = tmp_path / "out"
    assert run_build(world, spec, out) == 0
    capsys.readouterr()
    assert main(["proofsheet", "build", str(out / "spec.toml"), "--village", str(world.village), "--frames",
                 str(world.frames), "--out", str(out), "--remember-hint", REMEMBER_HINT]) == 0, capsys.readouterr().err
    assert (out / "spec.toml").read_bytes() == spec.read_bytes()


def test_an_out_under_a_file_exits_2_and_a_colour_crop_of_an_rgba_frame_is_cut(tmp_path: Path,
                                                                                 capsys: pytest.CaptureFixture[str]):
    world = sob_world(tmp_path, WINDOW_M3, records=RECORDS)
    spec = write_spec(world, EVERYTHING)
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    assert run_build(world, spec, blocker / "out") == 2
    err = capsys.readouterr().err
    assert str(blocker / "out") in err and "Traceback" not in err
    for frame in (world.frames / SOB_ALBUM).glob("*_1об.jpg"):       # leaf 1об, the colour crop's, as an RGBA PNG
        Image.open(frame).convert("RGBA").save(frame.with_suffix(".png"))
        frame.unlink()
    colour = EVERYTHING.replace('caption = "колонка"', 'caption = "колонка"\ncolour = true')
    spec = write_spec(world, colour)
    out = tmp_path / "out"
    assert run_build(world, spec, out) == 0, capsys.readouterr().err


def test_a_page_of_a_spread_is_drawn_whole_with_its_marks_where_they_lie_on_the_leaf():
    """A proofsheet's page is the page as shown — the right page of a spread with the strip of its facing leaf by the
    gutter — and a mark in the leaf's fractions is drawn on the leaf, not on the strip."""
    frame = Image.new("RGB", (1000, 400), "white")
    shown = show_half(frame, "R")
    page = cutmod._page(shown, [(Box(0.0, 0.25, 0.5, 0.75), "current", 0.0)],  # pyright: ignore[reportPrivateUsage]
                        grey=False, enhance=1.0)
    assert page.width == cutmod.PAGE_WIDTH
    scale = page.width / shown.image.width
    red = [x for x in range(page.width) if page.getpixel((x, page.height // 2)) != (255, 255, 255)]
    assert red, "the mark is drawn"
    assert abs(red[0] - shown.left * scale) <= 1                    # its left side on the leaf's edge, past the strip
    assert abs(red[-1] - (shown.left + shown.width * 0.5) * scale) <= 1


# ---------------------------------------------------------------------- a window of the whole frame (`on = "frame"`)

SPREAD_FRAME = "0005_(2об-3).jpg"
RECORD_M3 = f'[[question.crop]]\nkind = "record"\nrecord = "{SOB_BIRTHS}/m3"\nzoom = 1\ncolour = true\ncaption = "c"\n'


def on_frame(folio: str, box: Box, angle: float = 0.0) -> str:
    return (f'[[album."{SOB_ALBUM}".box]]\nfolio = "{folio}"\npart = 1\nrecord = 3\ngender = "м"\nangle = {angle}\n'
            f'box = [{box.x0}, {box.y0}, {box.x1}, {box.y1}]\non = "frame"\n')


def lay_on_its_side(world: World) -> Any:
    """The world's spread shot on its side, a quarter clockwise, and its album saying so (`rotate = 90`); the spread as
    it is read, upright."""
    path = world.frames / SOB_ALBUM / SPREAD_FRAME
    with Image.open(path) as im:
        upright = im.convert("RGB")
    path.unlink()
    upright.rotate(-90, expand=True).save(path.with_suffix(".png"))
    toml = world.village / "scans.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace("top = 0.12", "top = 0.12\nrotate = 90"), encoding="utf-8")
    return upright


@pytest.mark.parametrize("box", [Box(0.05, 0.3, 0.45, 0.4),       # on the left page
                                 Box(0.3, 0.3, 0.8, 0.4)])         # over both pages
def test_a_window_of_the_whole_frame_is_cut_from_the_frame(tmp_path: Path, box: Box):
    world = sob_world(tmp_path, on_frame("2об", box), records=RECORDS)
    ours = cut(one_plan(spec_of(RECORD_M3), ctx_of(world)), ctx_of(world))
    with Image.open(world.frames / SOB_ALBUM / SPREAD_FRAME) as frame:
        theirs = legible(frame.crop(box.pixels(*frame.size)), grey=False, enhance=1.0)
    assert ours.size == theirs.size
    assert ours.tobytes() == theirs.tobytes()


def test_a_window_of_the_whole_frame_is_turned_as_the_album_turns_the_frame(tmp_path: Path):
    read = Box(0.3, 0.25, 0.8, 0.375)                               # where it lies on the spread as it is read
    world = sob_world(tmp_path, on_frame("2об", read.turned(-90)), records=RECORDS)
    upright = lay_on_its_side(world)
    ours = cut(one_plan(spec_of(RECORD_M3), ctx_of(world)), ctx_of(world))
    theirs = legible(upright.crop(read.pixels(*upright.size)), grey=False, enhance=1.0)
    assert all(abs(a - b) <= 1 for a, b in zip(ours.size, theirs.size, strict=True))
    assert abs(ours.width / ours.height - theirs.width / theirs.height) < 0.05
    fit = ours.resize(theirs.size)
    assert ImageStat.Stat(ImageChops.difference(fit, theirs).convert("L")).mean[0] < 8


@pytest.mark.parametrize("turned", [False, True])
def test_a_spread_s_band_follows_a_window_of_the_whole_frame(tmp_path: Path, turned: bool):
    read = Box(0.05, 0.25, 0.45, 0.375)
    world = sob_world(tmp_path, on_frame("2об", read.turned(-90) if turned else read), records=RECORDS)
    if turned:
        lay_on_its_side(world)
    spec = spec_of(f'[[question.crop]]\nkind = "spread"\nrecord = "{SOB_BIRTHS}/m3"\ncaption = "c"\n')
    plan_ = one_plan(spec, ctx_of(world))
    assert plan_.box is not None
    assert (plan_.box.y0, plan_.box.y1) == pytest.approx((0.25, 0.375))


def test_a_slanted_window_of_the_whole_frame_gives_the_band_of_its_leaf(tmp_path: Path):
    """Turned about the frame's middle, a window of the left page lies lower or higher on the turned frame than on the
    page: the band is where it lies on the page."""
    frame = (4000, 3000)
    lies = (0.05, 0.4, 0.45, 0.5)
    slanted = Box(*carry(lies, *frame, 0.0, 5.0))
    assert abs(slanted.y0 - 0.4) > 0.02
    world = sob_world(tmp_path, on_frame("2об", slanted, 5.0), records=RECORDS)
    spec = spec_of(f'[[question.crop]]\nkind = "spread"\nrecord = "{SOB_BIRTHS}/m3"\ncaption = "c"\n')
    plan_ = one_plan(spec, ctx_of(world))
    assert plan_.box is not None
    assert (plan_.box.y0, plan_.box.y1) == pytest.approx((0.4, 0.5), abs=0.002)


@pytest.mark.parametrize(("folio", "half", "angle"), [("2об", "L", 0.0), ("3", "R", 0.0), ("3", "R", 4.0)])
def test_the_mark_of_a_window_of_the_whole_frame_lies_on_its_page(tmp_path: Path, folio: str, half: str, angle: float):
    lies = Box(0.1, 0.3, 0.4, 0.45) if half == "L" else Box(0.6, 0.3, 0.9, 0.45)      # on the frame as it lies
    with_album = sob_world(tmp_path, records=RECORDS)
    path = with_album.frames / SOB_ALBUM / SPREAD_FRAME
    with Image.open(path) as im:
        size = im.size
    drawn = Box(*carry((lies.x0, lies.y0, lies.x1, lies.y1), *size, 0.0, angle)) if angle else lies
    toml = with_album.village / "scans.toml"
    toml.write_text(toml.read_text(encoding="utf-8") + on_frame(folio, drawn, angle), encoding="utf-8")
    Image.new("RGB", size, "white").save(path)
    spec = spec_of(f'[[question.crop]]\nkind = "page"\nalbum = "{SOB_ALBUM}"\nfolio = "{folio}"\ncaption = "c"\n'
                   f'colour = true\nmarks = [{{ record = "{SOB_BIRTHS}/m3", role = "current" }}]\n')
    page = cut(one_plan(spec, ctx_of(with_album)), ctx_of(with_album))
    red = [x for x in range(page.width) if page.getpixel((x, int(page.height * 0.37))) != (255, 255, 255)]
    shown = show_half(Image.new("L", size), half)
    first = 0 if half == "L" else size[0] - shown.image.width        # the frame's column the page begins at
    scale = page.width / shown.image.width
    assert red, "the mark is drawn"
    assert red[0] == pytest.approx((lies.x0 * size[0] - first) * scale, abs=3)
    assert red[-1] == pytest.approx((lies.x1 * size[0] - first) * scale, abs=3)
