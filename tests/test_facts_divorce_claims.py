"""`check=divorce-claims`: an act of divorce against the weddings of the books (`verso.ru.facts.checks.divorces`).

The couple is matched by both names in full; whose another wedding is, the consolidation says and no name does.
"""
from __future__ import annotations

from calendar import Month
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import village_fixture

from verso.ru.church_calendar.julian import day_number
from verso.ru.domain import EventDate, person
from verso.ru.dsl.records.divorces import divorce
from verso.ru.dsl.records.marriages import marriage
from verso.ru.facts.checks import divorces as check
from verso.ru.facts.checks.divorces import DivorceClaims, divorce_claims, same_day
from verso.ru.facts.extract.divorces import facts_from_divorces
from verso.ru.facts.extract.marriages import facts_from_marriages
from verso.ru.facts.identity import IdentityKey, kin_identity
from verso.ru.facts.model import AssertionSet, Bound, FactDate, NameClaim, Persona, Record
from verso.ru.gender import Gender

HIM = ("Иванъ", "Петровъ", "Перекатовъ")
HER = ("Анна", "Лукина", "Перекатова")
MAIDEN = ("Анна", "Лукина", "Дроздова")


def _act(num: int = 1, year: int = 1925, *, him: Any = HIM, her: Any = HER, **more: Any) -> Any:
    return divorce(num, 3, Month.JULY, year=year, husband=person(*him), wife=person(*her), **more)


def _wedding(num: int, year: int, month: Month = Month.FEBRUARY, day: int | None = 9, *, him: Any = HIM,
             her: Any = MAIDEN, **more: Any) -> Any:
    return marriage(num, day, w_month=month, year=year, groom=person(*him), bride=person(*her), **more)


def _by_surname_and_name(record: Record) -> Callable[[Persona], IdentityKey | None]:
    """A consolidation that has folded every Ivan Perekatov into one man and every Anna, daughter of Luka, into one woman."""
    def key(who: Persona) -> IdentityKey | None:
        claim = next(a for a in record.about(who) if isinstance(a, NameClaim))
        if claim.given == "Иван" and claim.surname == "Перекатов":
            return ("ivan",)
        return ("anna",) if claim.given == "Анна" and claim.patronymic == "Лукинична" else None
    return key


def _nobody(_record: Record) -> Callable[[Persona], IdentityKey | None]:
    return lambda _who: None


def _claims(acts: list[Any], weddings: list[Any], placed: Any = _by_surname_and_name) -> DivorceClaims:
    facts = AssertionSet([*facts_from_marriages([(w, "marriages.py") for w in weddings], village="Горюхино"),
                          *facts_from_divorces([(a, "divorces.py") for a in acts], village="Горюхино")])
    return divorce_claims(facts.believed(), named=kin_identity(), placed=placed)


# --- another day ------------------------------------------------------------------------------------------------

def test_the_day_of_the_books_is_no_finding() -> None:
    claims = _claims([_act(marriage_date=EventDate(1920, Month.FEBRUARY, 9))], [_wedding(7, 1920)])
    assert (claims.findings, claims.acts, claims.placed) == ([], 1, 1)


def test_another_day_is_a_finding_citing_both_records() -> None:
    [f] = _claims([_act(marriage_date=EventDate(1920, Month.MARCH, 19))], [_wedding(7, 1920)], _nobody).findings
    assert (f.kind, f.confidence, f.role) == ("other_day", "HIGH", None)
    assert (f.married, f.other_date) == (FactDate(year=1920, month=3, day=19), FactDate(year=1920, month=2, day=9))
    assert (f.cite.record_kind, f.cite.record_num, f.other.record_kind, f.other.record_num) == ("divorce", "1", "marriage", "7")
    assert f.names == ("Перекатов Иоанн Петрович", "Перекатова Анна Лукинична")


