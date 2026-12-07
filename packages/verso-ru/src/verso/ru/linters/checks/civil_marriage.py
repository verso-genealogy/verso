"""The dates of a civil marriage act against each other (ZGS007–ZGS009) — the rules, on plain values.

A civil act may write, besides its own day (the registration), the day of the wedding it registers
(`marriage_date=`) and each spouse's birth (`groom_birth_date=`, `bride_birth_date=`), and still the ages
(`groom_age=`, `bride_age=`). `civil_register` reads them off a DSL file's AST, `on_json.estates` off the records JSON;
both hand an `Act` here, so the two answer alike.

- ZGS007 (advisory) — a spouse's stated age and stated birth disagree: the age the birth makes on the act's day lies
  more than `AGE_SLACK_DAYS` outside the interval the age asserts (`age_bounds`: «26» is [26, 27) years). One figure
  misread, most often. `age_note=` — the scan says so — stands it down.
- ZGS008 (hard) — the act's dates out of order: the wedding after its registration, a spouse born after the wedding
  (or, with no wedding named, after the act), a wedding more than `WEDDING_SPAN_YEARS` before its registration.
- ZGS009 (advisory) — a comment still says, in a reading's fixed form, a date a field holds and the field is empty
  (`verso.ru.domain.civil_date_text`, the reader `verso fix-civil-dates` moves by); and the older form «поздняя
  регистрация: рег. …, брак …», an act dated by its wedding, which no codemod moves.

A date that is no point or interval of days — «около», «до», «после» — asks nothing; a part not written is read whole
(a year alone is its year, a month its month).
"""
from __future__ import annotations

from calendar import Month
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from verso.ru.ages import DAYS_PER_YEAR, age_bounds, age_recorded
from verso.ru.church_calendar.julian import jdn, month_length
from verso.ru.domain.civil_date_text import (
    BIRTH_FIELDS, BORN, DATED_BY_WEDDING, LATE, MARRIAGE_DATE, ROLE_BORN, ROLES, read_person_comment,
    read_record_comment)
from verso.ru.domain.event_date import EventDate, written_date

#: How far a stated age may sit outside the interval the birth makes before it is a finding: a clerk's rounding and
#: a birthday not yet come are inside the interval already; a year more is the writer's habit, not a misreading.
AGE_SLACK_DAYS = DAYS_PER_YEAR
#: A wedding further back than this from its registration names spouses of ninety and more: a misread year.
WEDDING_SPAN_YEARS = 75

FIELDS = (MARRIAGE_DATE, *BIRTH_FIELDS.values())


@dataclass(frozen=True)
class Found:
    code: str
    variant: str
    token: str
    params: dict[str, Any] = field(default_factory=dict[str, Any])


@dataclass(frozen=True)
class Act:
    """What the rules read of one civil marriage act."""
    registration: tuple[int | None, int | None, int | None]     # (year, month, day) as the act dates itself
    wedding: EventDate | None = None
    births: Mapping[str, EventDate] = field(default_factory=dict[str, EventDate])    # role → its birth
    ages: Mapping[str, object] = field(default_factory=dict[str, object])            # role → its stated age
    age_note: str | None = None
    comment: str | None = None
    spouse_comments: Mapping[str, str | None] = field(default_factory=dict)
    written: frozenset[str] = frozenset()        # the act's own keywords: which fields are filled


def _point(year: int | None, month: int | None, day: int | None) -> tuple[int, int] | None:
    """The days (Julian Day Numbers) a date written in part can mean: a year its year, a month its month."""
    if year is None or (month is not None and not 1 <= month <= 12):
        return None
    if month is None:
        return jdn(year, 1, 1), jdn(year, 12, 31)
    if day is None:
        return jdn(year, month, 1), jdn(year, month, month_length(year, month))
    if not 1 <= day <= month_length(year, month):
        return None
    return jdn(year, month, day), jdn(year, month, day)


