from __future__ import annotations

import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

from tests.ru.proofsheet.fixture import (
    ALBUM, BIRTHS, BOOK, SOB, SOB_ALBUM, SOB_BIRTHS, World, mini_world, sob_world,
)
from verso.core.proofsheet.spec import Spec, parse_spec
from verso.core.scans import stanza
from verso.core.scans.window import Box
from verso.ru.proofsheet.kinds import CROP_KINDS
from verso.ru.proofsheet.plan import Context, plan
from verso.ru.proofsheet.records import RecordIndex
from verso.ru.scans.zoom import COLUMNS, DEFAULT_TOP, FORMS, row_band

EXPORT_HINT = "export --album '{album}' --out '{dir}' --village {village}"
REMEMBER_HINT = "remember '{album}' {folio} ч{part} №{record}{gender} [{box}] in {village} from {frames}"


def spec_of(crops: str, *, kind: str = "fold", facts: str = "", head: str = "") -> Spec:
    """A one-question spec whose question holds `crops` (TOML of `[[question.crop]]` tables)."""
    text = f'''
schema = "proofsheet-v1"
id = "toy"
rev = 1
title = "t"
date = "2026-12-08"
{head}
[[question]]
id = "q1"
kind = "{kind}"
title = "t"
ask = "a"
pro = "p"
none_found = true
{facts}
{crops}
'''
    spec, findings = parse_spec(tomllib.loads(text), CROP_KINDS)
    assert spec is not None, findings
    return spec


def ctx_of(world: World, *, frames: Path | None = None, no_frames: bool = False) -> Context:
    village_name = world.village.name
    return Context(village=world.village, stanzas=stanza.load(world.village / "scans.toml"),
                   frames=None if no_frames else (frames or world.frames),
                   records=RecordIndex.load(world.records, village_name),
                   export_hint=EXPORT_HINT, remember_hint=REMEMBER_HINT)


def codes(findings: list) -> list[tuple[str, str]]:  # type: ignore[type-arg]
    return [(f.code, f.where) for f in findings]


@pytest.fixture
def mini(tmp_path: Path) -> World:
    return mini_world(tmp_path)


def test_record_crop_takes_each_remembered_window(mini: World):
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m5"\ncaption = "c"\nscale = "reading"\n')
    plans, refusals, _ = plan(spec, ctx_of(mini))
    assert refusals == []
    assert [(p.owner, p.index, p.source, p.folios) for p in plans] == [
        ("q1", 1, "remembered", ("кадр7",)), ("q1", 2, "remembered", ("кадр8",))]
    assert [p.box for p in plans] == [Box(0.2, 0.74, 0.98, 0.9), Box(0, 0.74, 0.7, 0.9)]
    assert all(p.album == ALBUM and p.scale == 4.0 and p.hint is None for p in plans)
    assert plans[0].window is not None and plans[0].ref is not None and plans[0].ref.number == 5
    assert plans[0].frames_dir == mini.frames / ALBUM


def test_piece_takes_one_window(mini: World):
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m5"\npiece = 2\ncaption = "c"\n')
    plans, refusals, _ = plan(spec, ctx_of(mini))
    assert refusals == [] and [p.folios for p in plans] == [("кадр8",)]


def test_row_guess_when_no_window(mini: World):
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/f5"\nfolio = "кадр3"\nrow = [2, 5]\n'
                   'caption = "c"\n')
    plans, refusals, warnings = plan(spec, ctx_of(mini))
    assert refusals == []
    [one] = plans
    y0, y1 = row_band(2, 5, top=DEFAULT_TOP)
    assert (one.source, one.folios, one.box, one.scale) == ("row-guess", ("кадр3",), Box(0.0, y0, 1.0, y1), 2.5)
    assert one.hint is not None and f"remember '{ALBUM}' кадр3 ч1 №5ж" in one.hint
    assert f"in {mini.village} from {mini.frames / ALBUM}" in one.hint
    w1 = [w for w in warnings if w.code == "W1"]
    assert codes(w1) == [("W1", "q1.crop[1]")] and one.hint in str(w1[0].message)


