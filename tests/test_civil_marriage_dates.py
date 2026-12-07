"""The dates a civil marriage act names: `marriage(marriage_date=)` — the earlier wedding a late registration
registers — and `groom_birth_date=` / `bride_birth_date=` — the births the registry's form writes.

The act's own date stays the registration: its book, its year and its id (rule `r1`) do not move. The facts layer
dates the marriage by the wedding (`wedding-calendar`, `wedding-ages`, `date-order`), keeps the act's ages on the
act's day, and asserts each birth the act writes (`birth-claims`). Invented fixtures: Горюхино, its people and its
days are made up.
"""
from __future__ import annotations

import json
import warnings
from calendar import Month
from typing import Any

import pytest

from verso.core.records.decode import decode_file
from verso.core.records.encode import encode_namespace
from verso.core.records.graph import first_difference
from verso.core.records.ids import Ids
from verso.core.records.replay import replay_file
from verso.core.records.schema import build_schema
from verso.ru.domain import EventDate, person
from verso.ru.domain.civil_date_text import born_text, late_text, read_person_comment, read_record_comment
from verso.ru.dsl.records.marriages import marriage, marriage_records
from verso.ru.facts.checks.wedding_ages import wedding_age_findings
from verso.ru.facts.checks.wedding_calendar import wedding_calendar_findings
from verso.ru.facts.extract.marriages import facts_from_marriages
from verso.ru.facts.model import AgedYears, AssertionSet, BornOn, FactDate, MarriedOn

WEDDING = EventDate(1905, Month.OCTOBER, 16)        # a Sunday of the мясоед
IN_LENT = EventDate(1905, Month.MARCH, 15)


def _act(number: int = 7, **more: Any) -> Any:
    more.setdefault("groom", person("Иван", "Петров", "Горюхин"))
    more.setdefault("bride", person("Анна", "Ильина", "Горюхина"))
    return marriage(number, 25, Month.JANUARY, **more)


def _book(*acts: Any, civil: bool = True) -> Any:
    return marriage_records("Госархив", "21", "3", "114", "Горюхино", "", 1921, *acts, civil=civil)


def _facts(*acts: Any) -> AssertionSet:
    book = _book(*acts)
    for record in book.records:          # as the pipeline gives each record its set's year (`pipeline.facts`)
        record.year = record.year or book.year
    return AssertionSet(facts_from_marriages([(r, "1921/m.py") for r in book.records],
                                             village="Горюхино")).believed()


def _export(book: Any) -> dict[str, Any]:
    doc = encode_namespace({"marriages": book}, village="Горюхино", file="1921/m.py", sha256="0" * 64, ids=Ids())
    return json.loads(json.dumps(doc, ensure_ascii=False))


# ------------------------------------------------------------------ the DSL

def test_the_fields_hold_their_dates_and_the_act_keeps_its_own():
    act = _book(_act(marriage_date=WEDDING, groom_birth_date=EventDate(1883, Month.JULY, 4),
                     bride_birth_date=EventDate(1886))).records[0]
    assert (act.w_day, act.w_month, act.marriage_date.year) == (25, Month.JANUARY, 1905)
    assert act.groom_birth_date.day == 4 and act.bride_birth_date.month is None


def test_a_parish_book_takes_no_marriage_date():
    """A parish book's own date is the wedding: a second one has no meaning there."""
    with pytest.raises(ValueError, match="civil=True"):
        _book(_act(marriage_date=WEDDING), civil=False)


@pytest.mark.parametrize("field", ["marriage_date", "groom_birth_date", "bride_birth_date"])
def test_a_date_as_text_is_refused(field: str):
    text: dict[str, Any] = {field: "16 октября 1905"}
    with pytest.raises(TypeError, match=field):
        _act(**text)


