"""What two records of one person say against each other, told record by record — `verso.ru.facts.across`.

A finding of the checks that compare records is handed to the records it is about: a card of one record, a page of one
person. What this proves: each check is said at the record that can answer it, in one plain sentence; it finds what
`verso facts --check` and `verso death-age` find, no more and no less; and one record reckoned again, with the few it
touches, gives what the whole village gives. The books are invented, and read as a store holds them — from their JSON.
"""
from __future__ import annotations

import json
import types
from collections.abc import Iterable, Mapping
from functools import cache
from typing import Any

import pytest

from records_alone import located
from verso.core import i18n
from verso.core.pipeline.load import record_namespace
from verso.core.records.encode import encode_namespace
from verso.core.records.ids import Ids
from verso.ru.domain import EventDate
from verso.ru.dsl import (
    CensusRole, Gender, Month, Relationship, birth, birth_records, census_records, death, death_records, household, marriage, marriage_records,
    member, page, person, relative)
from verso.ru.facts.across import CHECKS, LEVELS, Contradiction, Key, contradictions, keys_of, scope, told_once
from verso.ru.facts.across import _whose  # pyright: ignore[reportPrivateUsage]
from verso.ru.facts.checks.birth_days import birth_day_findings
from verso.ru.facts.checks.births import birth_claims_of
from verso.ru.facts.checks.dates import date_order_findings
from verso.ru.facts.checks.deaths import death_claims
from verso.ru.facts.checks.fathers import father_findings
from verso.ru.facts.checks.parenthood import posthumous_births, premarital_births
from verso.ru.facts.checks.stated_age import stated_age_findings
from verso.ru.facts.extract import births as extract_births, census as extract_census, deaths as extract_deaths
from verso.ru.facts.extract import divorces as extract_divorces, external_sources as extract_cards
from verso.ru.facts.extract import marriages as extract_marriages, name_lists as extract_lists
from verso.ru.facts.model import AgedYears, Assertion, AssertionSet, EnumeratedIn, Persona, Record
from verso.ru.pipeline.across import facts_of_files, facts_on_json, folds_of

M, F = Gender.MALE, Gender.FEMALE
VILLAGE = "Маниловка"
_BOOK = ("ГА Глуповской области", "10", "4")


def births(year: int, *records: Any, **more: Any) -> Any:
    return birth_records(*_BOOK, "1", VILLAGE, "Церковь", year, *records, **more)


def deaths(year: int, *records: Any, **more: Any) -> Any:
    return death_records(*_BOOK, "2", VILLAGE, "Церковь", year, *records, **more)


def weddings(year: int, *records: Any, **more: Any) -> Any:
    return marriage_records(*_BOOK, "3", VILLAGE, "Церковь", year, *records, **more)


def roll(year: int, *households: Any, **more: Any) -> Any:
    return census_records(*_BOOK, "4", VILLAGE, year, *page("5", *households), **more)


def born(number: int, name: str, father: Any, day: int = 1, month: Month = Month.MARCH, *, gender: Gender = M, mother: Any = None,
         **more: Any) -> Any:
    return birth(number, gender, day, day + 1, month, month, child=person(name), father=father, mother=mother, **more)


def died(number: int, name: Any, day: int = 1, month: Month = Month.MARCH, *, gender: Gender = M, **more: Any) -> Any:
    return death(number, gender, day, day + 2, month, month, deceased=person(name) if isinstance(name, str) else name, **more)


def parent(who: Any) -> Any:
    return relative(who, Relationship.FATHER)


def files(*books: Any) -> list[tuple[str, dict[str, Any]]]:
    """The books as an export holds them, a file each."""
    out: list[tuple[str, dict[str, Any]]] = []
    ids = Ids()
    for n, book in enumerate(books):
        module = types.ModuleType(f"book{n}")
        vars(module)["records"] = book
        file = f"{book.year}/book{n}.py"
        doc = encode_namespace(record_namespace(module), village=VILLAGE, file=file, sha256="-", ids=ids)
        out.append((file, json.loads(json.dumps(doc, ensure_ascii=False))))
    return out


def rid(tail: str) -> str:
    """`1850/birth/m1/child` → the mention's id: the case is by the kind of the book, as the books above are made."""
    case = {"birth": 1, "death": 2, "marriage": 3, "household": 4}[tail.split("/")[1]]
    return f"r1:{VILLAGE}/10-4-{case}/{tail}"


def folded(**people: Iterable[str]) -> dict[str, str]:
    return {rid(tail): person for person, tails in people.items() for tail in tails}


def told(books: Iterable[Any], folds: Mapping[str, str]) -> list[Contradiction]:
    return contradictions(facts_of_files(files(*books)), folds)


def lines(found: Iterable[Contradiction]) -> dict[tuple[str, str], str]:
    """(the record's tail and the place in it, the check) → what is said there, in Russian."""
    out = {("/".join((*c.record.split("/")[2:], c.slot)), f"{c.check}:{c.level}"): i18n.render(c.said, "ru") for c in found}
    return out


@pytest.fixture(autouse=True)
def russian():
    with i18n.use("ru"):
        yield


