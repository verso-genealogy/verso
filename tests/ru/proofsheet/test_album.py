from __future__ import annotations

from pathlib import Path

from verso.core.scans.stanza import RecordWindow, Stanza, Stanzas
from verso.core.scans.window import Box
from verso.ru.proofsheet.album import (
    album_candidates, album_dir, album_dirs, durable_album, near_labels, windows_for,
)
from verso.ru.proofsheet.records import RecordRef

BOX = Box(0.1, 0.2, 0.9, 0.4)


def ref(number: int | None = 17, *, page: str | None = "2об", year: int | None = 1901, gender: str = "м") -> RecordRef:
    return RecordRef(id="r1:x", village="Собакевичи", shelfmark="1-2-3", year=year, kind="birth", part=1,
                     number=number, gender=gender, page=page, person=None)


def win(folio: str, *, number: int = 17, year: int | None = 1901, piece: int = 1, album: str = "Собакевичи 1901",
        gender: str = "м") -> RecordWindow:
    return RecordWindow(album=album, folio=folio, part=1, record=number, box=BOX, gender=gender, year=year,
                        piece=piece)


def test_album_by_year_and_shelfmark() -> None:
    titles = ["Собакевичи 1901 (АРХ 1-2-3)", "Собакевичи 1901 (АРХ 1-2-4)", "Собакевичи 1902"]
    assert album_candidates(titles, year=1901, shelfmark="1-2-4", roll=False) == ["Собакевичи 1901 (АРХ 1-2-4)"]
    assert album_candidates(titles, year=1901, shelfmark=None, roll=False) == titles[:2]


def test_titles_without_shelfmark_win_when_none_carries_it() -> None:
    titles = ["Собакевичи 1901 (АРХ 1-2-3)", "Собакевичи 1901"]
    assert album_candidates(titles, year=1901, shelfmark="9-9-9", roll=False) == ["Собакевичи 1901"]


def test_shelfmark_spaces_ignored() -> None:
    assert album_candidates(["Собакевичи 1901 (АРХ 1-2-3А)"], year=1901, shelfmark="1-2-3 А", roll=False) == [
        "Собакевичи 1901 (АРХ 1-2-3А)"]


def test_same_album_titles_are_one() -> None:
    titles = ["Собакевичи 1901", "Собакевичи 1901 (АРХ 1-2-3)"]
    assert len(album_candidates(titles, year=1901, shelfmark="1-2-3", roll=False)) == 1


def test_roll_and_book_of_one_year() -> None:
    titles = ["Собакевичи 1858 РС-10", "Собакевичи 1858"]
    assert album_candidates(titles, year=1858, shelfmark=None, roll=True) == ["Собакевичи 1858 РС-10"]
    assert album_candidates(titles, year=1858, shelfmark=None, roll=False) == ["Собакевичи 1858"]


def test_no_year_no_candidates() -> None:
    assert album_candidates(["Собакевичи 1901"], year=None, shelfmark=None, roll=False) == []


def test_near_labels() -> None:
    labels = ["529об", "530", "530об", "531"]
    assert near_labels("530", labels) == {"530", "530об", "529об", "531"}


def test_windows_on_the_leaf_and_its_facing_page() -> None:
    labels = ["2", "2об", "3", "40"]
    stz = Stanzas(albums={}, windows=(win("3", year=None), win("2об", year=None), win("40", year=None)))
    got = windows_for(stz, album="Собакевичи 1901", labels=labels, ref=ref())
    assert [w.folio for w in got] == ["2об", "3"]


def test_window_of_other_year_not_taken() -> None:
    labels = ["2об", "3", "40", "90"]
    album = "Собакевичи 1901-1902"
    stz = Stanzas(albums={}, windows=(
        win("2об", album=album, year=1901), win("2об", album=album, year=1902),
        win("90", album=album, year=1901), win("90", album=album, year=1902), win("40", album=album, year=None)))
    got = windows_for(stz, album=album, labels=labels, ref=ref())
    assert [(w.folio, w.year) for w in got] == [("2об", 1901), ("90", 1901)]