def test_records_json_writes_the_dates_whole_and_replays_and_the_id_stays():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        book = _book(_act(marriage_date=WEDDING, groom_birth_date=EventDate(1883, Month.JULY, 4)))
        plain = _book(_act())
    data = _export(book)
    from jsonschema import Draft202012Validator
    assert not list(Draft202012Validator(build_schema()).iter_errors(data))
    record = data["documents"][0]["pages"][0]["records"][0]
    assert record["written"]["marriage_date"] == {"year": 1905, "month": "october", "day": 16}
    assert record["written"]["groom_birth_date"] == {"year": 1883, "month": "july", "day": 4}
    # r1 names the act as it is cited: its book, its year, its number — the dates are no part of it.
    assert record["id"] == _export(plain)["documents"][0]["pages"][0]["records"][0]["id"]
    assert record["id"] == "r1:Горюхино/21-3-114/1921/marriage/7"
    ns = {"marriages": book}
    assert first_difference(ns, decode_file(data)) is None
    assert first_difference(ns, replay_file(data)) is None


# ------------------------------------------------------------------ the facts

def test_the_marriage_is_dated_by_the_wedding_and_the_ages_by_the_act():
    facts = _facts(_act(marriage_date=WEDDING, groom_age=38, bride_age=35))
    assert {a.date for a in facts.of(MarriedOn)} == {FactDate(year=1905, month=10, day=16)}
    assert {a.as_of for a in facts.of(AgedYears)} == {FactDate(year=1921, month=1, day=25)}


def test_without_a_marriage_date_the_act_is_its_marriage():
    facts = _facts(_act(groom_age=24, bride_age=20))
    assert {a.date for a in facts.of(MarriedOn)} == {FactDate(year=1921, month=1, day=25)}
    assert {a.as_of for a in facts.of(AgedYears)} == {FactDate(year=1921, month=1, day=25)}


def test_each_birth_the_act_writes_is_asserted_of_its_spouse():
    facts = _facts(_act(groom_birth_date=EventDate(1897, Month.JULY, 4), bride_birth_date=EventDate(1899)))
    born = {a.cite.locator: a.date for a in facts.of(BornOn)}
    assert born == {"groom": FactDate(year=1897, month=7, day=4), "bride": FactDate(year=1899)}


def test_a_day_without_its_month_says_only_the_year():
    facts = _facts(_act(groom_birth_date=EventDate(1897, None, 4), marriage_date=EventDate(1905, None, 16)))
    assert {a.date for a in facts.of(BornOn)} == {FactDate(year=1897)}
    assert {a.date for a in facts.of(MarriedOn)} == {FactDate(year=1905)}


def test_the_wedding_calendar_asks_the_wedding_not_the_registration():
    """The registration of 1921 is no church's; the wedding of 1905 is, and one in Lent is a finding."""
    assert wedding_calendar_findings(_facts(_act(marriage_date=WEDDING))).findings == []
    [finding] = wedding_calendar_findings(_facts(_act(marriage_date=IN_LENT))).findings
    assert finding.day == (1905, 3, 15) and finding.ban.strict
    assert wedding_calendar_findings(_facts(_act(marriage_date=IN_LENT, calendar_note="так в акте"))).noted == 1


def test_the_ages_of_the_registration_are_measured_back_to_the_wedding():
    """38 and 35 in 1921 were 22 and 19 at the wedding of 1905: of age. 19 in 1921 was 3: not."""
    assert wedding_age_findings(_facts(_act(marriage_date=WEDDING, groom_age=38, bride_age=35))).findings == []
    [finding] = wedding_age_findings(_facts(_act(marriage_date=WEDDING, groom_age=19, bride_age=35))).findings
    assert (finding.kind, finding.role, finding.minimum, finding.married) == (
        "under_age", "groom", 18, FactDate(year=1905, month=10, day=16))


def test_a_wedding_dated_to_a_range_is_measured_charitably():
    """1900–1910: the ages of 1921 are measured from the range's latest day — 30 then was 19 at least."""
    act = _act(marriage_date=EventDate(1900, year_end=1910), groom_age=30, bride_age=28)
    assert wedding_age_findings(_facts(act)).findings == []


