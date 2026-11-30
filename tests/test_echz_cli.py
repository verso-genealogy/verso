"""`verso echz`: a дело named by лист alone read off its notes as the binary search reads it, notes.json kept to
its own дело, the archive saved with the meta, a download that missed pages failing, no token said in a line.
The cases are invented."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from verso.ru.archives.kaisa import Delo, bare_folios, folio_index, pages_for
from verso.ru.cli import echz

BARE = {1: "001.jpg", 2: "001об-002.jpg", 3: "002об-003.jpg", 4: "004.jpg"}


def test_a_complete_note_map_of_bare_names_finds_every_page():
    assert pages_for("1-4", BARE, 4) == [1, 2, 3, 4]
    assert pages_for("4", BARE, 4) == [4]
    assert folio_index(BARE)["1"] == [1, 2]


def test_scan_numbers_with_no_evidence_are_no_folios():
    numbered = {1: "0027.jpg", 2: "0028.jpg"}
    assert not bare_folios(numbered.values())
    assert pages_for("27-28", numbered, 2) == []


class _Client:
    """A reading room answering from memory: one дело, and a download that misses what it is told to."""

    def __init__(self, code: str = "Ф. 777 Оп. 3 Д. 41", missed: tuple[int, ...] = ()) -> None:
        self.code, self.missed = code, missed

    def find_delo(self, fund: str, delo: str, opis: str) -> Delo:
        return Delo(code=self.code, object_id=7, title="Метрическая книга", dates="1850", folios=4,
                    urls=[f"u{i}" for i in range(1, 5)])

    def download(self, delo: Delo, pages: list[int], target: str, names: dict[int, str], workers: int):
        return len(pages) - len(self.missed), list(self.missed)


@pytest.fixture
def room(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    clients: list[_Client] = [_Client()]
    monkeypatch.setattr(echz, "_client", lambda archive: clients[0])  # pyright: ignore[reportUnknownLambdaType]
    return clients


def test_meta_saves_its_archive(room):
    assert echz.main(["--archive", "gato", "meta", "777", "3", "41"]) == 0
    assert json.loads(Path(echz.META).read_text(encoding="utf-8"))["archive"] == "gato"


def test_notes_of_another_delo_are_removed_and_of_the_same_kept(room):
    echz.main(["meta", "777", "3", "41"])
    Path(echz.NOTES).write_text(json.dumps({"1": "001.jpg"}), encoding="utf-8")
    echz.main(["meta", "777", "3", "41"])
    assert Path(echz.NOTES).exists()                          # the same дело: its harvest kept
    room[0] = _Client(code="Ф. 418 Оп. 2 Д. 95")
    echz.main(["meta", "418", "2", "95"])
    assert not Path(echz.NOTES).exists()                      # another дело: the old names would mislead get


def test_another_archive_than_the_meta_s_is_refused(room):
    echz.main(["--archive", "gato", "meta", "777", "3", "41"])
    with pytest.raises(SystemExit) as stopped:
        echz.main(["--archive", "gavo", "get", "all"])
    assert "gato" in str(stopped.value.code)


def test_a_download_that_missed_pages_exits_1(room):
    echz.main(["meta", "777", "3", "41"])
    Path(echz.NOTES).write_text(json.dumps({str(k): v for k, v in BARE.items()}), encoding="utf-8")
    assert echz.main(["get", "1-4"]) == 0
    room[0] = _Client(missed=(3,))
    assert echz.main(["get", "1-4"]) == 1


def test_no_token_is_a_line_not_a_traceback(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as stopped:
        echz._client("gavo")  # pyright: ignore[reportPrivateUsage]
    assert "echz_token.txt" in str(stopped.value.code)


def test_one_odd_name_among_scan_numbers_is_no_evidence():
    """A whole map takes a share of evidence (`BARE_SHARE`): one spread among scan numbers reads none as a лист."""
    mixed = {i: f"{i:04d}.jpg" for i in range(1, 40)} | {19: "019об-020.jpg"}
    assert not bare_folios(mixed.values(), 0.25)
    assert pages_for("27-28", mixed, 39) == []
    assert bare_folios(["0027.jpg", "019об-020.jpg"])          # a few probes (`locate`): one is enough


def test_notes_and_get_take_the_archive_meta_saved(room, monkeypatch):
    asked: list[str] = []
    monkeypatch.setattr(echz, "_client", lambda archive: asked.append(archive) or room[0])  # pyright: ignore[reportUnknownLambdaType]
    echz.main(["--archive", "gato", "meta", "777", "3", "41"])
    Path(echz.NOTES).write_text(json.dumps({str(k): v for k, v in BARE.items()}), encoding="utf-8")
    echz.main(["get", "1-4"])
    assert asked == ["gato", "gato"]


def test_a_meta_from_before_the_archive_was_saved_is_the_default_s(room):
    Path(echz.META).write_text(json.dumps({"code": "Ф. 777 Оп. 3 Д. 41", "objectId": 7, "urls": ["u1"]}),
                               encoding="utf-8")
    Path(echz.NOTES).write_text(json.dumps({"1": "001.jpg"}), encoding="utf-8")
    echz.main(["--archive", "gato", "meta", "777", "3", "41"])     # the same code, another archive
    assert not Path(echz.NOTES).exists()
