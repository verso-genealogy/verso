"""verso.ru.scans.pages — an album's pages, one calculation for `verso scans`, the review App and its reader: by the
marking, else by the names, else by place; and the count that marks an album from its anchors."""
from __future__ import annotations

import tomllib
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path

import pytest

from verso.core.cli import main
from verso.core.scans import marking, stanza
from verso.core.scans.marking import MarkedFrame, Marking
from verso.core.scans.stanza import Stanza
from verso.ru.scans.album import album_of, load_pages, read_album
from verso.ru.scans.folio import (Page, check_album, check_pages, expand_spreads, frame_pages, parse_album,
                                  parse_frame, renumber_scans)
from verso.ru.scans.pages import AlbumPages, Counted, album_pages, bare_numbers, count, marked

PHONE = [f"IMG_{i:04d}.jpg" for i in range(1, 7)]


def _labels(album: AlbumPages) -> list[str]:
    return [p.label for p in album.pages]


def _frames(album: AlbumPages) -> list[tuple[str, str, list[str]]]:
    return [(f.name, f.source, [p.label for p in f.pages]) for f in album.frames]


def _album(text: str, title: str = "A") -> Stanza:
    return stanza.parse(f'[album."{title}"]\n{text}').albums[title]


# Names.

@pytest.mark.parametrize(("name", "labels"), [
    ("Ф.Р-1 оп.2 д.3 л.069об-070.jpg", ["69об", "70"]),
    ("Ф.Р-1 оп.2 д.3 л.071.jpg", ["71"]),
    ("л.123об.-124.jpg", ["123об", "124"]),
    ("л.112а.jpg", ["112а"]),
    ("л.112а об..jpg", ["112аоб"]),
    ("лл. 7об-8.JPG", ["7об", "8"]),
    ("Л.9.jpeg", ["9"]),
])
def test_the_archives_names_read_by_leaf(name: str, labels: list[str]):
    assert parse_frame(name) == []          # by default, as before
    pages = parse_frame(name, archive=True)
    assert [p.label for p in pages] == labels
    assert [p.half for p in pages] == (["L", "R"] if len(labels) == 2 else [""])


@pytest.mark.parametrize("name", ["д.3 л.x.jpg", "Ф.Р-1 оп.2 д.3.jpg", "кадр л.jpg", "IMG_20241111_093004.jpg"])
def test_a_name_that_carries_no_leaf_is_not_read_as_one(name: str):
    assert parse_frame(name, archive=True) == []


def test_an_archive_album_is_in_its_leaves_order():
    names = ["л.10об.-11.jpg", "л.9об.-10.jpg", "л.11об.-12.jpg"]
    album = album_pages(names)
    assert _labels(album) == ["9об", "10", "10об", "11", "11об", "12"]
    assert [f.name for f in album.frames] == ["л.9об.-10.jpg", "л.10об.-11.jpg", "л.11об.-12.jpg"]
    assert [f.kind for f in album.frames] == ["spread"] * 3


def test_an_archive_album_with_a_stanza_is_read_by_place_until_it_is_marked():
    # Its windows and turns hang on «кадрN» (decision 11 of the marking): reading its names would move every page
    # away from under them. The count reads them, so its marking comes fully counted, for a person to confirm.
    names = ["л.9об.-10.jpg", "л.10об.-11.jpg", "л.11а.jpg"]
    album = _album('frames = "spread"\n')
    assert album_pages(names, album).by_position
    assert _labels(album_pages(names, album, archive=True, standing=lambda page: page.name == "л.11а.jpg")) == [
        "9об", "10", "10об", "11", "11а"]
    counted = count(names, album, shape=lambda f: STANDS if f == "л.11а.jpg" else LIES)
    assert [(c.pages, c.source) for c in counted] == [(("9об", "10"), "names"), (("10об", "11"), "names"),
                                                      (("11а",), "names")]
    written = marked(names, album, counted)
    assert _labels(album_pages(names, replace(album, marking=written))) == ["9об", "10", "10об", "11", "11а"]


