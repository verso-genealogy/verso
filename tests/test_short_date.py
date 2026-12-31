"""A date in one field of a page: `short_date` writes it, `read_short_date` reads it back, and `date_text`/`date_node`
do the same over the records JSON."""
from __future__ import annotations

from calendar import Month

import pytest

from verso.ru.domain.event_date import EventDate, read_short_date, short_date, written_date
from verso.ru.records.dates import date_node, date_text

MARCH, APRIL = Month.MARCH, Month.APRIL

#: A date, and what a page writes for it.
WRITTEN = [
    (EventDate(1915), "1915"),
    (EventDate(1915, MARCH), "март 1915"),
    (EventDate(1915, MARCH, 21), "21 марта 1915"),
    (EventDate(1915, circa=True), "около 1915"),
    (EventDate(1915, MARCH, circa=True), "около марта 1915"),
    (EventDate(1915, MARCH, 21, date_range="before"), "до 21 марта 1915"),
    (EventDate(1915, date_range="after"), "после 1915"),
    (EventDate(1914, year_end=1915), "1914–1915"),
    (EventDate(1915, MARCH, year_end=1915, month_end=APRIL), "март–апрель 1915"),
    (EventDate(1915, MARCH, 21, year_end=1915, month_end=MARCH, day_end=23), "21–23 марта 1915"),
    (EventDate(1915, MARCH, 21, year_end=1915, month_end=APRIL, day_end=3), "21 марта – 3 апреля 1915"),
    (EventDate(1914, MARCH, 21, year_end=1915, month_end=APRIL, day_end=3), "21 марта 1914 – 3 апреля 1915"),
    (EventDate(1914, MARCH, year_end=1915, month_end=APRIL), "март 1914 – апрель 1915"),
]


@pytest.mark.parametrize(("date", "text"), WRITTEN, ids=[text for _, text in WRITTEN])
def test_what_a_page_writes_it_reads_back(date: EventDate, text: str):
    assert short_date(date) == text
    read = read_short_date(text)
    assert read is not None and vars(read) == vars(date)
    node = date_node(text)
    assert node is not None and date_text(node) == text


def test_an_end_that_leaves_out_its_month_is_the_start_s():
    """`EventDate(1915, MARCH, 21, day_end=23)`: read back with the end written out, the same days."""
    date = EventDate(1915, MARCH, 21, day_end=23)
    assert short_date(date) == "21–23 марта 1915"
    read = read_short_date("21–23 марта 1915")
    assert read is not None and (read.year_end, read.month_end, read.day_end) == (1915, MARCH, 23)


@pytest.mark.parametrize(("typed", "text"), [
    ("21 - 23 марта 1915 г.", "21–23 марта 1915"), ("21—23 Марта 1915", "21–23 марта 1915"),
    ("21.03.1915", "21 марта 1915"), ("с 21 марта по 3 апреля 1915", "21 марта – 3 апреля 1915"), ("с 21 по 23 марта 1915", "21–23 марта 1915"), ("Около  1915", "около 1915"), ("марта 1915", "март 1915"),
    ("март–3 апреля 1915", "март 1915 – 3 апреля 1915"), ("21.03.1915 – 3.04.1915", "21 марта – 3 апреля 1915"), (" 1914 - 1915 ", "1914–1915"),
])
def test_a_date_may_be_typed_otherwise(typed: str, text: str):
    node = date_node(typed)
    assert node is not None and date_text(node) == text


@pytest.mark.parametrize("typed", [
    "", "весной 1915", "21", "март", "31 апреля 1915", "23–21 марта 1915", "21–21 марта 1915", "март–1915",
    "21–март 1915", "1915–1914", "21–23–25 марта 1915", "около весны 1915", "до", "21–32 марта 1915",
    "около 1914–1915", None, 1915,
])
def test_what_is_no_date_is_not_guessed(typed: object):
    assert read_short_date(typed) is None
    assert date_node(typed) is None


def test_a_text_an_older_file_wrote_stands_as_it_is():
    assert date_text("в феврале 1927 г.") == "в феврале 1927 г."
    assert date_text(None) == ""


def test_the_tables_write_a_range_as_they_did():
    """The CSV and the people's database write `written_date`, whose bytes do not move."""
    assert written_date(EventDate(1915, MARCH, 21, day_end=23)) == "21 марта 1915 – 23 марта 1915"


@pytest.mark.parametrize("held", [
    {"year": 1915, "month": "march", "day": 21}, {"month": "march", "day": 21}, {"year": 1915, "circa": True},
    {"year": 1915, "year_end": 1916, "circa": True, "circa_end": True, "date_range": "between"},
])
def test_an_object_of_a_date_is_itself(held: dict[str, object]):
    assert date_node(held) == held


@pytest.mark.parametrize("held", [
    {}, {"circa": True}, {"day": 40}, {"year": 1915, "day_end": 0}, {"year": 1915, "date_range": "foo"},
    {"year": 1915, "month": "мартобрь"}, {"year": 1915, "season": "spring"},
])
def test_an_object_that_is_no_date_is_none(held: dict[str, object]):
    assert date_node(held) is None
