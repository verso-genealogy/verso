"""`EventDate` — a DSL value object mirroring a Geni event date.

A single point in time or a range, with optional circa, expressed as one object
instead of separate year/month/day kwargs. Months are `calendar.Month`.

Pure value object: it holds data only. The terraform translator converts it to a
`GeniDate` (`verso/core/targets/geni/date.py`) — keeping the domain → terraform dependency
one-way.
"""
from __future__ import annotations

import re
from calendar import Month, monthrange
from typing import ClassVar


class EventDate:
    # A value, not an entity: `_written` keeps it, the records JSON writes it whole (verso.core.written).
    _record_value: ClassVar[bool] = True

    def __init__(
        self,
        year: int | None = None,
        month: Month | None = None,
        day: int | None = None,
        *,
        year_end: int | None = None,
        month_end: Month | None = None,
        day_end: int | None = None,
        circa: bool = False,
        circa_end: bool = False,
        date_range: str | None = None,
    ):
        self.year = year
        self.month = month
        self.day = day
        self.year_end = year_end
        self.month_end = month_end
        self.day_end = day_end
        self.circa = circa
        self.circa_end = circa_end
        # When an end bound is given without an explicit range kind, it's a
        # closed "between" range (matches GeniDate's range rendering).
        if date_range is None and (year_end or month_end or day_end):
            date_range = "between"
        self.date_range = date_range

    @property
    def has_range(self) -> bool:
        return bool(self.year_end or self.month_end or self.day_end)


# --------------------------------------------------------------------------- #
# A date as a record's text writes it — and back
# --------------------------------------------------------------------------- #

_GENITIVE = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",  # i18n: content — the months as a date writes them
             "сентября", "октября", "ноября", "декабря")  # i18n: content — the months as a date writes them
_NOMINATIVE = ("январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август",  # i18n: content — a month named alone
               "сентябрь", "октябрь", "ноябрь", "декабрь")  # i18n: content — a month named alone
# The old spelling an act of 1918–1919 may still write («іюня», «апрѣля», «генваря»).
_OLD_SPELLING = {"генваря": 1, "генварь": 1, "апрѣля": 4, "апрѣль": 4, "іюня": 6, "іюнь": 6, "іюля": 7, "іюль": 7}  # i18n: content — the months in the old spelling
_MONTH_WORDS: dict[str, int] = {
    **{w: i for i, w in enumerate(_GENITIVE, 1)}, **{w: i for i, w in enumerate(_NOMINATIVE, 1)}, **_OLD_SPELLING}
_YEAR_END = r"\s*(?:г\.?|года)?"  # i18n: content — «1915 г.», «1915 года»
# The figures are the ASCII ones: `\d` would read a digit of any script as a day.
_IN_WORDS = re.compile(rf"(?:([0-9]{{1,2}})\s+)?(?:([а-яёіѣ]+)\s+)?([0-9]{{4}}){_YEAR_END}")  # i18n: content — a date in words
_IN_FIGURES = re.compile(rf"([0-9]{{1,2}})\.([0-9]{{1,2}})\.([0-9]{{4}}){_YEAR_END}")
_CIRCA, _BEFORE, _AFTER = "около", "до", "после"  # i18n: content — how a date that is no point is written


def _julian_month_end(year: int, month: int) -> int:
    """The last day of a month in the Julian calendar the books were kept in: 1900 has its 29 February."""
    return 29 if month == 2 and year % 4 == 0 else monthrange(year, month)[1]


def _point(year: int | None, month: Month | None, day: int | None, *, governed: bool = False) -> str:
    """One end of a date: «24 февраля 1927», «февраль 1927», «1927». `governed` — after «до», «около», «после» —
    puts a month without a day in the genitive too («до мая 1915»)."""
    if year is None:
        return ""
    if month is None:
        return str(year)
    if day is None:
        return f"{(_GENITIVE if governed else _NOMINATIVE)[int(month) - 1]} {year}"
    return f"{day} {_GENITIVE[int(month) - 1]} {year}"


def written_date(date: EventDate) -> str:
    """`date` as a record's text writes a date: «24 февраля 1927», «февраль 1927», «1927»; «около 1915», «около мая
    1915»; «до 1915», «после мая 1915»; a range «1914–1915», or «3 мая 1914 – 1 июня 1914» where an end names more
    than a year (an end that names no month of its own takes the start's). A date with no year is "". What the CSV
    and the people's database write for an `EventDate` of a field that once held text (`divorce(marriage_date=)`),
    so a file moved to the structure writes the same bytes."""
    if date.year is None:
        return ""
    if date.date_range in ("before", "after"):
        word = _BEFORE if date.date_range == "before" else _AFTER
        return f"{word} {_point(date.year, date.month, date.day, governed=True)}"
    if date.has_range:
        start = _point(date.year, date.month, date.day)
        year_end = date.year_end if date.year_end is not None else date.year
        if date.month is None and date.month_end is None:
            return f"{start}–{year_end}"
        month_end = date.month_end if date.month_end is not None else (date.month if date.day_end else None)
        return f"{start} – {_point(year_end, month_end, date.day_end)}"
    if date.circa:
        return f"{_CIRCA} {_point(date.year, date.month, date.day, governed=True)}"
    return _point(date.year, date.month, date.day)


def date_text(value: object) -> str:
    """A field that holds a date as an `EventDate` or — as DSL v1 still allows — as text, written as text: the
    `EventDate` by `written_date`, a text as it is, nothing as "". What a table (a CSV, the people's database)
    writes of `divorce(marriage_date=)`."""
    if isinstance(value, EventDate):
        return written_date(value)
    return str(value) if value else ""