# ------------------------------------------------------------------ the patronymic

def _petr() -> tuple[list[Any], dict[str, str]]:
    """Петръ, father of three children: Лукинъ in two of their births, Савинъ in the third."""
    books = [births(1850, born(1, "Иванъ", person("Петръ", "Лукинъ"))), births(1852, born(1, "Фома", person("Петръ", "Лукинъ"))),
             births(1854, born(1, "Карпъ", person("Петръ", "Савинъ")))]
    return books, folded(petr=("1850/birth/m1/father", "1852/birth/m1/father", "1854/birth/m1/father"))


def test_a_patronymic_is_told_to_the_record_that_stands_apart():
    found = told(*_petr())
    assert lines(found) == {("1854/birth/m1/father", "father:check"): "В 2 других записях отчество отца «Лукинъ»."}
    [c] = found
    assert (c.at, c.person, c.confidence, c.answers) == ("patronymic", "petr", "HIGH", ())
    assert [str(o.label) for o in c.others] == ["рождение № 1, 1850", "рождение № 1, 1852"]
    assert (str(c.value), {str(o.value) for o in c.others}) == ("отчество «Савинъ»", {"отчество «Лукинъ»"})
    assert set(c.mentions) == set(_petr()[1])
    assert str(c.why) == "По данным проекта это один человек."


def test_one_record_of_the_other_side_is_named_in_the_sentence():
    books, folds = _petr()
    del books[1]
    assert lines(told(books, folds)) == {
        ("1854/birth/m1/father", "father:check"): "В рождении № 1, 1850 отчество отца «Лукинъ»."}


def test_of_two_records_and_no_third_the_later_is_told_whatever_order_they_are_read_in():
    books, folds = _petr()
    del books[1]
    assert told(books, folds) == told(books[::-1], folds)


def test_a_father_named_otherwise_is_told_at_his_name():
    """A newborn has no patronymic: the record names his father, and a later one gives him another man's."""
    books = [births(1850, born(1, "Иванъ", person("Петръ", "Лукинъ"))),
             weddings(1872, marriage(1, 9, Month.JANUARY, person("Иванъ", "Савинъ"), person("Анна", "Ильина"))),
             weddings(1880, marriage(1, 9, Month.JANUARY, person("Иванъ", "Савинъ"), person("Дарья", "Ильина")))]
    found = told(books, folded(ivan=("1850/birth/m1/child", "1872/marriage/1/groom", "1880/marriage/1/groom")))
    assert lines(found) == {("1850/birth/m1/child", "father:check"): "В 2 других записях отчество ребёнка «Савинъ»."}
    assert (found[0].at, str(found[0].value)) == ("father", "отец «Петръ»")


def test_a_patronymic_made_of_the_father_is_told_as_the_father_the_record_names():
    """A child's death names its father and writes no patronymic: «Саввичъ» is not to be found there."""
    books = [births(1850, born(1, "Иванъ", person("Лука", "Ильинъ"))),
             deaths(1852, died(1, "Иванъ", relatives=[parent(person("Савва", "Ильинъ"))]))]
    found = told(books, folded(ivan=("1850/birth/m1/child", "1852/death/m1/deceased")))
    assert lines(found) == {("1852/death/m1/deceased", "father:check"): "В рождении № 1, 1850 отец умершего назван «Лука»."}
    assert (found[0].at, str(found[0].value)) == ("father", "отец «Савва»")


def test_the_count_is_of_the_records_that_say_it():
    """Two write the patronymic, in two spellings; the third names the father, and is listed beside them."""
    def wed(year: int, patronymic: str) -> Any:
        return weddings(year, marriage(1, 9, Month.JANUARY, person("Иванъ", patronymic), person("Анна", "Ильина")))

    books = [births(1850, born(1, "Иванъ", person("Лука", "Ильинъ"))), wed(1871, "Лукинъ"), wed(1872, "Лукичъ"), wed(1875, "Савинъ")]
    found = told(books, folded(ivan=("1850/birth/m1/child", *(f"{year}/marriage/1/groom" for year in (1871, 1872, 1875)))))
    assert lines(found) == {("1875/marriage/1/groom", "father:check"): "В 2 других записях отчество жениха «Лукинъ»."}
    assert [str(o.value) for o in found[0].others] == ["отчество «Лукинъ»", "отчество «Лукичъ»", "отец «Лука»"]


def test_fathers_are_counted_by_the_name_each_record_gives():
    """The father is known as Петръ and as Павелъ, and each record says one of them."""
    books = [births(1850, born(1, "Иванъ", person("Петръ", "Лукинъ"))),
             deaths(1852, died(1, "Иванъ", relatives=[parent(person("Павелъ", "Лукинъ"))])),
             weddings(1875, marriage(1, 9, Month.JANUARY, person("Иванъ", "Савинъ"), person("Анна", "Ильина")))]
    found = told(books, folded(ivan=("1850/birth/m1/child", "1852/death/m1/deceased", "1875/marriage/1/groom"),
                               petr=("1850/birth/m1/father", "1852/death/m1/relative1")))
    assert lines(found)[("1875/marriage/1/groom", "father:check")] == "В рождении № 1, 1850 отец жениха назван «Петръ»."


