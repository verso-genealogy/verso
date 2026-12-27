"""`verso r1-move`: a corrected record's (or mention's) id carries the keys that grew from it, and `verso r1-forget`:
a key gone from the translation is let go of without a destroy. The village is the folds' Заманиловка
(`tests/ru/folds_fixture.py`, invented: its people, numbers and archive are made up), keyed by its records' ids, its
folds by their mentions (no `legacy`), its tree written by `verso generate-tf`."""
from __future__ import annotations

import json
import re
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.test_geni_foreach import _GENI, _zamanilovka
from tests.test_r1_folds_by_mentions import _without_legacy
from tests.test_r1_migrate import _PROVIDER, _TERRAFORM, _plan, _settle, _workdir
from tests.test_r1_migrate import _state as _state_json
from verso.core.targets.geni import address
from verso.ru.cli import generate_tf, r1_move

_BOOK = "r1:Заманиловка/12-3-45/1849/marriage"
_M3, _M4 = f"{_BOOK}/3", f"{_BOOK}/4"
_BIRTHS = "r1:Заманиловка/12-3-46/1850/birth"
_MARRIAGES = Path("1849") / "zamanilovka_marriages_1849.py"
_BIRTHS_FILE = Path("1850") / "zamanilovka_births_1850.py"
_PERSONS = Path("persons") / "brjukvin.py"
_FIX = Path("terraform") / "geni" / r1_move.FIX_FILE
_PINS = Path("terraform") / "geni" / "union_keys.tsv"
_PIN = f"{_M3}#couple\t{_M3}#couple;{_BIRTHS}/m7#parents\n"
_MOVED = re.compile(r"^moved \{\n  from = (?P<frm>.+)\n  to   = (?P<to>.+)\n\}$", re.M)
_LOCAL = re.compile(r"^  geni_(profile|union|document)_\S+ = \{\n(.*?)^  \}$", re.M | re.S)
_ENTRY = re.compile(r'^    ("(?:[^"\\]|\\.)*") = \{$', re.M)


@pytest.fixture(autouse=True)
def _no_fmt(monkeypatch: pytest.MonkeyPatch) -> None:
    def unformatted(_directory: Path) -> None:
        return None
    monkeypatch.setattr(generate_tf, "_terraform_fmt", unformatted)


#: The state of each village `_keyed` made, as `terraform state pull` would print it once its tree was applied.
_APPLIED: dict[Path, Path] = {}


@contextmanager
def _keyed(tmp_path: Path) -> Generator[Path]:
    """Заманиловка keyed, folding by its mentions, its union of Фома and Агафья pinned, its tree written — and applied
    (`_APPLIED`: every instance it declares in the state)."""
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        (v / _PINS).parent.mkdir(parents=True, exist_ok=True)
        (v / _PINS).write_text(f"# pins\n{_PIN}", encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        _APPLIED[v] = _state_file(tmp_path / "applied.json", _instances(v))
        yield v


def _state_file(path: Path, addresses: Iterable[str]) -> Path:
    """`terraform state pull`'s JSON of one instance an address, written to `path`."""
    path.write_text(json.dumps(_state_json(sorted(addresses)), ensure_ascii=False), encoding="utf-8")
    return path


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new), encoding="utf-8")


def _renumber(v: Path) -> None:
    """The marriage read № 3 is № 4: the DSL corrected (the union fold of `geni.py` names its union by key, which
    `r1-move` carries)."""
    _edit(v / _MARRIAGES, "marriage(3, 20,", "marriage(4, 20,")


def _texts(v: Path) -> dict[str, str]:
    return {str(p.relative_to(v)): p.read_text(encoding="utf-8") for p in sorted(v.rglob("*"))
            if p.is_file() and p.suffix in (".py", ".tf", ".toml", ".tsv")}


def spaced(v: Path) -> None:
    """The village's records and folds with a space in its name and in the marriages' shelfmark: `Малая Заманиловка`,
    `12-3-45 А`."""
    for path in [p for p in v.rglob("*") if p.suffix in (".py", ".tsv")]:
        text = path.read_text(encoding="utf-8")
        for old, new in (('", "Заманиловка",', '", "Малая Заманиловка",'), ("r1:Заманиловка/", "r1:Малая Заманиловка/"),
                         ('"3", "45"', '"3", "45 А"'), ("/12-3-45/", "/12-3-45 А/")):
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")


