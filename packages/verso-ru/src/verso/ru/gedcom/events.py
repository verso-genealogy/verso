"""A persona's events in one record, their dates, ages and places.

- `BornOn` → `BIRT`, `BaptizedOn` → `CHR`, `DiedOn` → `DEAT`, `BuriedOn` → `BURI`; `EnumeratedIn` → `CENS`
  typed «двор № N» and dated by the roll; `MovedTo` and `ArrivedFrom` → `EVEN` «Убыл» / «Прибыл» with the place
  and the reason as a note; `SurvivedUntil` with no `CENS` of the same record → `EVEN` typed by the entry's kind
  (a list's own name, the kind of a card — «Карточка участника …», not its catalog's); `ResidedIn` → `RESI` with
  its place, dated by the record's year; `Titled` → `CAST` with the status verbatim, typed «Сословие». A wedding
  and a divorce are the family's (`families`); a death's cause is the projection's (`CAUS`, off the record).
- **Dates** (`fact_date`): a point as given, `circa` → `ABT`, a bound → `BEF`/`AFT`, an interval → `BET … AND …`.
  The model cannot say a range and «about» at once: a range keeps its range and drops the circa. A `BETWEEN` with
  no end is the bound it has, `AFT` its start.
- **The calendar** is Russia's reform, decided here and never in the core, for each end of a date on its own:
  Julian up to 31 January 1918, Gregorian from 1 February 1918; a year-only 1918 is Gregorian.
- **Ages** (`age_text`): a number in years and months, rounded to the month (`15.5` → `15y 6m`); the scribe's
  word («полгода») as it stands — the writers make it a `PHRASE` (7) or a `NOTE` (5.5.1).
- **Places** (`place_of`): the place as the record writes it; where the corpus knows it (`verso.core.places`),
  its full name and its coordinates (which only 7 writes).
"""
from __future__ import annotations

import math
import re
from collections.abc import Callable, Sequence

from verso.core.places import FIELDS, Places, parse_body
from verso.core.targets.gedcom import Citation, Date, Event, Note, Place
from verso.core.targets.gedcom.date import Calendar
from verso.ru.facts.model import (
    ArrivedFrom, Assertion, BaptizedOn, Bound, BornOn, BuriedOn, DiedOn, EnumeratedIn, FactDate, MovedTo,
    ResidedIn, SurvivedUntil, Titled,
)
from verso.ru.gedcom import vocabulary

#: The last month of the Julian calendar in Russia: January 1918 (the reform skipped 1–13 February).
_REFORM = (1918, 2)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
#: The order of a persona's events in its record: life's order, the attributes between.
_ORDER = ("BIRT", "CHR", "CENS", "EVEN", "RESI", "CAST", "DEAT", "BURI")
_TAG = {BornOn: "BIRT", BaptizedOn: "CHR", DiedOn: "DEAT", BuriedOn: "BURI"}


def calendar_of(year: int, month: int | None) -> Calendar:
    """Julian up to January 1918, Gregorian from February 1918; a year with no month, 1918, is Gregorian."""
    if year < _REFORM[0]:
        return "julian"
    if year == _REFORM[0] and month is not None and month < _REFORM[1]:
        return "julian"
    return "gregorian"


def fact_date(d: FactDate) -> Date | None:
    """The `FactDate` as a GEDCOM `Date`, each end in its own calendar; None for a date with no year."""
    if d.year is None:
        return None
    start = calendar_of(d.year, d.month)
    if d.bound is Bound.BETWEEN and d.end_year is not None:
        return Date(start, d.year, d.month, d.day, range="between", end_year=d.end_year, end_month=d.end_month,
                    end_day=d.end_day, end_calendar=calendar_of(d.end_year, d.end_month))
    if d.bound is Bound.BETWEEN or d.bound is Bound.AFTER:
        return Date(start, d.year, d.month, d.day, range="after")
    if d.bound is Bound.BEFORE:
        return Date(start, d.year, d.month, d.day, range="before")
    return Date(start, d.year, d.month, d.day, about=d.circa)


