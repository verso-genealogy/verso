"""Familio's file of a revision roll (`verso.ru.exporters.familio_census`): what a row says, rule by rule, what is left
out and said, the `location` and `about` sheets, and the workbook — built by the library or filled into a template.

The rolls are invented: people, numbers and days of no book."""
from __future__ import annotations

import json
import warnings
import zipfile
from calendar import Month
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import openpyxl
import pytest
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Font
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.table import Table

from verso.ru.domain.status import Status
from verso.ru.dsl import CensusRole, census_records, household, member, person
from verso.ru.dsl.records.census import CensusHousehold, CensusMember, CensusRecords
from verso.ru.dsl.statuses import STATE_PEASANT_MALE
from verso.ru.exporters.familio_census import (
    COLUMNS, CONSENT_ROWS, DATA_START_ROW, At, DatedLocation, FamilioRollWriter, Roll, RollAbout, RollRefused, age_cell,
    birth_year_formula, collect_roll, landlords_by_status, names_in, read_roll_about, read_roll_locations,
    roll_about_of, roll_location_rows)
from verso.ru.exporters.familio_layout import build_roll_workbook, load_roll_layout
from verso.ru.exporters.familio_spravochnik import LocationRow
from verso.ru.gender import Gender

HEAD, WIFE, SON, DAUGHTER = CensusRole.HEAD, CensusRole.WIFE, CensusRole.SON, CensusRole.DAUGHTER
OF_MANILOV = Status("крестьянин помещика Прохора Савельевича Манилова", Gender.MALE)


def _man(number: int, name: str = "Прохор", patronymic: str = "Петрович", role: CensusRole | None = HEAD,
         **said: Any) -> CensusMember:
    return member(number, person(name, patronymic, said.pop("surname", None), status=said.pop("status", None)),
                  role, **said)


def _woman(number: int, name: str = "Анна", patronymic: str = "Петровна", role: CensusRole | None = WIFE,
           **said: Any) -> CensusMember:
    return _man(number, name, patronymic, role, **said)


def _roll_of(*households: CensusHousehold, year: int = 1834, case: str = "7", previous: int | None = 1816,
             archive: str = "ГАЭО", **said: Any) -> CensusRecords:
    return census_records(archive, "31", "4", case, "Маниловка", year, *households, prev_revision_year=previous, **said)


def _collect(*households: CensusHousehold, **asked: Any) -> Roll:
    return collect_roll([_roll_of(*households)], village="Маниловка", year=1834, **asked)


def _row(roll: Roll, index: int = 0) -> Mapping[str, object]:
    return dict(zip(COLUMNS, roll.rows[index], strict=True))


def _one(m: CensusMember, **asked: Any) -> Mapping[str, object]:
    return _row(_collect(household("1", m, page="3об"), **asked))


# --- the rows -------------------------------------------------------------------------------------------------------

def test_a_person_is_a_row_and_the_numbers_run_through_the_file() -> None:
    roll = _collect(household("1", _man(1, age=40), _woman(2, ref_member=1, age=38), page="1"),
                    household("2", _man(1, "Пётр", "Фомин", age=30), page="1об"))
    assert roll.column("seq") == [1, 2, 3]
    assert roll.column("number") == [1, 2, 1]
    assert roll.column("household") == ["1", "1", "2"]
    assert roll.column("page") == ["1", "1", "1об"]
    assert (roll.households, len(roll.rows)) == (2, 3)
    row = _row(roll, 1)
    assert (row["archive"], row["fund"], row["inventory"], row["case"]) == ("ГАЭО", "31", "4", "7")
    assert (row["place"], row["name"], row["patronymic"], row["gender"]) == ("Маниловка", "Анна", "Петровна", "жен")


def test_the_parts_of_a_case_go_by_their_leaves() -> None:
    late, early = _roll_of(household("9", _man(1), page="40")), _roll_of(household("2", _man(1), page="5об"))
    assert collect_roll([late, early], village="Маниловка", year=1834).column("household") == ["2", "9"]


def test_a_household_with_no_number_is_cited_by_its_place() -> None:
    assert _collect(household(None, _man(1), page="1"), household(None, _man(1), page="1")).column(
        "household") == ["1", "2"]