def test_an_archive_album_of_spreads_is_checked_as_one():
    album = album_pages(["л.9об-10.jpg", "л.10об-11.jpg"])
    assert album.spreads
    assert check_pages(album.pages, album.unmarked, spreads=album.spreads).ok


def test_a_file_that_is_no_image_is_no_frame():
    assert _labels(album_pages(["IMG_1.jpg", "scans.toml", "notes.txt", "IMG_2.JPG"])) == ["кадр1", "кадр2"]


def test_a_scan_numbering_that_names_no_leaf_is_passed_over():
    album = _album('scan_folio = [3001, "x"]\n')
    assert _labels(album_pages(["3001.jpg", "3002.jpg"], album)) == ["3001", "3002"]


def test_a_marking_that_is_no_list_is_no_marking():
    album = _album('marking = "IMG_1.jpg"\n')
    assert album.marking is None
    assert _labels(album_pages(["0118_57.jpg"], album)) == ["57"]


def test_bare_numbers_stay_leaves_unless_a_person_says_they_count_scans():
    names = ["0001.jpg", "0002.jpg", "0003.jpg"]
    assert bare_numbers(names) and not bare_numbers([*names, "IMG_1.jpg"]) and not bare_numbers([])
    assert _labels(album_pages(names)) == ["1", "2", "3"]
    scans = album_pages(names, numbers_are_leaves=False)
    assert scans.by_position and _labels(scans) == ["кадр1", "кадр2", "кадр3"]


def test_a_name_that_does_not_read_is_listed_unmarked_not_dropped():
    names = ["0118_57.jpg", "0119_57об.jpg", "IMG_0042.jpg", "0120_58.jpg"]
    album = album_pages(names)
    assert _labels(album) == ["57", "57об", "58"]                       # its labels: as they have always been
    assert album.unmarked == ("IMG_0042.jpg",)
    assert _frames(album) == [("0118_57.jpg", "names", ["57"]), ("0119_57об.jpg", "names", ["57об"]),
                              ("0120_58.jpg", "names", ["58"]), ("IMG_0042.jpg", "", [])]


def test_an_album_no_name_reads_is_read_by_place():
    album = album_pages(reversed(PHONE))
    assert album.by_position and album.unmarked == tuple(PHONE)
    assert _labels(album) == [f"кадр{i}" for i in range(1, 7)]


def test_the_scan_numbering_is_applied_for_every_reader():
    album = _album('scan_folio = [3001, "200"]\n')
    assert _labels(album_pages(["3001.jpg", "3002.jpg", "3003.jpg"], album)) == ["200", "200об", "201"]


def test_a_spread_album_named_by_its_left_leaf():
    album = _album('frames = "spread"\nsingle = ["033"]\n')
    names = ["0010_30об.jpg", "0011_31об.jpg", "0012_33.jpg"]
    found = album_pages(names, album)
    assert _labels(found) == ["30об", "31", "31об", "32", "33"]
    assert [f.kind for f in found.frames] == ["spread", "spread", "page"] and found.spreads
    standing = album_pages(names, album, standing=lambda page: page.name == "0011_31об.jpg")
    assert _labels(standing) == ["30об", "31", "31об", "33"]


# A marking.

MARKED = '''frames = "spread"
rotate = 90
checked = true
marking = [
  { file = "IMG_0002.jpg", size = 20, kind = "none", pages = [] },
  { file = "IMG_0001.jpg", size = 10, anchor = "8", pages = ["7об", "8"] },
  { file = "IMG_0003.jpg", size = 30, kind = "repeat", pages = [] },
  { file = "IMG_0004.jpg", size = 40, pages = ["8об", "9"] },
  { file = "IMG_0005.jpg", size = 50 },
  { file = "IMG_0009.jpg", size = 90, pages = ["9об"] },
]
'''
SIZES = {"IMG_0001.jpg": 10, "IMG_0002.jpg": 20, "IMG_0003.jpg": 30, "IMG_0004.jpg": 44, "IMG_0005.jpg": 50,
         "IMG_0006.jpg": 60}