def test_a_godparent_and_a_witness_are_named_as_they_stand():
    books = [births(1849, born(1, "Карпъ", person("Фома", "Карповъ"))),
             births(1850, born(1, "Иванъ", person("Петръ", "Лукинъ"), god_parent1=person("Фома", "Савинъ")))]
    folds = folded(foma=("1849/birth/m1/father", "1850/birth/m1/godparent1"))
    assert lines(told(books, folds)) == {
        ("1850/birth/m1/godparent1", "father:check"): "В рождении № 1, 1849 отчество восприемника «Карповъ»."}
    assert [str(_whose("witness1", M, kind)) for kind in ("marriage", "death")] == ["поручителя", "свидетеля"]


@pytest.mark.parametrize("number, segment, named", [
    ("7/8", "7%2F8", "В росписи 1840 (двор 7/8) отчество отца «Савинъ»."),
    (None, "_1", "В росписи 1840 (двор без номера) отчество отца «Савинъ».")])
def test_a_household_is_named_by_the_number_its_roll_writes(number: str | None, segment: str, named: str):
    books = [roll(1840, household(number, member(1, person("Фома", "Савинъ"), CensusRole.HEAD, age=30))),
             births(1849, born(1, "Иванъ", person("Фома", "Карповъ")))]
    found = told(books, folded(foma=(f"1840/household/{segment}/member1", "1849/birth/m1/father")))
    assert lines(found) == {("1849/birth/m1/father", "father:check"): named}


def test_a_patronymic_the_records_agree_on_and_an_unfolded_one_are_not_told():
    books, folds = _petr()
    assert told(books, {}) == []
    assert told(books[:2], folds) == []


# ------------------------------------------------------------------ the birth and the death

def test_two_births_of_one_person_are_told_to_both():
    books = [births(1850, born(3, "Иванъ", person("Петръ", "Лукинъ"))), births(1856, born(4, "Иванъ", person("Петръ", "Лукинъ")))]
    found = told(books, folded(ivan=("1850/birth/m3/child", "1856/birth/m4/child")))
    assert lines(found) == {
        ("1850/birth/m3/child", "born:check"): "Рождение этого человека записано и в № 4, 1856.",
        ("1856/birth/m4/child", "born:check"): "Рождение этого человека записано и в № 3, 1850."}
    assert {c.at for c in found} == {""}


def test_an_age_that_gives_another_birth_is_told_at_the_age():
    books = [births(1850, born(3, "Анна", person("Петръ", "Лукинъ"), gender=F)),
             weddings(1880, marriage(1, 9, Month.JANUARY, person("Фома", "Саввинъ"), person("Анна", "Петрова"), bride_age=18))]
    found = told(books, folded(anna=("1850/birth/f3/child", "1880/marriage/1/bride")))
    assert lines(found) == {
        ("1880/marriage/1/bride", "born:check"):
            "По возрасту Анна родилась около 1862 года, а рождение № 3 записано 1 марта 1850.",
        ("1850/birth/f3/child", "born:check"): "По возрасту в браке № 1, 1880 Анна родилась около 1862 года."}
    assert {c.slot: c.at for c in found} == {"bride": "age", "child": ""}


def test_two_ages_are_set_against_each_other():
    books = [weddings(1880, marriage(1, 9, Month.JANUARY, person("Фома", "Саввинъ"), person("Анна", "Петрова"), groom_age=20)),
             roll(1858, household("7", member(1, person("Фома", "Саввинъ"), CensusRole.HEAD, age=20)))]
    found = lines(told(books, folded(foma=("1880/marriage/1/groom", "1858/household/7/member1"))))
    assert found[("1880/marriage/1/groom", "born:check")] == (
        "По возрасту Фома родился около 1860 года, а по возрасту в росписи 1858 (двор 7) — около 1838 года.")


def test_an_unread_name_is_told_without_it():
    books = [births(1850, born(3, "?", person("Петръ", "Лукинъ"), gender=F)),
             weddings(1880, marriage(1, 9, Month.JANUARY, person("Фома", "Саввинъ"), person("?", "Петрова"), bride_age=18))]
    found = lines(told(books, folded(she=("1850/birth/f3/child", "1880/marriage/1/bride"))))
    assert found[("1880/marriage/1/bride", "born:check")] == (
        "По возрасту этот человек родился около 1862 года, а рождение № 3 записано 1 марта 1850.")


def test_two_deaths_of_one_person_are_told_to_both():
    books = [deaths(1850, died(1, "Иванъ", age=40)), deaths(1857, died(7, "Иванъ", age=47))]
    found = told(books, folded(ivan=("1850/death/m1/deceased", "1857/death/m7/deceased")))
    assert lines(found)[("1850/death/m1/deceased", "died:check")] == "Смерть этого человека записана и в № 7, 1857."
    assert lines(found)[("1857/death/m7/deceased", "died:check")] == "Смерть этого человека записана и в № 1, 1850."
    [first] = [c for c in found if c.record.endswith("m1") and c.check == "died"]
    assert len(first.others) == 1, "a death and its burial are one record's, named once"