def test_the_unread_are_left_out_and_counted() -> None:
    households = (household("1", _man(1), page="1"), household("2", _man(1), page="1", reviewed=False))
    roll = _collect(*households)
    assert (roll.column("household"), roll.left_out) == (["1"], 1)
    everyone = _collect(*households, reviewed_only=False)
    assert (everyone.column("household"), everyone.left_out) == (["1", "2"], 0)


def test_the_hidden_are_left_out_and_counted() -> None:
    roll = _collect(household("1", _man(1, hidden=True), _man(2, role=SON, ref_member=1), page="1"))
    assert (roll.column("number"), roll.hidden) == ([2], 1)


# --- the relation ---------------------------------------------------------------------------------------------------

def test_a_relation_is_to_the_member_named_else_to_the_head() -> None:
    roll = _collect(household("1", _man(1), _man(2, "Фома", "Иванов", SON), _woman(3, role=WIFE, ref_member=2),
                              page="1"))
    assert roll.column("relation") == ["глава", "сын", "жена"]
    assert roll.column("relation_number") == [None, 1, 2]


def test_a_relation_to_one_the_book_does_not_hold_names_them() -> None:
    roll = _collect(household("1", _man(1, hidden=True), _man(2, "Фома", "Иванов", SON), page="1"))
    assert (roll.column("relation"), roll.column("relation_number")) == (["сын Прохора Петровича"], [None])


def test_a_member_of_no_role_is_counted() -> None:
    roll = _collect(household("1", _man(1, role=None), page="1"))
    assert (roll.column("relation"), roll.doubts.no_relation) == ([None], 1)


# --- the ages and the dates -----------------------------------------------------------------------------------------

@pytest.mark.parametrize(("age", "cell", "said"), [
    (None, "-", None), ("", "-", None), ("-", "-", None), (7, 7, None), ("40", 40, None),
    ("?", "-", "возраст в документе не прочитан"),
    ("6 мес", 0.5, "возраст в документе: 6 мес"),
    ("6 нед", 0.12, "возраст в документе: 6 нед"),
])
def test_an_age_is_a_number_a_part_of_a_year_or_a_dash(age: object, cell: object, said: str | None) -> None:
    assert age_cell(age) == (cell, said)


def test_the_words_of_both_ages_are_kept_in_the_comment() -> None:
    row = _one(_man(1, previous_age="6 нед", age=18))
    assert (row["previous_age"], row["age"]) == (0.12, 18)
    assert row["comment"] == "возраст по прошлой ревизии в документе: 6 нед"
    assert _one(_man(1, age="6 мес"))["comment"] == "возраст в документе: 6 мес"


def test_the_previous_age_written_in_the_comment_is_an_age() -> None:
    row = _one(_man(1, age=18, comment="прошлая РС: 0.5 лет; приписан из мещан"))
    assert (row["previous_age"], row["comment"]) == (0.5, "приписан из мещан")
    row = _one(_man(1, age=20, comment="холост, прошлая РС: 2 года"))
    assert (row["previous_age"], row["comment"]) == (2, "холост")


def test_the_departed_whose_age_repeats_the_previous_one_has_none() -> None:
    gone = _man(1, previous_age=40, age=40, departure_year=1820, departure_reason="умер")
    roll = _collect(household("1", gone, _man(2, previous_age=1, age=19), page="1"))
    row = _row(roll)
    assert (row["previous_age"], row["age"], row["departure_reason"], row["departure_year"]) == (40, "-", "умер", 1820)
    assert (_row(roll, 1)["age"], roll.ages_dropped) == (19, 1)
    # An age of the day he went, and one of a man who did not go, are the roll's own.
    assert _one(_man(1, previous_age=40, age=44, departure_year=1820))["age"] == 44
    assert _one(_man(1, previous_age=40, age=40))["age"] == 40


def test_a_birth_date_is_written_only_where_the_source_says_one() -> None:
    dated = _one(_man(1, age=3, birth_day=5, birth_month=Month.MARCH, birth_year=1831))
    assert (dated["birth_day"], dated["birth_month"], dated["birth_year"]) == (5, 3, 1831)
    reckoned = _one(_man(1, age=3, birth_year=1831))
    assert (reckoned["birth_day"], reckoned["birth_month"], reckoned["birth_year"]) == (None, None, None)