def test_a_marked_album_takes_its_pages_from_the_marking():
    album = album_pages(SIZES, _album(MARKED))
    assert album.marked and album.checked and album.spreads and not album.by_position
    assert _frames(album) == [("IMG_0002.jpg", "marking", ["кадр1"]), ("IMG_0001.jpg", "marking", ["7об", "8"]),
                              ("IMG_0003.jpg", "marking", []), ("IMG_0004.jpg", "marking", ["8об", "9"]),
                              ("IMG_0005.jpg", "", ["кадр5"]), ("IMG_0006.jpg", "", ["кадр6"])]
    assert _labels(album) == ["кадр1", "кадр5", "кадр6", "7об", "8", "8об", "9"]
    assert album.frames[2].kind == "repeat" and album.frames[2].repeats == "IMG_0001.jpg"
    assert album.new == ("IMG_0006.jpg",) and album.missing == ("IMG_0009.jpg",)
    assert album.replaced == ("IMG_0004.jpg",)
    assert album.unmarked == ("IMG_0005.jpg", "IMG_0006.jpg")
    frame = album.frame_of("9")
    assert frame is not None and frame.name == "IMG_0004.jpg" and [p.half for p in frame.pages] == ["L", "R"]


def test_the_marking_wins_over_the_names_and_the_keys_it_replaces():
    text = ('frames = "side"\nscan_folio = [1, "500"]\nsingle = ["1"]\n'
            'marking = [{ file = "0001_1.jpg", pages = ["12об", "13"] }]\n')
    assert _labels(album_pages(["0001_1.jpg"], _album(text))) == ["12об", "13"]
    # `--frames` asks for the place outright, whatever says otherwise.
    assert _labels(album_pages(["0001_1.jpg"], _album(text), force_frames=True)) == ["кадр1"]


def test_two_frames_holding_one_page_are_named():
    text = 'marking = [{ file = "a.jpg", pages = ["5"] }, { file = "b.jpg", pages = ["5", "5об"] }]\n'
    assert album_pages(["a.jpg", "b.jpg"], _album(text)).twice == ("5",)


def test_a_stored_label_that_names_no_leaf_leaves_the_frame_unmarked():
    text = 'marking = [{ file = "a.jpg", pages = ["обложка"] }, { file = "b.jpg", pages = ["1"] }]\n'
    album = album_pages(["a.jpg", "b.jpg"], _album(text))
    assert _frames(album) == [("a.jpg", "", ["кадр1"]), ("b.jpg", "marking", ["1"])]


# The count.

def _count(text: str, files: Mapping[str, tuple[int, int] | None]) -> list[tuple[str, tuple[str, ...] | None]]:
    return [(c.file, c.pages) for c in count(list(files), _album(text), shape=files.get)]


LIES, STANDS = (1250, 1000), (620, 1000)


def test_an_anchor_counts_forward_and_back_by_each_frame_s_shape():
    files = {f"IMG_{i}.jpg": LIES for i in range(1, 6)} | {"IMG_6.jpg": STANDS}
    entries = [f'{{ file = "IMG_{i}.jpg" }}' for i in range(1, 7)]
    entries[2] = '{ file = "IMG_3.jpg", anchor = "8" }'
    text = f"marking = [{', '.join(entries)}]\n"
    assert _count(text, files) == [("IMG_1.jpg", ("5об", "6")), ("IMG_2.jpg", ("6об", "7")),
                                   ("IMG_3.jpg", ("7об", "8")), ("IMG_4.jpg", ("8об", "9")),
                                   ("IMG_5.jpg", ("9об", "10")), ("IMG_6.jpg", ("10об",))]


def test_the_count_back_takes_a_page_one_side():
    files = {"a.jpg": STANDS, "b.jpg": LIES, "c.jpg": LIES}
    text = 'marking = [{ file = "a.jpg" }, { file = "b.jpg" }, { file = "c.jpg", anchor = "8" }]\n'
    counted = count(list(files), _album(text), shape=files.get)
    assert [(c.pages, c.source) for c in counted] == [(("6",), "counted"), (("6об", "7"), "counted"),
                                                      (("7об", "8"), "anchor")]


