"""A names layer kept as three TSV files (`FilesLayer`): what it reads, what it writes, in what order."""
from __future__ import annotations

from pathlib import Path

import pytest

from verso.ru.gender import Gender
from verso.ru.naming.layer_files import (
    COLUMNS, FILES, PAIR_COLUMNS, FilesLayer, LayerFileError, is_base_source, keeps_pairs, read_pairs, read_rows, write_table)
from verso.ru.naming.lexicon import FormsEntry, Layer, NameEntry, PatronymicEntry
from verso.ru.naming.pairs import PatronymicPair

M, F = Gender.MALE, Gender.FEMALE

NAMES = [NameEntry(M, "Зюзей", source="editor"),
         NameEntry(M, "Зюзя", ("Зюзей",), source="mk"),
         NameEntry(None, "Зюзя", ("Зюзей",), "Зюзя", source="mk"),
         NameEntry(F, "Зюзея", ("Зюзеия", "Зюзения"), source="wikidata:Q7")]
FORMS = [FormsEntry(M, "Зюзей", "Зюзья", "Зюзьевич", None, "Зюзьев", "Зюзьева", "editor"),
         FormsEntry(F, "Зюзея", genitive="Зюзеи", source="editor")]
PATRONYMICS = [PatronymicEntry(M, "Зюзьев", "Зюзей", "Зюзьевич", "editor"),
               PatronymicEntry(F, "Зюзьевна", source="editor", old="Зюзьева"),
               PatronymicEntry(F, "Зюзекова", source="editor")]


def _write(layer: FilesLayer) -> None:
    for entry in (*NAMES, *FORMS, *PATRONYMICS):
        layer.put(entry)


def test_every_entry_type_round_trips(tmp_path: Path) -> None:
    layer = FilesLayer(tmp_path, name="corpus", writable=True)
    _write(layer)
    loaded = FilesLayer(tmp_path, name="corpus", writable=False).load()
    assert isinstance(loaded, Layer) and loaded.name == "corpus" and not loaded.writable
    assert sorted(loaded.names.values(), key=repr) == sorted(NAMES, key=repr)
    assert sorted(loaded.forms.values(), key=repr) == sorted(FORMS, key=repr)
    assert sorted(loaded.patronymics.values(), key=repr) == sorted(PATRONYMICS, key=repr)
    for table in (loaded.names, loaded.forms, loaded.patronymics):
        assert all(entry.key == key for key, entry in table.items())


