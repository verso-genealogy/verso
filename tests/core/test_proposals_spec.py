"""`proposals.toml` and `kept.toml` read: `verso.core.proposals.spec`. Every person and record is invented."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from verso.core.proposals.spec import Kept, Place, Set, Who, at_slot, folders, load, load_kept, place, read, read_kept

RECORD = "r1:Выдумкино/1-2-3/1901/birth/m21"
GOOD = f'''schema = "proposals-v1"
id = "sheet-1901"
source = "read again"

[[proposal]]
id = "m21-father"
record = "{RECORD}"
who = {{ given = "Иванъ", patronymic = "Ефимовъ", surname = "" }}
why = "the hand writes it so elsewhere"
  [[proposal.set]]
  path = "father/patronymic.original"
  was = "Ефимовъ"
  value = "Филатовъ"
  or = ["Филиповъ"]
  [proposal.comment]
  path = "father/comment"
  was = "read with doubt"

[[proposal]]
id = "m21-day"
record = "{RECORD}"
why = "a clear 11"
set = [{{ path = "birth.day", was = "12", value = "11" }}, {{ path = "comment", was = "x", clear = true }}]
'''


def _sheet(tmp_path: Path, text: str) -> Path:
    folder = tmp_path / "sheet-1901"
    folder.mkdir()
    (folder / "proposals.toml").write_text(text, encoding="utf-8")
    return folder


def test_load_reads_a_sheet(tmp_path: Path) -> None:
    sheet, findings = load(_sheet(tmp_path, GOOD))
    assert findings == []
    assert sheet is not None and (sheet.id, sheet.source, sheet.closed) == ("sheet-1901", "read again", None)
    father, day = sheet.proposals
    assert father.name == "sheet-1901/m21-father" and father.record == RECORD
    assert father.who == Who("Иванъ", "Ефимовъ", "")
    assert father.sets == (Set("father/patronymic.original", "Ефимовъ", "Филатовъ", ("Филиповъ",)),)
    assert father.comment == ("father/comment", "read with doubt")
    assert day.who is None and day.comment is None
    assert day.sets == (Set("birth.day", "12", "11"), Set("comment", "x", None))
    assert folders(tmp_path) == [tmp_path / "sheet-1901"]


def test_the_same_tables_from_elsewhere(tmp_path: Path) -> None:
    """A request's JSON holds the tables of a file: they read alike, under the name given."""
    sheet, _ = load(_sheet(tmp_path, GOOD))
    rows = json.loads(json.dumps(tomllib.loads(GOOD)["proposal"]))
    proposals, findings = read([*rows, "no table"], "sheet-1901")
    assert sheet is not None and tuple(proposals) == sheet.proposals
    assert [f.where for f in findings] == ["proposal[3]"]


def test_no_file_is_no_sheet(tmp_path: Path) -> None:
    assert load(tmp_path) == (None, [])
    assert load_kept(tmp_path / "kept.toml") == ([], [])
    assert folders(tmp_path / "nowhere") == []


@pytest.mark.parametrize(("old", "new", "said"), [
    ('schema = "proposals-v1"', 'schema = "proposals-v2"', "proposals-v2"),
    ('id = "sheet-1901"', 'id = "other"', "is not the directory's name"),
    ('source = "read again"', 'source = "read again"\nrev = 2', "unknown key «rev»"),
    ('source = "read again"', 'source = "read again"\nclosed = 2027-01-10', "«closed» must be an ISO date"),
    ('id = "m21-day"', 'id = "m21-father"', "used twice"),
    ('id = "m21-day"', 'id = "M 21"', "not «M 21»"),
    ('why = "a clear 11"', "", "«why»"),
    ('why = "a clear 11"', 'why = "a clear 11"\nwho = { given = "Иванъ" }', "have no «who»"),
    ('why = "a clear 11"', 'why = "a clear 11"\ngone = false', "only as true"),
    ('value = "11" }', 'value = 11 }', "«value» must be a non-empty string"),
    ('value = "11" }', 'value = "11", clear = true }', "exactly one"),
    ('was = "12", value', "value", "«was»"),
    ('path = "comment"', 'path = "birth.day"', "named twice"),
    ('path = "comment"', 'path = "mother/comment"', "two people"),
    ('path = "comment"', 'path = "/comment"', "no path"),
    ('or = ["Филиповъ"]', 'or = ["Филатовъ"]', "repeats"),
    ('or = ["Филиповъ"]', 'or = ["а", "б", "в", "г"]', "up to 3"),
    ('or = ["Филиповъ"]', 'or = "Филиповъ"', "a list"),
    ('value = "11" }', f'value = "{"1" * 2001}" }}', "longer than 2000"),
    ('or = ["Филиповъ"]', f'or = ["{"ф" * 2001}"]', "longer than 2000"),
    ('why = "a clear 11"', f'why = "{"y" * 1001}"', "longer than 1000"),
    ('path = "father/comment"', 'path = "mother/comment"', "two people"),
    ('surname = "" }', 'surname = "", number = "3" }', "whole number"),
    ('surname = "" }', 'surname = "", name = "" }', "unknown key «name»"),
    ('[[proposal]]\nid = "m21-day"', '[[proposal]\nid = "m21-day"', "TOML"),
])
def test_a_wrong_file_is_a_finding(tmp_path: Path, old: str, new: str, said: str) -> None:
    assert old in GOOD
    _, findings = load(_sheet(tmp_path, GOOD.replace(old, new, 1)))
    assert any(said in str(f.message) for f in findings), [str(f.message) for f in findings]