def test_lettered_leaves_are_counted_only_from_an_anchor_that_names_them():
    files = {"a.jpg": LIES, "b.jpg": LIES, "c.jpg": STANDS}
    text = 'marking = [{ file = "a.jpg", anchor = "46а" }, { file = "b.jpg" }, { file = "c.jpg" }]\n'
    counted = count(list(files), _album(text), shape=files.get)
    assert [c.pages for c in counted] == [("46об", "46а"), ("46аоб", "47"), ("47об",)]


def test_a_count_never_goes_below_the_first_leaf():
    files = {"a.jpg": LIES, "b.jpg": LIES, "c.jpg": STANDS}
    text = 'marking = [{ file = "a.jpg" }, { file = "b.jpg" }, { file = "c.jpg", anchor = "2" }]\n'
    counted = count(list(files), _album(text), shape=files.get)
    assert [(c.pages, c.hints) for c in counted] == [(None, ()), (("1", "1об"), ("recto",)), (("2",), ())]


def test_pages_typed_outright_none_and_repeat_take_no_count():
    files = {n: LIES for n in ("a.jpg", "b.jpg", "c.jpg", "d.jpg", "e.jpg")}
    text = ('marking = [{ file = "a.jpg", anchor = "10" }, { file = "b.jpg", kind = "repeat" }, '
            '{ file = "c.jpg", kind = "none" }, { file = "d.jpg", manual = ["88об", "87"] }, { file = "e.jpg" }]\n')
    counted = count(list(files), _album(text), shape=files.get)
    assert [(c.kind, c.pages, c.source) for c in counted] == [
        ("spread", ("9об", "10"), "anchor"), ("repeat", (), ""), ("none", (), ""),
        ("spread", ("88об", "87"), "manual"), ("spread", ("87об", "88"), "counted")]
    assert counted[3].hints == ("jump",) and counted[4].hints == ()


def test_a_page_two_frames_hold_is_hinted_on_both():
    files = {"a.jpg": LIES, "b.jpg": LIES}
    text = 'marking = [{ file = "a.jpg", anchor = "10" }, { file = "b.jpg", manual = ["9об", "10"] }]\n'
    assert [c.hints for c in count(list(files), _album(text), shape=files.get)] == [("twice",), ("jump", "twice")]


def test_a_label_that_names_no_leaf_marks_nothing_and_says_so():
    files = {"a.jpg": LIES, "b.jpg": LIES, "c.jpg": LIES}
    text = ('marking = [{ file = "a.jpg", anchor = "обложка" }, { file = "b.jpg", manual = ["ii-5"] }, '
            '{ file = "c.jpg", anchor = "1" }]\n')
    counted = count(list(files), _album(text), shape=files.get)
    # «1» on a spread: its left page is the cover's inside, no page — not counted either.
    assert [(c.pages, c.source, c.hints) for c in counted] == [(None, "", ("label",))] * 3


def test_a_frame_the_count_cannot_read_is_not_counted_through():
    files = {n: LIES for n in ("a.jpg", "b.jpg", "c.jpg", "d.jpg")}
    text = ('marking = [{ file = "a.jpg", anchor = "10" }, { file = "b.jpg" }, { file = "c.jpg", manual = ["обложка"] },'
            ' { file = "d.jpg" }]\n')
    counted = count(list(files), _album(text), shape=files.get)
    assert [c.pages for c in counted] == [("9об", "10"), ("10об", "11"), None, None]


def test_an_anchor_wins_over_a_name_read_as_a_cover_and_a_phone_s_time_is_no_cover():
    files = {"001_обложка.jpg": STANDS, "20240101_093001.jpg": STANDS, "20240101_093002.jpg": STANDS}
    text = 'marking = [{ file = "001_обложка.jpg", anchor = "1" }, { file = "20240101_093001.jpg" }]\n'
    counted = count(files, _album(text), shape=files.get)
    assert [(c.kind, c.pages) for c in counted] == [("page", ("1",)), ("page", ("1об",)), ("page", ("2",))]
    plain = count({"001_обложка.jpg": STANDS}, None, shape=lambda f: STANDS)
    assert [(c.kind, c.pages) for c in plain] == [("none", ())]


