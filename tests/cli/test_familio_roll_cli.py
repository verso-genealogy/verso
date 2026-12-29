"""`verso familio-spravochnik --kind rs`: a revision roll's file from the village's records — what it writes, what it
says, and what it refuses. The roll is invented; the corpus is the tests' own under a `familio.toml` of this file's."""
from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import openpyxl
import pytest

import village_fixture
from verso.core import workspace
from verso.ru import corpus_data
from verso.ru.cli.familio_spravochnik import main
from verso.ru.exporters.familio_census import DATA_START_ROW
from verso.ru.exporters.familio_layout import build_roll_workbook

VILLAGE = "Маниловка"
ROLL = '''\
"""An invented roll."""
from corpus.statuses import MANILOV_PS_PEASANT_FEMALE, MANILOV_PS_PEASANT_MALE, NOZDREV_PEASANT
from verso.ru.dsl import CensusRole, census_records, household, member, page, person

census = census_records(
    "ГАЭО", "31", "4", "{case}", "Маниловка", {year},
    *page("3",
          household("1",
                    member(1, person("Прохор", "Петрович", status=MANILOV_PS_PEASANT_MALE), CensusRole.HEAD,
                           previous_age=40, age=40, departure_year=1820, departure_reason="переведён",
                           destination="Нетово"),
                    member(2, person("Фома", "Прохорович", status=MANILOV_PS_PEASANT_MALE), CensusRole.SON,
                           previous_age=30, age=48),
                    member(3, person("Марфа", "Фомина", status=MANILOV_PS_PEASANT_FEMALE), CensusRole.WIFE,
                           ref_member=2, age=40, origin="Горюхино"),
                    member(4, person("Карп", "Фомич", status=NOZDREV_PEASANT), CensusRole.SON, ref_member=2,
                           previous_age=1, age=30),
                    member(5, person("Лука", "Фомич"), CensusRole.SON, ref_member=2, hidden=True))),
    *page("4", household("2", member(1, person("Лаврентий", "Лукич"), CensusRole.HEAD, age=30), reviewed=False)),
    prev_revision_year=1816)
'''
FAMILIO = '''\
[archives]
"ГАЭО" = "ГАЭО (Энск)"

[landlords]
MANILOV_PS = "Манилов Прохор Савельевич"
'''


