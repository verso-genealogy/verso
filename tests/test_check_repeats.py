"""REP001–REP004: a village's repeats state their tags, and a godparent's sex is the slot's or stated
(`verso.ru.linters.checks.repeats`). On only where the village says `[records] r1_tags = true`."""
from __future__ import annotations

from pathlib import Path
from typing import cast

import verso.ru.linters.checks.repeats as repeats
from verso.core import i18n
from verso.ru.linters.issue import Text

HEAD = "from verso.ru.dsl import Gender, Month, birth, birth_records, person\n\n"
BOOK = '"ГА", "12", "3", "77", "Заманиловка Нижняя", "Никольская", 1915'


def _codes(tmp_path: Path, body: str, *, on: bool = True, sets: int = 1, set_tags: tuple[str | None, ...] = (),
           head: str = "") -> list[str]:
    village = tmp_path / "Заманиловка Нижняя"
    (village / "1915").mkdir(parents=True, exist_ok=True)
    (village / "village.toml").write_text("schema = 1\n" + ("\n[records]\nr1_tags = true\n" if on else ""),
                                          encoding="utf-8")
    books = []
    for i in range(sets):
        tag = set_tags[i] if i < len(set_tags) else None
        books.append(f"b{i} = birth_records(\n    {BOOK},\n{body}" + (f"    tag={tag!r},\n" if tag else "") + ")\n")
    path = village / "1915" / "zn_births_1915.py"
    path.write_text(HEAD + head + "".join(books), encoding="utf-8")
    return [cast(Text, i["message"]).code for i in repeats.check_file_structured(path)]


def _b(number: object, sex: str = "MALE", tag: str | None = None, **slots: str) -> str:
    more = "".join(f", {k}={v}" for k, v in slots.items()) + (f", tag={tag!r}" if tag else "")
    return f"    birth({number}, Gender.{sex}, 3, 4, child=person('Иванъ'){more}),\n"


def test_rep001_untagged_group(tmp_path: Path):
    assert _codes(tmp_path, _b(1) + _b(1)) == ["REP001"]


def test_rep001_single_ok(tmp_path: Path):
    assert _codes(tmp_path, _b(1) + _b(2) + _b(1, "FEMALE")) == []


def test_rep001_numberless(tmp_path: Path):
    assert _codes(tmp_path, _b(None) + _b(None)) == ["REP001"]
    assert _codes(tmp_path, _b(None) + _b(None, tag="a")) == []


def test_tagged_repeats_are_clean(tmp_path: Path):
    assert _codes(tmp_path, _b(1) + _b(1, tag="февр") + _b(1, tag="март")) == []


def test_rep002_same_tag(tmp_path: Path):
    assert _codes(tmp_path, _b(1) + _b(1, tag="b") + _b(1, tag="b")) == ["REP002"]


def test_rep003_sets_of_one_book(tmp_path: Path):
    assert _codes(tmp_path, "", sets=2) == ["REP003"]
    assert _codes(tmp_path, "", sets=2, set_tags=(None, "b")) == []
    assert _codes(tmp_path, "", sets=3, set_tags=(None, "b", "b")) == ["REP003"]


def test_rep003_says_the_new_set_states_the_tag(tmp_path: Path):
    # As REP001: the set new to the book takes `tag=`, the one already named keeps its id (a Geni key among them).
    _codes(tmp_path, "", sets=2)
    path = tmp_path / "Заманиловка Нижняя" / "1915" / "zn_births_1915.py"
    with i18n.use("en"):
        assert [str(i["message"]) for i in repeats.check_file_structured(path)] == [
            "[REP003] a record set of a book already named, with no tag: the set new to the book states tag=, "
            "not the one named already"]
    with i18n.use("ru"):
        assert [str(i["message"]) for i in repeats.check_file_structured(path)] == [
            "[REP003] ещё один набор записей той же книги без метки: tag= ставит новый набор книги, а не тот, что уже назван"]


def test_a_set_tag_does_not_tag_its_records(tmp_path: Path):
    # A record's id is its book's, whatever set it stands in: a number of two sets of one book is a repeat.
    assert _codes(tmp_path, _b(1), sets=2, set_tags=(None, "b")) == ["REP001"]


def test_rep004_godparent_sex_against_the_slot(tmp_path: Path):
    assert _codes(tmp_path, _b(1, god_parent1="person('Марья')")) == ["REP004"]
    assert _codes(tmp_path, _b(1, god_parent1="person('Марья', gender=Gender.FEMALE)")) == []
    assert _codes(tmp_path, _b(1, god_parent1="person('Петръ')", god_parent2="person('Анна')")) == []


def test_off_where_the_village_does_not_say(tmp_path: Path):
    assert _codes(tmp_path, _b(1) + _b(1, god_parent1="person('Марья')"), on=False) == []


def test_the_slots_sex_is_the_ids():
    from verso.ru.records.cite import SLOT_SEX
    assert repeats.SLOT_SEX == SLOT_SEX


def test_a_sex_bound_to_a_name_is_read(tmp_path: Path):
    body = _b(1) + "    birth(1, M, 3, 4, child=person('Иванъ')),\n"
    assert _codes(tmp_path, body, head="M = Gender.MALE\n") == ["REP001"]


def test_no_number_and_an_empty_one_are_one_group(tmp_path: Path):
    assert _codes(tmp_path, _b(None) + _b('""')) == ["REP001"]


def test_the_births_and_the_deaths_of_one_book_are_two_documents(tmp_path: Path):
    village = tmp_path / "Заманиловка Нижняя"
    (village / "1915").mkdir(parents=True)
    (village / "village.toml").write_text("schema = 1\n\n[records]\nr1_tags = true\n", encoding="utf-8")
    path = village / "1915" / "zn_1915.py"
    path.write_text("from verso.ru.dsl import birth_records, death_records\n\n"
                    f"b = birth_records(\n    {BOOK},\n)\nd = death_records(\n    {BOOK},\n)\n", encoding="utf-8")
    assert repeats.check_file_structured(path) == []
