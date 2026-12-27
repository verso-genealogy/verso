"""`verso proposals`: what `check` refuses, how `status` counts, what `export` writes; and that proposals beside a
village's records change nothing of what is made of them."""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pytest

from tests.ru.proposals.fixture import (
    BIRTHS, DEATHS, ROLL, VILLAGE, World, change, proposal, tree, world,
)
from verso.core import cli as verso_cli
from verso.core.pipeline.records import export_village
from verso.core.proposals import wire
from verso.core.proposals.spec import Proposal, Set
from verso.ru.cli import export_csv, export_gedcom, generate_tf, site
from verso.ru.proofsheet.records import RecordIndex
from verso.ru.proposals.check import held_of, structure
from verso.ru.proposals.cli import main
from verso.ru.proposals.rules import against, form

SURNAME = change("father/surname.original", "Примеровъ", "Промеровъ")
FATHER = proposal("m2-father", f"{BIRTHS}/m2", SURNAME)


@pytest.fixture
def mini(tmp_path: Path) -> World:
    return world(tmp_path)


def run(mini: World, action: str, *more: str) -> int:
    return main([action, "--village", str(mini.village), *more])


def test_it_is_a_command_of_verso(mini: World, capsys: pytest.CaptureFixture[str]) -> None:
    assert verso_cli.commands()["proposals"] == "verso.ru.proposals.cli"
    mini.sheet(FATHER)
    assert run(mini, "check") == 0
    assert "предложений: 1" in capsys.readouterr().out


def test_the_form_alone(mini: World, capsys: pytest.CaptureFixture[str]) -> None:
    """No records are read, and a proposal decided long ago is no finding."""
    mini.sheet(proposal("a", f"{BIRTHS}/m999", change("comment", "x", None)))
    (mini.records / VILLAGE / "index.json").unlink()
    assert run(mini, "check") == 0
    capsys.readouterr()
    assert run(mini, "check", "sheet") == 2


@pytest.mark.parametrize(("row", "said"), [
    (proposal("a", f"{BIRTHS}/m2", change("number", "2", "3")), "sheet/a"),
    (proposal("a", f"{BIRTHS}/m2", change("birth.day", "12", "двенадцать")), "двенадцать"),
    (proposal("a", f"{BIRTHS}/m2", change("godparent/1/surname.original", "Образцовъ", "Образовъ")), "who"),
    (proposal("a", f"{BIRTHS}/m2/father", SURNAME), "/father"),
    (proposal("a", "not an id", SURNAME), "not an id"),
    (proposal("a", f"{BIRTHS}/m2", (*change("birth.day", "12", "13"), 'or = ["14"]')), "birth.day"),
    (proposal("a", f"{BIRTHS}/m2", SURNAME, comment=("father/residence", "x")), "father/residence"),
])
def test_a_wrong_form(mini: World, row: str, said: str, capsys: pytest.CaptureFixture[str]) -> None:
    mini.sheet(row)
    assert run(mini, "check") == 1
    out = capsys.readouterr().out
    assert said in out and out.startswith("sheet/a")
    assert run(mini, "export") == 1 and capsys.readouterr().out == ""


@pytest.mark.parametrize(("row", "said"), [
    (proposal("a", f"{BIRTHS}/m999", SURNAME), "m999"),
    (proposal("a", f"{BIRTHS}/m2", change("father/surname.original", "Примѣровъ", "Промеровъ")), "«Примѣровъ»"),
    (proposal("a", f"{BIRTHS}/m2", change("father/surname.original", "Примеровъ", "Примеровъ")), "Примеровъ"),
    (proposal("a", f"{BIRTHS}/m2", SURNAME, who='{ given = "Илья", patronymic = "", surname = "" }'), "Илья"),
    (proposal("a", f"{BIRTHS}/m2", change("father/status", "крестьянин", "космонавт")), "космонавт"),
    (proposal("a", f"{BIRTHS}/m2", SURNAME, comment=("father/comment", "неясно")), "неясно"),
    (FATHER + proposal("b", f"{BIRTHS}/m2", SURNAME), "sheet/b"),
])
def test_a_sheet_not_ready_to_be_sent(mini: World, row: str, said: str, capsys: pytest.CaptureFixture[str]) -> None:
    mini.sheet(row)
    assert run(mini, "check") == 0
    capsys.readouterr()
    assert run(mini, "check", "sheet") == 1
    assert said in capsys.readouterr().out


def test_ready(mini: World, capsys: pytest.CaptureFixture[str]) -> None:
    mini.sheet(FATHER, proposal("roll", ROLL, change("members/3/age", "12", "13"),
                                who='{ number = 3, given = "Іоаннъ", patronymic = "", surname = "" }'),
               proposal("death", f"{DEATHS}/f3", change("comment", "возраст не записан", None)))
    assert run(mini, "check", "sheet") == 0
    # A name the base does not know is worth a look and stops nothing.
    mini.sheet(proposal("a", f"{BIRTHS}/m2", change("father/given.original", "Іоаннъ", "Ыыхъ")))
    capsys.readouterr()
    assert run(mini, "check", "sheet") == 0
    assert "Ыыхъ" in capsys.readouterr().out


