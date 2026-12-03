"""A GEDCOM date in its two syntaxes (5.5.1 and 7), with no calendar reform: the caller
says in which calendar each end of the date is written."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Calendar = Literal["julian", "gregorian"]
Standard = Literal["5.5.1", "7"]

_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def _end(calendar: Calendar, year: int | None, month: int | None, day: int | None,
         standard: Standard) -> str:
    if year is None:
        raise ValueError("a GEDCOM date needs a year")
    parts: list[str] = []
    if calendar == "julian":
        parts.append("@#DJULIAN@" if standard == "5.5.1" else "JULIAN")
    if month is not None:
        if day is not None:
            parts.append(str(day))
        parts.append(_MONTHS[month - 1])
    parts.append(str(year))
    return " ".join(parts)


@dataclass(frozen=True)
class Date:
    calendar: Calendar
    year: int | None
    month: int | None = None
    day: int | None = None
    about: bool = False
    range: Literal["before", "after", "between"] | None = None
    end_year: int | None = None
    end_month: int | None = None
    end_day: int | None = None
    end_calendar: Calendar | None = None  # None = the start's

    def render(self, standard: Standard) -> str:
        start = _end(self.calendar, self.year, self.month, self.day, standard)
        if self.range == "between" and self.end_year is not None:
            end = _end(self.end_calendar or self.calendar, self.end_year, self.end_month,
                       self.end_day, standard)
            return f"BET {start} AND {end}"
        if self.range == "before":
            return f"BEF {start}"
        if self.range == "after":
            return f"AFT {start}"
        if self.about:
            return f"ABT {start}"
        return start