def _number(age: object) -> float | None:
    if isinstance(age, bool):
        return None
    if isinstance(age, int | float):
        value = float(age)
    else:
        text = str(age).strip()
        if not _NUMBER.fullmatch(text):
            return None
        value = float(text.replace(",", "."))
    return value if math.isfinite(value) and value >= 0 else None


def is_number(age: object) -> bool:
    """Whether an age is a figure (`5`, `15.5`, `"15.5"`), which GEDCOM writes in years and months; else a word."""
    return _number(age) is not None


def age_text(age: object) -> str:
    """An age the record states as GEDCOM writes it: `5y`, `15y 6m`, `6m`; a word that is no number as written."""
    value = _number(age)
    if value is None:
        return str(age)
    years, months = divmod(math.floor(value * 12 + 0.5), 12)
    return " ".join([*([f"{years}y"] if years else []), *([f"{months}m"] if months else [])]) or "0y"


def age_word(age: object) -> str:
    """An age as a note writes it: the figure as the record gives it (`5`, `15.5`), or its word."""
    if isinstance(age, float) and age.is_integer():
        return str(int(age))
    return str(age)


def place_of(written: str, known: Places) -> Place:
    """The place a record writes: its full name and coordinates where the corpus knows it, else as written."""
    if written not in known.canonicals or not known.bodies.get(written):
        return Place(written)
    fields = parse_body(known.bodies[written])
    name = ", ".join(fields[f] for f in FIELDS if fields.get(f)) or written
    where = known.coordinates_of(written)
    return Place(name, where.lat if where else None, where.lon if where else None)


def events_of(assertions: Sequence[Assertion], *, cite: Callable[[Assertion], Citation], year: int | None,
              kind: str, known: Places) -> tuple[Event, ...]:
    """The events one persona's assertions of one record make, each citing the record by its own basis."""
    counted = any(isinstance(a, EnumeratedIn) for a in assertions)
    out: list[Event] = []
    for a in assertions:
        event = _event(a, counted=counted, year=year, kind=kind, known=known)
        if event is None:
            continue
        event = Event(event.tag, type=event.type, date=event.date, place=event.place, value=event.value,
                      notes=event.notes, citations=(cite(a),))
        if not any(_same(event, e) for e in out):
            out.append(event)
    return tuple(sorted(out, key=lambda e: _ORDER.index(e.tag)))


def _same(a: Event, b: Event) -> bool:
    return (a.tag, a.type, a.date, a.place, a.value) == (b.tag, b.type, b.date, b.place, b.value)


def _event(a: Assertion, *, counted: bool, year: int | None, kind: str, known: Places) -> Event | None:
    if isinstance(a, BornOn | BaptizedOn | DiedOn | BuriedOn):
        return Event(_TAG[type(a)], date=fact_date(a.date))
    if isinstance(a, EnumeratedIn):
        return Event("CENS", type=vocabulary.word("event.household", number=a.group), date=fact_date(a.as_of))
    if isinstance(a, MovedTo | ArrivedFrom):
        word = "event.moved" if isinstance(a, MovedTo) else "event.arrived"
        return Event("EVEN", type=vocabulary.word(word), date=fact_date(a.when),
                     place=place_of(a.place, known) if a.place else None,
                     notes=(Note(a.reason),) if a.reason else ())
    if isinstance(a, SurvivedUntil):
        return None if counted else Event("EVEN", type=kind, date=fact_date(a.date))
    if isinstance(a, ResidedIn):
        dated = Date(calendar_of(year, None), year) if year is not None else None
        return Event("RESI", date=dated, place=place_of(a.place, known))
    if isinstance(a, Titled):
        return Event("CAST", type=vocabulary.word("event.status"), value=a.status)
    return None