@pytest.mark.parametrize("named", [
    EventDate(1920, Month.FEBRUARY), EventDate(1920), EventDate(1919, year_end=1921),
    EventDate(1912, circa=True), EventDate(1912, Month.MAY, 6, circa=True)])
def test_a_date_that_allows_the_day_or_is_approximate_asks_nothing(named: EventDate) -> None:
    assert _claims([_act(marriage_date=named)], [_wedding(7, 1920)]).findings == []


def test_an_act_that_names_no_day_is_asked_for_none() -> None:
    claims = _claims([_act()], [_wedding(7, 1920)])
    assert claims.findings == [] and claims.placed == 1


def test_the_authors_error_note_withdraws_the_day() -> None:
    assert _claims([_act(marriage_date=EventDate(1920, Month.MARCH, 19), source_date_error="так в акте")],
                   [_wedding(7, 1920)]).findings == []


def test_a_late_registration_agrees_by_its_own_day_and_by_the_wedding_s() -> None:
    late = _wedding(7, 1920, Month.MARCH, 24, marriage_date=EventDate(1912, Month.NOVEMBER, 4))
    for named in (EventDate(1912, Month.NOVEMBER, 4), EventDate(1920, Month.MARCH, 24)):
        assert _claims([_act(marriage_date=named)], [late]).findings == []
    assert len(_claims([_act(marriage_date=EventDate(1913, Month.NOVEMBER, 4))], [late]).findings) == 1


def test_one_of_two_records_of_the_wedding_is_enough() -> None:
    twice = [_wedding(7, 1920), _wedding(28, 1920, Month.MARCH, 24)]
    assert _claims([_act(marriage_date=EventDate(1920, Month.FEBRUARY, 9))], twice).findings == []
    [f] = _claims([_act(marriage_date=EventDate(1920, Month.APRIL, 1))], twice).findings
    assert f.other.record_num == "28"


@pytest.mark.parametrize("named, wedding", [
    (EventDate(1913, Month.MAY, 6), {"marriage_date": EventDate(1912, circa=True)}),
    (EventDate(1910, year_end=1912, circa_end=True), {}),
])
def test_an_approximate_date_of_either_contradicts_nothing(named: EventDate, wedding: dict[str, Any]) -> None:
    assert _claims([_act(marriage_date=named)], [_wedding(7, 1920, **wedding)]).findings == []


def test_the_nearest_record_is_the_one_cited() -> None:
    [f] = _claims([_act(marriage_date=EventDate(1891, Month.MAY, 6))], [_wedding(7, 1890), _wedding(8, 1920)]).findings
    assert f.other.record_num == "7"


@pytest.mark.parametrize("named, weddings, cited", [
    # A range is measured from its ends, and a late registration by its own day too.
    (EventDate(1890, year_end=1910), [_wedding(7, 1880), _wedding(8, 1912)], "8"),
    (EventDate(1920, Month.APRIL, 25), [_wedding(7, 1920, Month.MARCH, 24, marriage_date=EventDate(1912, Month.MAY, 6)),
                                        _wedding(8, 1919)], "7"),
    # A day no month has, of the act or of the record, is still near its own month.
    (EventDate(1920, Month.APRIL, 31), [_wedding(7, 1890), _wedding(8, 1920, Month.MAY, 12)], "8"),
    (EventDate(1920, Month.MAY, 12), [_wedding(7, 1890), _wedding(8, 1920, Month.APRIL, 31)], "8"),
    # A record that says the month alone is as near as its last day.
    (EventDate(1920, Month.APRIL, 15), [_wedding(7, 1920, Month.MARCH, None), _wedding(8, 1920, Month.MAY, 12)], "7"),
])
def test_the_nearest_record_by_any_of_its_days(named: EventDate, weddings: list[Any], cited: str) -> None:
    [f] = _claims([_act(marriage_date=named)], weddings).findings
    assert f.other.record_num == cited


# --- two calendars ----------------------------------------------------------------------------------------------

def _d(year: int, month: int | None = None, day: int | None = None, **more: Any) -> FactDate:
    return FactDate(year=year, month=month, day=day, **more)