def test_resaving_keeps_the_decisions_of_a_frame_away_from_disk():
    text = ('checked = true\nmarking = [{ file = "a.jpg", anchor = "8", turn = 90, pages = ["8"] }, '
            '{ file = "b.jpg", pages = ["8об"] }]\n')
    album = _album(text)
    written = marked({"b.jpg": 5}, album, count({"b.jpg": 5}, album, shape=lambda f: STANDS))
    assert written.checked
    assert written.frames == (MarkedFrame("a.jpg", anchor="8", turn=90, pages=("8",)),
                              MarkedFrame("b.jpg", size=5, pages=None))


def test_a_jump_between_anchors_is_expected_in_a_selective_album():
    files = {"a.jpg": STANDS, "b.jpg": STANDS}
    text = 'marking = [{ file = "a.jpg", anchor = "3" }, { file = "b.jpg", anchor = "40об" }]\n'
    assert count(list(files), _album(text), shape=files.get)[1].hints == ("jump",)
    assert count(list(files), _album("selective = true\n" + text), shape=files.get)[1].hints == ()


def test_a_frame_of_unknown_shape_is_taken_as_the_album_s_frames_and_said():
    files: dict[str, tuple[int, int] | None] = {"a.jpg": None, "b.jpg": STANDS}
    text = 'frames = "spread"\nmarking = [{ file = "a.jpg", anchor = "5" }, { file = "b.jpg" }]\n'
    counted = count(list(files), _album(text), shape=files.get)
    assert [(c.kind, c.pages, c.hints) for c in counted] == [("spread", ("4об", "5"), ("shape",)),
                                                             ("page", ("5об",), ())]


def test_the_shape_is_judged_after_the_turn():
    files = {"a.jpg": STANDS, "b.jpg": STANDS}
    text = 'marking = [{ file = "a.jpg", anchor = "5" }, { file = "b.jpg", turn = 90 }]\n'
    counted = count(list(files), _album(text), shape=files.get)
    assert [(c.kind, c.pages) for c in counted] == [("page", ("5",)), ("spread", ("5об", "6"))]


def test_a_spread_that_would_begin_on_a_recto_is_hinted():
    files = {"a.jpg": STANDS, "b.jpg": LIES}
    text = 'marking = [{ file = "a.jpg", anchor = "5об" }, { file = "b.jpg" }]\n'
    counted = count(list(files), _album(text), shape=files.get)
    assert counted[1].pages == ("6", "6об") and counted[1].hints == ("recto",)


def test_an_album_named_by_its_leaves_comes_out_counted_by_its_names():
    names = ["0010_30об.jpg", "0011_31об.jpg", "IMG_7.jpg", "0012_33.jpg"]
    files = {n: (LIES if n != "0012_33.jpg" else STANDS) for n in names}
    counted = count(files, _album('frames = "spread"\n'), shape=files.get)
    # A frame whose name does not read is counted from the frames named around it.
    assert [(c.file, c.pages, c.source) for c in counted] == [
        ("0010_30об.jpg", ("30об", "31"), "names"), ("0011_31об.jpg", ("31об", "32"), "names"),
        ("0012_33.jpg", ("33",), "names"), ("IMG_7.jpg", ("33об", "34"), "counted")]


def test_unknown_files_and_no_anchor_leave_every_frame_unreached():
    counted = count(PHONE, None)
    assert all(c.pages is None and c.kind == "page" and c.hints == ("shape",) for c in counted)


# Writing the count into the marking.

