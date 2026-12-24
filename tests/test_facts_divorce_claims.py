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

HIM = ("Иванъ", "Петровъ", "Чижовъ")
HER = ("Анна", "Лукина", "Чижова")
MAIDEN = ("Анна", "Лукина", "Дроздова")


def _act(num: int = 1, year: int = 1925, *, him: Any = HIM, her: Any = HER, **more: Any) -> Any:
    return divorce(num, 3, Month.JULY, year=year, husband=person(*him), wife=person(*her), **more)


def _wedding(num: int, year: int, month: Month = Month.FEBRUARY, day: int | None = 9, *, him: Any = HIM,
             her: Any = MAIDEN, **more: Any) -> Any:
    return marriage(num, day, w_month=month, year=year, groom=person(*him), bride=person(*her), **more)


def _by_surname_and_name(record: Record) -> Callable[[Persona], IdentityKey | None]:
    """A consolidation that has folded every Ivan Chizhov into one man and every Anna, daughter of Luka, into one woman."""
    def key(who: Persona) -> IdentityKey | None:
        claim = next(a for a in record.about(who) if isinstance(a, NameClaim))
        if claim.given == "Иван" and claim.surname == "Чижов":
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
    assert f.names == ("Чижов Иоанн Петрович", "Чижова Анна Лукинична")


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


# --- two calendars ----------------------------------------------------------------------------------------------

def _d(year: int, month: int | None = None, day: int | None = None, **more: Any) -> FactDate:
    return FactDate(year=year, month=month, day=day, **more)


def test_the_two_day_counts_meet_where_the_calendar_changed() -> None:
    assert day_number((1918, 2, 1)) == check._new_style((1918, 2, 14))
    assert check._new_style((1918, 2, 30)) is None


@pytest.mark.parametrize("a, b, one", [
    (_d(1914, 1, 29), _d(1914, 2, 11), True),       # thirteen days in the twentieth century
    (_d(1914, 1, 29), _d(1914, 2, 10), False),
    (_d(1890, 1, 29), _d(1890, 2, 10), True),       # twelve in the nineteenth
    (_d(1890, 1, 29), _d(1890, 2, 11), False),
    (_d(1918, 1, 31), _d(1918, 2, 13), True),       # the last day of the old style
    (_d(1918, 2, 14), _d(1918, 2, 27), False),      # the new style on both sides
    (_d(1920, 2, 9), _d(1920, 2, 22), False),
    (_d(1913, 12, 25), _d(1914), True),             # a year alone, read by the new style
    (_d(1914, 1, 31), _d(1914, 4, 31), False),      # a day no month has is no day to convert
    (_d(1914, 1, 29), _d(1913, bound=Bound.BEFORE), False),
])
def test_one_day_by_two_calendars(a: FactDate, b: FactDate, one: bool) -> None:
    assert same_day(a, b) is one and same_day(b, a) is one


# --- whose wedding it is ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("act, wedding", [
    ({"him": ("Иванъ", None, "Чижовъ")}, {}),
    ({}, {"him": ("Иванъ", None, "Чижовъ")}),
    ({"him": ("Иванъ", "Петровъ")}, {}),
    ({"her": ("Анна", None, "Чижова")}, {}),
    ({}, {"her": ("Анна", None, "Дроздова")}),
    ({"him": ("Иванъ", "Ильинъ", "Чижовъ")}, {}),
    ({"him": ("Иванъ", "Петровъ", "Снегиревъ")}, {}),
    ({"her": ("Анна", "Ильина", "Чижова")}, {}),
    ({"her": ("Марѳа", "Лукина", "Чижова")}, {}),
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


def test_the_term_opens_on_the_day_the_act_names() -> None:
    """The act's own day where it names one; the record's where it does not."""
    weddings = [_wedding(7, 1920), _wedding(9, 1920, Month.JANUARY, 5, her=OTHER_WOMAN)]
    assert _claims([_act()], weddings).findings == []
    kinds = {f.kind for f in _claims([_act(marriage_date=EventDate(1919, Month.MAY, 6))], weddings).findings}
    assert kinds == {"other_day", "other_spouse"}


def test_another_wedding_that_may_be_of_a_day_outside_the_term_is_no_finding() -> None:
    assert _claims([_act()], [_wedding(7, 1920), marriage(9, None, w_month=Month.JULY, year=1925, groom=person(*HIM),
                                                          bride=person(*OTHER_WOMAN))]).findings == []