def test_the_birth_year_formula_takes_a_dash() -> None:
    formula = birth_year_formula(9)
    assert "ISNUMBER(Z9)" in formula and "ISNUMBER(V9)" in formula and "$Z$3-Z9" in formula and "$V$3-V9" in formula


# --- the landlord ---------------------------------------------------------------------------------------------------

def test_a_landlord_is_read_off_the_constant_not_off_the_words() -> None:
    catalog = {"MANILOV_PS_PEASANT_MALE": OF_MANILOV, "MANILOV_PS_II_PEASANT_MALE": "крестьянин Манилова-сына",
               "STATE_PEASANT_MALE": STATE_PEASANT_MALE}
    statuses = landlords_by_status(catalog, ["MANILOV", "MANILOV_PS", "MANILOV_PS_II"])
    assert statuses == {str(OF_MANILOV): "MANILOV_PS", "крестьянин Манилова-сына": "MANILOV_PS_II",
                        str(STATE_PEASANT_MALE): None}
    asked: dict[str, Any] = {"statuses": statuses, "owners": ["MANILOV_PS"]}
    named = _one(_man(1, status=OF_MANILOV), landlords={"MANILOV_PS": "Манилов Прохор Савельевич"}, **asked)
    assert (named["status"], named["landlord"]) == (str(OF_MANILOV), "Манилов Прохор Савельевич")
    assert _one(_man(1, status=STATE_PEASANT_MALE), **asked)["landlord"] is None


def test_a_landlord_of_no_name_and_a_status_of_no_constant_are_said() -> None:
    odd = Status("крестьянин помещика неизвестного", Gender.MALE)
    roll = _collect(household("1", _man(1, status=OF_MANILOV), _man(2, status=odd, role=SON), page="1"),
                    statuses={str(OF_MANILOV): "MANILOV_PS"}, owners=["MANILOV_PS"])
    assert roll.column("landlord") == [None, None]
    assert roll.doubts.unnamed_landlords == ("MANILOV_PS",)
    assert roll.doubts.unknown_statuses == ((str(odd), 1),)


# --- the comment ----------------------------------------------------------------------------------------------------

def test_the_comment_keeps_the_name_as_written_then_the_records_words() -> None:
    row = _one(_man(1, "Козьма", "Петров", comment="приписан из мещан"))
    assert (row["name"], row["patronymic"]) == ("Косма", "Петрович")
    assert row["comment"] == "ФИО в документе: Козьма Петров; приписан из мещан"


def test_an_age_put_down_to_the_scribe_stays_out_of_the_comment() -> None:
    row = _one(_man(1, previous_age=40, age=20, source_age_error="описка писца",
                    previous_age_error="ещё описка"))
    assert row["comment"] is None


def test_a_households_comment_is_the_note_of_its_rows() -> None:
    roll = _collect(household("1", _man(1), _man(2, role=SON), page="1", comment="двор сгорел"))
    assert roll.column("note") == ["двор сгорел"] * 2


# --- the doubts -----------------------------------------------------------------------------------------------------

def test_a_child_too_near_a_parent_is_said() -> None:
    roll = _collect(household("1", _man(1, age=40), _man(2, "Фома", "Иванов", SON, age=28),
                              _man(3, "Карп", "Иванов", SON, age=45), _man(4, "Лука", "Иванов", SON, age=27),
                              _man(5, "Влас", "Иванов", SON, age=39, source_age_error="описка"), page="8"))
    assert roll.doubts.parents == ((At("8", "1", 1), At("8", "1", 2), 12), (At("8", "1", 1), At("8", "1", 3), -5))


def test_the_ages_must_make_the_years_between_the_revisions() -> None:
    roll = _collect(household("1", _man(1, previous_age=20, age=38), _man(2, role=SON, previous_age=1, age=20),
                              _man(3, role=SON, previous_age=1, age=17), _man(4, role=SON, previous_age=1, age=25),
                              _man(5, role=SON, previous_age=1, age=30, previous_age_error="описка"), page="8"))
    assert roll.previous_year == 1816
    assert roll.doubts.gaps == ((At("8", "1", 3), 16, 18), (At("8", "1", 4), 24, 18))


