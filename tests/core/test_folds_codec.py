"""persons-v1: the folds as JSON beside the records export, with their notes and inputs of their own."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from tests.core.test_folds_load import BOOK, FIXTURE
from verso.core.folds.codec import PERSONS, build_schema, decode, dumps, encode, fold_notes, schema_path
from verso.core.folds.load import read_folds
from verso.core.pipeline import records
from verso.core.pipeline.folds import village_identity


@pytest.fixture
def village(toy_workspace: Path) -> Path:
    target = toy_workspace / FIXTURE.name
    shutil.copytree(FIXTURE, target)
    return target


INPUTS = {"code": "c", "index": "i", "files": {}}


def test_encode_decode_fixed_point(village: Path):
    folds, errors = read_folds(village)
    assert errors == []
    doc = encode(folds, village, INPUTS)
    back = decode(json.loads(dumps(doc)))
    assert back == folds
    assert [p.site for p in back.persons] == [p.site for p in folds.persons]
    assert encode(back, village, INPUTS) == doc
    assert doc["persons"][0] == {  # type: ignore[index]
        "id": "foma_lukich", "file": "persons/lukich.py", "line": 4,
        "mentions": [{"id": f"{BOOK}/1850/note/13/who", "slug": "фома_лукич"},
                     {"id": f"{BOOK}/1851/note/5/who", "slug": "фома_лукич"}]}


def test_notes_carried(village: Path):
    path = village / "persons" / "lukich.py"
    text = path.read_text(encoding="utf-8")
    text = text.replace('person("agafja",', '# Агафья: одна и та же в обеих книгах.\nperson("agafja",  # по отчеству')
    text += "# конец\n"
    path.write_text(text, encoding="utf-8")
    folds, _ = read_folds(village)
    doc = encode(folds, village, INPUTS)
    agafja = next(p for p in doc["persons"] if p["id"] == "agafja")  # type: ignore[union-attr, index]
    assert agafja["note"] == "Агафья: одна и та же в обеих книгах.\nпо отчеству"
    assert doc["notes"] == [{"file": "persons/lukich.py",
                             "note": "The invented village's folds, in the core's neutral calls.\nконец"}]
    assert "note" not in doc["persons"][0]  # type: ignore[index]


def test_fold_notes_bind_to_the_statement_they_precede_or_lie_in():
    text = "# file\nimport x\n\n# a\nf(1,\n  # inside a\n  2)\n# b\nf(3)\n# tail\n"
    assert fold_notes(text, [5, 9]) == ({5: "a\ninside a", 9: "b"}, ["file", "tail"])


def test_index_json_unchanged_by_folds(village: Path, tmp_path: Path):
    with_folds = records.export_village(village, tmp_path / "a")
    assert (tmp_path / "a" / village.name / PERSONS).is_file()
    shutil.rmtree(village / "persons")
    records.export_village(village, tmp_path / "b")
    assert not (tmp_path / "b" / village.name / PERSONS).exists()
    a = (tmp_path / "a" / village.name / "index.json").read_bytes()
    assert a == (tmp_path / "b" / village.name / "index.json").read_bytes()
    assert with_folds.records > 0


def test_records_mode_reads_persons_json(village: Path, tmp_path: Path):
    records.export_village(village, tmp_path / "out")
    doc = json.loads((tmp_path / "out" / village.name / PERSONS).read_text(encoding="utf-8"))
    assert set(doc["inputs"]["files"]) == {"persons/lukich.py"} and doc["inputs"]["index"]
    with records.use(tmp_path / "out"):
        identity = village_identity(village)
    assert identity.of(f"{BOOK}/1851/note/5/who") == "foma_lukich"


def test_stale_persons_refuse_records(village: Path, tmp_path: Path):
    records.export_village(village, tmp_path / "out")
    fold = village / "persons" / "lukich.py"
    fold.write_text(fold.read_text(encoding="utf-8") + "# changed\n", encoding="utf-8")
    with records.use(tmp_path / "out"), pytest.raises(records.StaleRecords, match=r"persons/lukich\.py changed"):
        village_identity(village)
    (tmp_path / "out" / village.name / PERSONS).unlink()
    with records.use(tmp_path / "out"), pytest.raises(records.StaleRecords, match=r"persons\.json is not"):
        village_identity(village)


def test_schema_matches_committed():
    assert json.loads(schema_path().read_text(encoding="utf-8")) == build_schema()


def test_a_document_validates_against_the_schema(village: Path):
    jsonschema = pytest.importorskip("jsonschema")
    folds, _ = read_folds(village)
    jsonschema.Draft202012Validator(build_schema()).validate(json.loads(dumps(encode(folds, village, INPUTS))))
