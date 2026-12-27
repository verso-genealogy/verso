"""What is written to a village's proposals and refusals: `verso.core.proposals.write`, and their JSON (`wire`)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from verso.core.proposals import wire
from verso.core.proposals.spec import Kept, Who, load, load_kept
from verso.core.proposals.write import ProposalsError, add_kept, add_who, rename_records

BOOK = "r1:Выдумкино/1-2-3/1901/birth"
TEXT = f'''# The sheet's own words, kept.
schema = "proposals-v1"
id = "sheet"
source = "read again"

[[proposal]]
id = "one"            # the first
record = "{BOOK}/m21"   # № 21
why = "why"
[[proposal.set]]
path = "godparent/1/given.original"
was = "Ѳома"
value = "Ѳотій"

[[proposal]]
id = "two"
record = '{BOOK}/m21~2'
why = "why"
[[proposal.set]]
path = "birth.day"
was = "1"
value = "2"
'''


def _proofsheets(tmp_path: Path) -> Path:
    (tmp_path / "sheet").mkdir(parents=True)
    (tmp_path / "sheet" / "proposals.toml").write_text(TEXT, encoding="utf-8")
    return tmp_path


def _kept(record: str = f"{BOOK}/m21", value: str | None = "Ѳотій", at: str = "2027-01-05",
          who: Who | None = None) -> Kept:
    return Kept(record, who, "godparent/1/given.original", value, "sheet/one", at)


def test_add_kept_appends_what_is_missing(tmp_path: Path) -> None:
    path = tmp_path / "proofsheets" / "kept.toml"
    first, second = _kept(who=Who('Ѳома "\\', "", "", 3)), _kept(value=None)
    assert add_kept(path, []) == 0 and not path.exists()
    assert add_kept(path, [first, first]) == 1
    before = path.read_bytes()
    assert add_kept(path, [_kept(who=first.who, at="2027-02-01")]) == 0 and path.read_bytes() == before
    assert add_kept(path, [first, second]) == 1
    assert path.read_bytes().startswith(before)
    assert load_kept(path) == ([first, second], [])
    assert list(path.parent.iterdir()) == [path]            # no temporary file is left


def test_add_kept_refuses_a_file_it_cannot_read(tmp_path: Path) -> None:
    path = tmp_path / "kept.toml"
    path.write_text('schema = "kept-v1"\n[[kept]]\n', encoding="utf-8")
    with pytest.raises(ProposalsError):
        add_kept(path, [_kept()])
    assert path.read_text(encoding="utf-8") == 'schema = "kept-v1"\n[[kept]]\n'


def test_rename_all_at_once(tmp_path: Path) -> None:
    """The first of two records of one number removed: `m21~2` is `m21` now, and nothing of the removed one becomes
    the other's."""
    root = _proofsheets(tmp_path)
    add_kept(root / "kept.toml", [_kept(), _kept(f"{BOOK}/m21~2")])
    moved = {f"{BOOK}/m21": None, f"{BOOK}/m21~2": f"{BOOK}/m21"}
    assert rename_records(root, moved) == 4
    text = (root / "sheet" / "proposals.toml").read_text(encoding="utf-8")
    assert text == TEXT.replace("   # № 21\n", "   # № 21\ngone = true\n").replace(f"'{BOOK}/m21~2'", f'"{BOOK}/m21"')
    kept, _ = load_kept(root / "kept.toml")
    assert [(k.record, k.gone) for k in kept] == [(f"{BOOK}/m21", True), (f"{BOOK}/m21", False)]
    # What is gone names no living record: another move of the id leaves it.
    assert rename_records(root, {f"{BOOK}/m21": f"{BOOK}/m22"}) == 2
    kept, _ = load_kept(root / "kept.toml")
    assert [k.record for k in kept] == [f"{BOOK}/m21", f"{BOOK}/m22"]


def test_a_refusal_made_again_after_its_record_is_gone(tmp_path: Path) -> None:
    path = tmp_path / "kept.toml"
    add_kept(path, [_kept()])
    rename_records(tmp_path, {f"{BOOK}/m21": None})
    assert add_kept(path, [_kept()]) == 1


def test_rename_touches_nothing_else(tmp_path: Path) -> None:
    root = _proofsheets(tmp_path)
    crlf = TEXT.replace("\n", "\r\n").encode("utf-8")
    (root / "sheet" / "proposals.toml").write_bytes(crlf)
    assert rename_records(root, {f"{BOOK}/m9": f"{BOOK}/m10"}) == 0
    assert (root / "sheet" / "proposals.toml").read_bytes() == crlf
    assert rename_records(root, {f"{BOOK}/m21": f"{BOOK}/m22"}) == 1
    assert (root / "sheet" / "proposals.toml").read_bytes() == crlf.replace(b"/m21\"", b"/m22\"")