def test_the_women_familio_would_take_for_born_here_are_counted() -> None:
    roll = _collect(household("1", _man(1, age=40), _woman(2, age=30), _woman(3, "Дарья", role=DAUGHTER, age=5),
                              _woman(4, "Марфа", role=DAUGHTER, previous_age=2, age=20),
                              _woman(5, "Фёкла", role=WIFE, age=30, arrival_reason="из другой ревизии"), page="1"))
    assert (roll.doubts.women_as_born_here, roll.doubts.wives_as_born_here) == (2, 1)


def test_a_household_number_met_twice_is_said() -> None:
    assert _collect(household("3", _man(1), page="1"), household("3", _man(1), page="2")).doubts.repeated_households == (
        "3",)


# --- one roll of one year ---------------------------------------------------------------------------------------------

def test_two_cases_of_a_year_are_refused_unless_one_is_named() -> None:
    books = [_roll_of(household("1", _man(1), page="1")), _roll_of(household("2", _man(1), page="1"), case="8")]
    with pytest.raises(RollRefused, match=r"31-4-7 \(1\), 31-4-8 \(1\).*--cases"):
        collect_roll(books, village="Маниловка", year=1834)
    assert collect_roll(books, village="Маниловка", year=1834, case="31-4-8").column("household") == ["2"]
    with pytest.raises(RollRefused, match="31-4-9"):
        collect_roll(books, village="Маниловка", year=1834, case="31-4-9")


def test_two_previous_years_in_a_case_are_refused() -> None:
    books = [_roll_of(household("1", _man(1), page="1")),
             _roll_of(household("2", _man(1), page="2"), previous=1811)]
    with pytest.raises(RollRefused, match="1811, 1816"):
        collect_roll(books, village="Маниловка", year=1834)


def test_previous_ages_of_an_unknown_revision_are_refused() -> None:
    def asked(**said: Any) -> Roll:
        books = [_roll_of(household("1", _man(1, age=60, **said), page="1"), year=1700, previous=None)]
        return collect_roll(books, village="Маниловка", year=1700)

    with pytest.raises(RollRefused, match="prev_revision_year"):
        asked(previous_age=40)
    assert asked().previous_year is None


def test_a_confession_list_is_no_roll() -> None:
    confession = _roll_of(household("1", _man(1), page="1"), record_type="исповедная роспись")
    with pytest.raises(RollRefused, match="исповедные"):
        collect_roll([confession], village="Маниловка", year=1834)
    with pytest.raises(RollRefused, match="ревизии нет"):
        collect_roll([], village="Маниловка", year=1834)


def test_a_roll_nobody_proofread_is_refused_with_the_count() -> None:
    with pytest.raises(RollRefused, match="2"):
        _collect(*(household(n, _man(1), page="1", reviewed=False) for n in "12"))


# --- the archive ----------------------------------------------------------------------------------------------------

def test_an_archive_is_named_as_familios_list_has_it() -> None:
    assert _one(_man(1), archives={"ГАЭО": "ГАЭО (Энск)"})["archive"] == "ГАЭО (Энск)"
    assert _one(_man(1), archives={"ГАНО": "ГАНО (Нск)"})["archive"] == "ГАЭО"


# --- the places -----------------------------------------------------------------------------------------------------

DATED = [DatedLocation(LocationRow("Маниловка", "с.", "Глуповская губ.", "Пустой у.", "Старая вол.", ""), "", 1780, 1861),
         DatedLocation(LocationRow("Маниловка", "д.", "Энская губ.", "Прежний у.", "", ""), "Маниловская", 1719, 1779)]


def test_every_place_of_the_rows_has_its_row() -> None:
    roll = _collect(household("1", _man(1, destination="Горюхино"), _woman(2, origin="Дырявино 1834"),
                              _man(3, role=SON, destination="Горюхино"), page="1"))
    assert roll.places() == ["Маниловка", "Горюхино", "Дырявино"]
    assert roll.column("origin") == [None, "Дырявино", None]


