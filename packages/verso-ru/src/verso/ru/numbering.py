"""The number a new record of a metric book starts with.

A metric book numbers its births and deaths one of two ways: through the book (1, 2, 3 … whatever the sex), or by sex
— the boys 1…n and the girls 1…n, side by side. The kind is told from the records the book already holds: numbered by
sex once both sexes have a № 1 (a book read in part, or one only begun, counts as numbered through until then).

- A book numbered by sex: the previous record of the new one's sex + 1 (1 where there is none). The previous, not the
  largest: a few records typed in before the book was read whole (a boy № 12, № 22 …) do not lead the rest astray.
- A book numbered through, or a record of no sex (a marriage): the neighbour's + 1 — the neighbour's − 1 for a record
  put before it.

A number that is no number («2а») is passed over; none is suggested below 1. The App's records and the DSL's skeleton
(`verso.ru.dsl.source.insert`) both take the number from here: one rule for a book on disk and a book on the server.
"""
from __future__ import annotations

from collections.abc import Hashable, Sequence

__all__ = ["next_number", "numbered_by_sex"]


def _number(value: object) -> int | None:
    """A record's number as an integer: an int, or a string of digits; None for anything else («2а», no number)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit():
        return int(value)
    return None


def numbered_by_sex(book: Sequence[tuple[object, Hashable | None]]) -> bool:
    """Whether a book — its records' (number, sex) in order — is numbered by sex: two sexes each have a № 1. What
    `next_number` numbers by; a caller asks it too where a number's numbering matters beyond the next one (a number
    taken: by a record of its sex in a book numbered by sex, by any record in a book numbered through)."""
    return len({sex for number, sex in book if sex and _number(number) == 1}) >= 2


def next_number(book: Sequence[tuple[object, Hashable | None]], at: int | None, where: str,
                sex: Hashable | None) -> int | None:
    """The number of a record of `sex` added right `after` (or right `before`) the record at `at` of `book` — the
    book's records as (number, sex), in their order. A sex is any label the caller writes («м», "male"); None or ""
    is none. The first record of a set (`book` empty, `at` None) is № 1. None: nothing to suggest — the neighbour's
    number is no number, or the one before it would be below 1."""
    if where not in ("after", "before"):
        raise ValueError(f"where: 'after' or 'before', not {where!r}")
    if not book or at is None:
        return 1
    if sex and numbered_by_sex(book):
        before = book[:at + 1] if where == "after" else book[:at]
        previous = next((n for number, s in reversed(before) if s == sex and (n := _number(number)) is not None), 0)
        return previous + 1
    neighbour = _number(book[at][0])
    if neighbour is None:
        return None
    number = neighbour + (1 if where == "after" else -1)
    return number if number >= 1 else None
