"""Two records of one person that date the birth to two different DAYS — `verso facts --check birth-days`.

`birth-claims` asks whether two records can be one life at all, with a slack of years: a day, a week, a month
apart is inside it and never said. This asks the finer question of the records that date the birth to the day —
a metric book's birth, a roll's or a card's birth date, the birth a civil marriage act writes of a spouse
(`marriage(groom_birth_date=)`): one of the two figures is misread, or the two books keep two calendars.

**The style.** Russia kept the Julian calendar to 1 (14) February 1918; a civil act of the 1920s may write a birth
of 1900 in the new style. The two days of one birth then lie `style_days` apart — 12 in the 19th century, 13 in the
20th — which is the calendars' difference, not a misreading: such a pair is LOW, with the shift named. Every other
pair whose days differ is HIGH. Two records further apart than `MAX_DAYS` are `birth-claims`' to judge.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

from verso.ru.church_calendar.julian import JulianDate, day_number
from verso.ru.facts.identity import Identity, IdentityKey
from verso.ru.facts.model import AssertionSet, BornOn, Citation
from verso.ru.facts.projection import canonical_name
from verso.ru.facts.rules.disagreement import held

#: Two days of one birth further apart than this are `birth-claims`' question, not this one's.
MAX_DAYS = 366


def style_days(year: int) -> int:
    """How many days the new style runs ahead of the Julian one in `year` — 12 in the 1800s, 13 in the 1900s
    (the boundary's February ignored: no book of the corpus dates a birth to it)."""
    century = year // 100
    return century - century // 4 - 2


@dataclass(frozen=True)
class BirthDayFinding:
    """One person's two births to the day, `days` apart; `style` — the gap is the calendars' difference."""
    person: str
    first: tuple[JulianDate, Citation]
    second: tuple[JulianDate, Citation]
    days: int
    style: bool

    @property
    def confidence(self) -> str:
        return "LOW" if self.style else "HIGH"


def _day(claim: BornOn) -> tuple[int, JulianDate] | None:
    """A birth dated to the day — a point, its month and day written — as (its day number, the date)."""
    d = claim.date
    if d.year is None or d.month is None or d.day is None or d.bound is not None or d.circa or d.end_year:
        return None
    date = (d.year, d.month, d.day)
    n = day_number(date)
    return (n, date) if n is not None else None


def birth_day_findings(facts: AssertionSet, identity: Identity) -> list[BirthDayFinding]:
    found: list[BirthDayFinding] = []
    for key, claims in held(facts, kind=BornOn, identity=identity).items():
        dated = sorted(((day, c) for c in claims if (day := _day(c)) is not None),
                       key=lambda t: (t[0][0], t[1].cite.sort_key))
        seen: set[tuple[int, int]] = set()
        for ((n1, d1), a), ((n2, d2), b) in combinations(dated, 2):
            days = n2 - n1
            if a.cite.record_id == b.cite.record_id or days == 0 or days > MAX_DAYS or (n1, n2) in seen:
                continue
            seen.add((n1, n2))
            found.append(BirthDayFinding(person=_name(key), first=(d1, a.cite), second=(d2, b.cite), days=days,
                                         style=days == style_days(d1[0])))
    found.sort(key=lambda f: (f.confidence != "HIGH", f.person, f.first[0]))
    return found


def _name(key: IdentityKey) -> str:
    return canonical_name(key) or ""
