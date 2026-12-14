"""verso.core.scans.marking — which pages each frame of a marked album holds, as its stanza keeps it: read, checked
and written back line for line."""
from __future__ import annotations

import tomllib

import pytest

from verso.core.scans import marking, stanza
from verso.core.scans.marking import MarkedFrame, Marking, Problem

STANZA = '''[album."Маниловка 1900"]
frames = "spread"
checked = true
selective = true
marking = [
  { file = "IMG_0001.jpg", size = 1200, kind = "none", pages = [] },
  { file = "IMG_0002.jpg", size = 1300, anchor = "8", pages = ["7об", "8"] },
  { file = "IMG_0003.jpg", size = 1301, kind = "repeat", of = "IMG_0002.jpg", pages = [] },
  { file = "IMG_0004.jpg", kind = "page", manual = ["88об"], turn = 180, pages = ["88об"] },
  { file = "IMG_0005.jpg", size = 1290 },
]
'''


def _body(text: str = STANZA) -> dict[str, object]:
    return tomllib.loads(text)["album"]["Маниловка 1900"]


def test_a_marking_reads_frame_by_frame_in_its_order():
    read = marking.read(_body())
    assert read is not None and read.checked and read.selective
    assert [f.file for f in read.frames] == [f"IMG_000{i}.jpg" for i in range(1, 6)]
    assert read.frames[1] == MarkedFrame("IMG_0002.jpg", size=1300, anchor="8", pages=("7об", "8"))
    assert read.frames[2].kind == "repeat" and read.frames[2].of == "IMG_0002.jpg" and read.frames[2].pages == ()
    assert read.frames[3] == MarkedFrame("IMG_0004.jpg", kind="page", manual=("88об",), turn=180, pages=("88об",))
    assert read.frames[4].pages is None          # not marked yet
    assert marking.problems(_body()) == ()


def test_the_lines_written_read_back_as_they_were():
    read = marking.read(_body())
    assert read is not None
    lines = marking.render(read)
    assert lines[:3] == ["checked = true", "selective = true", "marking = ["]
    assert lines[4] == '  { file = "IMG_0002.jpg", size = 1300, anchor = "8", pages = ["7об", "8"] },'
    again = marking.read(tomllib.loads("\n".join(lines)))
    assert again == read
    # One line a frame: a frame's decision is an edit of its own line.
    assert len(lines) == len(read.frames) + 4


def test_a_file_name_is_quoted_as_toml_quotes_it():
    frame = MarkedFrame('Ф.Р-1 оп.2 "д".3 л.1\\2.jpg', pages=("1",))
    text = "marking = [\n  " + marking.render_frame(frame) + ",\n]"
    assert marking.read(tomllib.loads(text)) == Marking(frames=(frame,))


def test_labels_are_kept_as_a_page_is_labelled():
    body = tomllib.loads('marking = [{ file = "a.jpg", anchor = "046 А", pages = ["045Об", "046а"] }]')
    read = marking.read(body)
    assert read is not None
    assert read.frames[0].anchor == "46а" and read.frames[0].pages == ("45об", "46а")


def test_an_album_without_a_marking_has_none():
    assert marking.read({"frames": "spread"}) is None
    assert marking.read({"marking": []}) == Marking()


@pytest.mark.parametrize(("entry", "problem", "kept"), [
    ('{ file = "a.jpg", kind = "cover" }', Problem(1, "kind", "bad_value", "a.jpg"), MarkedFrame("a.jpg")),
    ('{ file = "a.jpg", turn = 45 }', Problem(1, "turn", "bad_value", "a.jpg"), MarkedFrame("a.jpg")),
    ('{ file = "a.jpg", turn = true }', Problem(1, "turn", "bad_value", "a.jpg"), MarkedFrame("a.jpg")),
    ('{ file = "a.jpg", size = -1 }', Problem(1, "size", "bad_value", "a.jpg"), MarkedFrame("a.jpg")),
    ('{ file = "a.jpg", pages = ["1", "1об", "2"] }', Problem(1, "pages", "bad_value", "a.jpg"),
     MarkedFrame("a.jpg")),
    ('{ file = "a.jpg", pages = "7об" }', Problem(1, "pages", "bad_value", "a.jpg"), MarkedFrame("a.jpg")),
    ('{ file = "a.jpg", manual = [7] }', Problem(1, "manual", "bad_value", "a.jpg"), MarkedFrame("a.jpg")),
    ('{ file = "a.jpg", anchor = 8 }', Problem(1, "anchor", "bad_value", "a.jpg"), MarkedFrame("a.jpg")),
    ('{ file = "a.jpg", anchr = "8" }', Problem(1, "anchr", "unknown_key", "a.jpg"), MarkedFrame("a.jpg")),
    ('{ file = "a.jpg", kind = "none", anchor = "8" }', Problem(1, "anchor", "unused", "a.jpg"),
     MarkedFrame("a.jpg", kind="none", anchor="8")),
    ('{ file = "a.jpg", of = "b.jpg" }', Problem(1, "of", "unused", "a.jpg"), MarkedFrame("a.jpg", of="b.jpg")),
    ('{ file = "a.jpg", kind = "repeat", of = "b.jpg" }', Problem(1, "of", "of_unknown", "a.jpg"),
     MarkedFrame("a.jpg", kind="repeat")),
])
def test_a_value_that_does_not_read_is_dropped_and_named(entry: str, problem: Problem, kept: MarkedFrame):
    body = tomllib.loads(f"marking = [{entry}]")
    assert marking.problems(body) == (problem,)
    read = marking.read(body)
    assert read is not None and read.frames == (kept,)