def _moves(text: str) -> list[tuple[str, str]]:
    return [(m["frm"], m["to"]) for m in _MOVED.finditer(text)]


def _p(key: str) -> str:
    return address.render("geni_profile", key)


def _u(key: str) -> str:
    return address.render("geni_union", key)


def _d(key: str) -> str:
    return address.render("geni_document", key)


def _instances(v: Path) -> set[str]:
    """The address of every instance the keyed tree declares, `verso generate-tf` run again."""
    assert generate_tf.main(["--village", str(v)]) == 0
    out: set[str] = set()
    for path in sorted((v / "terraform" / "geni").glob("*.tf")):
        for local in _LOCAL.finditer(path.read_text(encoding="utf-8")):
            rtype = f"geni_{local.group(1)}"
            out |= {address.render(rtype, address.parse(f"{rtype}.x[{lit}]").key or "")
                    for lit in _ENTRY.findall(local.group(2))}
    return out


def _all_moves(v: Path) -> list[tuple[str, str]]:
    return [m for path in sorted((v / "terraform" / "geni").glob("_moved_*.tf"))
            for m in _moves(path.read_text(encoding="utf-8"))]


def _follow(moves: Iterable[tuple[str, str]], start: str) -> str:
    to = dict(moves)
    at, seen = start, {start}
    while at in to and to[at] not in seen:
        at = to[at]
        seen.add(at)
    return at


def _move(v: Path, *more: str) -> int:
    return r1_move.main(["--village", str(v), *more])


def _write(v: Path, old: str, new: str, state: Path | None = None) -> int:
    """`r1-move OLD NEW --write` over `state` (the tree `_keyed` applied, by default)."""
    return _move(v, old, new, "--write", "--state", str(state or _APPLIED[v]))


# --- r1-move ------------------------------------------------------------------------------------------------------

def test_r1_move_rewrites_a_pin_of_a_book_with_a_part_whole():
    roll = "r1:Сонливка/40-2-11;part-2/1834/household"
    text = f"# pins\n{roll}/1#family-1\t{roll}/1#family-1;{roll}/4#family-2\n"
    renamed = r1_move._pins(text, {f"{roll}/4#family-2": f"{roll}/5#family-2"}.get)
    assert renamed == f"# pins\n{roll}/1#family-1\t{roll}/1#family-1;{roll}/5#family-2\n"


def test_level_takes_a_space_of_a_village_or_a_shelfmark():
    book = "r1:Малая Заманиловка/12-3-45 А/1849/marriage"
    assert r1_move.level(book) == "book"
    assert r1_move.level(f"{book}/3") == "record"
    assert r1_move.level(f"{book}/3/groom") == "mention"
    assert r1_move.level("r1:Малая Заманиловка/card/wwi/99-9-999") == "record"
    for wrong in (f"{book} /3", f"{book}/3 ", f"{book}/3/the groom", "r1: Заманиловка/12-3-45/1849/marriage/3",
                  "r1:Заманиловка /12-3-45/1849/marriage/3", "r1:Малая\tЗаманиловка/12-3-45/1849/marriage/3",
                  "r1:Малая\nЗаманиловка/12-3-45/1849/marriage/3"):
        assert r1_move.level(wrong) is None, wrong