def test_the_two_day_counts_meet_where_the_calendar_changed() -> None:
    assert day_number((1918, 2, 1)) == check._new_style((1918, 2, 14))
    assert check._new_style((1918, 2, 30)) is None
    assert check._new_style((1900, 2, 29)) is None


@pytest.mark.parametrize("a, b, one", [
    (_d(1914, 1, 29), _d(1914, 2, 11), True),       # thirteen days in the twentieth century
    (_d(1914, 1, 29), _d(1914, 2, 10), False),
    (_d(1890, 1, 29), _d(1890, 2, 10), True),       # twelve in the nineteenth
    (_d(1890, 1, 29), _d(1890, 2, 11), False),
    (_d(1918, 1, 31), _d(1918, 2, 13), True),       # the last day of the old style
    (_d(1918, 5, 6), _d(1918, 5, 19), True),        # and the Church's afterwards
    (_d(1918, 5, 6), _d(1918, 5, 18), False),
    (_d(1913, 12, 25), _d(1914), True),             # a year alone, read by the new style
    (_d(1914, 1, 31), _d(1914, 4, 31), False),      # a day no month has is no day to convert
    (_d(1914, 1, 29), _d(1913, bound=Bound.BEFORE), False),
    (_d(1914, 2, 5), _d(1914, 1, 29, bound=Bound.BEFORE), True),    # 23 January by the old style
    (_d(1914, 1, 29), _d(1914, 2, 9, bound=Bound.AFTER), True),     # 11 February by the new
    (_d(1914, 1, 29), _d(1914, 2, 12, bound=Bound.AFTER), False),
    (_d(1900, 1, 25), _d(1900, 2), True),           # a February of twenty-eight days by the new style
    (_d(1900, 2, 16), _d(1900, 2, 29), False),
    (_d(1900, 2, 17), _d(1900, 3), True),
    (_d(1904, 2, 16), _d(1904, 2, 29), True),
    (_d(1900, 1, 18), _d(1900, 2), False),
])
def test_one_day_by_two_calendars(a: FactDate, b: FactDate, one: bool) -> None:
    assert same_day(a, b) is one and same_day(b, a) is one


# --- whose wedding it is ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("act, wedding", [
    ({"him": ("Иванъ", None, "Перекатовъ")}, {}),
    ({}, {"him": ("Иванъ", None, "Перекатовъ")}),
    ({"him": ("Иванъ", "Петровъ")}, {}),
    ({"her": ("Анна", None, "Перекатова")}, {}),
    ({}, {"her": ("Анна", None, "Дроздова")}),
    ({"him": ("Иванъ", "Ильинъ", "Перекатовъ")}, {}),
    ({"him": ("Иванъ", "Петровъ", "Снегиревъ")}, {}),
    ({"her": ("Анна", "Ильина", "Перекатова")}, {}),
    ({"her": ("Марѳа", "Лукина", "Перекатова")}, {}),
    ({"her": ("Анна", "Лукина?", "Перекатова")}, {"her": ("Анна", "Лукина?", "Дроздова")}),
    ({"him": ("Иванъ", "?", "Перекатовъ")}, {"him": ("Иванъ", "?", "Перекатовъ")}),
    ({"him": ("Иванъ", "Петровъ", "?")}, {"him": ("Иванъ", "Петровъ", "?")}),
    ({"him": ("Иванъ?", "Петровъ", "Перекатовъ")}, {"him": ("Иванъ?", "Петровъ", "Перекатовъ")}),
])
def test_a_couple_not_named_in_full_or_named_otherwise_is_not_asked(act: dict[str, Any], wedding: dict[str, Any]) -> None:
    claims = _claims([_act(marriage_date=EventDate(1910), **act)], [_wedding(7, 1920, **wedding)])
    assert (claims.findings, claims.acts, claims.placed) == ([], 1, 0)