def test_a_region_is_of_the_rolls_year_or_not_said() -> None:
    curated = [LocationRow("Маниловка", "с.", "Поздняя губ.", "Поздний у.", "Новая вол.", "https://example.org/1"),
               LocationRow("Горюхино", "д.", "Поздняя губ.", "Поздний у.", "Новая вол.", "https://example.org/2")]
    known = {"Дырявино": LocationRow("Дырявино", "д.", "", "Поздний у.", "", "https://example.org/3")}
    rows = roll_location_rows(["Маниловка", "Горюхино", "Дырявино", "Нетово"], 1834, dated=DATED, curated=curated,
                              known=known.get)
    assert rows == [
        LocationRow("Маниловка", "с.", "Глуповская губ.", "Пустой у.", "Старая вол.", "https://example.org/1"),
        LocationRow("Горюхино", "д.", "", "", "", "https://example.org/2"),
        LocationRow("Дырявино", "д.", "", "", "", "https://example.org/3"),
        LocationRow("Нетово", "", "", "", "", "")]


def test_a_place_called_otherwise_then_is_written_so() -> None:
    names = names_in(DATED, 1762)
    assert (names, names_in(DATED, 1834)) == ({"Маниловка": "Маниловская"}, {})
    roll = collect_roll([_roll_of(household("1", _man(1, destination="Маниловка"), page="1"), year=1762, previous=1747)],
                        village="Маниловка", year=1762, names=names)
    assert (roll.column("place"), roll.column("destination")) == (["Маниловская"], ["Маниловская"])
    assert roll_location_rows(roll.places(), 1762, dated=DATED) == [
        LocationRow("Маниловская", "д.", "Энская губ.", "Прежний у.", "", "")]


def test_the_curated_places_are_read_from_their_file(tmp_path: Path) -> None:
    path = tmp_path / "location_rs.csv"
    assert read_roll_locations(path) is None
    path.write_text("place,type,region,district,volost,link,name,from,to\n"
                    "Маниловка,д.,Энская губ.,Прежний у.,,,Маниловская,1719,1779\nГорюхино,,,,,,,,\n", encoding="utf-8")
    assert read_roll_locations(path) == [DATED[1], DatedLocation(LocationRow("Горюхино", "", "", "", "", ""))]


# --- the about sheet ------------------------------------------------------------------------------------------------

def test_about_is_common_words_under_the_cases_own(tmp_path: Path) -> None:
    roll = _collect(household("1", _man(1), page="1"))
    path = tmp_path / "about_rs.json"
    assert read_roll_about(path, roll) is None
    path.write_text(json.dumps({"spravochnik_name": "{village}, ревизия {year}", "author_instrumental": "Иваном",
                                "settlement": "с. Маниловка", "cases": {"31-4-7": {"settlement": "д. Маниловка"},
                                                                        "31-4-8": {"estate": "другое"}}}),
                    encoding="utf-8")
    assert read_roll_about(path, roll) == RollAbout(spravochnik_name="Маниловка, ревизия 1834", author="Иваном",
                                                    settlement="д. Маниловка")
    assert roll_about_of({"author_instrumental": "Иваном", "cases": {"31-4-7": {"book_name": "Сказка"}}}, roll).blank() == [
        "spravochnik_name", "description", "settlement"]
    with pytest.raises(RollRefused, match="autor"):
        roll_about_of({"autor": "Иван"}, roll)


# --- the workbook ---------------------------------------------------------------------------------------------------

ABOUT = RollAbout(spravochnik_name="Маниловка, ревизия 1834", description="Описание", author="Иваном Составителем",
                  author_familio_url="https://example.org/u", author_telegram="@avtor", book_name="Ревизская сказка",
                  settlement="с. Маниловка", estate="крестьяне", landlord="Манилов Прохор Савельевич")
PLACES = [LocationRow("Маниловка", "с.", "Глуповская губ.", "Пустой у.", "", "https://example.org/s/1"),
          LocationRow("Горюхино", "", "", "", "", "")]


def _some_roll() -> Roll:
    return _collect(household("1", _man(1, previous_age=40, age=40, departure_year=1820),
                              _man(2, "Фома", "Иванов", SON, previous_age="6 мес", age=18), page="3об"),
                    household("2", _man(1, age=30), page="4"))


