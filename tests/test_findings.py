"""verso.ru.linters.findings — the linters' findings of one DSL file, each with its fix
— what a Verso save is checked on."""
from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

from verso.ru.linters import dsllint, findings

BIRTHS = Path(__file__).resolve().parent / "fixtures" / "mini" / "root" / "Маниловка" / "1900" / "manilovka_births_1900.py"
# The fixture's book with one godfather's status written as the book's default.
REDUNDANT_STATUS = BIRTHS.read_text(encoding="utf-8").replace(
    'god_parent1=person("Никифоръ", "Андреевъ", "Образцовъ"),',
    'god_parent1=person("Никифоръ", "Андреевъ", "Образцовъ", status=PEASANT_MALE),')


def test_a_finding_carries_its_fix(tmp_path: Path):
    assert "status=PEASANT_MALE" in REDUNDANT_STATUS
    like = tmp_path / "Маниловка" / "1900" / "manilovka_births_1900.py"
    found = findings.lint_text(REDUNDANT_STATUS, like)
    fix = next(f.fix for f in found if f.linter == "status_redundancy" and f.fix)
    assert (fix["type"], fix.get("kwarg")) == ("remove_kwarg", "status") and fix["col"] > 0
    assert not like.exists()


def test_new_findings_ignore_where_the_line_went():
    a = findings.Finding("names", "error", 3, "нет имени «Х»")
    assert findings.new_findings([a], [dataclasses.replace(a, line=9)]) == []
    assert findings.new_findings([a], [a, a]) == [a]


def test_advisory_is_the_registrys_flag():
    assert findings.ADVISORY == {linter.name for linter in dsllint.LINTERS if linter.advisory}
    assert findings.Finding("names", "warning", 1, "x").advisory is ("names" in findings.ADVISORY)
    assert str(findings.Finding("names", "error", 3, "нет имени")) == "names: стр. 3: нет имени"


# NOR001 is known by its person, not by the name's text: the fixture's book with the first father's name in two
# orthographies («Іоаннъ Семенов Примеров»), as a Verso save compares the file before and after an edit.
FATHER = '"Іоаннъ", "Семеновъ", "Примеровъ"'
MIXED = BIRTHS.read_text(encoding="utf-8").replace(FATHER, '"Іоаннъ", "Семенов", "Примеров"')


def _orthography(found: list[findings.Finding]) -> list[findings.Finding]:
    return [f for f in found if f.code == "NOR001"]


def _linted(text: str, tmp_path: Path) -> list[findings.Finding]:
    return findings.lint_text(text, tmp_path / "Маниловка" / "1900" / "manilovka_births_1900.py")


def test_a_name_half_fixed_or_a_letter_corrected_is_the_same_finding(tmp_path: Path):
    before = _linted(MIXED, tmp_path)
    [found] = _orthography(before)
    assert found.identity == {"record": "birth 2 male", "role": "father"}
    for text in (MIXED.replace('"Семенов", "Примеров"', '"Семеновъ", "Примеров"'),
                 MIXED.replace('"Семенов", "Примеров"', '"Симеонов", "Примеров"')):
        after = _linted(text, tmp_path)
        [again] = _orthography(after)
        assert again.params != found.params
        assert _orthography(findings.new_findings(before, after)) == []


def test_another_name_in_two_orthographies_is_a_new_finding(tmp_path: Path):
    before = _linted(MIXED, tmp_path)
    both = MIXED.replace('god_parent1=person("Никифоръ", "Андреевъ", "Образцовъ")',
                         'god_parent1=person("Никифоръ", "Андреев", "Образцовъ")')
    new = _orthography(findings.new_findings(before, _linted(both, tmp_path)))
    assert [f.identity for f in new] == [{"record": "birth 2 male", "role": "god_parent1"}]


def test_another_field_edited_or_a_record_inserted_above_is_no_new_finding(tmp_path: Path):
    before = _linted(MIXED, tmp_path)
    edited = MIXED.replace("birth(2, Gender.MALE, 12, 13,", "birth(2, Gender.MALE, 11, 13,")
    inserted = MIXED.replace("*birth_month(Month.JANUARY,\n", '*birth_month(Month.JANUARY,\n'
                             '                 birth(1, Gender.FEMALE, 2, 3, child=person("Анна")),\n', 1)
    for text in (edited, inserted):
        assert text != MIXED
        after = _linted(text, tmp_path)
        assert len(_orthography(after)) == 1
        assert _orthography(findings.new_findings(before, after)) == []


def test_a_name_the_scan_writes_so_is_no_finding(tmp_path: Path):
    noted = MIXED.replace('"Іоаннъ", "Семенов", "Примеров",', '"Іоаннъ", "Семенов", "Примеров", '
                          'orthography_note="так в подлиннике",')
    assert noted != MIXED
    assert _orthography(_linted(noted, tmp_path)) == []


def test_the_baseline_keeps_the_row_of_a_name_half_fixed_and_json_says_its_identity(tmp_path: Path, monkeypatch,
                                                                                    capsys):
    path = tmp_path / "Маниловка" / "1900" / "manilovka_births_1900.py"
    path.parent.mkdir(parents=True)
    path.write_text(MIXED, encoding="utf-8")
    base = tmp_path / "dsllint_baseline.tsv"

    def run(*args: str) -> int:
        monkeypatch.setattr(sys, "argv", ["dsllint", *args])
        return dsllint.main()

    run("--baseline", str(base), "--update-baseline", str(path))
    assert sum(row.startswith("NOR001\t") for row in base.read_text(encoding="utf-8").splitlines()) == 1
    path.write_text(MIXED.replace('"Семенов", "Примеров"', '"Семеновъ", "Примеров"'), encoding="utf-8")
    assert run("--baseline", str(base), str(path)) == 0
    path.write_text(MIXED.replace('god_parent1=person("Никифоръ", "Андреевъ", "Образцовъ")',
                                  'god_parent1=person("Никифоръ", "Андреев", "Образцовъ")'), encoding="utf-8")
    assert run("--baseline", str(base), str(path)) != 0
    capsys.readouterr()
    run("--json", str(path))
    printed = [i for r in json.loads(capsys.readouterr().out) for i in r["issues"] if i.get("code") == "NOR001"]
    assert sorted(i["identity"]["role"] for i in printed) == ["father", "god_parent1"]
    assert all("full" in i["params"] for i in printed)
