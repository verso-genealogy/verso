"""A refusal of the DSL as the review page says it: the constructor's error keeps its English text and carries a code and
params, and the catalogs hold the page's sentence of each code (`verso.ru.domain.refusal`)."""
from __future__ import annotations

import ast
from calendar import Month
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest

from verso.core import i18n
from verso.core.records import FormatError
from verso.ru.domain import EventDate, Person, page, refusal
from verso.ru.domain.statuses import PEASANT_FEMALE
from verso.ru.dsl.records.births import Birth
from verso.ru.dsl.records.census import CensusMember, CensusRole
from verso.ru.dsl.records.deaths import Death
from verso.ru.dsl.records.marriages import Marriage, MarriageRecords
from verso.ru.gender import Gender
from verso.ru.relationship import Relationship, Relative
from tests.test_page_findings import _CODE, _LATIN, _NEXT, _fields, _forms, _words

SRC = Path(refusal.__file__).resolve().parents[1]
CATALOGS = {lang: i18n.catalog("verso.ru", lang) for lang in ("en", "ru")}
KEYS = sorted(k for k in CATALOGS["en"] if k.startswith(refusal.PREFIX))

IVAN = Person("Иванъ")
MARYA = Person("Марья")


def _birth(**kwargs: Any) -> Birth:
    given: dict[str, Any] = {"record_num": 7, "gender": Gender.MALE, "child": Person("Петръ"), **kwargs}
    return Birth(**given)


def _death(**kwargs: Any) -> Death:
    given: dict[str, Any] = {"record_num": 7, "gender": Gender.MALE, "deceased": Person("Петръ"), **kwargs}
    return Death(**given)


def _marriage(**kwargs: Any) -> Marriage:
    given: dict[str, Any] = {"record_num": 7, "groom": Person("Петръ"), "bride": Person("Анна"), **kwargs}
    return Marriage(**given)


def _member(person: Person = IVAN, role: CensusRole = CensusRole.SON, **kwargs: Any) -> CensusMember:
    return CensusMember(3, person, role, **kwargs)


#: What a page may hold besides records: anything without the flag.
class _Unmarked:
    page: str | None = None


RAISED: dict[str, tuple[Callable[[], object], dict[str, object]]] = {
    "name.unknown": (lambda: Person("Хщъ"), {"name": "Хщъ"}),
    "patronymic.unknown": (lambda: Person("Иванъ", patr_orig="Хщъ"), {"name": "Хщъ"}),
    "gender.name": (lambda: Person("Марья", gender=Gender.MALE), {"name": "Марья"}),
    "gender.patronymic": (lambda: Person("?", patr_orig="Иванова", gender=Gender.MALE), {"name": "Иванова"}),
    "gender.status": (lambda: Person("Иванъ", status=PEASANT_FEMALE), {"name": "Иванъ", "status": str(PEASANT_FEMALE)}),
    "gender.child": (lambda: _birth(child=MARYA), {"name": "Марья"}),
    "gender.father": (lambda: _birth(father=MARYA), {"name": "Марья"}),
    "gender.mother": (lambda: _birth(mother=IVAN), {"name": "Иванъ"}),
    "gender.deceased": (lambda: _death(deceased=MARYA), {"name": "Марья"}),
    "gender.groom": (lambda: _marriage(groom=MARYA), {"name": "Марья"}),
    "gender.bride": (lambda: _marriage(bride=IVAN), {"name": "Иванъ"}),
    "gender.relative": (lambda: _birth(relatives=[Relative(IVAN, Relationship.FATHER), Relative(MARYA, Relationship.HUSBAND)]),
                        {"name": "Марья", "number": 2}),
    "gender.member": (lambda: _member(MARYA), {"name": "Марья", "member": "3"}),
    "gender.second_role": (lambda: _member(secondary_role=CensusRole.WIFE, secondary_ref_member=1),
                           {"name": "Иванъ", "member": "3"}),
    "date.birth_day": (lambda: _birth(b_day=45), {"day": 45}),
    "date.birth_month": (lambda: _birth(b_month=13), {"month": "13"}),
    "date.christening_day": (lambda: _birth(k_day=45), {"day": 45}),
    "date.christening_month": (lambda: _birth(k_month=13), {"month": "13"}),
    "date.christening_age": (lambda: _birth(christening_age=-1), {"age": "-1"}),
    "member.birth_day": (lambda: _member(birth_day=45), {"day": 45, "name": "Иванъ", "member": "3"}),
    "member.birth_year": (lambda: _member(birth_year=185), {"year": 185, "name": "Иванъ", "member": "3"}),
    "member.second_role_alone": (lambda: _member(secondary_role=CensusRole.SON), {"name": "Иванъ", "member": "3"}),
    "marriage.groom_status": (lambda: _marriage(groom=Person("Петръ", status="отрокъ"), groom_marriage_num=2),
                              {"number": 2, "status": "отрокъ"}),
    "marriage.bride_status": (lambda: _marriage(bride=Person("Анна", status="отроковица"), bride_marriage_num=2),
                              {"number": 2, "status": "отроковица"}),
    "marriage.date_as_text": (lambda: _marriage(marriage_date="5 мая 1920"), {"field": "marriage_date"}),
    "marriage.date_in_parish_book": (
        lambda: MarriageRecords(archive="Архив", fund="1", inventory="1", case="1", church="Успенская", village="Маниловка", year=1900, records=[
            _marriage(marriage_date=EventDate(5, Month.MAY, 1890))]), {"record": "7"}),
    "page.reviewed": (lambda: page("12", cast(Any, _Unmarked()), reviewed=True), {"page": "12"}),
}


