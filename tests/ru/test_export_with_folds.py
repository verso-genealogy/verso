"""An export of a village that writes its folds in the new form holds `persons.json` (persons-v1) beside
`index.json`: a reader of the export's `*.json` as records-v1 passes both by (`records.NOT_RECORDS`)."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.ru.folds_fixture import village
from verso.core.folds.codec import PERSONS
from verso.core.pipeline import records
from verso.core.pipeline.records import export_village
from verso.core.records import schema
from verso.ru.cli import export_gedcom


def _export(tmp_path: Path) -> Path:
    with village(tmp_path / "v") as v:
        export_village(v, tmp_path / "rec")
        return tmp_path / "rec" / v.name


def test_the_record_files_leave_out_the_folds_and_the_index(tmp_path: Path) -> None:
    target = _export(tmp_path)
    assert (target / PERSONS).is_file() and (target / records.INDEX).is_file()
    found = records.record_files(target)
    assert found and not {p.name for p in found} & records.NOT_RECORDS


def test_gedcom_reads_an_export_with_folds(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    target = _export(tmp_path)
    out = tmp_path / "tree.ged"
    assert export_gedcom.main(["--records", str(target), "--standard", "7", "--out", str(out)]) == 0, \
        capsys.readouterr().err
    assert out.read_text(encoding="utf-8").count(" INDI") >= 3      # the records came through


def test_the_records_schema_validates_an_export_with_folds(tmp_path: Path) -> None:
    """Gate G validates the whole export against records-v1: the folds' file is persons-v1's to check — and a book
    beside it is still held to records-v1."""
    target = _export(tmp_path)
    assert schema.validate(target) == []
    (target / "1850" / "broken.json").write_text('{"schema": "records-v1"}\n', encoding="utf-8")
    assert [p.split(":")[0] for p in schema.validate(target)] == ["1850/broken.json"]


def test_a_book_named_persons_in_a_year_is_a_book(tmp_path: Path) -> None:
    """A DSL file `persons.py` in a year directory exports `<YYYY>/persons.json`: a file of records like any."""
    target = _export(tmp_path)
    births = target / "1850" / "zamanilovka_births_1850.json"
    births.rename(births.with_name(PERSONS))
    assert target / "1850" / PERSONS in records.record_files(target)
    assert target / PERSONS not in records.record_files(target)


def test_the_site_reads_the_records_of_an_export_with_folds(tmp_path: Path) -> None:
    from verso.ru.cli import site
    files, _, persons = site._read(_export(tmp_path))  # pyright: ignore[reportPrivateUsage]
    assert files and {node.get("schema") for node in files} == {"records-v1"}
    assert persons is not None and persons["schema"] == "persons-v1"