def test_whose_the_other_wedding_is_no_name_says() -> None:
    """Two men of one full name: without the consolidation's word the second wedding is anybody's."""
    weddings = [_wedding(7, 1920), _wedding(9, 1923, her=OTHER_WOMAN)]
    assert _claims([_act()], weddings, _nobody).findings == []
    assert _claims([_act()], weddings[1:]).findings == []


@pytest.mark.parametrize("her", [("Анна", None, "Дроздова"), (None, None, "Дроздова")])
def test_the_same_spouse_named_in_part_is_no_other_one(her: Any) -> None:
    assert _claims([_act()], [_wedding(7, 1920), _wedding(28, 1921, her=her)]).findings == []


def test_a_spouse_the_consolidation_knows_under_another_name_is_no_other_one() -> None:
    def placed(record: Record) -> Callable[[Persona], IdentityKey | None]:
        return lambda who: ("her",) if next(a for a in record.about(who)).cite.locator == "bride" else ("him",)
    weddings = [_wedding(7, 1920), _wedding(28, 1921, her=("Аграфена", "Лукина", "Дроздова"))]
    assert _claims([_act()], weddings, placed).findings == []


# --- the reports ------------------------------------------------------------------------------------------------

def test_the_report_says_each_finding_and_what_was_read() -> None:
    from verso.ru.cli.facts import divorce_claims_text
    weddings = [_wedding(7, 1920), _wedding(9, 1923, her=OTHER_WOMAN), _wedding(10, 1924, him=OTHER_MAN)]
    acts = [_act(marriage_date=EventDate(1920, Month.MARCH, 19)), _act(2, her=OTHER_WOMAN, him=OTHER_MAN)]
    text = divorce_claims_text(_claims(acts, weddings))
    assert text.startswith("divorce-claims: 3 (актов о разводе: 2, из них с записью о браке той же пары: 1)"), text
    assert "акт называет брак 19.03.1920, а запись о браке — 09.02.1920  divorces.py №1 → marriages.py №7" in text
    assert "брак мужа с другой (Снегирева Марфа Ильинична) 09.02.1923" in text
    assert "брак жены с другим (Снегирев Павел Ильич) 09.02.1924" in text
    assert divorce_claims_text(_claims([], [])).startswith("divorce-claims: OK — 0 findings (актов о разводе: 0")


BOOKS = '''\
from calendar import Month

from verso.ru.dsl import EventDate, divorce, divorce_records, marriage, marriage_records, person

weddings = marriage_records(
    "ГАРО", "9", "1", "5", "Маниловка", "", 1920,
    marriage(7, 9, w_month=Month.FEBRUARY, groom=person("Иванъ", "Петровъ", "Чижовъ"),
             bride=person("Анна", "Лукина", "Дроздова")),
    marriage(9, 9, w_month=Month.JUNE, groom=person("Иванъ", "Петровъ", "Чижовъ"),
             bride=person("Марѳа", "Ильина", "Снегирева")))
divorces = divorce_records(
    "ГАРО", "9", "1", "6", "Маниловка", "", 1920,
    divorce(1, 3, Month.JULY, husband=person("Иванъ", "Петровъ", "Чижовъ"), wife=person("Анна", "Лукина", "Чижова"),
            marriage_date=EventDate(1920, Month.MARCH, 19){more}))
'''


def _village(tmp_path: Path, more: str = "", *, folded: bool = False) -> Path:
    manilovka = village_fixture.root(tmp_path) / "Маниловка"
    (manilovka / "1920").mkdir()
    (manilovka / "1920" / "manilovka_civil_1920.py").write_text(BOOKS.replace("{more}", more), encoding="utf-8")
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
    report, code = divorce_claims_report(_village(tmp_path, folded=True))
    assert code == 1 and "брак мужа с другой (Снегирева Марфа Ильинична) 09.06.1920" in report


def test_an_unreviewed_act_says_nothing(tmp_path: Path) -> None:
    from verso.ru.cli.facts import divorce_claims_report
    report, code = divorce_claims_report(_village(tmp_path, ", reviewed=False"))
    assert code == 0 and "актов о разводе: 0" in report