def test_a_wedding_of_the_couple_after_the_divorce_is_not_the_one_it_ended() -> None:
    """They married again: the act says nothing of it, whichever day it names."""
    claims = _claims([_act(marriage_date=EventDate(1912, Month.MAY, 6))], [_wedding(7, 1926)])
    assert (claims.findings, claims.placed) == ([], 0)


def test_a_second_divorce_is_weighed_against_the_wedding_since_the_first() -> None:
    first = _act(1, 1922, marriage_date=EventDate(1920, Month.FEBRUARY, 9))
    second = _act(2, 1927, marriage_date=EventDate(1924, Month.MAY, 6))
    assert _claims([first, second], [_wedding(7, 1920)]).findings == []
    [f] = _claims([first, second], [_wedding(7, 1920), _wedding(8, 1925)]).findings
    assert (f.cite.record_num, f.other.record_num) == ("2", "8")


@pytest.mark.parametrize("act, wedding", [("Егорова", "Георгіева"), ("Дмитріева", "Димитріева"), ("Кузьмина", "Козьмина")])
def test_a_patronymic_is_the_father_and_not_his_spelling(act: str, wedding: str) -> None:
    claims = _claims([_act(her=("Анна", act, "Перекатова"), marriage_date=EventDate(1910))],
                     [_wedding(7, 1920, her=("Анна", wedding, "Дроздова"))])
    assert (claims.placed, [f.kind for f in claims.findings]) == (1, ["other_day"])


def test_a_patronymic_the_names_table_refuses_is_compared_as_written(monkeypatch: pytest.MonkeyPatch) -> None:
    """A workspace may ignore a name of its book; its folded form is on no list, and the table raises."""
    def refuse(patronymic: str, _gender: Gender) -> frozenset[str]:
        raise ValueError(patronymic)
    monkeypatch.setattr(check, "patronymic_keys", refuse)
    act = _act(marriage_date=EventDate(1910))
    assert len(_claims([act], [_wedding(7, 1920)]).findings) == 1
    assert _claims([act], [_wedding(7, 1920, her=("Анна", "Ильина", "Дроздова"))]).placed == 0


def test_a_wife_by_the_other_spelling_of_her_father_is_no_other_wife() -> None:
    weddings = [_wedding(7, 1920, her=("Анна", "Егорова", "Дроздова")), _wedding(9, 1923, her=("Анна", "Георгіева", "Снегирева"))]
    claims = _claims([_act(her=("Анна", "Егорова", "Перекатова"))], weddings, _by_number(h7="him", h9="him"))
    assert (claims.placed, claims.findings) == (1, [])


def test_an_earlier_divorce_of_the_same_names_hides_no_wedding_of_the_very_day() -> None:
    """Two couples of one name, or two acts of one divorce: the act's day tells its own wedding."""
    acts = [_act(1, 1922), _act(2, 1927, marriage_date=EventDate(1920, Month.FEBRUARY, 9))]
    claims = _claims(acts, [_wedding(7, 1920), _wedding(8, 1925)])
    assert (claims.findings, claims.placed) == ([], 2)


def test_an_approximate_older_wedding_is_the_day_of_no_later_act() -> None:
    weddings = [_wedding(7, 1912, marriage_date=EventDate(1905, circa=True)), _wedding(8, 1925)]
    [f] = _claims([_act(1, 1915), _act(2, 1927, marriage_date=EventDate(1922, Month.MAY, 6))], weddings).findings
    assert (f.cite.record_num, f.other.record_num) == ("2", "8")
    for named in (EventDate(1905, Month.MAY, 6), EventDate(1906, Month.MAY, 6), EventDate(1914)):
        assert _claims([_act(1, 1915), _act(2, 1927, marriage_date=named)], weddings).findings == []