def test_an_event_after_the_death_is_told_to_both_with_the_other_date():
    books = [deaths(1850, died(1, "Иванъ", 3, Month.MAY)),
             weddings(1855, marriage(1, 9, Month.JANUARY, person("Иванъ", "Петровъ"), person("Анна", "Ильина")))]
    found = told(books, folded(ivan=("1850/death/m1/deceased", "1855/marriage/1/groom")))
    assert lines(found) == {
        ("1850/death/m1/deceased", "order:check"): "По другой записи венчание позже: 9 января 1855.",
        ("1855/marriage/1/groom", "order:check"): "По другой записи смерть раньше: 3 мая 1850."}
    assert {c.slot: c.at for c in found} == {"deceased": "death.day", "groom": "marriage.day"}


def test_a_person_counted_alive_after_the_death():
    books = [deaths(1850, died(1, "Иванъ", 3, Month.MAY)),
             roll(1858, household("7", member(1, person("Иванъ", "Петровъ"), CensusRole.HEAD, age=50)))]
    found = lines(told(books, folded(ivan=("1850/death/m1/deceased", "1858/household/7/member1"))))
    assert found == {
        ("1850/death/m1/deceased", "order:check"): "По другой записи этот человек ещё жив: в 1858 году.",
        ("1858/household/7/member1", "order:check"): "По другой записи смерть раньше: 3 мая 1850."}


# ------------------------------------------------------------------ parents and children

def test_a_child_before_the_wedding_is_told_to_the_birth_and_to_the_wedding():
    couple = person("Петръ", "Лукинъ"), person("Анна", "Ильина")
    books = [births(1850, born(5, "Иванъ", couple[0], mother=couple[1])), weddings(1853, marriage(2, 9, Month.JANUARY, *couple))]
    folds = folded(petr=("1850/birth/m5/father", "1853/marriage/2/groom"), anna=("1850/birth/m5/mother", "1853/marriage/2/bride"))
    found = told(books, folds)
    assert lines(found) == {
        ("1850/birth/m5/father", "premarital:check"): "Брак родителей записан позже: № 2, 1853.",
        ("1853/marriage/2/groom", "premarital:check"): "Ребёнок этих супругов родился раньше брака: рождение № 5, 1850."}
    assert all(set(c.mentions) == set(folds) for c in found), "it rests on both parents"


@pytest.mark.parametrize("parent, gender, child, dead", [
    ("father", M, "Отец умер раньше, чем за девять месяцев до рождения: смерть № 1, 1850.",
     "Ребёнок этого человека родился позже, чем через девять месяцев после смерти: рождение № 5, 1852."),
    ("mother", F, "Мать умерла раньше, чем родился ребёнок: смерть № 1, 1850.",
     "Ребёнок этой женщины родился после её смерти: рождение № 5, 1852.")])
def test_a_child_after_a_parents_death(parent: str, gender: Gender, child: str, dead: str):
    who = {"father": person("Петръ", "Лукинъ"), "mother": person("Анна", "Ильина")}
    books = [deaths(1850, died(1, who[parent], gender=gender)),
             births(1852, born(5, "Иванъ", person("Петръ", "Лукинъ"), mother=person("Анна", "Ильина")))]
    letter = "m" if gender is M else "f"
    found = lines(told(books, folded(who=(f"1850/death/{letter}1/deceased", f"1852/birth/m5/{parent}"))))
    assert found == {(f"1852/birth/m5/{parent}", "posthumous:check"): child,
                     (f"1850/death/{letter}1/deceased", "posthumous:check"): dead}


def test_an_unnumbered_wedding_is_named_in_both_tongues():
    couple = person("Петръ", "Лукинъ"), person("Анна", "Ильина")
    books = [births(1850, born(5, "Иванъ", couple[0], mother=couple[1])), weddings(1853, marriage(None, 9, Month.JANUARY, *couple))]
    found = told(books, folded(petr=("1850/birth/m5/father", "1853/marriage/_1/groom"),
                               anna=("1850/birth/m5/mother", "1853/marriage/_1/bride")))
    [child] = [c for c in found if c.slot == "father"]
    assert str(child.said) == "Брак родителей записан позже: запись без номера, 1853."
    with i18n.use("en"):
        assert str(child.said) == "The parents' wedding is recorded later: an unnumbered record, 1853."


def test_a_record_is_said_to_say_what_it_says_and_not_what_the_check_reckoned_with():
    """The check gives a roll's «около 1851» two years more and measures from the last day of 1853; a child whose birth
    has no day is dated by the christening."""
    books = [birth_records(*_BOOK, "1", VILLAGE, "Церковь", 1855, birth(5, M, None, 12, None, Month.MARCH, child=person("Иванъ"),
                                                                        father=person("Петръ", "Лукинъ"))),
             roll(1858, household("7", member(1, person("Петръ", "Лукинъ"), CensusRole.HEAD, previous_age=40, departure_year=1851,
                                              departure_reason="умеръ")))]
    found = {c.slot: c for c in told(books, folded(petr=("1855/birth/m5/father", "1858/household/7/member1")))}
    assert {slot: str(c.value) for slot, c in found.items()} == {"father": "крещение 12 марта 1855", "member1": "смерть около 1851 года"}
    assert [str(o.value) for o in found["father"].others] == ["смерть около 1851 года"]
    assert str(found["member1"].said).endswith("после смерти: крещение № 5, 1855.")