@pytest.mark.parametrize("code", sorted(RAISED))
def test_a_refusal_carries_its_code_and_its_params(code: str):
    make, params = RAISED[code]
    with pytest.raises((ValueError, TypeError)) as caught:
        make()
    assert getattr(caught.value, "verso_code", None) == code
    assert getattr(caught.value, "verso_params", None) == params
    said = refusal.said(caught.value)
    assert said is not None and str(said)


@pytest.mark.parametrize(("father", "name"), [(Person(patr_orig="Петрова"), "Петрова"), (Person(last_name="Примерова", gender=Gender.FEMALE), "Примерова"),
                                              (Person(gender=Gender.FEMALE), "?")])
def test_a_person_of_no_given_name_is_called_by_what_there_is(father: Person, name: str):
    with pytest.raises(ValueError) as caught:
        _birth(father=father)
    assert getattr(caught.value, "verso_params", None) == {"name": name}


def test_every_code_has_a_text_and_every_text_a_code():
    assert {k.removeprefix(refusal.PREFIX) for k in KEYS} == set(RAISED)
    assert {k for k in CATALOGS["ru"] if k.startswith(refusal.PREFIX)} == set(KEYS)


@pytest.mark.parametrize("lang", sorted(CATALOGS))
@pytest.mark.parametrize("key", KEYS)
def test_the_page_says_one_sentence_without_the_code(key: str, lang: str):
    template = CATALOGS[lang][key]
    assert _fields(template) <= set(RAISED[key.removeprefix(refusal.PREFIX)][1])
    assert "field" not in _fields(template)                            # a parameter's name is no word of the page
    assert _CODE.search(_words(template)) is None
    assert all(_NEXT.search(form) is None for form in _forms(template))
    if lang == "ru":
        assert _LATIN.findall(_words(template)) == []


def test_no_constructor_refuses_without_a_code():
    """A new `raise ValueError(…)` of the records and of a person is a refusal the page would say in English."""
    bare = []
    for path in [*(SRC / "dsl" / "records").glob("*.py"), SRC / "domain" / "person.py", SRC / "domain" / "factories.py"]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and isinstance(node.exc.func, ast.Name)
                    and node.exc.func.id in ("ValueError", "TypeError")):
                bare.append(f"{path.name}:{node.lineno}")
    assert bare == []


def test_a_refusal_is_found_behind_the_error_that_wraps_it():
    with pytest.raises(FormatError) as caught:
        try:
            _birth(b_day=45)
        except ValueError as exc:
            raise FormatError("a book that does not replay") from exc
    said = refusal.said(caught.value)
    assert said is not None and said.key == "ui.refusal.date.birth_day"
    assert refusal.said(KeyError("номер")) is None
    assert refusal.message("no.such", {}) is None