def test_pieces_sorted() -> None:
    stz = Stanzas(albums={}, windows=(win("2об", piece=2), win("2об", piece=1)))
    got = windows_for(stz, album="Собакевичи 1901", labels=["2об"], ref=ref())
    assert [w.piece for w in got] == [1, 2]


def test_record_without_a_leaf_takes_windows_by_key() -> None:
    labels = ["2об", "40"]
    stz = Stanzas(albums={}, windows=(win("40", year=None), win("2об", year=None), win("40", number=9)))
    got = windows_for(stz, album="Собакевичи 1901", labels=labels, ref=ref(page=None))
    assert [w.folio for w in got] == ["2об", "40"]


def test_windows_only_on_known_folios() -> None:
    stz = Stanzas(albums={}, windows=(win("77"),))
    assert windows_for(stz, album="Собакевичи 1901", labels=["2об"], ref=ref(page=None)) == []


def test_record_without_number_has_no_windows() -> None:
    stz = Stanzas(albums={}, windows=(win("2об"),))
    assert windows_for(stz, album="Собакевичи 1901", labels=["2об"], ref=ref(number=None)) == []


def test_album_and_frames_directory_by_same_album(tmp_path: Path) -> None:
    (tmp_path / "Собакевичи 1901 (АРХ 1-2-3)").mkdir()
    (tmp_path / "Собакевичи 1902").mkdir()
    assert album_dir(tmp_path, "Собакевичи 1901") == tmp_path / "Собакевичи 1901 (АРХ 1-2-3)"
    assert album_dir(tmp_path, "Собакевичи 1903") is None
    (tmp_path / "Собакевичи 1901 (АРХ 1-2-4)").mkdir()
    assert album_dir(tmp_path, "Собакевичи 1901") is None
    assert [p.name for p in album_dirs(tmp_path, "Собакевичи 1901")] == [
        "Собакевичи 1901 (АРХ 1-2-3)", "Собакевичи 1901 (АРХ 1-2-4)"]


def test_slash_in_title_is_division_slash_on_disk(tmp_path: Path) -> None:
    (tmp_path / "Собакевичи 1901∕1902").mkdir()
    assert album_dir(tmp_path, "Собакевичи 1901/1902") == tmp_path / "Собакевичи 1901∕1902"


def test_missing_frames_root() -> None:
    assert album_dirs(Path("/nonexistent-frames-root"), "Собакевичи 1901") == []


def test_durable_album_by_same_album_not_substring() -> None:
    a = Stanza(title="Собакевичи 1901", frames="spread")
    roll = Stanza(title="Собакевичи 1901 РС-7 (АРХ 5-5-5)")
    stz = Stanzas(albums={a.title: a, roll.title: roll})
    assert durable_album(stz, "Собакевичи 1901 (АРХ 1-2-3)") is a
    assert durable_album(stz, "Собакевичи 1901") is a
    assert durable_album(stz, "Собакевичи 1902") is None


def test_shelfmark_digits_are_not_a_year() -> None:
    """A шифр whose digits read like a year does not make the title a year's album."""
    assert album_candidates(["Собакевичи 1902 (АРХ 1901-2-3)"], year=1901, shelfmark=None, roll=False) == []
    assert album_candidates(["Собакевичи 1902 (АРХ 1901-2-3)"], year=1901, shelfmark="1901-2-3", roll=False) == []


def test_same_album_collapse_keeps_the_first_given() -> None:
    """The village's scans.toml titles come first, so the durable title is the one that survives."""
    durable, cached = "Собакевичи 1901", "Собакевичи 1901 (АРХ 1-2-3)"
    assert album_candidates([durable, cached], year=1901, shelfmark=None, roll=False) == [durable]
    assert album_candidates([cached, durable], year=1901, shelfmark=None, roll=False) == [cached]