def test_marking_an_album_first_takes_its_declared_turns_and_single_frames():
    names = ["0010_30об.jpg", "0011_31об.jpg", "0012_33.jpg"]
    album = _album('frames = "spread"\nsingle = ["33"]\nrotate_frames = { "31об" = 180 }\n')
    counted = count({n: 100 for n in names}, album, shape=lambda f: LIES)
    new = marked({n: 100 for n in names}, album, counted)
    assert new.frames == (MarkedFrame("0010_30об.jpg", size=100, pages=("30об", "31")),
                          MarkedFrame("0011_31об.jpg", size=100, turn=180, pages=("31об", "32")),
                          MarkedFrame("0012_33.jpg", size=100, kind="page", pages=("33",)))
    # Marking an album its names already mark moves no page and no turn.
    remarked = replace(album, marking=new)
    assert _labels(album_pages(names, remarked)) == _labels(album_pages(names, album, standing=lambda p: False))
    assert remarked.turn_of("31об", "0011_31об.jpg") == album.rotation_for("31об") == 180
    assert remarked.turn_of("32", "0011_31об.jpg") == 180       # the frame's turn: both its pages


def test_an_album_read_by_place_keeps_its_turns_when_marked():
    album = _album('rotate_frames = { "кадр2" = 90 }\n')
    counted = count(PHONE[:3], album)
    assert [f.turn for f in marked(PHONE[:3], album, counted).frames] == [None, 90, None]


def test_the_marking_written_reads_back_and_gives_the_counted_pages():
    files = {"a.jpg": LIES, "b.jpg": LIES, "c.jpg": STANDS}
    text = 'selective = true\nmarking = [{ file = "a.jpg", anchor = "8" }, { file = "c.jpg", kind = "none" }]\n'
    album = _album(text)
    counted = count({n: 7 for n in files}, album, shape=files.get)
    written = marked({n: 7 for n in files}, album, counted)
    assert written.selective and [f.file for f in written.frames] == ["a.jpg", "c.jpg", "b.jpg"]
    lines = "\n".join(marking.render(written))
    reread = _album(lines)
    assert reread.marking == written
    assert _frames(album_pages({n: 7 for n in files}, reread)) == [
        ("a.jpg", "marking", ["7об", "8"]), ("c.jpg", "marking", ["кадр2"]), ("b.jpg", "marking", ["8об", "9"])]


def test_counted_hints_are_tuples():
    assert Counted("a.jpg", "page", None).hints == ()


# Parity: every reader of an album on disk takes the same pages.

ALBUMS = [
    ("by its names", ["0118_57.jpg", "0119_57об.jpg", "0120_58.jpg", "001_обложка.jpg"], ""),
    ("an archive's spreads", ["Ф.Р-1 оп.2 д.3 л.069об-070.jpg", "Ф.Р-1 оп.2 д.3 л.070об-071.jpg"], ""),
    ("hand-named spreads", ["л.123об.-124.jpg", "л.124об.-125.jpg", "л.125а.jpg"], ""),
    ("named by the left leaf", ["0010_30об.jpg", "0011_31.jpg", "0012_31об.jpg"], 'frames = "spread"\nsingle = ["31"]\n'),
    ("numbered by scan", ["3001.jpg", "3002.jpg", "3003.jpg"], 'scan_folio = [3001, "200"]\n'),
    ("a phone's", PHONE, ""),
    ("mixed", ["0118_57.jpg", "IMG_0001.jpg", "0119_57об.jpg"], ""),
    ("marked", PHONE[:4], 'marking = [{ file = "IMG_0002.jpg", pages = ["3об", "4"] }, '
                          '{ file = "IMG_0001.jpg", kind = "none", pages = [] }, { file = "IMG_0003.jpg" }]\n'),
]