def test_the_built_workbook_has_the_templates_headers(tmp_path: Path) -> None:
    out = FamilioRollWriter().write(_some_roll(), tmp_path / "rs.xlsx", PLACES, ABOUT)
    wb, layout = openpyxl.load_workbook(out), load_roll_layout()
    for sheet in (layout.sheet, layout.about, layout.location):
        ws = wb[sheet.title]
        for r, c, text in sheet.cells:
            assert ws.cell(r, c).value == text, (sheet.title, r, c)
        assert {str(m) for m in ws.merged_cells.ranges} == set(sheet.merges)
    assert len({c for _, c, _ in layout.sheet.cells}) == len(COLUMNS) == 32


def test_the_rows_and_the_two_years_are_written(tmp_path: Path) -> None:
    out = FamilioRollWriter().write(_some_roll(), tmp_path / "rs.xlsx", PLACES, ABOUT)
    ws = openpyxl.load_workbook(out)[load_roll_layout().sheet.title]
    assert (ws["V3"].value, ws["Z3"].value) == (1816, 1834)
    assert [ws.cell(r, 1).value for r in range(DATA_START_ROW, DATA_START_ROW + 4)] == [1, 2, 3, None]
    first = {name: ws.cell(DATA_START_ROW, c).value for c, name in enumerate(COLUMNS, start=1)}
    assert (first["fund"], first["page"], first["previous_age"], first["age"]) == (31, "3об", 40, "-")
    assert first["reckoned_year"] == birth_year_formula(DATA_START_ROW)
    assert ws.cell(DATA_START_ROW + 1, COLUMNS.index("previous_age") + 1).value == 0.5


def test_the_places_and_the_about_are_written_and_the_consents_are_not(tmp_path: Path) -> None:
    out = FamilioRollWriter().write(_some_roll(), tmp_path / "rs.xlsx", PLACES, ABOUT)
    wb = openpyxl.load_workbook(out)
    location, about = wb["location"], wb["about"]
    assert [location.cell(4, c).value for c in (1, 2, 3, 4, 5, 8)] == [
        "Маниловка", "с.", "Глуповская губ.", "Пустой у.", None, "https://example.org/s/1"]
    # A comma stands only before what is filled.
    assert location["G4"].value.count('="","",", "') == 3
    assert [about.cell(r, 4).value for r in range(4, 10)] == [
        "Маниловка, ревизия 1834", "Описание", "1834", "Иваном Составителем", "https://example.org/u", "@avtor"]
    assert [about.cell(r, 2).value for r in range(17, 25)] == [
        "ГАЭО", 31, 4, 7, "Ревизская сказка", "с. Маниловка", "крестьяне", "Манилов Прохор Савельевич"]
    assert [about.cell(r, 4).value for r in CONSENT_ROWS] == [None, None, None]


def test_a_template_is_filled_over_its_samples_and_keeps_what_is_its_own(tmp_path: Path) -> None:
    wb = build_roll_workbook()
    sheet, about = wb[load_roll_layout().sheet.title], wb["about"]
    for r in range(DATA_START_ROW, DATA_START_ROW + 6):         # Familio's sample rows, more than the roll has
        for c in range(1, len(COLUMNS) + 1):
            sheet.cell(r, c, "образец")
    about["D7"], about["B21"], about["D35"] = "Чужим Автором", "образец", "нет"
    wb.create_sheet("spiski")["A1"] = "ГАЭО (Энск)"
    template = tmp_path / "template.xlsx"
    wb.save(template)
    out = FamilioRollWriter(template).write(_some_roll(), tmp_path / "rs.xlsx", PLACES, RollAbout())
    filled = openpyxl.load_workbook(out)
    rows = filled[load_roll_layout().sheet.title]
    assert not any(cell.value == "образец" for row in rows.iter_rows() for cell in row)
    assert (filled["about"]["D7"].value, filled["about"]["B21"].value) == (None, None)
    assert (filled["about"]["D35"].value, filled["spiski"]["A1"].value) == ("нет", "ГАЭО (Энск)")
    built = openpyxl.load_workbook(FamilioRollWriter().write(_some_roll(), tmp_path / "b.xlsx", PLACES, RollAbout()))
    assert [[c.value for c in row] for row in rows.iter_rows(max_row=DATA_START_ROW + 2)] == [
        [c.value for c in row] for row in built[load_roll_layout().sheet.title].iter_rows(max_row=DATA_START_ROW + 2)]