def test_an_age_of_the_registration_says_so():
    from verso.ru.facts.signals import signal_of
    [finding] = wedding_age_findings(_facts(_act(marriage_date=WEDDING, groom_age=19, bride_age=35))).findings
    assert finding.as_of == FactDate(year=1921, month=1, day=25)
    said = str(signal_of(finding).said)
    assert "19" in said and "25.01.1921" in said and "16.10.1905" in said


def test_reconcile_dates_the_act_by_its_own_day_not_the_days_it_names():
    from verso.ru.facts.checks.reconcile import entry_days
    days = entry_days(_facts(_act(marriage_date=WEDDING, groom_birth_date=EventDate(1883, Month.JULY, 4))))
    [(first, last)] = days.values()
    assert first[0] == last[0] == 1921


def test_a_birth_with_no_age_is_asked_by_the_age_it_makes():
    of_age = _act(bride_birth_date=EventDate(1904, Month.MAY, 2))      # 16 and more on 25 January 1921
    young = _act(8, bride_birth_date=EventDate(1906, Month.MAY, 2))     # 14
    assert wedding_age_findings(_facts(of_age)).findings == []
    [finding] = wedding_age_findings(_facts(young)).findings
    assert (finding.kind, finding.role) == ("under_age", "bride")


def test_a_stated_age_is_asked_before_a_birth():
    """Both written: the age is the act's answer to the question the check asks, as before."""
    act = _act(bride_age=17, bride_birth_date=EventDate(1906, Month.MAY, 2))
    assert wedding_age_findings(_facts(act)).findings == []


# ------------------------------------------------------------------ the comment forms

@pytest.mark.parametrize("comment, field, date, left", [
    ("поздняя регистрация: брак 16.10.1905", "marriage_date", EventDate(1905, Month.OCTOBER, 16), None),
    ("ЗАГС; поздняя регистрация: брак 3.02.1905; со слов", "marriage_date", EventDate(1905, Month.FEBRUARY, 3),
     "ЗАГС; со слов"),
    ("жених р. 4.07.1897", "groom_birth_date", EventDate(1897, Month.JULY, 4), None),
    ("невеста р. 1899 г.", "bride_birth_date", EventDate(1899), None),
])
def test_the_record_forms_are_read(comment: str, field: str, date: EventDate, left: str | None):
    lifted = read_record_comment(comment, ("marriage_date", "groom_birth_date", "bride_birth_date"))
    assert lifted is not None and lifted.comment == left
    [(name, got)] = lifted.dates.items()
    assert name == field and (got.year, got.month, got.day) == (date.year, date.month, date.day)


@pytest.mark.parametrize("comment", [
    "поздняя регистрация: брак 1905?",            # a date with a doubt is not read
    "р. 4.07.1897",                                # a spouse's form, not the record's
    "брак 16.10.1905",                             # not the fixed form
])
def test_what_is_no_record_form_stays(comment: str):
    assert read_record_comment(comment, ("marriage_date", "groom_birth_date", "bride_birth_date")) is None


def test_a_written_field_is_not_filled_again():
    assert read_record_comment("поздняя регистрация: брак 16.10.1905", ("groom_birth_date",)) is None


def test_the_older_form_is_named_and_not_lifted():
    lifted = read_record_comment("поздняя регистрация: рег. 25.01.1921, брак 16.10.1905", ("marriage_date",))
    assert lifted is not None and lifted.dated_by_wedding and not lifted.dates
    assert lifted.comment == "поздняя регистрация: рег. 25.01.1921, брак 16.10.1905"


@pytest.mark.parametrize("comment, left", [
    ("р. 4.07.1897", None),
    ("он же Ванька; р. 4.07.1897", "он же Ванька"),
])
def test_a_spouse_s_birth_is_read(comment: str, left: str | None):
    lifted = read_person_comment(comment)
    assert lifted is not None and lifted.comment == left and lifted.dates["birth"].day == 4


