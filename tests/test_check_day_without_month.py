"""DWM001: a record that writes a day and nothing gives the day its month.

The shape it was written for: a reader carries a book's records over to a new leaf, opens `page()` for it and
leaves the month section behind on the last leaf — every day of the new leaf is then «the 17th, month not
written», though the book heads the leaf's month column with its month. The fixtures are invented.
"""
from __future__ import annotations

import ast
import tempfile
from pathlib import Path

import pytest

from verso.core import i18n
from verso.ru.linters import dsllint
from verso.ru.linters.checks.day_without_month import _collect, check_file


def _found(src: str) -> list[dict[str, object]]:
    return _collect(ast.parse(src))


def _births(*body: str) -> str:
    return ('birth_records("ГА", "1", "2", "3", "Степанчиково", "Степанчиковская", 1871,\n'
            + ",\n".join(f"    {b}" for b in body) + ")\n")


CARRIED_OVER = _births(
    '*page("12об", *birth_month(Month.MAY, birth(9, Gender.MALE, 28, 29, child=person("Ѳома"))))',
    '*page("13об", birth(10, Gender.MALE, 30, 31, child=person("Илья")), '
    'birth(7, Gender.FEMALE, 30, 31, child=person("Анна")))',
)


def test_a_leaf_opened_without_its_section_is_found_record_by_record():
    found = _found(CARRIED_OVER)
    assert [f["line"] for f in found] == [3, 3]
    first = found[0]
    assert first["level"] == "warn"
    message = first["message"]
    assert str(message).startswith("[DWM001] ")
    assert message.code == "DWM001" and message.variant == "record"  # type: ignore[attr-defined]
    assert message.params == {"days": "b_day=30, k_day=31", "months": "b_month=, k_month=",  # type: ignore[attr-defined]
                              "section": "birth_month"}
    assert message.token == "30"  # type: ignore[attr-defined]
    assert "birth_month(None, …)" in str(message)


def test_the_message_reads_in_english_too():
    with i18n.use(i18n.SOURCE):
        [first, _] = _found(CARRIED_OVER)
        assert str(first["message"]) == (
            "[DWM001] a day with no month (b_day=30, k_day=31): the record is in no birth_month() and writes no "
            "b_month=, k_month= — the month heads the column on this leaf or an earlier one; if the book has none "
            "either, declare birth_month(None, …)")


def test_a_section_through_a_page_gives_the_month():
    assert _found(_births('*page("4об", *birth_month(Month.MARCH, birth(1, Gender.MALE, 2, 3)))')) == []
    assert _found(_births('*birth_month(Month.MARCH, birth(1, Gender.MALE, 2, 3))')) == []
    assert _found(_births('*birth_month_year(Month.DECEMBER, 1870, birth(1, Gender.MALE, 30, 2))')) == []


def test_a_section_of_none_declares_that_the_book_wrote_no_month():
    """The turn of two years written as one, a torn margin: the reader looked, and the book has no month."""
    assert _found(_births('*page("4об", *birth_month(None, birth(1, Gender.MALE, 2, 3)))')) == []
    assert _found('marriage_records("ГА", "1", "2", "3", "Степанчиково", "Степанчиковская", 1871,\n'
                  '    *marriage_month(None, marriage(1, 30, groom=g, bride=b)))\n') == []


def test_a_section_whose_month_this_check_cannot_read_gives_a_month_all_the_same():
    assert _found(_births('*birth_month(MAY, birth(1, Gender.MALE, 2, 3))')) == []


def test_a_month_written_on_the_record_answers_for_its_own_date_only():
    """`b_month=` on a record outside any section dates the birth; the christening's day still has no month."""
    [f] = _found(_births('*page("4об", birth(1, Gender.MALE, 2, 3, b_month=Month.MARCH))'))
    assert f["message"].params == {"days": "k_day=3", "months": "k_month=",  # type: ignore[attr-defined]
                                   "section": "birth_month"}
    assert _found(_births('birth(1, Gender.MALE, 2, 3, Month.MARCH, Month.MARCH)')) == []
    assert _found(_births('birth(1, Gender.MALE, 2, 3, b_month=Month.MARCH, k_month=Month.MARCH)')) == []


def test_a_month_written_as_none_is_no_month():
    [f] = _found(_births('birth(1, Gender.MALE, 2, 3, b_month=None, k_month=Month.MARCH)'))
    assert f["message"].params["days"] == "b_day=2"  # type: ignore[attr-defined]