def test_a_second_divorce_that_names_the_second_wedding_is_no_finding() -> None:
    acts = [_act(1, 1915), _act(2, 1927, marriage_date=EventDate(1925, Month.FEBRUARY, 9))]
    claims = _claims(acts, [_wedding(7, 1912), _wedding(8, 1925)])
    assert (claims.findings, claims.placed) == ([], 2)
    about = _wedding(8, 1925, marriage_date=EventDate(1921, circa=True))
    assert _claims([_act(1, 1915), _act(2, 1927, marriage_date=EventDate(1924))], [_wedding(7, 1912), about]).findings == []


@pytest.mark.parametrize("church", [EventDate(1912, Month.NOVEMBER, 4), EventDate(1912, circa=True)])
def test_a_registration_s_own_day_answers_past_a_divorce_after_the_church_wedding(church: EventDate) -> None:
    acts = [_act(1, 1915), _act(2, 1927, marriage_date=EventDate(1920, Month.MARCH, 24))]
    weddings = [_wedding(7, 1920, Month.MARCH, 24, marriage_date=church), _wedding(8, 1925)]
    assert _claims(acts, weddings).findings == []


def test_an_act_of_an_older_wedding_is_not_asked_of_the_marriages_since() -> None:
    """Married, divorced, married another, married the first again: the second act names the first wedding's day."""
    acts = [_act(1, 1915), _act(2, 1927, marriage_date=EventDate(1910, Month.FEBRUARY, 9))]
    weddings = [_wedding(7, 1910), _wedding(9, 1917, her=OTHER_WOMAN), _wedding(8, 1925)]
    assert _claims(acts, weddings, _by_number(h7="him", h9="him", h8="him")).findings == []


def test_another_couple_s_divorce_cuts_off_no_wedding() -> None:
    theirs = _act(1, 1922, him=("Павелъ", "Ильинъ", "Снегиревъ"), her=("Марѳа", "Ильина", "Снегирева"))
    claims = _claims([theirs, _act(2, 1927, marriage_date=EventDate(1919))], [_wedding(7, 1920)])
    assert (claims.placed, [f.cite.record_num for f in claims.findings]) == (1, ["2"])


# --- another spouse ---------------------------------------------------------------------------------------------

OTHER_WOMAN = ("Марѳа", "Ильина", "Снегирева")
OTHER_MAN = ("Павелъ", "Ильинъ", "Снегиревъ")


def test_a_husband_s_other_wedding_before_the_divorce() -> None:
    [f] = _claims([_act()], [_wedding(7, 1920), _wedding(9, 1923, her=OTHER_WOMAN)]).findings
    assert (f.kind, f.role, f.confidence, f.other.record_num) == ("other_spouse", "husband", "HIGH", "9")
    assert (f.married, f.other_date) == (_d(1920, 2, 9), _d(1923, 2, 9))
    assert f.other_name == "Снегирева Марфа Ильинична"


def test_a_wife_s_other_wedding_before_the_divorce() -> None:
    [f] = _claims([_act()], [_wedding(7, 1920), _wedding(9, 1923, him=OTHER_MAN)]).findings
    assert (f.role, f.other_name) == ("wife", "Снегирев Павел Ильич")


@pytest.mark.parametrize("year", [1918, 1926])
def test_another_wedding_outside_the_marriage_is_a_life_and_no_finding(year: int) -> None:
    assert _claims([_act()], [_wedding(7, 1920), _wedding(9, year, her=OTHER_WOMAN)]).findings == []


def test_one_wrong_day_is_one_finding() -> None:
    """Which day opens the marriage is the first question: until it is answered the second is not asked."""
    weddings = [_wedding(7, 1920), _wedding(9, 1915, her=OTHER_WOMAN), _wedding(10, 1923, her=OTHER_WOMAN)]
    wrong = EventDate(1910, Month.MAY, 6)
    assert [f.kind for f in _claims([_act(marriage_date=wrong)], weddings).findings] == ["other_day"]
    answered = _claims([_act(marriage_date=wrong, source_date_error="так в акте")], weddings).findings
    assert [(f.kind, f.other.record_num) for f in answered] == [("other_spouse", "10")]