def read_written_date(text: object) -> EventDate | None:
    """A date written as text, as an `EventDate` — or None where the text is not one.

    Read: «24 февраля 1927», «февраль 1927», «1927», «24.02.1927», each with or without «г.», the months also in
    the old spelling. A day needs its month, a month must be one, the day must exist in it (by the Julian
    calendar), the year is not nought. Anything else — «в феврале 1927 г.», «1915?», «24/II-1927», a value that is
    no text — is None: a date is never guessed. What the linter offers in place of a text (`divorce(marriage_date=)`).
    """
    if not isinstance(text, str):
        return None
    written = text.strip().lower()
    figures = _IN_FIGURES.fullmatch(written)
    if figures:
        day, month, year = (int(part) for part in figures.groups())
        return _a_day(year, month, day)
    words = _IN_WORDS.fullmatch(written)
    if not words:
        return None
    day_text, month_word, year_text = words.groups()
    year = int(year_text)
    if year == 0:
        return None
    if month_word is None:
        return None if day_text else EventDate(year)
    month = _MONTH_WORDS.get(month_word)
    if month is None:
        return None
    if day_text is None:
        return EventDate(year, Month(month))
    return _a_day(year, month, int(day_text))


# --------------------------------------------------------------------------- #
# A date as a page writes it in one field, and reads it back
# --------------------------------------------------------------------------- #

_GOVERNED = re.compile(rf"({_CIRCA}|{_BEFORE}|{_AFTER})\s+(.+)")
_DASH = re.compile(r"\s*[–—-]\s*")
_FROM_TO = re.compile(r"со?\s+(.+?)\s+по\s+(.+)")  # i18n: content — «с 21 марта по 3 апреля 1915»
_DAY_ONLY = re.compile(r"[0-9]{1,2}")
_DAY_MONTH = re.compile(r"(?:([0-9]{1,2})\s+)?([а-яёіѣ]+)")  # i18n: content — «21 марта», «март»: a start without its year


def short_date(date: EventDate) -> str:
    """`date` in one field of a page: `written_date`, but a range that says once what its two ends share — «21–23 марта
    1915», «21 марта – 3 апреля 1915», «март–апрель 1915», «1914–1915». `read_short_date` reads it back."""
    if date.year is None or not date.has_range or date.date_range in ("before", "after") or date.month is None:
        return written_date(date)
    year_end = date.year_end if date.year_end is not None else date.year
    month_end = date.month_end if date.month_end is not None else date.month if date.day_end else None
    if year_end != date.year or month_end is None:
        return written_date(date)
    end = _point(year_end, month_end, date.day_end)
    if date.day is None or date.day_end is None:
        return written_date(date) if date.day or date.day_end else f"{_NOMINATIVE[int(date.month) - 1]}–{end}"
    if month_end == date.month:
        return f"{date.day}–{end}"
    return f"{date.day} {_GENITIVE[int(date.month) - 1]} – {end}"


def read_short_date(text: object) -> EventDate | None:
    """A date typed into one field of a page, as an `EventDate` — or None where the text is not one: a point
    (`read_written_date`); «около», «до», «после» with a point; a range of two points, whose start may leave out what
    its end says («21–23 марта 1915», «21 марта – 3 апреля 1915», «март–апрель 1915»; «с 21 марта по 3 апреля 1915»). A range must end after it
    starts. What `short_date` writes is read back as the date it was, a range's end written out whole."""
    if not isinstance(text, str):
        return None
    written = text.strip().lower()
    governed = _GOVERNED.fullmatch(written)
    if governed:
        word, rest = governed.groups()
        point = read_written_date(rest)
        if point is None:
            return None
        return EventDate(point.year, point.month, point.day, circa=word == _CIRCA,
                         date_range={_BEFORE: "before", _AFTER: "after"}.get(word))
    point = read_written_date(written)
    if point is not None:
        return point
    said = _FROM_TO.fullmatch(written)
    ends = said.groups() if said else _DASH.split(written)
    if len(ends) != 2:
        return None
    end = read_written_date(ends[1])
    if end is None:
        return None
    start = _start_of(ends[0], end)
    if start is None or not _before(start, end):
        return None
    return EventDate(start.year, start.month, start.day, year_end=end.year, month_end=end.month, day_end=end.day)


def _start_of(text: str, end: EventDate) -> EventDate | None:
    """The start of a range, what it leaves out taken from its `end`."""
    whole = read_written_date(text)
    if whole is not None:
        return whole
    assert end.year is not None
    if _DAY_ONLY.fullmatch(text):
        return None if end.month is None or end.day is None else _a_day(end.year, int(end.month), int(text))
    words = _DAY_MONTH.fullmatch(text)
    if not words or end.month is None:
        return None
    day, month = words[1], _MONTH_WORDS.get(words[2])
    if month is None:
        return None
    return EventDate(end.year, Month(month)) if day is None else _a_day(end.year, month, int(day))


def _before(start: EventDate, end: EventDate) -> bool:
    """Whether `start` is before `end`, told by what both name."""
    for a, b in ((start.year, end.year), (start.month, end.month), (start.day, end.day)):
        if a is None or b is None:
            return False
        if a != b:
            return int(a) < int(b)
    return False


def _a_day(year: int, month: int, day: int) -> EventDate | None:
    if year == 0 or not 1 <= month <= 12 or not 1 <= day <= _julian_month_end(year, month):
        return None
    return EventDate(year, Month(month), day)