def test_what_he_refused_is_not_asked_again(mini: World, capsys: pytest.CaptureFixture[str]) -> None:
    given = change("father/given.original", "Іоаннъ", "Іона")
    mini.sheet(proposal("again", f"{BIRTHS}/m2", SURNAME, given))
    mini.kept(f'record = "{BIRTHS}/m2"\npath = "father/surname.original"\nvalue = "Промеровъ"\n'
              'from = "old/x"\nat = "2027-01-05"')
    assert run(mini, "check", "sheet") == 1
    out = capsys.readouterr().out
    assert "Промеровъ" in out and "Іона" not in out


def test_a_number_is_a_number(mini: World) -> None:
    """Written another way it is no other offer: refused where it is offered, the same where it is quoted."""
    for day in ("07", "0", "32", "012"):
        mini.sheet(proposal("a", f"{BIRTHS}/m2", change("birth.day", "12", day)))
        assert run(mini, "check") == 1, day
    mini.sheet(proposal("a", f"{BIRTHS}/m2", change("birth.day", "012", "13")))
    assert run(mini, "check", "sheet") == 0
    mini.sheet(proposal("a", ROLL, change("members/2/age", "40", "040"),
                        who='{ number = 2, given = "Анна", patronymic = "Петрова", surname = "" }'))
    assert run(mini, "check", "sheet") == 1


def test_a_field_named_by_two_spellings_of_its_place(mini: World) -> None:
    who = '{ given = "Никифоръ", patronymic = "Андреевъ", surname = "Образцовъ" }'
    mini.sheet(proposal("a", f"{BIRTHS}/m2", change("godparent/01/surname.original", "Образцовъ", "Образовъ"), who=who))
    assert run(mini, "check") == 1


def test_whom_is_about_in_another_spelling(mini: World) -> None:
    who = unicodedata.normalize("NFD", '{ given = "Андрей", patronymic = "Никитинъ", surname = "Выпискинъ" }')
    mini.sheet(proposal("a", f"{BIRTHS}/f9", change("father/surname.original", "Выпискинъ", "Выпискинскій"), who=who))
    assert run(mini, "check", "sheet") == 0


def test_a_row_whose_record_is_no_more_asks_nothing(mini: World, capsys: pytest.CaptureFixture[str]) -> None:
    dead = [proposal(id_, f"{BIRTHS}/m2", one).replace("[[proposal.set]]", "gone = true\n[[proposal.set]]")
            for id_, one in (("old", change("father/surname.original", "Иной", "Промеровъ")),
                             ("older", change("godparent/1/surname.original", "Иной", "Промеровъ")))]
    path = mini.sheet(*dead, FATHER)
    assert run(mini, "check", "sheet", "--who") == 0
    assert path.read_text(encoding="utf-8").count("who = ") == 1
    capsys.readouterr()
    assert run(mini, "status") == 0 and "sheet/old" not in capsys.readouterr().out


def test_a_sheet_that_does_not_read_says_why(mini: World, capsys: pytest.CaptureFixture[str]) -> None:
    mini.sheet("[[proposal]")
    assert run(mini, "check", "sheet") == 1
    assert "TOML" in capsys.readouterr().out


def test_who_of_a_closed_sheet(mini: World) -> None:
    mini.sheet(proposal("a", f"{BIRTHS}/m2", change("godparent/1/surname.original", "Образцовъ", "Образовъ")),
               head='closed = "2027-01-10"')
    assert run(mini, "check") == 1
    assert run(mini, "check", "sheet", "--who") == 0


@pytest.mark.parametrize(("record", "path"), [("x", "comment"), (f"{BIRTHS}/m2", "nope/9/zz")])
def test_a_refusal_of_no_field(mini: World, record: str, path: str) -> None:
    mini.kept(f'record = "{record}"\npath = "{path}"\nclear = true\nfrom = "s/x"\nat = "2027-01-05"')
    assert run(mini, "check") == 1


@pytest.mark.parametrize("record", ["", "x", "r1:", "r1:a/b/1900/birth", f"{BIRTHS}/m2/father", "r1:" + "/" * 50])
def test_the_rules_raise_nothing(mini: World, record: str) -> None:
    held = held_of(RecordIndex.load(mini.records, VILLAGE), f"{BIRTHS}/m2")
    p = Proposal("agent:x", "a", record, None, "why", (Set("father/surname.original", "", "Иной"),))
    assert list(form(p)) and list(against(p, held, []))


def test_who_is_written_once(mini: World) -> None:
    path = mini.sheet(
        proposal("m2-god", f"{BIRTHS}/m2", change("godparent/1/surname.original", "Образцовъ", "Образовъ")),
        proposal("m2-day", f"{BIRTHS}/m2", change("birth.day", "12", "13")),
        proposal("roll", ROLL, change("members/2/age", "40", "41")))
    assert run(mini, "check") == 1                                  # a numbered slot must say whom
    assert run(mini, "check", "--who") == 2                         # of which sheet?
    assert run(mini, "check", "sheet", "--who") == 0
    text = path.read_text(encoding="utf-8")
    assert 'who = { given = "Никифоръ", patronymic = "Андреевъ", surname = "Образцовъ" }' in text
    assert 'who = { number = 2, given = "Анна", patronymic = "Петрова", surname = "" }' in text
    assert text.count("who = ") == 2
    assert run(mini, "check", "sheet", "--who") == 0
    assert path.read_text(encoding="utf-8") == text


