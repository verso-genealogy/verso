from __future__ import annotations

from pathlib import Path

import pytest

from tests.ru.proofsheet.fixture import BIRTHS, BOOK, SHELFMARK, VILLAGE, export_mini
from verso.core.proofsheet.spec import parse_spec
from verso.ru.proofsheet.kinds import CROP_KINDS
from verso.ru.proofsheet.records import PART, RecordIndex, RecordsMissing


@pytest.fixture
def index(tmp_path: Path) -> RecordIndex:
    return RecordIndex.load(export_mini(tmp_path), VILLAGE)


def test_part_codes_are_the_kinds_of_the_export():
    assert PART == {"birth": 1, "marriage": 2, "death": 3, "household": 1, "listed": 1}


def test_record_and_persona_refs(index: RecordIndex):
    ref = index.get(f"{BIRTHS}/m2")
    assert ref is not None
    assert (ref.part, ref.number, ref.gender, ref.year, ref.page, ref.person) == (1, 2, "м", 1900, None, None)
    assert (ref.village, ref.shelfmark, ref.kind) == (BOOK, SHELFMARK, "birth")
    persona = index.get(f"{BIRTHS}/m2/child")
    assert persona is not None and persona.person == "child"
    assert (persona.part, persona.number, persona.gender, persona.year, persona.page) == (1, 2, "м", 1900, None)


def test_marriage_has_no_sex(index: RecordIndex):
    ref = index.get(f"r1:{BOOK}/384-961-387/1899/marriage/4")
    assert ref is not None and (ref.part, ref.gender, ref.number) == (2, "", 4)


def test_quote_of_a_record_and_of_a_persona(index: RecordIndex):
    quote = index.quote([f"{BIRTHS}/m2"])
    assert "№ м2" in quote.header and "1900" in quote.header
    assert any("Тимоѳей" in text for _, text in quote.lines)
    assert len(quote.lines) > 1
    only = index.quote([f"{BIRTHS}/m2"], roles=("child",))
    assert [("Тимоѳей" in text) for _, text in only.lines[:1]] == [True]
    assert not any("Семенов" in text for _, text in only.lines[:1])
    assert index.quote([f"{BIRTHS}/m2/child"]).lines[0] == only.lines[0]
    two = index.quote([f"{BIRTHS}/m2", f"{BIRTHS}/m8"])
    assert "№ м2" in two.header and "№ м8" in two.header


def test_unknown_id_is_none(index: RecordIndex):
    assert index.get(f"{BIRTHS}/m999") is None
    assert index.get(f"{BIRTHS}/m2/nobody") is None


def test_missing_export_says_how_to_make_it(tmp_path: Path):
    with pytest.raises(RecordsMissing, match="verso export-records"):
        RecordIndex.load(tmp_path, VILLAGE)


def test_persons_json_is_passed_by(tmp_path: Path):
    root = export_mini(tmp_path)
    (root / VILLAGE / "1900" / "persons.json").write_text('{"schema": "persons-v1", "persons": []}', encoding="utf-8")
    assert RecordIndex.load(root, VILLAGE).get(f"{BIRTHS}/m2") is not None


EXAMPLE = f'''
schema = "proofsheet-v1"
id = "toy-1900-godparents"
rev = 1
title = "t"
date = "2026-12-08"
intro = "i"
[source]
album = "А"
[[question]]
id = "q1"
kind = "fold"
title = "t"
none_found = true
pro = "p"
ask = "a"
[[question.part]]
key = "a"
text = "x"
[[question.crop]]
kind = "record"
record = "{BIRTHS}/m2"
caption = "c"
[[question.crop]]
kind = "box"
album = "А"
folio = "кадр7"
box = [0.1, 0.1, 0.5, 0.5]
caption = "c"
[[question.crop]]
kind = "spread"
record = "{BIRTHS}/m2"
band = [0.1, 0.5]
layout = "side"
caption = "c"
[[question.crop]]
kind = "column"
album = "А"
folio = "кадр7"
part = 1
col = "name"
caption = "c"
[[question.crop]]
kind = "page"
folio = "кадр7"
caption = "c"
marks = [{{ record = "{BIRTHS}/m2", role = "current" }}]
'''


def test_crop_kinds_cover_the_spec_example():
    import tomllib
    spec, findings = parse_spec(tomllib.loads(EXAMPLE), CROP_KINDS)
    assert [(f.code, f.where, str(f.message)) for f in findings] == []
    assert spec is not None
    assert set(CROP_KINDS) == {"record", "box", "spread", "column", "page"}