@pytest.fixture
def village(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """The mini corpus with the invented roll, run as a workspace whose corpus names things for Familio."""
    root = village_fixture.workspace(tmp_path, village_fixture.root(tmp_path))
    names = tmp_path / corpus_data.FAMILIO_FILE
    names.write_text(FAMILIO, encoding="utf-8")
    shipped = corpus_data.corpus_file

    def corpus_file(name: str) -> Path | None:
        return names if name == names.name else shipped(name)

    monkeypatch.setattr(corpus_data, "corpus_file", corpus_file)
    _write(root / VILLAGE, 1834, "7")
    with workspace.use(root):
        yield root / VILLAGE


def _write(village: Path, year: int, case: str) -> None:
    (village / str(year)).mkdir(exist_ok=True)
    (village / str(year) / f"roll_{case}.py").write_text(ROLL.format(year=year, case=case), encoding="utf-8")


def _run(village: Path, *asked: str) -> int:
    return main([VILLAGE, *asked, "--kind", "rs", "--village-dir", str(village)])


def _refused(village: Path, capsys: pytest.CaptureFixture[str], *asked: str) -> str:
    with pytest.raises(SystemExit) as stopped:
        _run(village, *asked)
    assert stopped.value.code == 2
    assert not list(village.rglob("rs_*.xlsx"))
    return capsys.readouterr().err


def test_a_roll_is_written_to_its_own_file(village: Path) -> None:
    assert _run(village, "1834") == 0
    (out,) = village.rglob("*.xlsx")
    assert out.parent == village / "familio_submissions" and out.name.startswith("rs_") and out.stem.endswith("_1834")
    wb = openpyxl.load_workbook(out)
    ws = wb["РС"]
    assert [ws.cell(r, 14).value for r in range(DATA_START_ROW, DATA_START_ROW + 5)] == [
        "Прохор", "Фома", "Марфа", "Карп", None]
    assert ws.cell(DATA_START_ROW, 2).value == wb["about"]["B17"].value == "ГАЭО (Энск)"
    assert [ws.cell(r, 11).value for r in range(DATA_START_ROW, DATA_START_ROW + 4)] == [
        "Манилов Прохор Савельевич"] * 3 + [None]


def test_what_was_left_out_and_what_is_doubtful_is_said(village: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(village, "1834") == 0
    said = capsys.readouterr().out
    assert "пропущено невычитанных: 1" in said.splitlines()
    for part in ("(hidden): 1", "текущий возраст выбывших убран: 1", "мест без ссылки на Familio: 1 — Нетово",
                 "без губернии и уезда на 1834 год: 3 — Маниловка, Нетово, Горюхино", "about_rs.json",
                 "прошлого возраста и причины прибытия: 1, из них жён 1",
                 "about!D35, about!D36, about!D37"):
        assert part in said, part
    assert "меньше чем на 13 лет — 1" in said and "л. 3, двор 1, № 2: разница с № 1 — 10" in said
    assert "между ревизиями — 1" in said and "л. 3, двор 1, № 4: 29 вместо 18" in said


def test_the_curated_files_fill_the_places_and_the_about(village: Path, capsys: pytest.CaptureFixture[str]) -> None:
    submissions = village / "familio_submissions"
    submissions.mkdir(exist_ok=True)
    (submissions / "location_rs.csv").write_text(
        "place,type,region,district,volost,link,name,from,to\n"
        "Маниловка,с.,Энская губ.,Пустой у.,,https://example.org/s/1,Маниловская,1780,1861\n"
        "Горюхино,д.,Энская губ.,Пустой у.,,https://example.org/s/2,,,\n"
        "Нетово,д.,Энская губ.,Пустой у.,,https://example.org/s/3,,,\n", encoding="utf-8")
    (submissions / "about_rs.json").write_text(json.dumps(
        {"spravochnik_name": "{village}, {year}", "author_instrumental": "Составителем",
         "cases": {"31-4-7": {"description": "Описание", "book_name": "Сказка", "settlement": "д. Маниловка"}}}),
        encoding="utf-8")
    assert _run(village, "1834", "--out", str(village / "a.xlsx")) == 0
    said = capsys.readouterr().out
    assert "без ссылки" not in said and "без губернии" not in said and "about_rs.json" not in said
    wb = openpyxl.load_workbook(village / "a.xlsx")
    assert [[wb["location"].cell(r, c).value for c in (1, 2, 3, 4)] for r in (4, 6)] == [
        ["Маниловская", "с.", "Энская губ.", "Пустой у."], ["Горюхино", "д.", "Энская губ.", "Пустой у."]]
    assert (wb["about"]["D4"].value, wb["about"]["D7"].value) == ("Маниловка, 1834", "Составителем")


def test_with_unreviewed(village: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(village, "1834", "--with-unreviewed", "--out", str(village / "a.xlsx")) == 0
    assert "невычитанных" not in capsys.readouterr().out
    assert openpyxl.load_workbook(village / "a.xlsx")["РС"].cell(DATA_START_ROW + 4, 14).value == "Лаврентий"


def test_a_template_is_filled_and_its_consents_said_not_ticked(village: Path, tmp_path: Path) -> None:
    template = tmp_path / "template.xlsx"
    build_roll_workbook().save(template)
    assert _run(village, "1834", "--template", str(template), "--out", str(village / "a.xlsx")) == 0
    about = openpyxl.load_workbook(village / "a.xlsx")["about"]
    assert [about[f"D{r}"].value for r in (35, 36, 37)] == [None] * 3


def test_several_years_or_cases_at_once_are_refused(village: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert "один год" in _refused(village, capsys, "1834", "1850")
    assert "один год" in _refused(village, capsys, "--years", "1816,1834")
    assert "одно дело" in _refused(village, capsys, "1834", "--cases", "31-4-7,31-4-8")


def test_a_year_of_two_cases_asks_which(village: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(village, 1834, "8")
    assert "--cases" in _refused(village, capsys, "1834")
    assert _run(village, "1834", "--cases", "31-4-8") == 0
    (out,) = village.rglob("*.xlsx")
    assert out.stem.endswith("1834_31-4-8")


def test_a_case_whose_number_has_a_letter_is_asked_as_written(village: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(village, 1834, "8 А")
    submissions = village / "familio_submissions"
    submissions.mkdir(exist_ok=True)
    (submissions / "about_rs.json").write_text('{"cases": {"31-4-7": {"book_name": "Сказка"}}}', encoding="utf-8")
    assert _run(village, "1834", "--cases", "31-4-8 А", "--out", str(village / "a.xlsx")) == 0
    assert ("для дела 31-4-8 А не заполнено: spravochnik_name, description, author_instrumental, book_name, settlement"
            in capsys.readouterr().out)


def test_a_year_of_no_roll_is_refused(village: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert "1811" in _refused(village, capsys, "1811")


def test_a_roll_of_a_file_that_writes_no_csv_is_read(village: Path) -> None:
    toml = village / "village.toml"
    toml.write_text((toml.read_text(encoding="utf-8") if toml.exists() else "schema = 1\n")
                    + '\n[csv]\nskip = ["1834/roll_7.py"]\n', encoding="utf-8")
    assert _run(village, "1834", "--out", str(village / "a.xlsx")) == 0


def test_an_archive_the_table_does_not_name_is_said(village: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["Хлестаковка", "1900", "1900", "--village-dir", str(village), "--out", str(village / "mk.xlsx")]) == 0
    assert "архивы без названия из списка Familio: " in capsys.readouterr().out
