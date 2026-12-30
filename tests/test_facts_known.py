"""A disagreement of one person's records that the folds say is known (`verso.ru.facts.known`): the check that finds it
hears the answer, for the records it names, of the person it is about, in the point it is given."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import test_facts_across as across
from test_facts_across import births, born, deaths, died, facts_of_files, files, folded, parent, rid, roll, weddings
from tests.ru.folds_fixture import village
from verso.ru.dsl import CensusRole, Gender, Month, birth, household, marriage, member, person
from verso.ru.facts.across import Contradiction, contradictions
from verso.ru.facts.checks.birth_days import birth_day_findings
from verso.ru.facts.checks.births import birth_claims_of
from verso.ru.facts.checks.dates import date_order_findings
from verso.ru.facts.checks.deaths import death_claims
from verso.ru.facts.checks.fathers import father_findings
from verso.ru.facts.checks.parenthood import posthumous_births, premarital_births
from verso.ru.facts.known import Answer, Known, answers_to, known_of
from verso.ru.facts.model import Assertion, AssertionSet, Persona, Record

type Ask = Callable[[AssertionSet, Any, Known], object]

CHECKS: dict[str, Ask] = {
    "father": lambda facts, who, known: [f for f in father_findings(facts, who, None, known) if f.across],
    "born": lambda facts, who, known: birth_claims_of(facts, who, known=known),
    "died": death_claims,
    "order": lambda facts, who, known: date_order_findings(facts, who, known)[1],
    "premarital": premarital_births,
    "posthumous": posthumous_births,
    "birth_day": lambda facts, who, known: birth_day_findings(facts, who, known=known)}


def _identity(folds: dict[str, str]) -> Any:
    def identity(_record: Record) -> Any:
        def who(persona: Persona) -> tuple[str] | None:
            return (folds[persona.id],) if persona.id in folds else None
        return who
    return identity


def _ask(check: str, facts: list[Assertion], folds: dict[str, str], *answers: Answer) -> object:
    believed, identity = AssertionSet(facts).believed(), _identity(folds)
    return CHECKS[check](believed, identity, known_of(answers, believed, identity))


def _petr(year: int = 1850, number: int = 1, patronymic: str = "Лукинъ", **more: Any) -> Any:
    return births(year, born(number, "Иванъ", person("Петръ", patronymic), **more))


def _gone(day: int, month: Month, year: int = 1860) -> Any:
    return deaths(year, died(1, person("Петръ", "Лукинъ"), day, month, age=60))


#: check → the books, the folds and the mentions of the disagreement: each finds the one.
_CASES: dict[str, tuple[list[Any], dict[str, str], tuple[str, ...]]] = {
    "father": ([_petr(), _petr(1854, patronymic="Савинъ")], folded(petr=("1850/birth/m1/father", "1854/birth/m1/father")),
               ("1850/birth/m1/father", "1854/birth/m1/father")),
    "born": ([births(1850, born(1, "Иванъ", person("Фома"))), births(1857, born(2, "Иванъ", person("Фома")))],
             folded(ivan=("1850/birth/m1/child", "1857/birth/m2/child")), ("1850/birth/m1/child", "1857/birth/m2/child")),
    "died": ([deaths(1860, died(1, "Иванъ", 1), died(2, "Иванъ", 2))],
             folded(ivan=("1860/death/m1/deceased", "1860/death/m2/deceased")), ("1860/death/m1/deceased", "1860/death/m2/deceased")),
    "order": ([_gone(1, Month.MARCH), weddings(1863, marriage(2, 9, Month.JANUARY, person("Петръ", "Лукинъ"), person("Анна")))],
              folded(petr=("1860/death/m1/deceased", "1863/marriage/2/groom")), ("1860/death/m1/deceased", "1863/marriage/2/groom")),
    "premarital": ([_petr(mother=person("Анна", "Ильина")),
                    weddings(1853, marriage(2, 9, Month.JANUARY, person("Петръ", "Лукинъ"), person("Анна", "Ильина")))],
                   folded(petr=("1850/birth/m1/father", "1853/marriage/2/groom"), anna=("1850/birth/m1/mother", "1853/marriage/2/bride")),
                   ("1850/birth/m1/father", "1853/marriage/2/groom")),
    "posthumous": ([_gone(1, Month.MARCH, 1850), _petr(1852)], folded(petr=("1850/death/m1/deceased", "1852/birth/m1/father")),
                   ("1850/death/m1/deceased", "1852/birth/m1/father")),
    "birth_day": ([births(1850, born(1, "Иванъ", person("Фома"), 3), born(2, "Иванъ", person("Фома"), 9))],
                  folded(ivan=("1850/birth/m1/child", "1850/birth/m2/child")), ("1850/birth/m1/child", "1850/birth/m2/child"))}


def test_a_case_for_every_point_an_answer_may_be_in():
    from verso.ru.folds.vocabulary import CHECKS as said
    assert set(_CASES) == set(CHECKS) == set(said)


@pytest.mark.parametrize("check", _CASES)
def test_the_check_hears_the_answer(check: str):
    books, folds, tails = _CASES[check]
    facts, mentions = facts_of_files(files(*books)), tuple(map(rid, tails))
    assert _ask(check, facts, folds), "it is found while nobody has answered"
    assert not _ask(check, facts, folds, (check, mentions, "описка"))
    other = "order" if check != "order" else "father"
    assert _ask(check, facts, folds, (other, mentions, None)), "an answer in another point"
    assert _ask(check, facts, folds, (check, mentions[:1], None)), "an answer of one record alone"
    assert _ask(check, facts, folds, (check, (rid("1799/birth/m1/child"), *mentions[1:]), None)), "an answer of another record"


@pytest.mark.parametrize("check", _CASES)
def test_the_line_at_the_record_is_covered_by_the_same_answer(check: str):
    books, folds, tails = _CASES[check]
    answer: Answer = (check, tuple(map(rid, tails)), "описка")
    found = [c for c in contradictions(facts_of_files(files(*books)), folds) if c.check == check]
    assert found
    for c in found:
        assert answers_to(c.check, c.person, c.mentions, folds, [answer]) == (answer,)
        assert answers_to(c.check, c.person, c.mentions, folds, [(check, answer[1][:1], None)]) == ()
        assert answers_to("father" if check != "father" else "born", c.person, c.mentions, folds, [answer]) == ()


def test_a_third_record_that_says_so_too_is_a_finding():
    books = [_petr(), _petr(1852, patronymic="Савинъ"), _petr(1854, patronymic="Савинъ")]
    folds = folded(petr=("1850/birth/m1/father", "1852/birth/m1/father", "1854/birth/m1/father"))
    facts = facts_of_files(files(*books))
    answer: Answer = ("father", (rid("1850/birth/m1/father"), rid("1852/birth/m1/father")), None)
    assert _ask("father", facts, folds, answer)
    assert not _ask("father", facts, folds, answer, ("father", (rid("1850/birth/m1/father"), rid("1854/birth/m1/father")), None))
    [c] = contradictions(facts, folds)
    assert answers_to("father", c.person, c.mentions, folds, [answer]) == ()


def test_an_answer_about_one_says_nothing_of_another_in_the_same_records():
    def house(year: int, his: int, hers: int) -> Any:
        return roll(year, household("7", member(1, person("Петръ", "Лукинъ"), CensusRole.HEAD, age=his),
                                    member(2, person("Анна", "Ильина"), CensusRole.WIFE, ref_member=1, age=hers)))
    folds = folded(petr=("1834/household/7/member1", "1850/household/7/member1"),
                   anna=("1834/household/7/member2", "1850/household/7/member2"))
    facts = facts_of_files(files(house(1834, 20, 20), house(1850, 60, 60)))
    his: Answer = ("born", (rid("1834/household/7/member1"), rid("1850/household/7/member1")), None)
    left: Any = _ask("born", facts, folds, his)
    assert [f.who for f in left] == [("anna",)]


def test_two_deaths_the_order_check_finds_are_answered_as_two_deaths():
    """A burial in one record before the death another gives: the page tells it as two deaths."""
    books = [_gone(1, Month.MARCH), _gone(1, Month.MARCH, 1861)]
    folds = folded(petr=("1860/death/m1/deceased", "1861/death/m1/deceased"))
    facts, mentions = facts_of_files(files(*books)), (rid("1860/death/m1/deceased"), rid("1861/death/m1/deceased"))
    assert {c.check for c in contradictions(facts, folds)} == {"died"}
    assert _ask("order", facts, folds) and not _ask("order", facts, folds, ("died", mentions, None))


def test_every_folded_line_of_a_village_can_be_answered():
    """What a page would send of each line, its own mentions of the person, leaves no line and no finding."""
    facts, folds = across._facts(), across._village()[1]  # pyright: ignore[reportPrivateUsage]
    lines: list[Contradiction] = [c for c in contradictions(facts, folds) if c.check != "death_age"]
    answers: list[Answer] = [(c.check, tuple(m for m in c.mentions if folds.get(m) == c.person), None) for c in lines]
    assert lines and all(answers_to(c.check, c.person, c.mentions, folds, answers) for c in lines)
    for check in CHECKS:
        assert not _ask(check, facts, folds, *answers), check


def test_three_fathers_answered_line_by_line_leave_nothing():
    """The page tells the two that stand apart against the first alone; who answers both has seen the three."""
    books = [_petr(), _petr(1852, patronymic="Савинъ"), _petr(1854, patronymic="Ѳоминъ")]
    folds = folded(petr=("1850/birth/m1/father", "1852/birth/m1/father", "1854/birth/m1/father"))
    facts = facts_of_files(files(*books))
    found = contradictions(facts, folds)
    answers: list[Answer] = [("father", c.mentions, None) for c in found]
    assert len(answers) == 2 and _ask("father", facts, folds, answers[0]) and not _ask("father", facts, folds, *answers)
    assert [answers_to("father", "petr", c.mentions, folds, answers) for c in found] == [(a,) for a in answers]


def test_answers_given_pair_by_pair_cover_a_line_of_all():
    books = [_petr(), _petr(1852, patronymic="Савинъ"), _petr(1854, patronymic="Савинъ")]
    tails = ("1850/birth/m1/father", "1852/birth/m1/father", "1854/birth/m1/father")
    folds = folded(petr=tails)
    one, two, three = map(rid, tails)
    answers: list[Answer] = [("father", (one, two), None), ("born", (two, three), None), ("father", (three, one), "описка")]
    for c in contradictions(facts_of_files(files(*books)), folds):
        assert answers_to("father", "petr", c.mentions, folds, answers) == (answers[0], answers[2])


def test_the_answers_about_fathers_go_from_one_to_the_next():
    """Each line is known by two answers, and the pair no line tells of by three."""
    books = [births(year, born(1, f"{child}", person("Петръ", said))) for year, child, said in (
        (1844, "Иванъ", "Лукинъ"), (1849, "Фома", "Лукинъ"), (1850, "Карпъ", "Савинъ"), (1853, "Нилъ", "Ѳоминъ"), (1856, "Кузьма", "Ильинъ"))]
    folds = folded(petr=[f"{y}/birth/m1/father" for y in (1844, 1849, 1850, 1853, 1856)])
    a, b, c, d, e = folds
    answers: list[Answer] = [("father", (c, b), ""), ("father", (d, a), ""), ("father", (e, a, b), "")]
    facts = facts_of_files(files(*books))
    found = contradictions(facts, folds)
    assert len(found) == 3 and all(answers_to("father", "petr", x.mentions, folds, answers) for x in found)
    assert not _ask("father", facts, folds, *answers)
    assert _ask("father", facts, folds, *answers[:2])


def test_an_unread_record_joins_two_answers_as_a_read_one_does():
    """The commands leave out what nobody has proofread; the folds and their answers name it."""
    books = [_petr(1852, patronymic="Савинъ"), _petr(1854, patronymic="Ѳоминъ")]
    folds = folded(petr=("1850/birth/m1/father", "1852/birth/m1/father", "1854/birth/m1/father"))
    first, second, third = folds
    facts = facts_of_files(files(*books))
    assert _ask("father", facts, folds, ("father", (second, first), None))
    assert not _ask("father", facts, folds, ("father", (second, first), None), ("father", (third, first), None))


def test_a_later_death_is_asked_of_each_child():
    """Two births after the death of 1849, both answered; a death of 1850 is read, and one of the two answered again."""
    books = [_gone(1, Month.MARCH, 1849), _gone(1, Month.MARCH, 1850), _petr(1852), _petr(1854)]
    folds = folded(petr=("1849/death/m1/deceased", "1850/death/m1/deceased", "1852/birth/m1/father", "1854/birth/m1/father"))
    old, new, one, two = folds
    answers: list[Answer] = [("posthumous", (one, old), None), ("posthumous", (two, old), None), ("posthumous", (one, new), None)]
    facts = facts_of_files(files(*books))
    left: Any = _ask("posthumous", facts, folds, *answers)
    assert [f.child_cite.year for f in left] == [1854]
    asked = [c for c in contradictions(facts, folds) if c.check == "posthumous" and not answers_to(c.check, c.person, c.mentions, folds, answers)]
    assert {c.record for c in asked} == {two.rsplit("/", 1)[0], new.rsplit("/", 1)[0]}


def test_two_children_answered_in_their_parents_folds_answer_the_wedding():
    anna = person("Анна", "Ильина")
    books = [_petr(mother=anna), _petr(1852, mother=anna), weddings(1855, marriage(2, 9, Month.JANUARY, person("Петръ", "Лукинъ"), anna))]
    folds = folded(petr=("1850/birth/m1/father", "1852/birth/m1/father", "1855/marriage/2/groom"),
                   anna=("1850/birth/m1/mother", "1852/birth/m1/mother", "1855/marriage/2/bride"))
    answers: list[Answer] = [("premarital", (rid("1850/birth/m1/father"), rid("1855/marriage/2/groom")), None),
                             ("premarital", (rid("1852/birth/m1/mother"), rid("1855/marriage/2/bride")), None)]
    facts = facts_of_files(files(*books))
    assert not _ask("premarital", facts, folds, *answers)
    found = contradictions(facts, folds)
    assert len(found) == 3 and all(answers_to(c.check, c.person, c.mentions, folds, answers) for c in found)


def test_a_child_before_the_wedding_is_answered_of_either_parent():
    books, folds, _ = _CASES["premarital"]
    facts = facts_of_files(files(*books))
    hers: Answer = ("premarital", (rid("1850/birth/m1/mother"), rid("1853/marriage/2/bride")), None)
    assert not _ask("premarital", facts, folds, hers)
    assert all(answers_to(c.check, c.person, c.mentions, folds, [hers]) == (hers,) for c in contradictions(facts, folds))


def test_a_later_wedding_adds_nothing_to_the_answer_and_an_earlier_one_asks_again():
    def wed(year: int) -> Any:
        return weddings(year, marriage(2, 9, Month.JANUARY, person("Петръ", "Лукинъ"), person("Анна", "Ильина")))
    child, answer = _petr(mother=person("Анна", "Ильина")), ("premarital", _of("1853"), None)
    folds = folded(petr=("1850/birth/m1/father", *(f"{y}/marriage/2/groom" for y in (1852, 1853, 1856))),
                   anna=("1850/birth/m1/mother", *(f"{y}/marriage/2/bride" for y in (1852, 1853, 1856))))
    assert not _ask("premarital", facts_of_files(files(child, wed(1853), wed(1856))), folds, answer)
    assert _ask("premarital", facts_of_files(files(child, wed(1853), wed(1852))), folds, answer)


def _of(wedding: str) -> tuple[str, ...]:
    return rid("1850/birth/m1/father"), rid(f"{wedding}/marriage/2/groom")


def test_a_christening_before_the_birth_another_record_gives_is_answered_as_the_birth():
    books = [births(1850, birth(1, Gender.MALE, 3, 5, Month.MARCH, Month.MARCH, child=person("Иванъ"), father=person("Фома")),
                    birth(2, Gender.MALE, 9, 11, Month.MARCH, Month.MARCH, child=person("Иванъ"), father=person("Фома")))]
    _, folds, tails = _CASES["birth_day"]
    facts, mentions = facts_of_files(files(*books)), tuple(map(rid, tails))
    assert _ask("order", facts, folds)
    for check in ("born", "birth_day", "order"):
        assert not _ask("order", facts, folds, (check, mentions, None)), check
    assert _ask("order", facts, folds, ("died", mentions, None))


_FINDERS = {"date_order_findings", "birth_claims_of", "death_claims", "father_findings", "posthumous_births", "premarital_births",
            "birth_day_findings"}


def _spied(monkeypatch: pytest.MonkeyPatch, module: Any) -> set[str]:
    """The finders of a command's module that are handed what the village's folds say is known, as they are called."""
    got: set[str] = set()

    def said(_who: Any, _one: Any, _other: Any, /, *_checks: str) -> str | None:
        return None

    def spy(name: str, finder: Callable[..., Any]) -> Callable[..., Any]:
        def called(*args: Any, **more: Any) -> Any:
            if said in (*args, *more.values()):
                got.add(name)
            return finder(*args, **more)
        return called

    def said_known(*_: Any) -> Any:
        return said
    monkeypatch.setattr(module, "said_known", said_known)
    for name in _FINDERS & set(vars(module)):
        monkeypatch.setattr(module, name, spy(name, getattr(module, name)))
    return got


def test_every_report_asks_the_folds(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    from verso.ru.cli import facts, facts_snapshot
    asked, counted = _spied(monkeypatch, facts), _spied(monkeypatch, facts_snapshot)
    with village(tmp_path) as v:
        for check in ("posthumous-birth", "premarital-birth", "birth-days"):
            facts.parenthood_report(v, check)
        for report in (facts.date_order, facts.birth_claims, facts.death_claims_report, facts.father_claims_report):
            report(v)
        facts_snapshot.findings_snapshot(v)
    assert asked == _FINDERS
    assert counted == _FINDERS - {"premarital_births", "birth_day_findings"}, "the two are not counted"


def test_the_mothers_mention_is_not_asked_for():
    books, folds, _ = _CASES["premarital"]
    [c, _] = contradictions(facts_of_files(files(*books)), folds)
    assert {folds[m] for m in c.mentions} == {"petr", "anna"}


def test_an_age_at_death_is_answered_in_its_record():
    books = [births(1850, born(1, "Иванъ", person("Петръ", "Лукинъ"))),
             deaths(1860, died(1, "Иванъ", age=3, relatives=[parent(person("Петръ", "Лукинъ"))]))]
    ages = [c for c in contradictions(facts_of_files(files(*books)), {}) if c.check == "death_age"]
    assert ages and all(answers_to(c.check, c.person, c.mentions, {}, [("death_age", c.mentions, None)]) == () for c in ages)


