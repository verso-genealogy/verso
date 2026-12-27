"""What a proposal may name, and what stands there: `verso.ru.proposals.fields` and `held`."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.ru.proposals.fixture import BIRTHS, DEATHS, ROLL, VILLAGE, world
from verso.core.proposals.spec import Who
from verso.ru.proofsheet.records import RecordIndex
from verso.ru.proposals.fields import bad_value, field_of, plain, refusal, unlisted
from verso.ru.proposals.held import NodeHeld


@pytest.mark.parametrize(("kind", "path"), [
    ("birth", "birth.day"), ("birth", "baptism.month"), ("birth", "comment"), ("birth", "child/given.original"),
    ("birth", "father/patronymic.original"), ("birth", "mother/status"), ("birth", "godparent/2/residence"),
    ("birth", "godparent/1/comment"), ("death", "age"), ("death", "cause_of_death"), ("death", "deceased/given.original"),
    ("household", "members/3/person/given.original"), ("household", "members/3/age"),
    ("household", "members/12/previous_age"), ("household", "members/3/comment"),
])
def test_a_path_a_proposal_may_name(kind: str, path: str) -> None:
    assert field_of(kind, path) is not None
    assert refusal(kind, path) is None


@pytest.mark.parametrize(("kind", "path", "said"), [
    ("birth", "number", "forbidden"), ("birth", "gender", "forbidden"), ("birth", "page", "forbidden"),
    ("birth", "child/gender", "forbidden"), ("birth", "reviewed", "no_path"),
    ("household", "family_id", "forbidden"), ("household", "members/2/number", "forbidden"),
    ("household", "members/2/role", "forbidden"), ("household", "members/2/person/gender", "forbidden"),
    ("birth", "birth.hour_of_day", "no_path"), ("birth", "uncle/given.original", "no_path"),
    ("birth", "godparent/given.original", "no_path"), ("birth", "father/1/given.original", "no_path"),
    ("birth", "godparent/99/given.original", "no_path"), ("birth", "members/1/age", "no_path"),
    ("household", "members/0/age", "no_path"), ("household", "members/2/given.original", "no_path"),
])
def test_a_path_it_may_not(kind: str, path: str, said: str) -> None:
    message = refusal(kind, path)
    assert message is not None and message.key == f"proposals.check.{said}"


@pytest.mark.parametrize(("kind", "path", "good", "bad"), [
    ("birth", "birth.day", "7", "7-го"), ("birth", "birth.month", "january", "январь"), ("death", "age", "5 лет", "много"),
    ("household", "members/1/age", "42", "сорокъ два"),
])
def test_a_value_of_the_fields_type(kind: str, path: str, good: str, bad: str) -> None:
    field = field_of(kind, path)
    assert field is not None
    assert bad_value(field, good) is None and bad_value(field, bad) is not None


def test_a_word_of_no_catalog_and_an_age_by_its_years() -> None:
    status, name = field_of("birth", "father/status"), field_of("birth", "father/given.original")
    assert status is not None and name is not None
    assert unlisted(status, "крестьянин") is None and unlisted(status, "космонавт") is not None
    assert unlisted(name, "космонавт") is None
    assert plain("members/2/age", "5 лет") == "5" == plain("age", "5")
    assert plain("age", "5 месяцев") == "5 месяцев" and plain("comment", "5 лет") == "5 лет"


@pytest.fixture
def index(tmp_path: Path) -> RecordIndex:
    return RecordIndex.load(world(tmp_path).records, VILLAGE)


def _held(index: RecordIndex, record: str) -> NodeHeld:
    node = index.node(record)
    assert node is not None
    return NodeHeld(node)


def test_what_stands_in_a_birth(index: RecordIndex) -> None:
    held = _held(index, f"{BIRTHS}/m2")
    assert held.value("birth.day") == "12" and held.value("birth.month") == "january"
    assert held.value("father/surname.original") == "Примеровъ"
    assert held.value("godparent/2/given.original") == "Ѳекла"
    assert held.value("godparent/3/given.original") is None and held.value("comment") is None
    # The book gives them both; the page shows them, a proposal quotes them.
    assert (held.value("father/status"), held.value("mother/residence")) == ("крестьянин", "Хлестаково")
    # A patronymic made of the father's name is a hint, not a reading.
    assert held.value("child/patronymic.original") is None
    assert held.slots("godparent") == [(1, Who("Никифоръ", "Андреевъ", "Образцовъ")),
                                       (2, Who("Ѳекла", "Семенова", "Опытова"))]
    assert held.slots("father") == []
    assert held.who("father/surname.original") == Who("Іоаннъ", "Семеновъ", "Примеровъ")
    assert held.who("birth.day") is None and held.who("godparent/3/comment") is None


def test_what_stands_in_a_household_and_a_death(index: RecordIndex) -> None:
    roll = _held(index, ROLL)
    assert (roll.value("members/3/age"), roll.value("members/3/previous_age")) == ("12", "4")
    assert roll.value("members/3/person/given.original") == "Іоаннъ"
    assert roll.value("members/3/person/patronymic.original") is None       # his father's, not written
    assert roll.who("members/2/age") == Who("Анна", "Петрова", "", 2)
    assert [n for n, _ in roll.slots("members")] == [1, 2, 3]
    death = _held(index, f"{DEATHS}/f3")
    assert death.value("age") is None and death.value("comment") == "возраст не записан"
    group = "relatives" if field_of("death", "relatives/1/person/surname.original") else "relative"
    path = f"{group}/1/{'person/' if group == 'relatives' else ''}surname.original"
    assert death.value(path) == "Заметкинъ" and refusal("death", path) is None


def test_a_record_that_is_not_there(index: RecordIndex) -> None:
    assert index.node(f"{BIRTHS}/m999") is None
    assert index.node(f"{BIRTHS}/m2/father") is None