@pytest.mark.parametrize("comment", [
    "он же Иван Горюхин, р. 1897 (1897 №12)",     # a note of another record, not the act's form
    "р. 4.07.1897; р. 5.07.1897",                  # two: which is the act's is the author's
    "р. 1897 г. 4/VII",                            # the act's own words, not the fixed form
])
def test_what_is_no_spouse_form_stays(comment: str):
    assert read_person_comment(comment) is None


def test_the_csv_says_the_fields_as_the_forms_did():
    assert late_text(EventDate(1905, Month.FEBRUARY, 3)) == "поздняя регистрация: брак 03.02.1905"
    assert born_text(EventDate(1897, Month.JULY, 4)) == "р. 4.07.1897"
    assert born_text(EventDate(1897)) == "р. 1897"
    assert born_text(EventDate(1897, circa=True)) == "р. около 1897"
    assert late_text(None) == born_text(None) == ""


# ------------------------------------------------------------------ the translator and the CSV

def _tf(act: Any) -> str:
    from verso.ru.targets.geni.translator import TerraformGenerator
    gen = TerraformGenerator(village_dir=None)
    gen.add_marriage_records(_book(act))
    return gen.get_output("mk_1921_marriage.tf")


def _has(text: str, key: str, value: int) -> bool:
    import re
    return re.search(rf"\b{key}\s*=\s*{value}\b", text) is not None


def _block(output: str, kind: str) -> str:
    import re
    found = re.search(rf'resource "{kind}" "[^"]+" \{{\n(.+?)\n\}}', output, re.DOTALL)
    assert found is not None, output
    return found.group(1)


def test_the_union_is_married_on_the_wedding_and_the_document_says_both_dates():
    output = _tf(_act(marriage_date=WEDDING, groom_birth_date=EventDate(1883, Month.JULY, 4)))
    union = _block(output, "geni_union")
    assert _has(union, "year", 1905) and _has(union, "month", 10) and _has(union, "day", 16)
    assert not _has(union, "year", 1921) and "location" not in union
    assert "Дата регистрации: 25.1.1921" in output and "Дата брака: 16.10.1905" in output
    assert "р. 4.7.1883" in output


def test_without_the_fields_the_translation_does_not_move():
    plain = _tf(_act())
    assert "Дата брака" not in plain and "р. " not in plain
    assert _has(_block(plain, "geni_union"), "year", 1921)


def test_a_spouse_s_birth_is_the_profile_s_birth():
    groom = _block(_tf(_act(groom_birth_date=EventDate(1883, Month.JULY, 4))), "geni_profile")
    birth = groom[groom.index("birth"):]
    birth = birth[:birth.index("death")]
    assert _has(birth, "day", 4) and _has(birth, "month", 7) and _has(birth, "year", 1883) and "circa" not in birth


def test_the_familio_csv_says_the_dates_in_the_comments(tmp_path, monkeypatch):
    import csv
    from verso.ru.exporters.csv_familio import MarriageRecordsCsvFamilioExporter
    monkeypatch.chdir(tmp_path)
    path = MarriageRecordsCsvFamilioExporter().export(_book(_act(
        comment="ЗАГС", marriage_date=EventDate(1905, Month.FEBRUARY, 3),
        groom_birth_date=EventDate(1883, Month.JULY, 4))))
    with open(path, encoding="utf-8") as f:
        header, row = list(csv.reader(f))[:2]
    comment = row[next(i for i, h in enumerate(header) if "оммент" in h)]
    assert comment.startswith("ЗАГС; поздняя регистрация: брак 03.02.1905; жених р. 4.07.1883")


def test_the_plain_csv_says_the_dates_too(tmp_path, monkeypatch):
    """The plain CSV writes no spouse's comment: the births are said in the record's, by role."""
    from verso.ru.exporters.csv import MarriageRecordsCsvExporter
    monkeypatch.chdir(tmp_path)
    path = MarriageRecordsCsvExporter().export(_book(_act(bride_birth_date=EventDate(1899))))
    with open(path, encoding="utf-8") as f:
        text = f.read()
    assert "невеста р. 1899" in text
