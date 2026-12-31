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

__all__ = ["date_node", "date_text"]


def date_text(value: object) -> str:
    """The value of a date field as the records JSON holds it, in words (`short_date`); a text an older file wrote in
    its place (`divorce(marriage_date=)`) as it is; nothing as ""."""
    if isinstance(value, Mapping):
        return short_date(cast(EventDate, decode_value(dict(cast(Mapping[str, Any], value)), EventDate)))
    return str(value) if value else ""


def date_node(text: object) -> dict[str, Any] | None:
    """A date typed into a field, as the records JSON holds it (`read_short_date`), or None where it is no date."""
    date = read_short_date(text)
    return None if date is None else cast(dict[str, Any], encode_value(date, EventDate))