def test_r1_move_renumbered_record(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """№ 3 read as № 4: a `moved` for every key that grew from the record — its witness's profile, its document, its
    union (pinned: the pin follows) and the groom's persona, which a pending fold absorbs — persons/*.py and
    union_keys.tsv name the new id; a second run writes the same bytes, and the tree takes each old address to an
    instance it declares."""
    with _keyed(tmp_path) as v:
        _renumber(v)
        assert _move(v, _M3, _M4) == 0
        assert not (v / _FIX).exists()                         # without --write: printed, nothing written
        printed = capsys.readouterr().out
        assert _write(v, _M3, _M4) == 0
        written = (v / _FIX).read_text(encoding="utf-8")
        moves = _moves(written)
        assert moves == sorted([
            (_d(_M3), _d(_M4)),
            (_p(f"{_M3}/groom"), _p(f"{_M4}/groom")),
            (_p(f"{_M3}/witness1"), _p(f"{_M4}/witness1")),
            (_u(f"{_M3}#couple"), _u(f"{_M4}#couple")),
        ])
        assert written.startswith("# ") and all(f"from = {frm}" in printed for frm, _ in moves)
        persons = (v / _PERSONS).read_text(encoding="utf-8")
        assert f'"{_M4}/groom"' in persons and f'"{_M4}/bride"' in persons and f'"{_M3}/' not in persons
        assert "# Фома: жених 1849 года и отец 1850-го." in persons              # the notes kept
        assert (v / _PINS).read_text(encoding="utf-8") == f"# pins\n{_M4}#couple\t{_M4}#couple;{_BIRTHS}/m7#parents\n"
        after = _texts(v)
        assert _write(v, _M3, _M4) == 0
        assert _texts(v) == after
        instances = _instances(v)
        everything = _all_moves(v)
    for old in (_d(_M3), _p(f"{_M3}/witness1"), _u(f"{_M3}#couple")):
        assert _follow(everything, old) in instances, old
    assert _follow(everything, _p(f"{_M3}/groom")) == address.absorbed("geni_profile", f"{_M4}/groom")


def test_r1_move_in_a_village_with_a_space_in_its_name(tmp_path: Path):
    """The village and the marriages' shelfmark with a space (`Малая Заманиловка`, `45 А`): № 3 read as № 4 moves the
    same keys, the folds and the pin follow, and the tree takes each old address to an instance it declares."""
    book = "r1:Малая Заманиловка/12-3-45 А/1849/marriage"
    m3, m4 = f"{book}/3", f"{book}/4"
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        (v / _PINS).parent.mkdir(parents=True, exist_ok=True)
        (v / _PINS).write_text(f"# pins\n{_PIN}", encoding="utf-8")
        spaced(v)
        applied = _state_file(tmp_path / "applied.json", _instances(v))
        _renumber(v)
        assert _write(v, m3, m4, applied) == 0
        moves = _moves((v / _FIX).read_text(encoding="utf-8"))
        assert moves == sorted([
            (_d(m3), _d(m4)),
            (_p(f"{m3}/groom"), _p(f"{m4}/groom")),
            (_p(f"{m3}/witness1"), _p(f"{m4}/witness1")),
            (_u(f"{m3}#couple"), _u(f"{m4}#couple")),
        ])
        assert f'"{m4}/groom"' in (v / _PERSONS).read_text(encoding="utf-8")
        assert f"{m4}#couple\t{m4}#couple;" in (v / _PINS).read_text(encoding="utf-8")
        instances = _instances(v)
        everything = _all_moves(v)
    for old in (_d(m3), _p(f"{m3}/witness1"), _u(f"{m3}#couple")):
        assert _follow(everything, old) in instances, old


def test_r1_move_sex_correction(tmp_path: Path):
    """The birth № 7 read as a boy's is a girl's: `…/birth/m7` → `…/birth/f7`. Its child, godparents and document
    move, and the father's persona, the keeper of a pending fold — whose id `geni.py` names as the keeper — moves to the
    keeper's new id; the union the child's parents fold into (the marriage's) keeps its key, its pin names the new
    source."""
    old, new = f"{_BIRTHS}/m7", f"{_BIRTHS}/f7"
    with _keyed(tmp_path) as v:
        _edit(v / _BIRTHS_FILE, "birth(7, Gender.MALE, 4, 5,\n                       child=person(\"Савва\"),",
              "birth(7, Gender.FEMALE, 4, 5,\n                       child=person(\"Анна\"),")
        assert _write(v, old, new) == 0
        moves = _moves((v / _FIX).read_text(encoding="utf-8"))
        geni = (v / "geni.py").read_text(encoding="utf-8")
        persons = (v / _PERSONS).read_text(encoding="utf-8")
        pins = (v / _PINS).read_text(encoding="utf-8")
        instances = _instances(v)
        everything = _all_moves(v)
    assert moves == sorted([(_d(old), _d(new))] + [(_p(f"{old}/{role}"), _p(f"{new}/{role}"))
                                                   for role in ("child", "father", "godparent1", "godparent2")])
    assert f'keeper="{new}/father"' in geni and f"{old}/" not in geni
    assert f'"{new}/father"' in persons and f'"{new}/mother"' in persons and f"{old}/" not in persons
    assert pins == f"# pins\n{_M3}#couple\t{_M3}#couple;{new}#parents\n"
    assert _follow(everything, _p(f"{old}/father")) == _p("foma_lukich_brjukvin")
    for role in ("child", "godparent1", "godparent2"):
        assert _follow(everything, _p(f"{old}/{role}")) in instances


def test_r1_move_slot_shift(tmp_path: Path):
    """A mention's slot corrected (the book's поручитель is its second): the one profile moves, nothing else."""
    with _keyed(tmp_path) as v:
        _edit(v / _MARRIAGES, "witness1=person(", "witness2=person(")
        persons = (v / _PERSONS).read_text(encoding="utf-8")
        assert _write(v, f"{_M3}/witness1", f"{_M3}/witness2") == 0
        moves = _moves((v / _FIX).read_text(encoding="utf-8"))
        assert (v / _PERSONS).read_text(encoding="utf-8") == persons
    assert moves == [(_p(f"{_M3}/witness1"), _p(f"{_M3}/witness2"))]


def test_r1_move_a_mention_carries_its_own_union():
    """A mention's union (a поручитель's kin, `<record>#<the kin's role>`) is the mention's, and moves with it."""
    old, new = f"{_M3}/relative1", f"{_M3}/relative2"
    assert r1_move.renamed(old, new, f"{_M3}#relative2") == f"{_M3}#relative1"
    assert r1_move.renamed(old, new, new) == old
    assert r1_move.renamed(old, new, f"{_M3}#couple") is None
    assert r1_move.renamed(_M3, _M4, f"{_M4}#couple") == f"{_M3}#couple"
    assert r1_move.renamed(_M3, _M4, f"{_M4}/groom") == f"{_M3}/groom"
    assert r1_move.renamed(_M3, _M4, f"{_BOOK}/40/groom") is None


@pytest.mark.parametrize(("why", "old", "new", "said"), [
    ("res_name", _M3, _M4, "res_name"),
    ("form", "marriage-3", _M4, "не id r1"),
    ("levels", _M3, f"{_M4}/groom", "уровней"),
    ("same", _M4, _M4, "совпадают"),
    ("still", _M3, _M4, "DSL не исправлен"),
    ("absent", _M3, f"{_BOOK}/5", "нет в переводе"),
    ("two_into_one", _M3, _M4, "уже ведёт"),
    ("chain", _M3, _M4, "не сцепить"),
    ("migration", _M3, _M4, "_moved_r1.tf"),
])
def test_r1_move_refuses(tmp_path: Path, capsys: pytest.CaptureFixture[str], why: str, old: str, new: str,
                         said: str):
    with _keyed(tmp_path) as v:
        geni_dir = v / "terraform" / "geni"
        if why != "still":
            _renumber(v)
        if why == "res_name":
            (v / "village.toml").unlink()
        elif why == "two_into_one":
            (geni_dir / "_moved_manual_profiles.tf").write_text(
                f"moved {{\n  from = {_d(f'{_BOOK}/9')}\n  to   = {_d(_M4)}\n}}\n", encoding="utf-8")
        elif why == "chain":
            (geni_dir / "_moved_manual_profiles.tf").write_text(
                f"moved {{\n  from = {_d(_M3)}\n  to   = {_d(f'{_BOOK}/9')}\n}}\n", encoding="utf-8")
        elif why == "migration":
            (geni_dir / "_moved_r1.tf").write_text(
                f"moved {{\n  from = geni_document.x\n  to   = {_d(_M4)}\n}}\n", encoding="utf-8")
        before = _texts(v)
        assert _write(v, old, new) == 1
        assert said in capsys.readouterr().err
        assert _texts(v) == before


def test_r1_move_write_needs_the_state(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`--write` reads the state (`--state`, `terraform state pull`'s JSON): without it, refused, nothing written; a
    state that cannot be read, the same."""
    with _keyed(tmp_path) as v:
        _renumber(v)
        before = _texts(v)
        assert _move(v, _M3, _M4, "--write") == 1
        assert "--state" in capsys.readouterr().err
        assert _move(v, _M3, _M4, "--write", "--state", str(tmp_path / "none.json")) == 1
        assert "none.json" in capsys.readouterr().err
        assert _texts(v) == before


def test_r1_move_a_block_written_is_held_to_the_state_too(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`r1-move 3 4` written, then run again over a state that holds № 4's keys (the block applied since, or written
    over a state out of date): refused, the block named as written already, nothing changed."""
    with _keyed(tmp_path) as v:
        _renumber(v)
        assert _write(v, _M3, _M4) == 0
        four = _state_file(tmp_path / "four.json", _instances(v))
        before = _texts(v)
        capsys.readouterr()
        assert _write(v, _M3, _M4, four) == 1
        assert "уже записан, а его цель в стейте уже есть" in capsys.readouterr().err
        assert _texts(v) == before


_M5 = f"{_BOOK}/5"
_REC4 = """                    marriage(4, 22,
                             groom=person("Тит", "Ерофеевъ", "Сундучковъ"), groom_age=24, groom_marriage_num=1,
                             bride=person("Мавра", "Тихонова"), bride_age=20,
                             witness1=person("Онисим", "Карпов", "Лапоткин"))),
"""
_SAVVA = 'witness1=person("Савва", "Кузьминъ", "Чернилкинъ")'


def _with_record_4(v: Path) -> None:
    """The book's marriage № 4 beside № 3 (its people invented as the book's)."""
    _edit(v / _MARRIAGES, f"{_SAVVA})),\n", f"{_SAVVA}),\n{_REC4}")


def _prune(v: Path, tmp_path: Path, addresses: Iterable[str]) -> None:
    """`verso stale-moved --prune` over a state that holds `addresses`: the applied batches' blocks dropped."""
    from verso.ru.cli import stale_moved
    listed = tmp_path / "state.txt"
    listed.write_text("".join(f"{a}\n" for a in sorted(addresses)), encoding="utf-8")
    assert stale_moved.main(["--village", str(v), "--state-file", str(listed), "--prune"]) == 0


def test_r1_move_refuses_a_shift(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """№ 3 and № 4 both applied, and the book read again: № 4 is № 5, № 3 is № 4. `r1-move 3 4` would move № 3's keys
    into № 4's, which the state holds for № 4's people: Terraform would destroy № 3's, rebrand № 4's with its data and
    create № 5's. Refused, nothing written, the recipe said: one record at a time, from the end whose new id is free —
    № 4 → № 5, applied (its blocks pruned), then № 3 → № 4."""
    with _keyed(tmp_path) as v:
        _with_record_4(v)
        applied = _instances(v)
        assert _p(f"{_M4}/groom") in applied
        state = _state_file(tmp_path / "both.json", applied)
        _edit(v / _MARRIAGES, "marriage(4, 22,", "marriage(5, 22,")
        _renumber(v)
        before = _texts(v)
        capsys.readouterr()
        assert _write(v, _M3, _M4, state) == 1
        err = capsys.readouterr().err
        assert f'{_M4}"]: в стейте уже есть' in err and "по одной записи" in err
        assert _texts(v) == before
        # the recipe: № 4 → № 5 first (№ 3 as it was), applied; then № 3 → № 4
        _edit(v / _MARRIAGES, "marriage(4, 20,", "marriage(3, 20,")
        assert _write(v, _M4, _M5, state) == 0
        after_five = _instances(v)
        _prune(v, tmp_path, after_five)
        _renumber(v)
        assert _write(v, _M3, _M4, _state_file(tmp_path / "five.json", after_five)) == 0
        moves = _moves((v / _FIX).read_text(encoding="utf-8"))
        instances = _instances(v)
    assert (_p(f"{_M3}/witness1"), _p(f"{_M4}/witness1")) in moves
    assert all(_M4 not in frm for frm, _ in moves)                # № 4 → № 5 applied, pruned
    assert _follow(moves, _p(f"{_M3}/witness1")) in instances


def test_r1_move_refuses_into_a_key_a_pending_moved_leaves(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """№ 4 struck (a duplicate) and its keys forgotten — and, before that is applied, № 3 found to be № 4: NEW's keys
    are the `from` of the forget's pending blocks, which Terraform refuses (the moved object still exists). Refused,
    the recipe said; the correction taken back, the forget applied and its blocks pruned, the move is taken."""
    from verso.ru.cli import r1_forget
    with _keyed(tmp_path) as v:
        _with_record_4(v)
        _instances(v)
        _edit(v / _MARRIAGES, _REC4, "")
        _edit(v / _MARRIAGES, f"{_SAVVA}),\n", f"{_SAVVA})),\n")
        keys = [_M4, f"{_M4}/groom", f"{_M4}/bride", f"{_M4}/witness1", f"{_M4}#couple"]
        assert r1_forget.main(["--village", str(v), *keys, "--write"]) == 0
        forgotten = _instances(v)
        _renumber(v)
        before = _texts(v)
        capsys.readouterr()
        assert _write(v, _M3, _M4) == 1
        err = capsys.readouterr().err
        assert f'{_M4}"]: из него ведёт ожидающий moved' in err and "stale-moved --prune" in err
        assert _texts(v) == before
        _edit(v / _MARRIAGES, "marriage(4, 20,", "marriage(3, 20,")      # the correction taken back: applied, pruned
        _prune(v, tmp_path, forgotten)
        _renumber(v)
        assert _write(v, _M3, _M4) == 0
        moves = _moves((v / _FIX).read_text(encoding="utf-8"))
    assert (_p(f"{_M3}/witness1"), _p(f"{_M4}/witness1")) in moves
    assert not any(frm == _p(f"{_M4}/witness1") for frm, _ in moves)


# --- terraform ----------------------------------------------------------------------------------------------------

@pytest.mark.skipif(_TERRAFORM is None or not _PROVIDER,
                    reason="terraform plan needs terraform on PATH and VERSO_TERRAFORM_PROVIDER")
def test_r1_move_plans_no_destroy(tmp_path: Path):
    """`terraform plan -refresh=false` (0.26.8 offline, a fake token, no apply): the keyed tree settled over an invented
    state; № 3 read as № 4 and `r1-move` written, every resource of the record moves to its new key, and only the
    document changes there: its text cites the number (`verso document-sync`'s)."""
    with _keyed(tmp_path / "move") as v:
        geni = v / "terraform" / "geni"
        state = _settle(_workdir(geni, tmp_path / "tf" / "before"))
        _renumber(v)
        assert _write(v, _M3, _M4) == 0
        assert generate_tf.main(["--village", str(v)]) == 0
        after = _workdir(geni, tmp_path / "tf" / "after")
        (after / "terraform.tfstate").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        plan = _plan(after)
    changed = {c["address"]: c for c in plan["resource_changes"] if c["mode"] == "managed"
               and c["change"]["actions"] != ["no-op"]}
    assert {c["previous_address"] for c in plan["resource_changes"] if c.get("previous_address")} == {
        _d(_M3), _p(f"{_M3}/witness1"), _u(f"{_M3}#couple")}
    # Only the document changes: its text cites the number (`verso document-sync`'s), at the address it moved to.
    assert list(changed) == [_d(_M4)] and changed[_d(_M4)]["previous_address"] == _d(_M3)
    assert "text" in changed[_d(_M4)]["change"]["after"]


def test_r1_move_carries_the_records_proposals(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """The proposals about the record and the owner's refusals of them name the new id, and the dry run says so; a
    mention's move, of whom a record's proposals say nothing, touches neither file."""
    sheet, kept = Path("proofsheets") / "sheet" / "proposals.toml", Path("proofsheets") / "kept.toml"
    row = ('schema = "proposals-v1"\nid = "sheet"\nsource = "read again"\n\n[[proposal]]\nid = "day"\n'
           f'record = "{_M3}"   # № 3\nwhy = "clear"\n[[proposal.set]]\npath = "comment"\nwas = "x"\nclear = true\n')
    refused = ('schema = "kept-v1"\n\n[[kept]]\n' f'record = "{_M3}"\n'
               'path = "comment"\nclear = true\nfrom = "sheet/day"\nat = "2027-01-05"\n')
    with _keyed(tmp_path) as v:
        (v / sheet).parent.mkdir(parents=True)
        (v / sheet).write_text(row, encoding="utf-8")
        (v / kept).write_text(refused, encoding="utf-8")
        _renumber(v)
        assert _move(v, _M3, _M4) == 0
        printed = capsys.readouterr().out
        assert "proofsheets/sheet/proposals.toml" in printed and "proofsheets/kept.toml" in printed
        assert (v / sheet).read_text(encoding="utf-8") == row
        assert _write(v, _M3, _M4) == 0
        assert (v / sheet).read_text(encoding="utf-8") == row.replace(_M3, _M4)
        assert (v / kept).read_text(encoding="utf-8") == refused.replace(_M3, _M4)


def test_r1_move_refuses_proposals_it_cannot_carry(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _keyed(tmp_path) as v:
        (v / "proofsheets").mkdir()
        (v / "proofsheets" / "kept.toml").write_text(f'schema = "kept-v1"\nkept = [{{ record = "{_M3}" }}]\n',
                                                     encoding="utf-8")
        _renumber(v)
        before = _texts(v)
        assert _write(v, _M3, _M4) == 1
        assert "kept.toml" in capsys.readouterr().err
        assert _texts(v) == before