def test_no_day_and_an_empty_column_are_quiet():
    """A day of 0 is how the corpus spells an empty column; a record without days says nothing to date."""
    assert _found(_births('birth(1, Gender.MALE, 0, 0)', 'birth(2, Gender.MALE)', 'birth(3, Gender.MALE, day, 0)')) == []


@pytest.mark.parametrize("src, days, months, section", [
    ('death_records("ГА", "1", "2", "3", "Степанчиково", "Степанчиковская", 1871,\n'
     '    *page("40об", death(4, Gender.FEMALE, 9, 11, deceased=person("Марѳа"), age=70)))\n',
     "d_day=9, b_day=11", "d_month=, b_month=", "death_month"),
    ('death_records("ГА", "1", "2", "3", "Степанчиково", "Степанчиковская", 1871,\n'
     '    *page("40об", death(4, Gender.FEMALE, 9, 11, d_month=Month.JULY)))\n',
     "b_day=11", "b_month=", "death_month"),
    ('marriage_records("ГА", "1", "2", "3", "Степанчиково", "Степанчиковская", 1871,\n'
     '    *page("30об", marriage(5, 14, groom=g, bride=b)))\n',
     "w_day=14", "w_month=", "marriage_month"),
    ('birth_records("ГА", "1", "2", "3", "Степанчиково", "Степанчиковская", 1871,\n'
     '    *page("14об", christening(3, Gender.MALE, 6, child=person("Петръ"))))\n',
     "k_day=6", "k_month=", "birth_month"),
])
def test_every_kind_of_record(src: str, days: str, months: str, section: str):
    [f] = _found(src)
    assert f["message"].variant == "record"  # type: ignore[attr-defined]
    assert f["message"].params == {"days": days, "months": months, "section": section}  # type: ignore[attr-defined]


def test_a_divorce_is_told_to_take_its_month_from_the_act():
    src = ('divorce_records("ГА", "1", "2", "3", "Степанчиково", "", 1925,\n'
           '    divorce(1, 3, husband=h, wife=w))\n')
    [f] = _found(src)
    assert f["message"].variant == "divorce"  # type: ignore[attr-defined]
    assert f["message"].params["section"] == "divorce_month"  # type: ignore[attr-defined]
    assert _found(src.replace("divorce(1, 3,", "*divorce_month(Month.JULY, divorce(1, 3,").replace("w))", "w)))")) == []


def test_a_record_bound_to_a_name_is_not_followed():
    """Its section is wherever the name is used; this check does not follow names."""
    src = ('BORN = birth(1, Gender.MALE, 2, 3)\n'
           + _births('*birth_month(Month.MAY, BORN)', 'BORN'))
    assert _found(src) == []


def test_a_record_outside_a_set_is_not_a_record_of_a_book():
    assert _found('birth(1, Gender.MALE, 2, 3)\n') == []


def test_dsllint_runs_it_as_advisory(tmp_path: Path):
    path = tmp_path / "births.py"
    path.write_text(CARRIED_OVER, encoding="utf-8")
    results = {r["linter"]: r for r in dsllint.check_file_json(path)}
    issues = results["day_without_month"]["issues"]
    assert [i["level"] for i in issues] == ["warn", "warn"]
    assert [i["code"] for i in issues] == ["DWM001", "DWM001"]


def test_check_file_names_the_line():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "births.py"
        path.write_text(CARRIED_OVER, encoding="utf-8")
        lines = check_file(path)
    assert len(lines) == 2 and all(line.startswith(f"{path}:3: [DWM001] ") for line in lines)


def test_a_book_passes_its_records_and_their_section_through():
    """`book(name, priest, *records)` wraps records as `page()` does."""
    [f] = _found(_births('*book("Б", priest, birth(2, Gender.MALE, 2, 3))'))
    assert f["message"].params["days"] == "b_day=2, k_day=3"  # type: ignore[attr-defined]
    assert _found(_births('*book("Б", priest, *birth_month(Month.MAY, birth(2, Gender.MALE, 2, 3)))')) == []
    assert _found(_births('*birth_month(Month.MAY, *book("Б", priest, birth(2, Gender.MALE, 2, 3)))')) == []


def test_a_record_that_spreads_kwargs_may_carry_its_month():
    assert _found(_births('*page("4об", birth(7, Gender.MALE, 2, 3, **dates))')) == []


def test_a_section_may_name_its_month():
    assert _found(_births('*birth_month(birth(1, Gender.MALE, 2, 3), month=Month.MAY)')) == []
    assert _found(_births('*birth_month(birth(1, Gender.MALE, 2, 3), month=None)')) == []