# ------------------------------------------------------------------ the roll

def test_a_rolls_year_of_birth_is_a_note_at_the_roll_alone():
    books = [births(1850, born(3, "Иванъ", person("Петръ", "Лукинъ"))),
             roll(1858, household("7", member(1, person("Петръ", "Лукинъ"), CensusRole.HEAD, age=40),
                                  member(2, person("Иванъ"), CensusRole.SON, ref_member=1, birth_year=1851)))]
    found = told(books, folded(ivan=("1850/birth/m3/child", "1858/household/7/member2")))
    assert lines(found) == {("1858/household/7/member2", "birth_day:note"):
                            "По росписи Иванъ родился в 1851 году, а крещение № 3 записано 2 марта 1850."}
    assert (found[0].at, found[0].answers) == ("birth.year", ())


def test_a_roll_too_far_from_the_birth_is_two_births_and_no_note_beside():
    books = [births(1850, born(3, "Иванъ", person("Петръ", "Лукинъ"))),
             roll(1858, household("7", member(1, person("Иванъ"), CensusRole.HEAD, age=2)))]
    found = told(books, folded(ivan=("1850/birth/m3/child", "1858/household/7/member1")))
    assert {(c.check, c.level) for c in found} == {("born", "check")}


def test_a_birth_dated_to_two_days():
    """A civil act writes the groom's birth: another day than the metric book's, or the same in the new style."""
    def books(day: int) -> list[Any]:
        return [births(1899, born(3, "Иванъ", person("Петръ", "Лукинъ"), 5)),
                weddings(1925, marriage(1, 9, Month.JANUARY, person("Иванъ", "Петровъ"), person("Анна", "Ильина"),
                                        groom_birth_date=EventDate(1899, Month.MARCH, day)))]
    folds = folded(ivan=("1899/birth/m3/child", "1925/marriage/1/groom"))
    assert lines(told(books(9), folds)) == {
        ("1899/birth/m3/child", "birth_day:check"): "По другой записи день рождения другой: 9 марта 1899.",
        ("1925/marriage/1/groom", "birth_day:check"): "По другой записи день рождения другой: 5 марта 1899."}
    assert lines(told(books(17), folds)) == {
        ("1899/birth/m3/child", "birth_day:check"): "По другой записи тот же день рождения, но по новому стилю: 17 марта 1899.",
        ("1925/marriage/1/groom", "birth_day:check"): "По другой записи тот же день рождения, но по старому стилю: 5 марта 1899."}


def _roll_day(year: int, day: int) -> Any:
    return roll(year, household("7", member(1, person("Иванъ", "Петровъ"), CensusRole.HEAD, birth_year=1849, birth_month=Month.MARCH,
                                            birth_day=day)))


def test_a_third_record_of_the_same_other_day_is_told_too():
    def wed(year: int) -> Any:
        return weddings(year, marriage(1, 9, Month.JANUARY, person("Иванъ", "Петровъ"), person("Анна", "Ильина"),
                                       groom_birth_date=EventDate(1899, Month.MARCH, 9)))

    books = [births(1899, born(3, "Иванъ", person("Петръ", "Лукинъ"), 5)), wed(1925), wed(1927)]
    found = told(books, folded(ivan=("1899/birth/m3/child", "1925/marriage/1/groom", "1927/marriage/1/groom")))
    assert {(c.record.split("/")[2], c.check) for c in found} == {(year, "birth_day") for year in ("1899", "1925", "1927")}
    assert [len(c.others) for c in found] == [2, 1, 1]


def test_two_rolls_that_give_two_days_are_told_as_any_two_records():
    found = told([_roll_day(1858, 5), _roll_day(1869, 9)], folded(ivan=("1858/household/7/member1", "1869/household/7/member1")))
    assert lines(found) == {
        ("1858/household/7/member1", "birth_day:check"): "По другой записи день рождения другой: 9 марта 1849.",
        ("1869/household/7/member1", "birth_day:check"): "По другой записи день рождения другой: 5 марта 1849."}


@pytest.mark.parametrize("day", [5, 20])
def test_two_rolls_that_differ_are_a_check_whatever_the_book_says(day: int):
    books = [births(1849, born(3, "Иванъ", person("Петръ", "Лукинъ"), day)), _roll_day(1858, 9), _roll_day(1869, 12)]
    found = told(books, folded(ivan=("1849/birth/m3/child", "1858/household/7/member1", "1869/household/7/member1")))
    at = {c.record.split("/")[2]: c for c in found}
    assert {(year, c.check, c.level, len(c.others)) for year, c in at.items()} == {
        ("1858", "birth_day", "check", 2), ("1869", "birth_day", "check", 2)}
    assert str(at["1858"].said) == "По другой записи день рождения другой: 12 марта 1849."