def event_days(date: EventDate | None) -> tuple[int, int] | None:
    """The first and the last day an `EventDate` can mean; None for no date, an open bound, «около»."""
    if date is None or date.year is None or date.circa or date.date_range in ("before", "after"):
        return None
    month = int(date.month) if date.month else None
    start = _point(date.year, month, date.day if month else None)
    if start is None:
        return None
    if not date.has_range:
        return start
    end_month = int(date.month_end) if date.month_end else None
    end = _point(date.year_end or date.year, end_month, date.day_end if end_month else None)
    return (start[0], end[1]) if end is not None else None


def _said(date: EventDate) -> str:
    return written_date(date)


def _registration_said(act: Act) -> str:
    year, month, day = act.registration
    return written_date(EventDate(year, Month(month) if month else None, day if month else None))


def _dated_by_wedding(act: Act) -> bool:
    """The older form: the act's own date is the wedding, the registration in the comment — its ages are of a day
    the record does not hold (ZGS009 says so)."""
    said = read_record_comment(act.comment, ())
    return said is not None and said.dated_by_wedding


def age_birth_conflicts(act: Act) -> Iterator[Found]:
    """ZGS007: a spouse's age and birth, both written, that cannot both be true on the act's day."""
    on = _point(*act.registration)
    if on is None or act.age_note or _dated_by_wedding(act):
        return
    for role in ROLES:
        age, born = act.ages.get(role), act.births.get(role)
        if born is None or not age_recorded(age) or (bounds := age_bounds(age)) is None:
            continue
        if (birth := event_days(born)) is None:
            continue
        youngest, oldest = on[0] - birth[1], on[1] - birth[0]
        if youngest > bounds[1] + AGE_SLACK_DAYS or oldest < bounds[0] - AGE_SLACK_DAYS:
            yield Found("ZGS007", role, BIRTH_FIELDS[role],
                        {"age": str(age), "birth": _said(born), "registration": _registration_said(act)})


def out_of_order(act: Act) -> Iterator[Found]:
    """ZGS008: the wedding after its registration or long before it, a spouse born after the wedding or the act."""
    on = _point(*act.registration)
    wedding = event_days(act.wedding)
    if wedding is not None and act.wedding is not None and on is not None:
        if wedding[0] > on[1]:
            yield Found("ZGS008", "wedding_after", MARRIAGE_DATE,
                        {"wedding": _said(act.wedding), "registration": _registration_said(act)})
        elif on[0] - wedding[1] > WEDDING_SPAN_YEARS * DAYS_PER_YEAR:
            yield Found("ZGS008", "wedding_long_before", MARRIAGE_DATE,
                        {"wedding": _said(act.wedding), "registration": _registration_said(act),
                         "years": WEDDING_SPAN_YEARS})
    for role in ROLES:
        born = act.births.get(role)
        if (birth := event_days(born)) is None or born is None:
            continue
        if wedding is not None and act.wedding is not None:
            if birth[0] > wedding[1]:
                yield Found("ZGS008", f"{role}_born_after_wedding", BIRTH_FIELDS[role],
                            {"birth": _said(born), "wedding": _said(act.wedding)})
        elif on is not None and birth[0] > on[1]:
            yield Found("ZGS008", f"{role}_born_after_registration", BIRTH_FIELDS[role],
                        {"birth": _said(born), "registration": _registration_said(act)})


def forms_left(act: Act) -> Iterator[Found]:
    """ZGS009: a fixed form a field should hold, still in a comment, the field empty; the older form, which no
    codemod moves."""
    empty = tuple(f for f in FIELDS if f not in act.written)
    own = read_record_comment(act.comment, empty)
    taken: set[str] = set()
    if own is not None:
        if own.dated_by_wedding:
            yield Found("ZGS009", DATED_BY_WEDDING, "comment")
        for (name, _date), form in zip(own.dates.items(), own.forms, strict=True):
            taken.add(name)
            yield Found("ZGS009", LATE if form == LATE else ROLE_BORN, "comment", {"field": name})
    for role in ROLES:
        target = BIRTH_FIELDS[role]
        if target in empty and target not in taken and read_person_comment(act.spouse_comments.get(role)):
            yield Found("ZGS009", BORN, "comment", {"field": target})


def hard(act: Act) -> list[Found]:
    return list(out_of_order(act))


def advisory(act: Act) -> list[Found]:
    return [*age_birth_conflicts(act), *forms_left(act)]