@pytest.mark.parametrize("named", [EventDate(1920), EventDate(1919, year_end=1924), EventDate(1912, circa=True)])
def test_the_marriage_opens_on_the_day_of_the_books_however_vague_the_act_is(named: EventDate) -> None:
    weddings = [_wedding(7, 1920), _wedding(9, 1920, Month.JUNE, her=OTHER_WOMAN)]
    [f] = _claims([_act(marriage_date=named)], weddings).findings
    assert (f.kind, f.married, f.other.record_num) == ("other_spouse", _d(1920, 2, 9), "9")


def _by_number(**people: str) -> Callable[[Record], Callable[[Persona], IdentityKey | None]]:
    """A consolidation written out: `h7="a"` places the groom of №7 on `a`, `w7=` its bride."""
    def placed(record: Record) -> Callable[[Persona], IdentityKey | None]:
        def key(who: Persona) -> IdentityKey | None:
            cite = next(a.cite for a in record.about(who))
            person_ = people.get(("h" if cite.locator == "groom" else "w") + cite.record_num)
            return (person_,) if person_ else None
        return key
    return placed


@pytest.mark.parametrize("groom, found", [("a", 0), ("b", 1)])
def test_of_two_couples_of_one_name_the_act_s_day_says_whose_divorce_it_is(groom: str, found: int) -> None:
    weddings = [_wedding(7, 1890), _wedding(8, 1920), _wedding(9, 1922, her=OTHER_WOMAN)]
    placed = _by_number(h7="a", h8="b", h9=groom)
    acts = [_act(marriage_date=EventDate(1920, Month.FEBRUARY, 9))]
    assert len(_claims(acts, weddings, placed).findings) == found
    # An act that names no day cannot say which of the two it ends.
    assert _claims([_act()], weddings, placed).findings == []


def test_two_records_of_one_wedding_open_the_marriage_by_the_later() -> None:
    weddings = [_wedding(28, 1922), _wedding(7, 1920), _wedding(9, 1921, her=OTHER_WOMAN),
                _wedding(10, 1923, her=OTHER_WOMAN)]
    assert [f.other.record_num for f in _claims([_act()], weddings).findings] == ["10"]


def test_which_wedding_is_the_later_its_day_says_and_not_the_act_s() -> None:
    """A registration of 1923 names a wedding of 1919: the later of the two is the one of 1920."""
    weddings = [_wedding(28, 1923, marriage_date=EventDate(1919, Month.FEBRUARY, 9)), _wedding(7, 1920),
                _wedding(9, 1919, Month.NOVEMBER, her=OTHER_WOMAN)]
    assert _claims([_act()], weddings).findings == []


def test_a_wedding_the_consolidation_places_on_nobody_leaves_the_couple_untold() -> None:
    weddings = [_wedding(7, 1920), _wedding(28, 1920, Month.MARCH, 1), _wedding(9, 1923, her=OTHER_WOMAN)]
    assert _claims([_act()], weddings, _by_number(h7="him", h9="him")).findings == []
    assert len(_claims([_act()], weddings, _by_number(h7="him", h28="him", h9="him")).findings) == 1


@pytest.mark.parametrize("wife", ["w7", "w28"])
def test_a_spouse_placed_by_either_record_of_the_wedding_is_no_other_one(wife: str) -> None:
    weddings = [_wedding(7, 1920), _wedding(28, 1920, Month.MARCH, 1),
                _wedding(9, 1923, her=("Аграфена", "Ильина", "Дроздова"))]
    placed = _by_number(h7="him", h28="him", h9="him", w9="her", **{wife: "her"})
    assert _claims([_act()], weddings, placed).findings == []


@pytest.mark.parametrize("weddings", [
    [_wedding(7, 1920), _wedding(9, 1923, her=OTHER_WOMAN, marriage_date=EventDate(1922, circa=True))],
    [_wedding(7, 1923, marriage_date=EventDate(1920, circa=True)), _wedding(9, 1922, her=OTHER_WOMAN)]])