_DROPDOWN = ('<ext uri="{CCE6A557-97BC-4b89-ADB6-D9C93CAAB3DF}" '
             'xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main">'
             '<x14:dataValidations count="1" xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main">'
             '<x14:dataValidation type="list" allowBlank="1"><x14:formula1><xm:f>spiski!$A$1:$A$9</xm:f></x14:formula1>'
             "<xm:sqref>R4:R5</xm:sqref></x14:dataValidation></x14:dataValidations></ext>")


def _familios_template(path: Path) -> Path:
    """A workbook with what Familio's own has over the built one: samples in merged cells, colours by condition, a table
    of places, a name of the consents, links of its author's, and a dropdown openpyxl does not read."""
    wb = build_roll_workbook()
    title = load_roll_layout().sheet.title
    sheet, about, location = wb[title], wb["about"], wb["location"]
    for r in (DATA_START_ROW, DATA_START_ROW + 1):
        sheet.cell(r, 1, "образец").font = Font(italic=True)
    sheet.merge_cells(start_row=DATA_START_ROW, end_row=DATA_START_ROW + 1, start_column=31, end_column=31)
    sheet.conditional_formatting.add(f"A{DATA_START_ROW}:AF{DATA_START_ROW + 1}",
                                     FormulaRule(formula=['$P4="глава"'], font=Font(bold=True)))
    about["D8"].value, about["D8"].hyperlink = "https://example.org/чужой", "https://example.org/чужой"
    location["A4"] = "образец"
    location.add_table(Table(displayName="Places", ref="A2:I4"))
    wb.create_sheet("spiski")
    wb.defined_names["CONSENT_OK"] = DefinedName("CONSENT_OK", attr_text='AND(about!$D$35="✔ Согласен")')
    plain = path.with_name("plain.xlsx")
    wb.save(plain)
    with zipfile.ZipFile(plain) as src, zipfile.ZipFile(path, "w") as out:
        for item in src.namelist():
            data = src.read(item)
            if item == f"xl/worksheets/sheet{wb.sheetnames.index(title) + 1}.xml":
                data = data.replace(b"</worksheet>", f"<extLst>{_DROPDOWN}</extLst></worksheet>".encode())
            out.writestr(item, data)
    return path


def test_what_is_the_templates_own_outlives_the_filling(tmp_path: Path) -> None:
    template = _familios_template(tmp_path / "template.xlsx")
    title = load_roll_layout().sheet.title
    many = [*PLACES, LocationRow("Дырявино", "", "", "", "", "")]
    out = FamilioRollWriter(template).write(_some_roll(), tmp_path / "rs.xlsx", many, ABOUT)
    with zipfile.ZipFile(out) as book:
        assert sum(b"x14:dataValidations" in book.read(n) for n in book.namelist() if "worksheets/sheet" in n) == 1
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(out)
    sheet, about, location = wb[title], wb["about"], wb["location"]
    last = DATA_START_ROW + 2                                   # three rows where the template had two
    assert [str(ranges.sqref) for ranges in sheet.conditional_formatting] == [f"A{DATA_START_ROW}:AF{last}"]
    assert all(sheet.cell(r, 1).font.italic for r in range(DATA_START_ROW, last + 1))
    assert not any(m.min_row >= DATA_START_ROW for m in sheet.merged_cells.ranges)
    assert "CONSENT_OK" in wb.defined_names
    assert location.tables["Places"].ref == "A2:I6"
    assert about["D8"].hyperlink.target == ABOUT.author_familio_url
    assert about["D9"].hyperlink.target.endswith("/avtor")
    unsaid = FamilioRollWriter(template).write(_some_roll(), tmp_path / "bare.xlsx", many)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        cell = openpyxl.load_workbook(unsaid)["about"]["D8"]
    assert (cell.value, cell.hyperlink) == (None, None)