def test_an_entry_that_names_no_frame_or_one_again_is_dropped_whole():
    body = tomllib.loads('marking = [{ file = "a.jpg" }, { anchor = "3" }, "b.jpg", { file = "a.jpg", pages = [] }]')
    assert marking.problems(body) == (Problem(2, "file", "no_file"), Problem(3, "", "not_a_table"),
                                      Problem(4, "file", "twice", "a.jpg"))
    read = marking.read(body)
    assert read is not None and read.frames == (MarkedFrame("a.jpg"),)


def test_switches_of_the_wrong_kind_are_off():
    body = tomllib.loads('checked = "yes"\nmarking = "IMG_1.jpg"')
    assert marking.problems(body) == (Problem(0, "checked", "bad_value"), Problem(0, "marking", "not_a_list"))
    assert marking.read(body) is None       # no marking at all: the album reads as if it had none


def test_a_name_composed_otherwise_is_the_same_frame():
    import unicodedata
    whole, decomposed = "Йошкин 1.jpg", unicodedata.normalize("NFD", "Йошкин 1.jpg")
    assert whole != decomposed
    read = marking.read({"marking": [{"file": whole, "pages": ["1"]}]})
    assert read is not None and read.frame(decomposed) == read.frames[0]
    assert marking.problems({"marking": [{"file": whole}, {"file": decomposed}]}) == (
        Problem(2, "file", "twice", decomposed),)


def test_del_in_a_file_name_is_written_as_toml_reads_it():
    frame = MarkedFrame("a\x7fb.jpg", pages=("1",))
    assert marking.read(tomllib.loads("marking = [\n  " + marking.render_frame(frame) + ",\n]")) == Marking(
        frames=(frame,))


def test_pages_that_contradict_the_kind_are_named():
    body = tomllib.loads('marking = [{ file = "a.jpg", kind = "none", pages = ["1"] }, '
                         '{ file = "b.jpg", kind = "page", pages = ["2", "2об"] }]')
    assert marking.problems(body) == (Problem(1, "pages", "unused", "a.jpg"), Problem(2, "pages", "bad_value", "b.jpg"))


def test_a_marked_album_s_page_turns_with_its_frame():
    album = stanza.parse(STANZA + 'rotate = 90\nrotate_frames = { "88об" = 270, "8" = 0 }\n').albums["Маниловка 1900"]
    assert album.rotation_for("88об") == 180 and album.rotation_for("8") == 90 and album.rotation_for("кадр5") == 90
    assert stanza.rotation  # the public `rotation` asks `rotation_for`


def test_the_stanza_carries_its_marking_and_its_scan_numbering():
    album = stanza.parse(STANZA + 'scan_folio = [3001, "200"]\n').albums["Маниловка 1900"]
    assert album.marking == marking.read(_body())
    assert album.scan_folio == (3001, "200")


def test_a_stanza_without_the_new_keys_reads_as_before():
    album = stanza.parse('[album."Маниловка 1900"]\nframes = "spread"\nsingle = ["090об"]\n'
                         'scan_folio = ["3001", 200]\n').albums["Маниловка 1900"]
    assert album.marking is None and album.scan_folio is None
    assert album.single == frozenset({"90об"})


def test_a_marked_frame_turns_by_its_own_entry_not_by_its_label():
    album = stanza.parse(STANZA + 'rotate = 90\nrotate_frames = { "88об" = 270 }\n').albums["Маниловка 1900"]
    assert album.turn_of("88об", "IMG_0004.jpg") == 180
    assert album.turn_of("8", "IMG_0002.jpg") == 90          # the album's, not rotate_frames'
    assert album.turn_of("кадр9", "IMG_0009.jpg") == 90       # a frame the marking does not list
    plain = stanza.parse('[album."A"]\nrotate = 90\nrotate_frames = { "12" = 0 }\n').albums["A"]
    assert plain.turn_of("12", "anything.jpg") == 0 and plain.turn_of("13", "x.jpg") == 90