def test_a_layout_that_cannot_be_followed_is_refused(tmp_path: Path) -> None:
    root = _proofsheets(tmp_path)
    add_kept(root / "kept.toml", [_kept()])
    before = (root / "kept.toml").read_bytes()
    row = f'proposal = [{{ id = "one", record = "{BOOK}/m21", why = "w", set = [] }}]\n'
    (root / "sheet" / "proposals.toml").write_text(row, encoding="utf-8")
    with pytest.raises(ProposalsError):
        rename_records(root, {f"{BOOK}/m21": f"{BOOK}/m22"})
    assert (root / "kept.toml").read_bytes() == before      # one file refused, none is written


def test_add_who(tmp_path: Path) -> None:
    root = _proofsheets(tmp_path)
    path = root / "sheet" / "proposals.toml"
    foma = Who("Ѳома", "Лукинъ", "", 3)
    assert add_who(path, {"one": foma}) == 1
    sheet, findings = load(root / "sheet")
    assert sheet is not None and findings == [] and sheet.proposals[0].who == foma
    before = path.read_bytes()
    assert add_who(path, {"one": Who("Иной", "", "")}) == 0 and path.read_bytes() == before


def test_the_wire_brings_back_what_it_took(tmp_path: Path) -> None:
    root = _proofsheets(tmp_path)
    add_who(root / "sheet" / "proposals.toml", {"one": Who("Ѳома", "", "", 3)})
    sheet, _ = load(root / "sheet")
    assert sheet is not None
    gone = Kept(f"{BOOK}/m1", None, "comment", None, "sheet/x", "2027-01-05", gone=True)
    document = json.loads(json.dumps(wire.dump("Выдумкино", sheet.proposals, [_kept(value=None), gone])))
    assert wire.load(document) == ("Выдумкино", list(sheet.proposals), [_kept(value=None)])
    for broken in ({}, {**document, "schema": "x"}, {**document, "proposals": [{}]}, {**document, "kept": None}):
        with pytest.raises(ValueError):
            wire.load(broken)


@pytest.mark.parametrize("wrong", [_kept(at="2027-01-05T10:00:00Z"), _kept(at="20270105"), _kept(value=" "), _kept(value="я" * 2001),
                                   _kept(value="\ud800")])
def test_a_refusal_the_file_could_not_hold_is_not_written(tmp_path: Path, wrong: Kept) -> None:
    path = tmp_path / "kept.toml"
    with pytest.raises(ProposalsError):
        add_kept(path, [wrong])
    assert not list(tmp_path.iterdir())
    add_kept(path, [_kept(f"{BOOK}/f1")])
    before = path.read_bytes()
    with pytest.raises(ProposalsError):
        add_kept(path, [wrong])
    assert path.read_bytes() == before and list(tmp_path.iterdir()) == [path]


def test_an_array_that_takes_no_more_rows_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "kept.toml"
    path.write_text('schema = "kept-v1"\nkept = []\n', encoding="utf-8")
    with pytest.raises(ProposalsError):
        add_kept(path, [_kept()])
    assert path.read_text(encoding="utf-8") == 'schema = "kept-v1"\nkept = []\n'


def test_a_file_that_names_no_moved_record_may_be_laid_out_as_it_likes(tmp_path: Path) -> None:
    root = _proofsheets(tmp_path)
    (root / "other").mkdir()
    (root / "other" / "proposals.toml").write_text(
        f'proposal = [{{ id = "a", record = "{BOOK}/f3", why = """\nrecord = "x"\n""" }}]\n', encoding="utf-8")
    assert rename_records(root, {f"{BOOK}/m21": f"{BOOK}/m22"}) == 1


@pytest.mark.parametrize("change", [{"why": 5}, {"sets": []}, {"id": "abc"}, {"id": "/abc"}, {"id": "\ud800/a"}, {"record": 5},
                                    {"sets": [{"path": 5, "was": "", "value": "x", "or": []}]},
                                    {"sets": [{"path": "comment", "was": "", "value": "x", "or": "abc"}]}])
def test_the_wire_holds_a_row_to_the_format(tmp_path: Path, change: dict[str, object]) -> None:
    sheet, _ = load(_proofsheets(tmp_path) / "sheet")
    assert sheet is not None
    with pytest.raises(ValueError):
        wire.proposal_of({**wire.proposal_json(sheet.proposals[0]), **change})
    with pytest.raises(ValueError):
        wire.kept_of({**wire.kept_json(_kept()), "value": 5})