def test_a_proposal_with_a_finding_is_left_out_and_the_rest_stay(tmp_path: Path) -> None:
    sheet, findings = load(_sheet(tmp_path, GOOD.replace('was = "12", ', "")))
    assert [f.where for f in findings] == ["m21-day.set[1]"]
    assert sheet is not None and [p.id for p in sheet.proposals] == ["m21-father"]


def test_no_set_is_a_finding(tmp_path: Path) -> None:
    text = GOOD[:GOOD.index("set = [")]
    _, findings = load(_sheet(tmp_path, text))
    assert ["at least one" in str(f.message) for f in findings] == [True]


def test_kept(tmp_path: Path) -> None:
    path = tmp_path / "kept.toml"
    path.write_text(f'''schema = "kept-v1"
[[kept]]
record = "{RECORD}"
who = {{ number = 3, given = "Иванъ", patronymic = "", surname = "" }}
path = "father/patronymic.original"
value = "Филатовъ"
from = "sheet-1901/m21-father"
at = "2027-01-05"
[[kept]]
record = "{RECORD}"
path = "comment"
clear = true
from = "sheet-1901/m21-day"
at = "2027-01-05"
gone = true
[[kept]]
record = "{RECORD}"
''', encoding="utf-8")
    kept, findings = load_kept(path)
    assert kept == [
        Kept(RECORD, Who("Иванъ", "", "", 3), "father/patronymic.original", "Филатовъ", "sheet-1901/m21-father",
             "2027-01-05"),
        Kept(RECORD, None, "comment", None, "sheet-1901/m21-day", "2027-01-05", gone=True)]
    assert {f.where for f in findings} == {"kept[3]"}


def test_place_and_slot() -> None:
    assert place("birth.day") == Place(None, None, "birth.day")
    assert place("father/given.original") == Place("father", None, "given.original")
    assert place("godparent/2/given.original") == Place("godparent", 2, "given.original")
    assert place("members/3/person/given.original") == Place("members", 3, "person/given.original")
    assert at_slot("members/3/age", 4) == "members/4/age"
    assert at_slot("father/given.original", None) == "father/given.original"


@pytest.mark.parametrize("number", ["0", "01", "١", "99999", "9" * 5000])
def test_a_number_of_a_slot_has_one_spelling(number: str) -> None:
    assert place(f"godparent/{number}/given.original").slot is None


@pytest.mark.parametrize("change", [
    {"path": "godparent/" + "9" * 5000 + "/given.original"}, {"path": 5}, {"was": None}, {"value": "\ud800"},
    {"value": "а\x00"}, {"or": ["\udfff"]}, {"or": [["x"]]}, {"set": 5}, {"set": []}, {"record": "r" * 5000},
    {"record": []}, {"who": {"given": "\ud800"}}, {"who": "Иванъ"}, {"id": None}, {"comment": 5}])
def test_untrusted_tables_are_findings_and_nothing_else(change: dict[str, object]) -> None:
    one: dict[str, object] = {"path": "father/given.original", "was": "Иванъ", "value": "Иовъ"}
    row: dict[str, object] = {"id": "a", "record": RECORD, "why": "why", "set": [one]}
    for key, value in change.items():
        (one if key in ("path", "was", "value", "or") else row)[key] = value
    proposals, findings = read([row], "agent:x")
    assert proposals == [] and findings


@pytest.mark.parametrize("rows", [None, 5, "text", {"id": "a"}])
def test_no_list_of_tables(rows: object) -> None:
    assert [len(findings) for _, findings in (read(rows, "s"), read_kept(rows))] == [1, 1]
