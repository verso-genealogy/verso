"""ZGS007–ZGS009: a civil marriage act's dates against each other (`verso.ru.linters.checks.civil_marriage`).

Invented fixtures: a civil book of Горюхино, its people and days made up.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from verso.ru.cli import fix_civil_dates
from verso.ru.linters import findings

HEAD = "from verso.ru.dsl import EventDate, Month, marriage, marriage_month, marriage_records, person\n\n"


def _book(*acts: str, civil: bool = True, year: int = 1926) -> str:
    flag = "    civil=True,\n" if civil else ""
    return (HEAD + f'marriages = marriage_records(\n    "Госархив", "21", "3", "116", "Горюхино", "", {year},\n'
            "    *marriage_month(Month.AUGUST,\n" + "".join(f"        {a},\n" for a in acts) + "    ),\n" + flag + ")\n")


def _act(number: int = 1, /, **more: str) -> str:
    extra = "".join(f", {k}={v}" for k, v in more.items())
    return f'marriage({number}, 26, groom=person("Николай"), bride=person("Ольга"){extra})'


def _found(tmp_path: Path, text: str, code: str) -> list[findings.Finding]:
    path = tmp_path / "Горюхино" / "1926" / "goryukhino_marriages_1926.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return [f for f in findings.lint_text(text, path) if f.code == code]


# ------------------------------------------------------------------ ZGS007

@pytest.mark.parametrize("age, birth, found", [
    ("26", "EventDate(1899, Month.DECEMBER, 25)", False),     # 26.67 on 26.08.1926: inside «26»
    ("25", "EventDate(1899, Month.DECEMBER, 25)", False),     # a year short: the writer's habit, no finding
    ("27", "EventDate(1899, Month.DECEMBER, 25)", False),     # a year over: the same
    ("24", "EventDate(1899, Month.DECEMBER, 25)", True),      # two years short
    ("29", "EventDate(1899, Month.DECEMBER, 25)", True),      # two years over
    ("26", "EventDate(1899)", False),                        # a year alone is its whole year
    ("40", "EventDate(1899, circa=True)", False),            # «около» asks nothing
    ('"26 лет"', "EventDate(1899, Month.DECEMBER, 25)", False),
])
def test_an_age_and_a_birth_of_one_spouse(tmp_path: Path, age: str, birth: str, found: bool):
    got = _found(tmp_path, _book(_act(groom_age=age, groom_birth_date=birth)), "ZGS007")
    assert bool(got) is found
    if found:
        assert got[0].variant == "groom" and got[0].params["registration"] == "26 августа 1926"


def test_an_age_note_stands_it_down(tmp_path: Path):
    act = _act(bride_age="30", bride_birth_date="EventDate(1910, Month.MAY, 2)", age_note='"так в акте"')
    assert _found(tmp_path, _book(act), "ZGS007") == []


def test_a_parish_book_is_not_asked(tmp_path: Path):
    act = _act(groom_age="40", groom_birth_date="EventDate(1899, Month.DECEMBER, 25)")
    assert _found(tmp_path, _book(act, civil=False, year=1826), "ZGS007") == []


# ------------------------------------------------------------------ ZGS008

@pytest.mark.parametrize("more, variants", [
    ({"marriage_date": "EventDate(1927, Month.MAY, 1)"}, ["wedding_after"]),
    ({"marriage_date": "EventDate(1926, Month.AUGUST)"}, []),                # the act's own month: no finding
    ({"marriage_date": "EventDate(1840)"}, ["wedding_long_before"]),
    ({"marriage_date": "EventDate(1905, Month.OCTOBER, 16)",
      "bride_birth_date": "EventDate(1906)"}, ["bride_born_after_wedding"]),
    ({"groom_birth_date": "EventDate(1926, Month.SEPTEMBER, 1)"}, ["groom_born_after_registration"]),
    ({"groom_birth_date": "EventDate(1926, Month.AUGUST)"}, []),             # may be the first days of August
    ({"marriage_date": "EventDate(1905, date_range='before')"}, []),          # an open bound asks nothing
])
def test_the_act_s_dates_in_order(tmp_path: Path, more: dict[str, str], variants: list[str]):
    got = _found(tmp_path, _book(_act(**more)), "ZGS008")
    assert sorted(f.variant for f in got) == variants
    assert all(f.level == "error" for f in got)


# ------------------------------------------------------------------ ZGS009

def test_the_forms_the_codemod_moves_are_said_and_then_gone(tmp_path: Path):
    act = ('marriage(1, 26, groom=person("Николай", comment="р. 4.07.1897"), bride=person("Ольга"), '
           'comment="поздняя регистрация: брак 16.10.1905; невеста р. 1901")')
    text = _book(act)
    found = _found(tmp_path, text, "ZGS009")
    assert sorted((f.variant, f.params.get("field")) for f in found) == [
        ("born", "groom_birth_date"), ("late", "marriage_date"), ("role_born", "bride_birth_date")]
    path = tmp_path / "Горюхино" / "1926" / "goryukhino_marriages_1926.py"
    assert fix_civil_dates.fix_file(path).changed
    assert _found(tmp_path, path.read_text(encoding="utf-8"), "ZGS009") == []


def test_a_written_field_leaves_its_form_alone(tmp_path: Path):
    act = _act(comment='"поздняя регистрация: брак 16.10.1905"', marriage_date="EventDate(1905)")
    assert _found(tmp_path, _book(act), "ZGS009") == []


def test_the_older_form_is_said_and_no_codemod_moves_it(tmp_path: Path):
    act = _act(comment='"поздняя регистрация: рег. 25.01.1921, брак 16.10.1905"')
    [f] = _found(tmp_path, _book(act), "ZGS009")
    assert f.variant == "dated_by_wedding"


def test_a_leaf_s_month_is_no_marriage_s(tmp_path: Path):
    """`page(month=)` is the leaf's date of entry: the act's own month stays unknown, and a wedding of June
    1926 is not «after» a registration of «1926»."""
    text = (HEAD + 'marriages = marriage_records(\n    "Госархив", "21", "3", "116", "Горюхино", "", 1926,\n'
            '    *page("5", marriage(1, 26, groom=person("Николай"), bride=person("Ольга"),'
            ' marriage_date=EventDate(1926, Month.JUNE, 1)), month=Month.MAY),\n    civil=True,\n)\n')
    assert _found(tmp_path, text.replace("import EventDate,", "import EventDate, page,"), "ZGS008") == []


def test_a_section_s_month_reaches_through_a_page(tmp_path: Path):
    text = (HEAD.replace("import EventDate,", "import EventDate, page,")
            + 'marriages = marriage_records(\n    "Госархив", "21", "3", "116", "Горюхино", "", 1926,\n'
            '    *marriage_month(Month.MAY, *page("5", marriage(1, 26, groom=person("Николай"), bride=person("Ольга"),'
            ' marriage_date=EventDate(1926, Month.JUNE, 1)))),\n    civil=True,\n)\n')
    [f] = _found(tmp_path, text, "ZGS008")
    assert (f.variant, f.params["registration"]) == ("wedding_after", "26 мая 1926")


def test_a_date_bound_to_a_name_is_read_through_it(tmp_path: Path):
    text = _book(_act(marriage_date="WED")).replace("marriages = ", "WED = EventDate(1927, Month.OCTOBER, 16)\n\nmarriages = ")
    [f] = _found(tmp_path, text, "ZGS008")
    assert f.variant == "wedding_after"


def test_an_act_dated_by_its_wedding_asks_no_age(tmp_path: Path):
    act = _act(groom_age="34", groom_birth_date="EventDate(1886, Month.MAY, 2)",
               comment='"поздняя регистрация: рег. 25.01.1921, брак 16.10.1905"')
    assert _found(tmp_path, _book(act), "ZGS007") == []


def test_a_field_written_none_is_filled_by_the_codemod_as_the_linter_says(tmp_path: Path):
    act = _act(comment='"поздняя регистрация: брак 16.10.1905"', marriage_date="None")
    text = _book(act)
    assert [f.variant for f in _found(tmp_path, text, "ZGS009")] == ["late"]
    path = tmp_path / "Горюхино" / "1926" / "goryukhino_marriages_1926.py"
    outcome = fix_civil_dates.fix_file(path)
    assert outcome.changed and outcome.refused is None
    fixed = path.read_text(encoding="utf-8")
    assert "marriage_date=EventDate(1905, Month.OCTOBER, 16)" in fixed and "None" not in fixed
    compile(fixed, "f.py", "exec")
    assert _found(tmp_path, fixed, "ZGS009") == []
