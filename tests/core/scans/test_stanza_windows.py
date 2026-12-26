"""verso.core.scans.stanza — the remembered record windows of `scans.toml`, read and never written."""
from __future__ import annotations

from verso.core.scans.stanza import MAX_ANGLE, ON_FRAME, RecordWindow, normalize_record, parse, same_album
from verso.core.scans.window import Box

ALBUM = "Собакевичи 1901"


def _file(*boxes: str) -> str:
    return f'[album."{ALBUM}"]\nframes = "side"\n' + "".join(boxes)


def _box(folio="1об", part=1, record="5", box="[0.1, 0.2, 0.9, 0.3]", extra="") -> str:
    return f'[[album."{ALBUM}".box]]\nfolio = "{folio}"\npart = {part}\nrecord = {record}\nbox = {box}\n{extra}'


def test_windows_are_read_with_every_field():
    text = _file(_box(extra='gender = "м"\nnote = "x"\nyear = 1901\npiece = 2\nangle = -1.5\n'))
    stanzas = parse(text)
    assert stanzas.windows == (RecordWindow(
        album=ALBUM, folio="1об", part=1, record=5, box=Box(0.1, 0.2, 0.9, 0.3),
        gender="м", note="x", year=1901, piece=2, angle=-1.5),)


def test_a_window_says_what_it_is_a_fraction_of():
    """`on = "frame"` — the whole frame as shot; no key, or a word this reader does not know — the page's leaf."""
    text = _file(_box(extra='on = "frame"\n'), _box(), _box(extra='on = "sheet"\n'), _box(extra="on = 1\n"))
    assert [w.on for w in parse(text).windows] == [ON_FRAME, "", "", ""]


def test_malformed_windows_are_skipped():
    text = _file(_box(box="[0.1, 0.2, 0.9]"), _box(extra="angle = 46\n"), _box(extra="angle = true\n"))
    stanzas = parse(text)
    assert stanzas.windows == ()
    assert ALBUM in stanzas.albums
    assert MAX_ANGLE == 45.0
    assert parse(_file(_box(extra="angle = -46\n"))).windows == ()
    assert parse(_file(_box(extra='angle = "3"\n'))).windows == ()
    assert len(parse(_file(_box(extra="angle = 45\n"))).windows) == 1


def test_record_numbers_fold():
    text = _file(_box(record="56"), _box(record='"1в"', folio="2"))
    stanzas = parse(text)
    for record in (56, "56"):
        assert len(stanzas.remembered(album=ALBUM, part=1, record=record)) == 1
    assert stanzas.windows[1].record == "1в"
    assert normalize_record("56") == 56 and normalize_record("1в") == "1в"
    assert len(stanzas.remembered(album=ALBUM, part=1, record="1в")) == 1


def test_unspecified_gender_matches_either_side():
    text = _file(_box(record="7", extra='gender = "м"\n'), _box(record="7", folio="2"))
    stanzas = parse(text)
    assert len(stanzas.remembered(album=ALBUM, part=1, record=7)) == 2
    assert len(stanzas.remembered(album=ALBUM, part=1, record=7, gender="м")) == 2
    assert [w.folio for w in stanzas.remembered(album=ALBUM, part=1, record=7, gender="ж")] == ["2"]


def test_year_filters_only_when_both_have_one():
    text = _file(_box(extra="year = 1901\n"), _box(folio="2", extra="year = 1902\n"), _box(folio="3"))
    stanzas = parse(text)
    assert [w.folio for w in stanzas.remembered(album=ALBUM, part=1, record=5)] == ["1об", "2", "3"]
    assert [w.folio for w in stanzas.remembered(album=ALBUM, part=1, record=5, year=1901)] == ["1об", "3"]


def test_remembered_keeps_file_order_and_part():
    text = _file(_box(folio="9"), _box(folio="1", part=2), _box(folio="3"))
    stanzas = parse(text)
    assert [w.folio for w in stanzas.remembered(album=ALBUM, part=1, record=5)] == ["9", "3"]


def test_same_album_takes_the_title_before_the_shelfmark():
    assert same_album("Собакевичи 1901", "Собакевичи 1901 (АРХ 1-2-3)")
    assert same_album("Собакевичи 1901 (АРХ 1-2-3)", "Собакевичи 1901")
    assert same_album("Собакевичи 1901", "Собакевичи 1901")
    assert not same_album("Собакевичи 1901", "Собакевичи 1901 РС-7 (…)")


def test_no_windows_by_default():
    assert parse(_file()).windows == ()
