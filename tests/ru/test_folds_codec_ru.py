"""persons-v1 on the Russian books' vocabulary: what `person(…)` says round-trips through JSON as written."""
from __future__ import annotations

import json
from pathlib import Path

from tests.ru.folds_fixture import village
from verso.core.folds.codec import decode, dumps, encode
from verso.core.folds.load import read_folds
from verso.core.pipeline import records
from verso.core.pipeline.folds import village_identity
from verso.ru.folds.calls import options_of
from verso.ru.folds.vocabulary import Date, Death, Known, Name, Reject, Residence


def test_options_round_trip(tmp_path: Path):
    with village(tmp_path) as v:
        folds, errors = read_folds(v)
        assert errors == []
        doc = encode(folds, v, {"code": "", "index": "", "files": {}})
        back = decode(json.loads(dumps(doc)))
        assert back == folds
        for a, b in zip(folds.persons, back.persons, strict=True):
            assert options_of(a) == options_of(b)
        foma = options_of(back.persons[0])
        assert foma.name == Name(surname="Брюквин", aliases=("Брюквинъ",))
        assert foma.reject == (Reject(Name(patronymic="Игнатьевич")),)
        assert foma.known == (Known(Death(date=Date(1890, range="after"))),)
        assert foma.fixed == (Residence("Заманиловка"),)
        written = doc["persons"][0]["written"]  # type: ignore[index]
        assert written["known"] == [{"kind": "Known", "facts": [{"kind": "Death", "date": {
            "kind": "Date", "year": 1890, "range": "after"}}]}]
        assert doc["persons"][0]["note"] == "Фома: жених 1849 года и отец 1850-го."  # type: ignore[index]


def test_export_and_identity_from_json(tmp_path: Path):
    with village(tmp_path) as v:
        records.export_village(v, tmp_path / "out")
        direct = village_identity(v)
        with records.use(tmp_path / "out"):
            from_json = village_identity(v)
        assert from_json.partition() == direct.partition()
        assert direct.of("r1:Заманиловка/12-3-45/1849/marriage/3/groom") == "foma_lukich_brjukvin"
        assert direct.derived("ignatij_brjukvin")