def test_an_approximate_wedding_is_between_no_two_days(weddings: list[Any]) -> None:
    assert _claims([_act()], weddings).findings == []


def test_another_wedding_that_may_be_of_a_day_outside_the_term_is_no_finding() -> None:
    assert _claims([_act()], [_wedding(7, 1920), marriage(9, None, w_month=Month.JULY, year=1925, groom=person(*HIM),
                                                          bride=person(*OTHER_WOMAN))]).findings == []


def test_whose_the_other_wedding_is_no_name_says() -> None:
    """Two men of one full name: without the consolidation's word the second wedding is anybody's."""
    weddings = [_wedding(7, 1920), _wedding(9, 1923, her=OTHER_WOMAN)]
    assert _claims([_act()], weddings, _nobody).findings == []
    assert _claims([_act()], weddings[1:]).findings == []


@pytest.mark.parametrize("her", [
    ("Анна", None, "Дроздова"), (None, None, "Дроздова"), ("Анна", "Лукина?", "Дроздова"), ("Анна?", "Лукина", "Дроздова"),
    ("Анна", "?", "Дроздова"), ("?", None, "Дроздова"), ("Анна", "Лукина", "Снегирева")])
def test_the_same_spouse_named_in_part_is_no_other_one(her: Any) -> None:
    placed = _by_number(h7="him", h28="him")
    assert _claims([_act()], [_wedding(7, 1920), _wedding(28, 1921, her=her)], placed).findings == []


@pytest.mark.parametrize("him", [("Иванъ", None, "Перекатовъ"), ("Иванъ", "Петровъ?", "Перекатовъ")])
def test_nor_is_the_husband(him: Any) -> None:
    placed = _by_number(w7="her", w28="her")
    assert _claims([_act()], [_wedding(7, 1920), _wedding(28, 1921, him=him)], placed).findings == []


def test_a_spouse_the_consolidation_knows_under_another_name_is_no_other_one() -> None:
    def placed(record: Record) -> Callable[[Persona], IdentityKey | None]:
        return lambda who: ("her",) if next(a for a in record.about(who)).cite.locator == "bride" else ("him",)
    weddings = [_wedding(7, 1920), _wedding(28, 1921, her=("Аграфена", "Лукина", "Дроздова"))]
    assert _claims([_act()], weddings, placed).findings == []


# --- the reports ------------------------------------------------------------------------------------------------

def test_the_report_says_each_finding_and_what_was_read() -> None:
    from verso.ru.cli.facts import divorce_claims_text
    weddings = [_wedding(7, 1920), _wedding(9, 1923, her=OTHER_WOMAN), _wedding(10, 1924, him=OTHER_MAN)]
    acts = [_act(marriage_date=EventDate(1920, Month.MARCH, 19)), _act(2), _act(3, her=OTHER_WOMAN, him=OTHER_MAN)]
    text = divorce_claims_text(_claims(acts, weddings))
    assert text.startswith("divorce-claims: 3 (актов о разводе: 3, из них с записью о браке той же пары: 2)"), text
    assert "акт называет брак 19.03.1920, а запись о браке — 09.02.1920  divorces.py №1 → marriages.py №7" in text
    assert "брак мужа с другой (Снегирева Марфа Ильинична) 09.02.1923" in text
    assert "брак жены с другим (Снегирев Павел Ильич) 09.02.1924" in text
    assert divorce_claims_text(_claims([], [])).startswith("divorce-claims: OK — 0 findings (актов о разводе: 0")