def test_files_are_sorted_by_key_whatever_the_order_of_put(tmp_path: Path) -> None:
    one, two = tmp_path / "one", tmp_path / "two"
    _write(FilesLayer(one, name="a", writable=True))
    other = FilesLayer(two, name="a", writable=True)
    for entry in reversed((*NAMES, *FORMS, *PATRONYMICS)):
        other.put(entry)
    for file in FILES.values():
        assert (one / file).read_bytes() == (two / file).read_bytes()
    lines = (one / "names.tsv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "sex\tname\tbases\tcanonical\tsource\tnote"
    assert [line.split("\t")[:2] for line in lines[1:]] == [["", "Зюзя"], ["F", "Зюзея"], ["M", "Зюзей"], ["M", "Зюзя"]]


def test_put_replaces_its_key_and_keeps_the_note(tmp_path: Path) -> None:
    layer = FilesLayer(tmp_path, name="a", writable=True)
    _write(layer)
    path = tmp_path / "names.tsv"
    path.write_text(path.read_text(encoding="utf-8").replace("\tmk\t\n", "\tmk\tпочему так\n", 1), encoding="utf-8")
    layer.put(NameEntry(None, "Зюзя", ("Зюзей",), source="editor"))
    rows = read_rows(tmp_path)["names"]
    assert [(r["name"], r["source"], r["note"]) for _, r in rows if r["sex"] == ""] == [("Зюзя", "editor", "почему так")]
    assert len(rows) == len(NAMES)


def test_remove_drops_one_key_of_one_table(tmp_path: Path) -> None:
    layer = FilesLayer(tmp_path, name="a", writable=True)
    _write(layer)
    layer.remove("names", (M, "Зюзя"))
    layer.remove("patronymics", (None, "Зюзекова"))
    loaded = layer.load()
    assert (M, "Зюзя") not in loaded.names and (None, "Зюзя") in loaded.names
    assert (None, "Зюзекова") not in loaded.patronymics and len(loaded.forms) == 2
    with pytest.raises(KeyError):
        layer.remove("forms", (M, "Зюзя"))


def test_a_read_only_layer_refuses_to_write(tmp_path: Path) -> None:
    layer = FilesLayer(tmp_path, name="base", writable=False)
    with pytest.raises(TypeError, match="base"):
        layer.put(NAMES[0])
    with pytest.raises(TypeError, match="base"):
        layer.remove("names", NAMES[0].key)


def test_a_missing_table_is_empty_and_the_stamp_follows_the_files(tmp_path: Path) -> None:
    layer = FilesLayer(tmp_path, name="a", writable=True)
    empty = layer.stamp()
    assert layer.load().names == {}
    layer.put(NAMES[0])
    assert layer.stamp() != empty


def test_a_duplicate_key_is_refused_on_load(tmp_path: Path) -> None:
    layer = FilesLayer(tmp_path, name="a", writable=True)
    layer.put(NAMES[0])
    path = tmp_path / "names.tsv"
    path.write_text(path.read_text(encoding="utf-8") + "M\tЗюзей\t\t\tmk\t\n", encoding="utf-8")
    with pytest.raises(LayerFileError, match="Зюзей"):
        layer.load()


def test_a_value_the_file_cannot_hold_is_refused(tmp_path: Path) -> None:
    layer = FilesLayer(tmp_path, name="a", writable=True)
    with pytest.raises(ValueError, match="Зюз"):
        layer.put(NameEntry(M, "Зюз\tей", source="mk"))
    with pytest.raises(ValueError, match="Зюз"):
        layer.put(NameEntry(M, "Зюзей", ("Зюз|ей",), source="mk"))


def test_the_base_sources() -> None:
    for good in ("trebnik1906:5", "wikidata:Q42", "mk", "rule", "editor"):
        assert is_base_source(good)
    for bad in ("", "names.csv", "trebnik1906:", "trebnik1906:x", "wikidata:42", "wikidata:Q", "Петровский", "mk:1"):
        assert not is_base_source(bad)


# -- patronymics.tsv: a row a pair, and the older row a spelling

SON = PatronymicEntry(M, "Зюзеин", "Зюзей", "Зюзеевич", "mk")
DAUGHTER = PatronymicEntry(F, "Зюзеина", "Зюзей", "Зюзеевна", "mk")
BOTH = PatronymicPair("Зюзеин", "Зюзеина", "Зюзей", "Зюзеевич", "Зюзеевна", "mk")
ROW = "Зюзеин\tЗюзеина\tЗюзей\tЗюзеевич\tЗюзеевна\tmk"


def _pins(directory: Path) -> list[str]:
    return (directory / "patronymics.tsv").read_text(encoding="utf-8").splitlines()


def test_a_new_file_keeps_a_row_a_pair(tmp_path: Path) -> None:
    layer = FilesLayer(tmp_path, name="a", writable=True)
    assert keeps_pairs(tmp_path) and layer.pairs() == []
    layer.put(DAUGHTER)
    assert _pins(tmp_path) == ["\t".join(PAIR_COLUMNS), "\tЗюзеина\tЗюзей\t\tЗюзеевна\tmk"]
    layer.put(SON)
    assert _pins(tmp_path)[1:] == [ROW] and layer.pairs() == [BOTH]
    assert layer.load().patronymics == {SON.key: SON, DAUGHTER.key: DAUGHTER}
    layer.remove("patronymics", SON.key)
    assert layer.load().patronymics == {DAUGHTER.key: DAUGHTER}
    with pytest.raises(KeyError):
        layer.remove("patronymics", SON.key)


def test_a_file_of_a_row_a_spelling_stays_so_until_rewritten(tmp_path: Path) -> None:
    write_table(tmp_path, "patronymics", [])
    layer = FilesLayer(tmp_path, name="a", writable=True)
    assert not keeps_pairs(tmp_path)
    layer.put(BOTH)
    assert _pins(tmp_path) == ["\t".join(COLUMNS["patronymics"]), "F\tЗюзеина\tЗюзей\tЗюзеевна\t\tmk",
                               "M\tЗюзеин\tЗюзей\tЗюзеевич\t\tmk"]
    held, rows = layer.load(), read_rows(tmp_path)["patronymics"]
    assert layer.pairs() == [BOTH]
    layer.keep_pairs()
    assert keeps_pairs(tmp_path) and _pins(tmp_path)[1:] == [ROW]
    assert layer.load().patronymics == held.patronymics
    # A reader of the rows sees one shape: the halves, each at its pair's line.
    assert sorted((row for _, row in read_rows(tmp_path)["patronymics"]), key=lambda r: r["sex"]) == [row for _, row in rows]
    assert [line for line, _ in read_rows(tmp_path)["patronymics"]] == [2, 2]


@pytest.mark.parametrize("old", [True, False])
def test_one_edit_takes_pins_out_and_writes_others(tmp_path: Path, old: bool) -> None:
    if old:
        write_table(tmp_path, "patronymics", [])
    layer = FilesLayer(tmp_path, name="a", writable=True)
    layer.put(BOTH)
    respelt = BOTH._replace(old_m="Зюзин", old_f="Зюзина")
    before = _pins(tmp_path)
    with pytest.raises(KeyError):
        layer.put_all([NAMES[0], respelt], unpin=[SON.key, (M, "Нет")])
    assert _pins(tmp_path) == before and not (tmp_path / "names.tsv").exists()     # all or nothing
    layer.put_all([NAMES[0], respelt], unpin=[SON.key, DAUGHTER.key])
    assert layer.pairs() == [respelt] and list(layer.load().names) == [NAMES[0].key]
    assert not list(tmp_path.glob("*.tmp"))


@pytest.mark.parametrize("rows,said", [
    (["Зюзеин\t\tЗюзей\tЗюзеевич\tЗюзеевна\tmk"], "2"),                      # a modern form of no short one
    (["\t\tЗюзей\t\t\tmk"], "2"),
    ([ROW, "Зюзеин\t\tЗюзей\tЗюзеевич\t\tmk"], "3"),                       # a form in two rows
    (["Зюзеин\tЗюзеина"], "2"),
])
def test_a_bad_row_of_pairs_is_named(tmp_path: Path, rows: list[str], said: str) -> None:
    (tmp_path / "patronymics.tsv").write_text("\n".join(["\t".join(PAIR_COLUMNS), *rows]) + "\n", encoding="utf-8")
    with pytest.raises(LayerFileError, match=rf"(line|строка) {said}:"):
        FilesLayer(tmp_path, name="a", writable=False).load()


def test_a_row_no_pair_can_hold_is_named_when_the_file_is_read_as_pairs(tmp_path: Path) -> None:
    write_table(tmp_path, "patronymics", [dict(zip(COLUMNS["patronymics"], ("M", "Зюзеин", "", "Зюзеевич", "", "mk"), strict=True))])
    assert FilesLayer(tmp_path, name="a", writable=False).load().patronymics        # still read
    with pytest.raises(LayerFileError, match="Зюзеевич"):
        read_pairs(tmp_path)