def test_a_rolls_day_in_the_new_style_is_told_so():
    books = [births(1849, born(3, "Иванъ", person("Петръ", "Лукинъ"), 5)), _roll_day(1858, 17)]
    found = told(books, folded(ivan=("1849/birth/m3/child", "1858/household/7/member1")))
    assert lines(found) == {("1858/household/7/member1", "birth_day:note"):
                            "По другой записи тот же день рождения, но по старому стилю: 5 марта 1849."}
    assert found[0].confidence == "LOW"


# ------------------------------------------------------------------ the age at death

def _anna(age: Any = 4, **more: Any) -> list[Any]:
    """Анна, born in 1917 and buried a year old, at four by the record: a child no fold holds."""
    return [births(1917, born(1, "Анна", person("Петръ", "Лукинъ"), 5, gender=F)),
            deaths(1918, died(2, "Анна", 2, gender=F, age=age, relatives=[parent(person("Петръ", "Лукинъ"))], **more))]


def test_an_age_at_death_needs_no_fold():
    found = told(_anna(), {})
    assert lines(found) == {
        ("1918/death/f2/deceased", "death_age:check"):
            "По возрасту Анна родилась около 1914 года, а рождение № 1 записано 5 марта 1917.",
        ("1917/birth/f1/child", "death_age:note"): "По возрасту в записи о смерти № 2, 1918 Анна родилась около 1914 года."}
    dead, child = sorted(found, key=lambda c: c.slot, reverse=True)
    assert (dead.at, dead.person, dead.answers) == ("age", "", ("source_age_error", "namesake"))
    assert (child.at, child.answers) == ("", ())
    assert str(dead.why) == "Совпали имя ребёнка и имя отца или матери."


@pytest.mark.parametrize("answer", ["source_age_error", "namesake"])
def test_the_two_answers_stand_it_down(answer: str):
    assert told(_anna(**{answer: "такъ въ подлинникѣ"}), {}) == []


def test_an_infants_birth_is_named_to_the_month():
    """«Около 1917 года» against 5 March 1917 would contradict nothing."""
    [dead] = [c for c in told(_anna("2 мес"), {}) if c.level != "note"]
    assert str(dead.said) == "По возрасту Анна родилась около декабря 1917 года, а рождение № 1 записано 5 марта 1917."


def test_an_age_that_gives_the_year_of_the_birth_is_named_to_the_month_too():
    books = [births(1917, born(1, "Анна", person("Петръ", "Лукинъ"), 5, Month.DECEMBER, gender=F)),
             deaths(1919, died(2, "Анна", 10, Month.JANUARY, gender=F, age=2, relatives=[parent(person("Петръ", "Лукинъ"))]))]
    [dead] = [c for c in told(books, {}) if c.level != "note"]
    assert str(dead.said) == "По возрасту Анна родилась около января 1917 года, а рождение № 1 записано 5 декабря 1917."
    assert str(dead.value) == "по возрасту рождение около января 1917 года"


def test_what_the_fold_and_the_names_both_find_is_shown_once():
    found = told(_anna(), folded(anna=("1917/birth/f1/child", "1918/death/f2/deceased")))
    assert len(found) == 4
    shown = {c.slot: c for c in told_once(found)}
    assert {(slot, c.check, c.level, c.person) for slot, c in shown.items()} == {
        ("child", "born", "check", "anna"), ("deceased", "death_age", "check", "anna")}
    assert len(told_once(found)) == 2 and all(len(c.others) == 1 for c in shown.values())
    assert shown["deceased"].answers == ("source_age_error", "namesake")
    unfolded = told(_anna(), {})
    assert told_once(unfolded) == unfolded


def test_the_pair_is_shown_once_beside_a_third_record_too():
    """The fold's line speaks of the widest gap, the names' of the birth that fits best: two sentences of one pair."""
    third = births(1905, born(4, "Анна", person("Петръ", "Лукинъ"), 5, gender=F))
    folds = folded(anna=("1917/birth/f1/child", "1918/death/f2/deceased", "1905/birth/f4/child"))
    found = told([third, *_anna()], folds)
    assert len([c for c in found if c.slot == "deceased"]) == 2
    shown = told_once(found)
    [dead] = [c for c in shown if c.slot == "deceased"]
    assert (dead.check, dead.level, dead.confidence, {o.record.split("/")[2] for o in dead.others}) == (
        "death_age", "check", "HIGH", {"1905", "1917"})
    assert sorted(c.check for c in shown) == ["born", "born", "death_age"]