BOOKS = '''\
from calendar import Month

from verso.ru.dsl import EventDate, divorce, divorce_records, marriage, marriage_records, person

weddings = marriage_records(
    "ГАРО", "9", "1", "5", "Маниловка", "", 1920,
    marriage(7, 9, w_month=Month.FEBRUARY, groom=person("Иванъ", "Петровъ", "Перекатовъ"),
             bride=person("Анна", "Лукина", "Дроздова")),
    marriage(9, 9, w_month=Month.JUNE, groom=person("Иванъ", "Петровъ", "Перекатовъ"),
             bride=person("Марѳа", "Ильина", "Снегирева")))
divorces = divorce_records(
    "ГАРО", "9", "1", "6", "Маниловка", "", 1920,
    divorce(1, 3, Month.JULY, husband=person("Иванъ", "Петровъ", "Перекатовъ"), wife=person("Анна", "Лукина", "Перекатова"),
            marriage_date=EventDate(1920, Month.{month}, {day}){more}))
'''


def test_an_act_and_a_wedding_of_one_file_numbered_alike_are_both_read() -> None:
    """The provenance of an entry carries no kind: the two are one `Record`, and neither hides the other."""
    from verso.ru.dsl.records.divorces import divorce_records
    from verso.ru.dsl.records.marriages import marriage_records
    from verso.ru.pipeline.facts import assertions_of
    where = ("ГАРО", "9", "1", "5", "Маниловка", "", 1920)
    books = [("civil.py", marriage_records(*where, _wedding(1, 1920))),
             ("civil.py", divorce_records(*where, _act(1, 1920, marriage_date=EventDate(1919))))]
    facts = AssertionSet(assertions_of(books, village="Маниловка", slots=None))
    assert len(facts.records()) == 1
    claims = divorce_claims(facts, named=kin_identity(), placed=_nobody)
    assert (claims.acts, claims.placed, [f.kind for f in claims.findings]) == (1, 1, ["other_day"])


def _village(tmp_path: Path, more: str = "", *, month: str = "MARCH", day: int = 19, folded: bool = False) -> Path:
    manilovka = village_fixture.root(tmp_path) / "Маниловка"
    (manilovka / "1920").mkdir()
    (manilovka / "1920" / "manilovka_civil_1920.py").write_text(BOOKS.format(more=more, month=month, day=day), encoding="utf-8")
    if folded:
        from verso.ru.pipeline.translate import translate_village
        gen, _ = translate_village(manilovka)
        grooms = sorted(n for n in gen.canonical_profiles() if n.startswith("_1920_") and n.endswith("_groom"))
        assert len(grooms) == 2
        (manilovka / "generate_config_names.py").write_text(
            f"profiles_to_consolidate = {{'ivan': {{'profile_names': {grooms!r}}}}}\n"
            f"profile_move_list = {{name: 'ivan' for name in {grooms!r}}}\n",
            encoding="utf-8")
    return manilovka


def _row(village: Path) -> str:
    from verso.ru.cli.facts_snapshot import findings_snapshot
    return next(line for line in findings_snapshot(village).splitlines() if line.startswith("divorce-claims\t"))


def test_a_village_is_asked_by_the_command_and_counted_in_its_snapshot(tmp_path: Path,
                                                                     capsys: pytest.CaptureFixture[str]) -> None:
    from verso.ru.cli import facts as cli
    village = _village(tmp_path)
    assert cli.main(["--village", str(village), "--check", "divorce-claims"]) == 1
    said = capsys.readouterr().out
    assert said.startswith("divorce-claims: 1 ") and "manilovka_civil_1920.py №1" in said
    assert _row(village) == "divorce-claims\t1\t1"


def test_a_fold_of_the_two_grooms_tells_the_other_wedding(tmp_path: Path) -> None:
    from verso.ru.cli.facts import divorce_claims_report
    report, code = divorce_claims_report(_village(tmp_path, month="FEBRUARY", day=9, folded=True))
    assert code == 1 and "брак мужа с другой (Снегирева Марфа Ильинична) 09.06.1920" in report


def test_an_unreviewed_act_says_nothing(tmp_path: Path) -> None:
    from verso.ru.cli.facts import divorce_claims_report
    report, code = divorce_claims_report(_village(tmp_path, ", reviewed=False"))
    assert code == 0 and "актов о разводе: 0" in report