def test_row_guess_uses_the_albums_top(tmp_path: Path):
    world = sob_world(tmp_path, records={f"{SOB_BIRTHS}/m3": "2об"})
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{SOB_BIRTHS}/m3"\nrow = [1, 4]\ncaption = "c"\n')
    [one], refusals, _ = plan(spec, ctx_of(world))
    y0, y1 = row_band(1, 4, top=0.12)
    assert refusals == [] and one.box == Box(0.0, y0, 1.0, y1)
    assert one.folios == ("2об",)


def _refusal_spec(case: str) -> Spec:
    m5 = f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m5"\ncaption = "c"\n'
    f5_row = f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/f5"\nfolio = "кадр3"\nrow = [2, 5]\n'
    reading_facts = ('[[question.fact]]\nlabel = "x"\nrole = "current"\ntext = "a"\n'
                     '[[question.fact]]\nlabel = "y"\nrole = "proposed"\ntext = "b"\n'
                     '[[question.option]]\nkey = "a"\ntext = "a"\n')
    return {
        "unknown_id": spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m999"\ncaption = "c"\n'),
        "unknown_quote": spec_of("", facts=f'[[question.fact]]\nlabel = "x"\nquote = ["{BIRTHS}/m2", '
                                           f'"{BIRTHS}/m998"]\n'),
        "album_absent": spec_of(m5.replace('caption', 'album = "Хлестаковка 1950"\ncaption')),
        "no_album_of_year": spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "r1:{BOOK}/384-961-387/1899/'
                                    'marriage/4"\ncaption = "c"\n'),
        "no_frames_dir": spec_of(m5),
        "no_leaf": spec_of('[[question.crop]]\nkind = "page"\nalbum = "Хлестаковка 1900"\nfolio = "кадр40"\n'
                           'caption = "c"\n'),
        "no_window": spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/f5"\ncaption = "c"\n'),
        "row_at_reading": spec_of(f5_row + 'scale = "reading"\ncaption = "c"\n'),
        "row_at_reading_ok": spec_of(f5_row + 'scale = "reading"\nguess_ok = true\ncaption = "c"\n'),
        "role_at_overview": spec_of(m5.replace("caption", 'role = "proposed"\ncaption'), kind="reading",
                                    facts=reading_facts),
        "role_at_reading": spec_of(m5.replace("caption", 'role = "proposed"\nscale = "reading"\ncaption'),
                                   kind="reading", facts=reading_facts),
    }[case]


@pytest.mark.parametrize(("case", "expected"), [
    ("unknown_id", [("C2", "q1.crop[1]")]),
    ("unknown_quote", [("C2", "q1.fact[1]")]),
    ("album_absent", [("C3", "q1.crop[1]")]),
    ("no_album_of_year", [("C3", "q1.crop[1]")]),
    ("no_frames_dir", [("C4", "q1.crop[1]")]),
    ("no_leaf", [("C4", "q1.crop[1]")]),
    ("no_window", [("C5", "q1.crop[1]")]),
    ("row_at_reading", [("C6", "q1.crop[1]")]),
    ("row_at_reading_ok", []),
    ("role_at_overview", [("C7", "q1.crop[1]")]),
    ("role_at_reading", []),
])
def test_refusals(tmp_path: Path, case: str, expected: list[tuple[str, str]]):
    world = mini_world(tmp_path)
    ctx = ctx_of(world)
    if case == "no_frames_dir":
        empty = tmp_path / "empty-frames"
        empty.mkdir()
        ctx = ctx_of(world, frames=empty)
    _, refusals, _ = plan(_refusal_spec(case), ctx)
    assert codes(refusals) == expected
    if case == "no_frames_dir":
        text = str(refusals[0].message)
        assert f"export --album '{ALBUM}' --out '{tmp_path / 'empty-frames' / ALBUM}' --village {world.village}" in text
    if case == "unknown_quote":
        assert "m998" in str(refusals[0].message)
    if case == "row_at_reading":
        assert f"remember '{ALBUM}' кадр3 ч1 №5ж" in str(refusals[0].message)
    if case == "album_absent":
        assert ALBUM in str(refusals[0].message)