def test_the_death_a_child_outlives_is_the_one_the_check_measured_from():
    """A roll writes one man twice, dead in 1849 and in 1851: the child is measured from the later."""
    def gone(line: int, year: int) -> Any:
        return member(line, person("Петръ", "Лукинъ"), CensusRole.HEAD if line == 1 else CensusRole.BROTHER, previous_age=40,
                      departure_year=year, departure_reason="умеръ")

    books = [births(1857, born(5, "Иванъ", person("Петръ", "Лукинъ"))), roll(1858, household("7", gone(1, 1849), gone(2, 1851)))]
    found = told(books, folded(petr=("1857/birth/m5/father", "1858/household/7/member1", "1858/household/7/member2")))
    [dead] = [c for c in found if c.check == "posthumous" and c.slot != "father"]
    assert (dead.slot, str(dead.value)) == ("member2", "смерть около 1851 года")


# ------------------------------------------------------------------ a whole village

@cache
def _village() -> tuple[tuple[Any, ...], dict[str, str]]:
    """Every contradiction above in one village, some of them of one person."""
    def petr() -> Any:
        return person("Петръ", "Лукинъ")

    def anna() -> Any:
        return person("Анна", "Ильина")

    books = (
        births(1850, born(1, "Иванъ", petr(), mother=anna()), born(2, "Дарья", petr(), 9, gender=F, mother=anna()),
               born(3, "Иванъ", person("Фома", "Карповъ"), 20)),
        births(1852, born(1, "Фома", person("Петръ", "Савинъ"), mother=anna(), reviewed=False)),
        births(1862, born(1, "Карпъ", petr(), mother=anna()), born(2, "Марья", person("Иванъ", "Савинъ"), gender=F)),
        weddings(1851, marriage(1, 9, Month.JANUARY, petr(), anna())),
        weddings(1870, marriage(2, 9, Month.JANUARY, person("Иванъ", "Савинъ"), person("Ольга", "Ильина"), groom_age=35)),
        deaths(1851, died(1, "Иванъ", age=6, relatives=[parent(petr())]),
               died(2, "Дарья", gender=F, age=9, relatives=[parent(petr())], reviewed=False)),
        deaths(1860, died(1, petr(), age=60), died(2, "Иванъ", age=3, relatives=[parent(person("Фома"))])),
        deaths(1865, died(3, "Иванъ", 3, Month.MAY)),
        roll(1858, household("7", member(1, petr(), CensusRole.HEAD, age=30), member(2, anna(), CensusRole.WIFE, ref_member=1, age=28),
                             member(3, person("Иванъ"), CensusRole.SON, ref_member=1, age=7))))
    folds = folded(
        petr=("1850/birth/m1/father", "1850/birth/f2/father", "1852/birth/m1/father", "1862/birth/m1/father", "1851/marriage/1/groom",
              "1860/death/m1/deceased", "1858/household/7/member1"),
        anna=("1850/birth/m1/mother", "1850/birth/f2/mother", "1851/marriage/1/bride", "1858/household/7/member2"),
        ivan=("1850/birth/m1/child", "1870/marriage/2/groom", "1862/birth/f2/father", "1858/household/7/member3",
              "1865/death/m3/deceased"),
        foma=("1852/birth/m1/child",), karp=("1862/birth/m1/child",))
    return books, folds


def _facts() -> list[Assertion]:
    return facts_of_files(files(*_village()[0]))


def test_it_finds_what_the_reports_find():
    """`verso facts --check` by person, `verso death-age` by record: the same people, the same records."""
    facts, folds = _facts(), _village()[1]
    believed = AssertionSet(facts).believed()
    record = {a.cite.record_id: a.subject.id.rsplit("/", 1)[0] for a in facts}

    def identity(_record: Record) -> Any:
        def who(persona: Persona) -> tuple[str] | None:
            return (folds[persona.id],) if persona.id in folds else None
        return who

    want = {
        "father": {f.canonical for f in father_findings(believed, identity) if f.across},
        "born": {f.who[0] for f in birth_claims_of(believed, identity)},
        "premarital": {f.father for f in premarital_births(believed, identity)},
        "posthumous": {f.parent for f in posthumous_births(believed, identity)}}
    found = contradictions(facts, folds)
    assert {f.canonical for f in death_claims(believed, identity)} <= {c.person for c in found if c.check == "died"}
    assert {check: {c.person for c in found if c.check == check} for check in want} == want
    rows = date_order_findings(believed, identity)[1]
    assert set(rows) | {f.person for f in birth_day_findings(believed, identity)} <= {
        c.person for c in found if c.check in ("order", "birth_day", "born", "died")}
    ages = stated_age_findings(AssertionSet(a for a in facts if a.cite.record_kind == "death" or (
        a.cite.record_kind == "birth" and not isinstance(a, AgedYears))))
    assert {c.record for c in found if c.check == "death_age" and c.level != "note"} == {record[f.cite.record_id] for f in ages}
    assert {c.record for c in found if c.check == "death_age" and c.level == "note"} == {record[f.origin.cite.record_id] for f in ages}
    assert {c.check for c in found} >= {"father", "born", "order", "premarital", "posthumous", "death_age"}, "the village is not empty"


def _alone() -> dict[str, list[Assertion]]:
    return {str(item.node["id"]): facts_on_json(item.node, header=item.header, page=item.page, position=item.position)
            for _, doc in files(*_village()[0]) for item in located(doc)}