def test_status(mini: World, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(mini, "status") == 0                                 # no proposals: nothing to read
    mini.sheet(FATHER,
               proposal("done", f"{BIRTHS}/m2", change("birth.day", "11", "12")),
               proposal("other", f"{BIRTHS}/m2", change("baptism.day", "1", "2")),
               proposal("nobody", f"{BIRTHS}/m999", SURNAME),
               proposal("no", f"{BIRTHS}/m2", change("mother/given.original", "Пелагія", "Палагея")))
    mini.sheet(proposal("old", f"{BIRTHS}/m999", SURNAME), name="closed", head='closed = "2027-01-10"')
    mini.kept(f'record = "{BIRTHS}/m2"\npath = "mother/given.original"\nvalue = "Палагея"\n'
              'from = "sheet/no"\nat = "2027-01-05"')
    capsys.readouterr()
    assert run(mini, "status") == 0
    out = capsys.readouterr().out
    assert "sheet/other" in out and "sheet/nobody" in out and "closed/old" not in out
    assert [out.splitlines()[-1].count("1")] == [5]                 # one of each of the five


def test_a_stale_export_is_refused(mini: World, capsys: pytest.CaptureFixture[str]) -> None:
    mini.sheet(FATHER)
    births = mini.village / "1900" / "manilovka_births_1900.py"
    births.write_text(births.read_text(encoding="utf-8").replace("Примеровъ", "Промеровъ"), encoding="utf-8")
    assert run(mini, "status") == 2
    assert run(mini, "check", "sheet") == 2
    export_village(mini.village, mini.records)
    capsys.readouterr()
    assert run(mini, "status") == 0


def test_export(mini: World, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mini.sheet(FATHER)
    mini.sheet(proposal("old", f"{BIRTHS}/m2", SURNAME), name="closed", head='closed = "2027-01-10"')
    mini.kept(f'record = "{BIRTHS}/m2"\npath = "comment"\nclear = true\nfrom = "closed/old"\nat = "2027-01-05"')
    out = tmp_path / "proposals.json"
    assert run(mini, "export", "--out", str(out)) == 0 and capsys.readouterr().out == ""
    village, proposals, kept = wire.load(json.loads(out.read_text(encoding="utf-8")))
    assert (village, [p.name for p in proposals], [k.source for k in kept]) == (VILLAGE, ["sheet/m2-father"],
                                                                              ["closed/old"])
    assert run(mini, "export") == 0
    assert json.loads(capsys.readouterr().out) == json.loads(out.read_text(encoding="utf-8"))


def test_no_village(tmp_path: Path) -> None:
    assert main(["check", "--village", str(tmp_path / "nowhere")]) == 2


def test_proposals_change_nothing_that_is_made_of_the_records(mini: World, tmp_path: Path,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    """The records JSON, the CSVs, the Terraform tree, the GEDCOM and the site are the same bytes with `proofsheets/`
    beside the records and without it."""
    village = ["--village", str(mini.village)]

    def made(into: Path) -> dict[str, bytes]:
        into.mkdir()
        export_village(mini.village, into / "records")
        assert export_csv.main([*village, "--out", str(into / "csv")]) == 0
        assert generate_tf.main([*village, "--output-dir", str(into / "tf")]) == 0
        with monkeypatch.context() as m:
            m.setenv("VERSO_RECORDS", str(into / "records"))
            assert export_gedcom.main([*village, "--standard", "5.5.1", "--drafts", "--out", str(into / "v.ged")]) == 0
            assert site.main([*village, "--out", str(into / "site")]) == 0
        return dict(tree(into))

    without = made(tmp_path / "without")
    mini.sheet(FATHER)
    mini.kept(f'record = "{BIRTHS}/m2"\npath = "comment"\nclear = true\nfrom = "sheet/x"\nat = "2027-01-05"')
    assert made(tmp_path / "with") == without
    assert {name.partition("/")[0] for name in without} == {"records", "csv", "tf", "v.ged", "site"}


@pytest.mark.parametrize("page", ["scans.md", "scans.ru.md"])
def test_the_guides_example(mini: World, page: str) -> None:
    text = (Path(__file__).resolve().parents[3] / "docs" / page).read_text(encoding="utf-8")
    example = next(b for b in text.split("```toml\n")[1:] if b.startswith('schema = "proposals-v1"')).partition("```")[0]
    path = mini.village / "proofsheets" / "births-1900-reread" / "proposals.toml"
    path.parent.mkdir(parents=True)
    path.write_text(example, encoding="utf-8")
    found = structure(mini.village)
    assert found.findings == () and [p.id for p in found.open()] == ["m2-godparent"]
