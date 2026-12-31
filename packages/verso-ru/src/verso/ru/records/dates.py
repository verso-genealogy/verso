"""A date of a record as a page shows and takes it: one field, one text.

The records JSON holds an `EventDate` as an object — `{"year": 1915, "month": "march", "day": 21, "day_end": 23, …}` —,
and a page of `ui-v1` draws a field of the type `date` as the words a book writes it by. The words are the source's,
Russian in every language of the interface, as a place or a rank is.

    >>> date_text({"year": 1915, "month": "march", "day": 21})
    '21 марта 1915'
    >>> date_node("21–23 марта 1915")["day_end"]
    23
    >>> date_node("весной 1915") is None
    True
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from verso.core.records.decode import decode_value
from verso.core.records.encode import encode_value
from verso.ru.domain.event_date import EventDate, read_short_date, short_date

#: How a date that is no point is said (`EventDate.date_range`).
_RANGES = (None, "between", "before", "after")

__all__ = ["date_node", "date_text"]


def date_text(value: object) -> str:
    """The value of a date field as the records JSON holds it, in words (`short_date`); a text an older file wrote in
    its place (`divorce(marriage_date=)`) as it is; nothing as ""."""
    if isinstance(value, Mapping):
        return short_date(cast(EventDate, decode_value(dict(cast(Mapping[str, Any], value)), EventDate)))
    return str(value) if value else ""


def date_node(value: object) -> dict[str, Any] | None:
    """A date typed into a field, as the records JSON holds it (`read_short_date`), or None where it is no date. An object of the
    records JSON is itself, written its one way; None where it holds what no date does: no part of one, a day past the 31st, a
    range of a word nobody knows."""
    if not isinstance(value, Mapping):
        date = read_short_date(value)
        return None if date is None else cast(dict[str, Any], encode_value(date, EventDate))
    try:
        held = cast(EventDate, decode_value(dict(cast(Mapping[str, Any], value)), EventDate))
    except (ValueError, TypeError):
        return None
    days = [day for day in (held.day, held.day_end) if day is not None]
    if (held.year is None and held.month is None and held.day is None) or any(not 1 <= day <= 31 for day in days) or (
            held.date_range not in _RANGES):
        return None
    return cast(dict[str, Any], encode_value(held, EventDate))