def test_a_record_read_alone_asserts_what_its_book_says_it_does():
    def claim(a: Assertion) -> tuple[str, str, str]:
        return type(a).__name__, a.subject.id, str(a.group if isinstance(a, EnumeratedIn) else a.payload)  # not its file

    by: dict[str, list[tuple[str, str, str]]] = {}
    for a in _facts():
        by.setdefault(a.subject.id.rsplit("/", 1)[0], []).append(claim(a))
    assert {r: [claim(a) for a in held] for r, held in _alone().items()} == by


def test_one_record_reckoned_again_says_what_the_village_says():
    alone, folds = _alone(), _village()[1]
    whole = contradictions(_facts(), folds)
    keys = {record: keys_of(held, folds) for record, held in alone.items()}

    def holding(asked: Iterable[Key]) -> dict[str, frozenset[Key]]:
        wanted = set(asked)
        return {record: held for record, held in keys.items() if held & wanted}

    for record in alone:
        reach = scope(record, keys[record], holding)
        assert record in reach.records
        again = [c for c in contradictions([a for r in reach.records for a in alone[r]], folds) if reach.holds(c.owner)]
        assert again == [c for c in whole if reach.holds(c.owner)], record
        assert {c.owner for c in whole if c.record == record} <= reach.owners, "every line of the record is replaced"
    lone = scope(rid("1850/birth/m3"), keys[rid("1850/birth/m3")], holding)
    assert lone.records == {rid("1850/birth/m3"), rid("1860/death/m2")}, "a child of other people reads no more than the pair"


def test_a_corrected_name_reaches_the_children_the_father_is_named_to():
    """The father's own records say what he is called: correct one, and his son's patronymic may agree or not."""
    folds = _village()[1]
    keys = {record: keys_of(held, folds) for record, held in _alone().items()}

    def holding(asked: Iterable[Key]) -> dict[str, frozenset[Key]]:
        wanted = set(asked)
        return {record: held for record, held in keys.items() if held & wanted}

    dead = rid("1860/death/m1")
    reach = scope(dead, keys[dead], holding)
    assert reach.holds("person:ivan") and rid("1870/marriage/2") in reach.records


# ------------------------------------------------------------------ the shape

def test_every_line_is_of_a_named_check_and_level_and_stands_once():
    found = contradictions(_facts(), _village()[1])
    assert {c.check for c in found} <= set(CHECKS) and {c.level for c in found} <= set(LEVELS)
    assert len({(c.record, c.slot, c.check, c.owner) for c in found}) == len(found)
    for c in found:
        assert c.others and c.mentions[0] == f"{c.record}/{c.slot}"
        assert all(f"{o.record}/{o.slot}" in c.mentions and o.record != c.record for o in c.others)


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_every_line_renders_whole(lang: str):
    """A key of no catalog, or a param short, renders as itself: none does, and a sentence is one sentence."""
    with i18n.use(lang):
        for c in contradictions(_facts(), _village()[1]):
            said = str(c.said)
            assert said.endswith(".") and said.count(". ") == said.count("No. "), said
            for text in (said, c.why, c.value, *(m for o in c.others for m in (o.label, o.value))):
                assert "facts." not in str(text) and "{" not in str(text) and "?" not in str(text), text


def test_the_catalogs_name_every_kind_of_record_in_every_way_it_is_named():
    kinds = {"birth", "marriage", "death", "divorce", "census", "list", "external"}
    assert kinds == {module.RECORD_KIND for module in (
        extract_births, extract_marriages, extract_deaths, extract_divorces, extract_census, extract_lists, extract_cards)}
    held = {key.removeprefix("facts.across.record.") for key in i18n.catalog("verso.ru", "en") if key.startswith("facts.across.record.")}
    named = {f"{kind}.{case}{end}" for kind in {*kinds, "baptism"} for case in ("nom", "prep")
             for end in ("", "_undated" if kind == "external" else "_unnumbered")}
    named |= {f"{kind}.bare{end}" for kind in ("birth", "baptism") for end in ("", "_unnumbered")}
    assert held == named | {"short", "short_unnumbered.nom", "short_unnumbered.prep"}


def test_folds_are_read_off_the_exports_file():
    persons = {"persons": [{"id": "petr", "mentions": [{"id": "r1:x/1", "slug": "a"}, {"record": "r1:x", "role": "head", "pin": "b"}]},
                           {"id": "none"}]}
    assert folds_of(persons) == {"r1:x/1": "petr"}


def test_the_days_said_are_of_the_old_calendar():
    """29 February 1900 is a day of the books, and of no other calendar."""
    books = [deaths(1900, death(1, M, 29, 29, Month.FEBRUARY, Month.FEBRUARY, deceased=person("Иванъ"))),
             weddings(1905, marriage(1, 9, Month.JANUARY, person("Иванъ", "Петровъ"), person("Анна", "Ильина")))]
    found = told(books, folded(ivan=("1900/death/m1/deceased", "1905/marriage/1/groom")))
    assert lines(found)[("1905/marriage/1/groom", "order:check")] == "По другой записи смерть раньше: 29 февраля 1900."
