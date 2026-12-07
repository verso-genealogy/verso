"""`premarital-birth` (a child born before its parents' wedding) and `birth-days` (two records date one birth to
two days). Invented people: every ordinal 1 is Иван, every ordinal 2 is Ксения, a child (ordinal 0) is its own."""
from __future__ import annotations

from collections.abc import Callable

import pytest

from verso.ru.cli.facts import format_birth_days, format_premarital
from verso.ru.facts.checks.birth_days import birth_day_findings, in_new_style
from verso.ru.facts.checks.parenthood import premarital_births
from verso.ru.facts.identity import IdentityKey
from verso.ru.facts.model import (
    Assertion, AssertionSet, BornOn, Citation, FactDate, MarriedOn, ParentOf, Persona, Record, SpouseOf, Stated)

_IVAN, _KSENIA = ("ivan",), ("ksenia",)


def _cite(kind: str, entry: int, year: int, locator: str) -> Citation:
    return Citation(village="Горюхино", source_file=f"{kind}{entry}.py", record_kind=kind,
                    record_num=str(entry), entry=entry, year=year, locator=locator)


def _wedding(entry: int, date: FactDate, kind: str = "marriage") -> list[Assertion]:
    groom, bride = Persona(f"w{entry}/1"), Persona(f"w{entry}/2")
    year = date.year or 0
    return [MarriedOn(subject=groom, cite=_cite(kind, entry, year, "groom"), date=date, basis=Stated()),
            MarriedOn(subject=bride, cite=_cite(kind, entry, year, "bride"), date=date, basis=Stated()),
            SpouseOf(subject=groom, cite=_cite(kind, entry, year, "groom"), other=bride, basis=Stated()),
            SpouseOf(subject=bride, cite=_cite(kind, entry, year, "bride"), other=groom, basis=Stated())]


def _birth(entry: int, y: int, m: int, d: int) -> list[Assertion]:
    child = Persona(f"b{entry}/0")
    return [BornOn(subject=child, cite=_cite("birth", entry, y, "child"), date=FactDate(year=y, month=m, day=d),
                   basis=Stated()),
            ParentOf(subject=Persona(f"b{entry}/1"), cite=_cite("birth", entry, y, "father"), other=child,
                     basis=Stated()),
            ParentOf(subject=Persona(f"b{entry}/2"), cite=_cite("birth", entry, y, "mother"), other=child,
                     basis=Stated())]


def _born(entry: int, kind: str, date: FactDate) -> list[Assertion]:
    """Ксения's birth as a record of `kind` dates it."""
    return [BornOn(subject=Persona(f"{kind[0]}{entry}/2"), cite=_cite(kind, entry, date.year or 0, "bride"),
                   date=date, basis=Stated())]


def _identity(record: Record) -> Callable[[Persona], IdentityKey | None]:
    def who(p: Persona) -> IdentityKey | None:
        head, _, ordinal = p.id.rpartition("/")
        return {"1": _IVAN, "2": _KSENIA}.get(ordinal, (head,))
    return who


def _facts(*groups: list[Assertion]) -> AssertionSet:
    return AssertionSet(a for g in groups for a in g)


# ------------------------------------------------------------------ premarital-birth

def test_a_child_born_after_the_wedding_is_no_finding():
    assert premarital_births(_facts(_wedding(1, FactDate(1905, 10, 16)), _birth(2, 1906, 8, 1)), _identity) == []


def test_a_child_born_months_before_the_wedding_is_low():
    [f] = premarital_births(_facts(_wedding(1, FactDate(1905, 10, 16)), _birth(2, 1905, 5, 1)), _identity)
    assert (f.confidence, f.born, f.married, f.days) == ("LOW", (1905, 5, 1), (1905, 10, 16), 168)


def test_a_child_born_years_before_the_wedding_is_high():
    [f] = premarital_births(_facts(_wedding(1, FactDate(1905, 10, 16)), _birth(2, 1899, 5, 1)), _identity)
    assert f.confidence == "HIGH"


def test_the_earliest_day_a_wedding_can_mean_is_asked():
    """A wedding dated to its year alone may be 1 January: a child of March is no finding."""
    assert premarital_births(_facts(_wedding(1, FactDate(1905)), _birth(2, 1905, 3, 1)), _identity) == []


def test_a_wedding_an_act_of_divorce_names_counts():
    found = premarital_births(_facts(_wedding(1, FactDate(1905, 10, 16), "divorce"), _birth(2, 1903, 5, 1)),
                              _identity)
    assert [f.wedding_cite.record_kind for f in found] == ["divorce"]


def test_the_report_names_both_parents():
    found = premarital_births(_facts(_wedding(1, FactDate(1905, 10, 16)), _birth(2, 1899, 5, 1)), _identity)
    text = format_premarital(found, lambda key: f"«{key}»")
    assert "premarital-birth" in text and "HIGH" in text and "01.05.1899" in text
    assert format_premarital([], str).endswith("0 findings (no child born before its parents' wedding).")


# ------------------------------------------------------------------ birth-days

@pytest.mark.parametrize("julian, new", [
    ((1850, 6, 21), (1850, 7, 3)), ((1907, 6, 21), (1907, 7, 4)),
    ((1900, 1, 10), (1900, 1, 22)),     # twelve days still: the Julian 29 February 1900 is yet to come
    ((1900, 3, 10), (1900, 3, 23)), ((1800, 1, 10), (1800, 1, 21)),
])
def test_the_new_style_of_a_julian_day(julian: tuple[int, int, int], new: tuple[int, int, int]):
    assert in_new_style(julian) == new


def test_the_style_early_in_1900_is_twelve_days():
    [f] = birth_day_findings(_facts(_born(1, "birth", FactDate(1900, 1, 10)),
                                    _born(2, "marriage", FactDate(1900, 1, 22))), _identity)
    assert (f.days, f.style) == (12, True)


def test_two_days_of_one_birth_are_high():
    [f] = birth_day_findings(_facts(_born(1, "birth", FactDate(1907, 7, 4)),
                                    _born(2, "marriage", FactDate(1907, 7, 14))), _identity)
    assert (f.days, f.style, f.confidence) == (10, False, "HIGH")


def test_the_old_style_and_the_new_are_low():
    """A metric book's Julian 21 June 1907 and a civil form's new-style 4 July 1907: 13 days."""
    [f] = birth_day_findings(_facts(_born(1, "birth", FactDate(1907, 6, 21)),
                                    _born(2, "marriage", FactDate(1907, 7, 4))), _identity)
    assert (f.days, f.style, f.confidence) == (13, True, "LOW")
    assert "старый и новый стиль" in format_birth_days([f], str) or "old style" in format_birth_days([f], str)


@pytest.mark.parametrize("second", [
    FactDate(1907, 7, 4),          # the same day
    FactDate(1907, 7),             # a month alone is no day
    FactDate(1907),                # a year alone neither
    FactDate(1910, 7, 4),          # years apart: birth-claims' question
])
def test_what_is_no_finding(second: FactDate):
    assert birth_day_findings(_facts(_born(1, "birth", FactDate(1907, 7, 4)), _born(2, "census", second)),
                              _identity) == []