def test_stale_album_copy_is_ignored(tmp_path: Path):
    """The export's own copy of scans.toml says spread, a turn and no windows: the village's geometry and windows
    stand."""
    dirname = f"{ALBUM} (АРХ 9-9-9)"
    world = mini_world(tmp_path, album_dir=dirname)
    (world.frames / dirname / "scans.toml").write_text(
        f'[album."{dirname}"]\nframes = "spread"\nrotate = 90\n', encoding="utf-8")
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m5"\ncaption = "c"\n')
    plans, refusals, _ = plan(spec, ctx_of(world))
    assert refusals == []
    assert [(p.source, p.folios) for p in plans] == [("remembered", ("кадр7",)), ("remembered", ("кадр8",))]
    for p in plans:
        assert p.album == ALBUM and p.frames_dir == world.frames / dirname
        assert p.geometry is not None and (p.geometry.frames, p.geometry.rotate) == ("side", 0)
        assert p.angle == 0.0


def test_remember_hint_for_record_bound_box(tmp_path: Path):
    world = sob_world(tmp_path)
    bound = spec_of(f'[[question.crop]]\nkind = "box"\nalbum = "{SOB_ALBUM}"\nfolio = "2об"\nnumber = 5\n'
                    'gender = "м"\nbox = [0.1, 0.2, 0.9, 0.35]\ncaption = "c"\n')
    [one], refusals, _ = plan(bound, ctx_of(world))
    assert refusals == [] and one.source == "box" and one.box == Box(0.1, 0.2, 0.9, 0.35)
    assert one.hint == (f"remember '{SOB_ALBUM}' 2об ч1 №5м [0.1 0.2 0.9 0.35] in {world.village} "
                        f"from {world.frames / SOB_ALBUM}")
    plain = spec_of(f'[[question.crop]]\nkind = "box"\nalbum = "{SOB_ALBUM}"\nfolio = "2об"\n'
                    'box = [0.1, 0.2, 0.9, 0.35]\ncaption = "c"\n')
    [two], refusals, _ = plan(plain, ctx_of(world))
    assert refusals == [] and two.hint is None


WINDOW_M3 = f'''[[album."{SOB_ALBUM}".box]]
folio = "2об"
part = 1
record = 3
gender = "м"
box = [0.05, 0.4, 0.95, 0.55]
'''


def test_column_and_spread_and_page_plans(tmp_path: Path):
    world = sob_world(tmp_path, WINDOW_M3, records={f"{SOB_BIRTHS}/m3": "2об"})
    spec = spec_of(f'''
[[question.crop]]
kind = "column"
album = "{SOB_ALBUM}"
folio = "2"
part = 1
col = "dates"
caption = "c"
[[question.crop]]
kind = "spread"
record = "{SOB_BIRTHS}/m3"
caption = "c"
[[question.crop]]
kind = "page"
album = "{SOB_ALBUM}"
folio = "2об"
caption = "c"
marks = [{{ record = "{SOB_BIRTHS}/m3", role = "current" }}, {{ box = [0.1, 0.6, 0.9, 0.7], role = "proposed" }}]
''')
    plans, refusals, _ = plan(spec, ctx_of(world))
    assert refusals == []
    column, spread, page = plans
    x0, x1 = COLUMNS[1]["dates"]
    assert (column.source, column.folios, column.box) == ("column", ("2",), Box(x0, 0.12, x1, 1.0))
    assert (spread.source, spread.folios, spread.box) == ("spread", ("2об", "3"), Box(0.0, 0.4, 1.0, 0.55))
    assert spread.album == SOB_ALBUM and spread.hint is None
    assert (page.source, page.folios, page.box) == ("page", ("2об",), None)
    assert page.marks == ((Box(0.05, 0.4, 0.95, 0.55), "current", 0.0, ""),
                          (Box(0.1, 0.6, 0.9, 0.7), "proposed", 0.0, ""))
    assert [p.index for p in plans] == [1, 2, 3]


def test_spread_with_band_given_carries_the_hint(tmp_path: Path):
    world = sob_world(tmp_path, records={f"{SOB_BIRTHS}/m3": "2об"})
    spec = spec_of(f'[[question.crop]]\nkind = "spread"\nrecord = "{SOB_BIRTHS}/m3"\nband = [0.3, 0.5]\n'
                   'layout = "side"\ncaption = "c"\n')
    [one], refusals, _ = plan(spec, ctx_of(world))
    assert refusals == [] and one.folios == ("2об", "3") and one.box == Box(0.0, 0.3, 1.0, 0.5)
    assert one.hint is not None and "2об ч1 №3м [0 0.3 1 0.5]" in one.hint


