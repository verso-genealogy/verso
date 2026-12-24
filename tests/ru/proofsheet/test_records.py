from __future__ import annotations

import json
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
    assert quote.header == "Рождение 1900 № м2"
    assert any("Тимоѳей" in text for _, text in quote.lines)
    assert len(quote.lines) > 1
    two = index.quote([f"{BIRTHS}/m2", f"{BIRTHS}/m8"])
    assert "№ м2" in two.header and "№ м8" in two.header


def test_roles_keep_only_those_persona_lines(index: RecordIndex):
    child = index.quote([f"{BIRTHS}/m2"], roles=("child",))
    assert [label for label, _ in child.lines] == ["младенец"]
    assert "Тимоѳей" in child.lines[0][1]
    assert child.header == "Рождение 1900 № м2"
    godparents = index.quote([f"{BIRTHS}/m2"], roles=("godparent",))
    assert [label for label, _ in godparents.lines] == ["восприемник", "восприемник"]


def test_status_is_what_the_book_wrote_not_the_default(index: RecordIndex):
    father = index.quote([f"{BIRTHS}/m2/father"])
    assert father.lines == (("отец", "Іоаннъ Семеновъ Примеровъ"),)


def test_a_godparent_persona_id(index: RecordIndex):
    ref = index.get(f"{BIRTHS}/m2/godparent2")
    assert ref is not None and (ref.person, ref.number, ref.gender) == ("godparent2", 2, "м")
    lines = index.quote([f"{BIRTHS}/m2/godparent2"]).lines
    assert len(lines) == 1 and lines[0][0] == "восприемник"


def test_quote_of_an_unknown_id_names_it(index: RecordIndex):
    with pytest.raises(LookupError, match="m999"):
        index.quote([f"{BIRTHS}/m999"])


def _hand_export(tmp_path: Path, ids: list[str], skipped: dict[str, str] | None = None) -> Path:
    base = tmp_path / "ex" / "Село"
    (base / "1900").mkdir(parents=True)
    records = [{"id": i, "label": "x", "kind": "birth", "written": {}, "persons": []} for i in ids]
    doc = {"schema": "records-v1", "documents": [{"id": "d", "pages": [{"page": "5об", "records": records}]}]}
    (base / "1900" / "f.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    (base / "index.json").write_text(json.dumps({"schema": "records-v1", "files": {}, "skipped": skipped or {}}),
                                     encoding="utf-8")
    return tmp_path / "ex"


def test_odd_ids_read(tmp_path: Path):
    ids = ["r1:Б/1-2-3/1900/birth/m2", "r1:Б/1-2-3/1900/birth/m2~2", "r1:Б/1-2-3/1900/birth/_1",
           "r1:Б/1-2-3/1900/birth/m_2", "r1:Б/1-2-3;ч2/1900/marriage/4", "r1:А%2FБ/1-2-3/1900/death/7",
           "r1:Б/1-2-3/birth/5"]
    index = RecordIndex.load(_hand_export(tmp_path, ids), "Село")
    plain, repeat = index.get(ids[0]), index.get(ids[1])
    assert plain is not None and repeat is not None and plain is not repeat and plain.number == repeat.number == 2
    assert [index.get(i).number for i in ids[2:4]] == [None, None]  # type: ignore[union-attr]
    part = index.get(ids[4])
    assert part is not None and (part.shelfmark, part.part, part.kind) == ("1-2-3", 2, "marriage")
    slash = index.get(ids[5])
    assert slash is not None and slash.village == "А/Б" and slash.part == 3
    undated = index.get(ids[6])
    assert undated is not None and undated.year is None and undated.number == 5
    assert plain.page == "5об"
    assert index.quote([ids[0]]).header == "Рождение 1900 № м2, л. 5об"
    assert index.quote([ids[2]]).header == "Рождение 1900, л. 5об"
    assert index.quote([ids[6]]).header == "Рождение № 5, л. 5об"


@pytest.mark.parametrize(("written", "said"), [
    ({"day": 9, "month": "october"}, "09.10"),
    ({"day": 9, "month": "october", "year": 1900}, "09.10.1900"),
    ({"day": None, "month": "october"}, "октябрь"),
    ({"month": "october"}, "октябрь"),
    ({"month": "october", "year": 1900}, "октябрь 1900"),
    ({"day": None, "month": None, "year": 1900}, "1900"),
    ({"day": None, "month": None}, None),
])
def test_a_date_without_its_day_is_its_month(tmp_path: Path, written: dict[str, object], said: str | None):
    root = _hand_export(tmp_path, [f"r1:{BOOK}/1-2-3/1900/death/m2"])
    file = root / "Село" / "1900" / "f.json"
    document = json.loads(file.read_text(encoding="utf-8"))
    document["documents"][0]["pages"][0]["records"][0]["written"] = {"burial": written}
    file.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    lines = RecordIndex.load(root, "Село").quote([f"r1:{BOOK}/1-2-3/1900/death/m2"]).lines
    assert lines == ((("погребён", said),) if said else ())


def test_skipped_files_are_surfaced(tmp_path: Path):
    index = RecordIndex.load(_hand_export(tmp_path, [], {"1900/bad.py": "ValueError: x"}), "Село")
    assert index.skipped == {"1900/bad.py": "ValueError: x"}


def test_a_record_without_id_names_its_file(tmp_path: Path):
    base = _hand_export(tmp_path, [])
    doc = {"documents": [{"pages": [{"page": None, "records": [{"label": "x"}]}]}]}
    (base / "Село" / "1900" / "f.json").write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(RecordsMissing, match=r"f\.json"):
        RecordIndex.load(base, "Село")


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