@pytest.mark.parametrize(("what", "names", "text"), ALBUMS, ids=[a[0] for a in ALBUMS])
def test_every_reader_of_an_album_takes_the_same_pages(tmp_path: Path, what: str, names: list[str], text: str):
    for name in names:
        (tmp_path / name).write_bytes(b"\0" * (len(name) + 1))
    (tmp_path / "scans.toml").write_text(f'[album."{what}"]\n{text}', encoding="utf-8")
    album = album_of(tmp_path)
    assert album is not None
    sizes = {name: len(name) + 1 for name in names}
    # The App and its reader: the names and sizes of the frames wherever they are, and the stanza.
    expected = album_pages(sizes, album, standing=lambda page: False)
    # `verso scans` and the proofsheet: the album on disk.
    on_disk = read_album(tmp_path, album)
    assert on_disk == expected, what
    assert on_disk.replaced == ()
    if album.marking is None and album.scan_folio is None:
        pages, by_frame = load_pages(tmp_path, expand=album.frames == "spread", turn=album.rotate, single=album.single)
        assert (pages, by_frame) == (list(expected.pages), expected.by_position)
        if not expected.by_position:
            folio_check = check_album(names, spreads=(lambda page: page.label in album.single)
                                      if album.frames == "spread" else None)
            assert folio_check == check_pages(expected.pages, expected.unmarked, spreads=expected.spreads)
    assert main(["scans", "check", str(tmp_path)]) in (0, 1)


def test_check_says_what_a_marking_lacks(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    for name, size in SIZES.items():
        (tmp_path / name).write_bytes(b"\0" * size)
    (tmp_path / "scans.toml").write_text('[album."A"]\n' + MARKED, encoding="utf-8")
    assert main(["scans", "check", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "IMG_0009.jpg" in out and "IMG_0006.jpg" in out and "IMG_0004.jpg" in out and "IMG_0005.jpg" in out


def test_a_marking_kept_beside_other_keys_is_valid_toml():
    text = "\n".join(['[album."A"]', 'frames = "spread"', *marking.render(Marking(frames=(MarkedFrame("a.jpg"),))),
                      '[[album."A".box]]', 'folio = "1"', 'part = 1', 'record = 1', 'box = [0, 0, 1, 1]'])
    assert tomllib.loads(text)["album"]["A"]["marking"] == [{"file": "a.jpg"}]


def _the_app_until_now(names: list[str], album: Stanza, standing: Callable[[Page], bool]) -> list[Page]:
    """The review App's own calculation before this one (`DiskFrames.pages`, then `renumber_scans` in
    `Albums.album_pages` and the reader's `reader_pages`), written out: what `album_pages` replaces there."""
    pages, _ = parse_album(names)
    if album.frames == "spread":
        single = frozenset(album.single)
        pages = expand_spreads(pages, lambda page: page.label in single or standing(page))
    pages = pages or frame_pages(names)
    return renumber_scans(pages, *album.scan_folio) if album.scan_folio is not None else pages


@pytest.mark.parametrize(("what", "names", "text"), [a for a in ALBUMS if "marking" not in a[2]],
                         ids=[a[0] for a in ALBUMS if "marking" not in a[2]])
def test_the_app_s_pages_until_now_are_album_pages(what: str, names: list[str], text: str):
    album = _album(text)
    oracles: tuple[Callable[[Page], bool], ...] = (lambda page: False, lambda page: page.name.endswith("_31об.jpg"))
    for standing in oracles:
        assert list(album_pages(names, album, standing=standing).pages) == sorted(
            _the_app_until_now(names, album, standing)), what


def test_the_cli_judges_a_standing_frame_by_its_image_as_the_app_does_by_its_shape(tmp_path: Path):
    Image = pytest.importorskip("PIL.Image")
    shapes = {"0010_30об.jpg": (40, 30), "0011_31об.jpg": (30, 40), "0012_32об.jpg": (40, 30)}
    for name, size in shapes.items():
        Image.new("L", size).save(tmp_path / name)
    (tmp_path / "scans.toml").write_text('[album."A"]\nframes = "spread"\n', encoding="utf-8")
    album = album_of(tmp_path)
    assert album is not None
    on_disk = read_album(tmp_path, album)
    sizes = {name: (tmp_path / name).stat().st_size for name in shapes}
    by_shape = album_pages(sizes, album, standing=lambda page: shapes[page.name][1] > shapes[page.name][0])
    assert on_disk == by_shape
    assert _labels(on_disk) == ["30об", "31", "31об", "32об", "33"]