def test_album_named_by_year_alone_warns(mini: World):
    """The mini album's title carries no шифр of the book: taken by the year, and said once."""
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m5"\ncaption = "c"\n'
                   f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m2"\ncaption = "c"\n')
    _, refusals, warnings = plan(spec, ctx_of(mini))
    assert refusals == []
    assert [w.code for w in warnings].count("W2") == 1
    assert "755-473-169" in str(next(w for w in warnings if w.code == "W2").message)


def test_shelfmark_on_the_frames_directory_no_warning(tmp_path: Path):
    world = mini_world(tmp_path, album_dir=f"{ALBUM} (АРХ 755-473-169)")
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m5"\ncaption = "c"\n')
    plans, refusals, warnings = plan(spec, ctx_of(world))
    assert refusals == [] and [w.code for w in warnings if w.code == "W2"] == []
    assert all(p.album == ALBUM for p in plans)   # the durable title, not the directory's


def test_owners_of_notes_and_more(mini: World):
    spec = spec_of(f'''
[[question.crop]]
kind = "record"
record = "{BIRTHS}/m2"
caption = "c"
[[question.more]]
summary = "s"
[[question.more.crop]]
kind = "page"
folio = "кадр9"
caption = "c"
''', head=f'[source]\nalbum = "{ALBUM}"\n[[note]]\ntitle = "n"\ntext = "t"\n[[note.crop]]\nkind = "page"\n'
          'folio = "кадр7"\ncaption = "c"\n')
    plans, refusals, _ = plan(spec, ctx_of(mini))
    assert refusals == []
    assert [(p.owner, p.index, p.folios) for p in plans] == [
        ("n1", 1, ("кадр7",)), ("q1", 1, ("кадр6",)), ("q1.more1", 1, ("кадр9",))]


def test_example_of_the_design_plans_clean(mini: World):
    """The spec of the design's 0.4 (the skill's example) on the mini fixture as it stands."""
    from tests.core.proofsheet.test_spec import EXAMPLE
    spec, findings = parse_spec(tomllib.loads(EXAMPLE), CROP_KINDS)
    assert spec is not None and findings == []
    plans, refusals, _ = plan(spec, ctx_of(mini))
    assert refusals == []
    assert [(p.owner, p.source, p.folios) for p in plans] == [
        ("n1", "page", ("кадр7",)),
        ("q1", "remembered", ("кадр7",)), ("q1", "remembered", ("кадр8",)),
        ("q2", "remembered", ("кадр6",)),
        ("q2", "remembered", ("кадр9",)), ("q2", "remembered", ("кадр10",)),
        ("q2.more1", "page", ("кадр9",)),
    ]
    assert plans[0].marks == ((Box(0.2, 0.74, 0.98, 0.9), "current", 0.0, ""),)


def test_without_frames_the_leaves_are_not_checked(mini: World):
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m5"\ncaption = "c"\n')
    plans, refusals, warnings = plan(spec, ctx_of(mini, no_frames=True))
    assert refusals == [] and [p.folios for p in plans] == [("кадр7",), ("кадр8",)]
    assert all(p.frames_dir is None for p in plans)
    assert "W3" in [w.code for w in warnings]


def test_bad_values_are_structure(mini: World):
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/f5"\nfolio = "кадр3"\nrow = [6, 5]\n'
                   'caption = "c"\n'
                   f'[[question.crop]]\nkind = "column"\nalbum = "{ALBUM}"\nfolio = "кадр3"\npart = 1\ncol = "x"\n'
                   'caption = "c"\n')
    _, refusals, _ = plan(spec, ctx_of(mini))
    assert codes(refusals) == [("C1", "q1.crop[1].row"), ("C1", "q1.crop[2].col")]



# ------------------------------------------------------------------------------------------------ review round 1

WINDOW_F7_RECTO = f'''[[album."{SOB_ALBUM}".box]]
folio = "3"
part = 1
record = 7
gender = "ж"
box = [0.05, 0.6, 0.95, 0.7]
'''


@pytest.mark.parametrize("frames", [True, False])
def test_spread_of_a_record_on_the_recto(tmp_path: Path, frames: bool):
    world = sob_world(tmp_path, WINDOW_F7_RECTO, records={f"{SOB_BIRTHS}/f7": "3"})
    spec = spec_of(f'[[question.crop]]\nkind = "spread"\nrecord = "{SOB_BIRTHS}/f7"\ncaption = "c"\n')
    [one], refusals, _ = plan(spec, ctx_of(world, no_frames=not frames))
    assert refusals == []
    assert (one.folios, one.box) == (("2об", "3"), Box(0.0, 0.6, 1.0, 0.7))


def test_spread_whose_facing_leaf_is_missing(tmp_path: Path):
    world = sob_world(tmp_path)
    (world.frames / SOB_ALBUM / "0004_2.jpg").unlink()
    spec = spec_of(f'[[question.crop]]\nkind = "spread"\nalbum = "{SOB_ALBUM}"\nfolio = "1об"\nband = [0.2, 0.4]\n'
                   'caption = "c"\n')
    _, refusals, _ = plan(spec, ctx_of(world))
    assert codes(refusals) == [("C4", "q1.crop[1]")]
    text = str(refusals[0].message)
    assert "1об" in text and f"--out '{world.frames / SOB_ALBUM}'" in text


def test_export_hint_names_the_existing_directory(tmp_path: Path):
    """A leaf missing from an album whose frames sit under the cache's name: the export completes that directory."""
    dirname = f"{ALBUM} (АРХ 9-9-9)"
    world = mini_world(tmp_path, album_dir=dirname)
    spec = spec_of(f'[[question.crop]]\nkind = "page"\nalbum = "{ALBUM}"\nfolio = "кадр40"\ncaption = "c"\n')
    _, refusals, _ = plan(spec, ctx_of(world))
    assert codes(refusals) == [("C4", "q1.crop[1]")]
    assert f"--out '{world.frames / dirname}'" in str(refusals[0].message)


@pytest.mark.parametrize(("extra", "expected", "w1"), [
    ("zoom = 6\n", [("C6", "q1.crop[1]")], False),
    ("zoom = 6\nguess_ok = true\n", [], False),
    ("zoom = 3\n", [], True),
])
def test_guess_refused_by_the_effective_scale(mini: World, extra: str, expected: list[tuple[str, str]], w1: bool):
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/f5"\nfolio = "кадр3"\nrow = [2, 5]\n'
                   f'{extra}caption = "c"\n')
    _, refusals, warnings = plan(spec, ctx_of(mini))
    assert codes(refusals) == expected
    assert ("W1" in [w.code for w in warnings]) is w1


def test_lost_leaf_only_of_the_chosen_piece(tmp_path: Path):
    """м5's windows are on кадр7 and кадр8; an album of seven frames has the first."""
    world = mini_world(tmp_path, frames=7)
    first = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m5"\npiece = 1\ncaption = "c"\n')
    plans, refusals, _ = plan(first, ctx_of(world))
    assert refusals == [] and [p.folios for p in plans] == [("кадр7",)]
    both = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/m5"\ncaption = "c"\n')
    _, refusals, _ = plan(both, ctx_of(world))
    assert codes(refusals) == [("C4", "q1.crop[1]")] and "кадр8" in str(refusals[0].message)


@pytest.mark.parametrize("frames", [True, False])
def test_a_page_run_is_its_first_leaf(tmp_path: Path, frames: bool):
    world = sob_world(tmp_path, records={f"{SOB_BIRTHS}/m3": "2об-3"})
    spec = spec_of(f'[[question.crop]]\nkind = "box"\nrecord = "{SOB_BIRTHS}/m3"\nbox = [0.1, 0.2, 0.9, 0.3]\n'
                   'caption = "c"\n')
    [one], refusals, _ = plan(spec, ctx_of(world, no_frames=not frames))
    assert refusals == [] and one.folios == ("2об",)


def test_album_of_a_record_without_year(tmp_path: Path):
    world = sob_world(tmp_path, records={f"r1:{SOB}/1-2-3/birth/7": "2об"})
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "r1:{SOB}/1-2-3/birth/7"\ncaption = "c"\n')
    _, refusals, _ = plan(spec, ctx_of(world))
    assert codes(refusals) == [("C3", "q1.crop[1]")]
    assert "None" not in str(refusals[0].message)


@pytest.mark.parametrize(("template", "problem"), [("zoom '{album}' {nope}", "{nope}"), ("zoom {", "")])
def test_a_hint_that_does_not_fill_is_said(mini: World, template: str, problem: str):
    spec = spec_of(f'[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/f5"\nfolio = "кадр3"\nrow = [2, 5]\n'
                   f'caption = "c"\n[[question.crop]]\nkind = "record"\nrecord = "{BIRTHS}/f5"\nfolio = "кадр4"\n'
                   'row = [1, 5]\ncaption = "c"\n')
    ctx = replace(ctx_of(mini), remember_hint=template)
    plans, refusals, warnings = plan(spec, ctx)
    assert refusals == []
    w4 = [w for w in warnings if w.code == "W4"]
    assert codes(w4) == [("W4", "remember_hint")]
    assert "--remember-hint" in str(w4[0].message) and problem in str(w4[0].message)
    if problem:
        assert plans[0].hint == f"zoom '{ALBUM}' {{nope}}"


def test_a_box_may_run_past_its_leaf_across_and_a_band_may_not():
    """A box (and a mark's) may run onto the strip a page of a spread is shown with, x below 0 or above 1; a band is
    of the leaf's height and stays within it."""
    from verso.ru.proofsheet.plan import _fractions  # pyright: ignore[reportPrivateUsage]
    assert _fractions([-0.08, 0.2, 0.5, 0.4], 4) == (-0.08, 0.2, 0.5, 0.4)
    assert _fractions([0.5, 0.2, 1.1, 0.4], 4) == (0.5, 0.2, 1.1, 0.4)
    assert _fractions([0.5, 0.2, 1.2, 0.4], 4) is None
    assert _fractions([0.1, -0.1, 0.5, 0.4], 4) is None
    assert _fractions([0.1, 0.2, 0.05, 0.4], 4) is None
    assert _fractions([0.2, 0.6], 2) == (0.2, 0.6)
    assert _fractions([-0.1, 0.6], 2) is None and _fractions([0.6, 0.2], 2) is None
    assert _fractions([True, 0.2, 0.5, 0.4], 4) is None and _fractions("0 0 1 1", 4) is None


def _column_crop(col: str) -> Spec:
    return spec_of(f'[[question.crop]]\nkind = "column"\nalbum = "{SOB_ALBUM}"\nfolio = "2"\npart = 1\ncol = "{col}"\n'
                   'caption = "c"\n')


def _declare_form(world: World, form: str) -> None:
    path = world.village / "scans.toml"
    path.write_text(path.read_text(encoding="utf-8").replace("top = 0.12\n", f'top = 0.12\nform = "{form}"\n'),
                    encoding="utf-8")


def test_a_column_crop_cuts_by_the_form_the_albums_stanza_declares(tmp_path: Path):
    world = sob_world(tmp_path)
    _declare_form(world, "pre1838")
    plans, refusals, _ = plan(_column_crop("baptism"), ctx_of(world))
    assert refusals == []
    x0, x1 = FORMS["pre1838"][1]["baptism"]
    assert plans[0].box == Box(x0, 0.12, x1, 1.0)


def test_a_column_of_another_form_is_refused_with_the_albums_columns(tmp_path: Path):
    world = sob_world(tmp_path)
    plans, refusals, _ = plan(_column_crop("baptism"), ctx_of(world))       # the usual form: no christening column
    assert plans == [] and codes(refusals) == [("C1", "q1.crop[1].col")]
    assert "godparents" in str(refusals[0].message) and "baptism" not in str(refusals[0].message).split(":")[-1]


def test_a_form_no_preset_knows_is_refused_with_the_forms(tmp_path: Path):
    world = sob_world(tmp_path)
    _declare_form(world, "1802")
    plans, refusals, _ = plan(_column_crop("dates"), ctx_of(world))
    assert plans == [] and codes(refusals) == [("C3", "q1.crop[1]")]
    assert "1838, pre1838" in str(refusals[0].message)


def test_a_column_of_no_form_of_the_album_is_refused_before_the_album_is_looked_up(tmp_path: Path):
    # As before forms: a word the album's form lacks is C1 at the crop's `col`, whether or not the album is known.
    world = sob_world(tmp_path)
    spec = spec_of('[[question.crop]]\nkind = "column"\nalbum = "Нет такого 1900"\nfolio = "2"\npart = 1\n'
                   'col = "baptism"\ncaption = "c"\n')
    plans, refusals, _ = plan(spec, ctx_of(world))
    assert plans == [] and codes(refusals) == [("C1", "q1.crop[1].col")]
    assert str(refusals[0].message).endswith(", ".join(sorted(COLUMNS[1])))
