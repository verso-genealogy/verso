"""`verso r1-forget`: a key gone from the translation let go of, its live resource kept. The village is the folds'
Заманиловка (`tests/ru/folds_fixture.py`, invented: its people, numbers and archive are made up), keyed by its records'
ids, its folds by their mentions, with a second marriage (№ 5) when its tree was written, since removed from the DSL."""
from __future__ import annotations

import json
import re
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.test_geni_foreach import _GENI, _zamanilovka
from tests.test_r1_folds_by_mentions import _without_legacy
from tests.test_r1_migrate import _PROVIDER, _TERRAFORM, _plan, _settle, _workdir
from tests.test_r1_move import (_BIRTHS, _BOOK, _FIX, _M3, _M4, _MARRIAGES, _d, _edit, _keyed, _moves, _p, _texts, _u,
                                _write, spaced)
from tests.test_r1_move import _no_fmt  # noqa: F401 — the fixture, by its name
from verso.core.targets.geni import address
from verso.ru.cli import generate_tf, r1_forget

_REMOVED = re.compile(r"^removed \{\n  from = (?P<frm>.+)\n  lifecycle \{\n    destroy = false\n  \}\n\}$", re.M)


# --- r1-forget ----------------------------------------------------------------------------------------------------

_M5 = f"{_BOOK}/5"
_SECOND = """,
                    marriage(5, 27,
                             groom=person("Нилъ", "Кузьминъ", "Чернилкинъ"), groom_age=25, groom_marriage_num=1,
                             bride=person("Анна", "Петрова"), bride_age=20)"""


@contextmanager
def _second_gone(tmp_path: Path) -> Generator[Path]:
    """Заманиловка with a second marriage (№ 5) when its tree was written, the marriage since removed from the DSL."""
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        _edit(v / _MARRIAGES, '"))),\n)', f'")){_SECOND}),\n)')
        assert generate_tf.main(["--village", str(v)]) == 0
        tree = "".join(p.read_text(encoding="utf-8") for p in sorted((v / "terraform" / "geni").glob("*.tf")))
        assert f'"{_M5}#couple"' in tree and f'"{_M5}/groom"' in tree
        _edit(v / _MARRIAGES, f'")){_SECOND}),\n)', '"))),\n)')
        yield v


def _forget(v: Path, *more: str) -> int:
    return r1_forget.main(["--village", str(v), *more])


def test_r1_forget_union_and_document(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A record gone from the DSL: its union, its document and its people's profiles, each moved out to a label of
    its own and removed with `destroy = false` (Terraform takes no `removed` of an instance key)."""
    keys = {"geni_union": f"{_M5}#couple", "geni_document": _M5}
    profiles = [f"{_M5}/groom", f"{_M5}/bride"]
    with _second_gone(tmp_path) as v:
        assert _forget(v, *keys.values(), *profiles) == 0
        assert not (v / _FIX).exists()
        printed = capsys.readouterr().out
        assert _forget(v, *keys.values(), *profiles, "--write") == 0
        text = (v / _FIX).read_text(encoding="utf-8")
        after = _texts(v)
        assert _forget(v, keys["geni_union"], "--write") == 0           # forgotten already: the same bytes
        assert _texts(v) == after
        assert generate_tf.main(["--village", str(v)]) == 0
    pairs = sorted([(address.render(rtype, key), address.absorbed(rtype, key)) for rtype, key in keys.items()]
                   + [(_p(key), address.absorbed("geni_profile", key)) for key in profiles])
    assert _moves(text) == pairs
    assert [m["frm"] for m in _REMOVED.finditer(text)] == sorted(to for _, to in pairs)
    assert all(f"from = {frm}" in printed for frm, _ in pairs)


def test_r1_forget_reads_the_type_from_the_key():
    assert r1_forget.resource_type(f"{_M5}#couple") == "geni_union"
    assert r1_forget.resource_type(f"{_M5}#relative2") == "geni_union"
    assert r1_forget.resource_type("r1:Заманиловка/card/wwi/99-9-999#scan-2") == "geni_document"
    assert r1_forget.resource_type(_M5) == r1_forget.resource_type(_BOOK) == "geni_document"
    assert r1_forget.resource_type(f"{_M5}/groom") == "geni_profile"
    assert r1_forget.resource_type("r1:Заманиловка/12-3-47/1850/household/4/head") == "geni_profile"
    assert r1_forget.resource_type("foma_lukich_brjukvin") == "geni_profile"
    for wrong in ("foma lukich", f"{_M5}#", f"{_M5}/groom#couple", "r1:Заманиловка", f"{_M5}/groom/x"):
        assert r1_forget.resource_type(wrong) is None, wrong


def test_r1_forget_in_a_village_with_a_space_in_its_name(tmp_path: Path):
    gone = "r1:Малая Заманиловка/12-3-45 А/1849/marriage/5"
    keys = {"geni_union": f"{gone}#couple", "geni_document": gone, "geni_profile": f"{gone}/groom"}
    with _second_gone(tmp_path) as v:
        spaced(v)
        assert _forget(v, *keys.values(), "--write") == 0
        text = (v / _FIX).read_text(encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
    pairs = sorted((address.render(rtype, key), address.absorbed(rtype, key)) for rtype, key in keys.items())
    assert _moves(text) == pairs
    assert [m["frm"] for m in _REMOVED.finditer(text)] == sorted(to for _, to in pairs)


@pytest.mark.parametrize(("why", "key", "said"), [
    ("res_name", f"{_M5}#couple", "res_name"),
    ("present", f"{_M3}#couple", "ещё в переводе"),
    ("present_document", _M3, "ещё в переводе"),
    ("present_person", "foma_lukich_brjukvin", "ещё в переводе"),
    ("present_folded", f"{_M3}/groom", "ещё в переводе"),
    ("form", "foma lukich", "не ключ"),
    ("moved", f"{_M5}#couple", "не сцепить"),
])
def test_r1_forget_refuses(tmp_path: Path, capsys: pytest.CaptureFixture[str], why: str, key: str, said: str):
    with _second_gone(tmp_path) as v:
        if why == "res_name":
            (v / "village.toml").unlink()
        elif why == "moved":
            (v / _FIX).write_text(f"moved {{\n  from = {_u(key)}\n  to   = {_u(f'{_M4}#couple')}\n}}\n",
                                  encoding="utf-8")
        before = _texts(v)
        assert _forget(v, key, "--write") == 1
        assert said in capsys.readouterr().err
        assert _texts(v) == before


def test_r1_forget_beside_a_move(tmp_path: Path):
    """A key forgotten before stays forgotten beside a move, both in the one file."""
    with _keyed(tmp_path) as v:
        _edit(v / _MARRIAGES, "witness1=person(", "witness2=person(")
        gone = f"{_BIRTHS}/m9/child"
        assert r1_forget.main(["--village", str(v), gone, "--write"]) == 0
        assert _write(v, f"{_M3}/witness1", f"{_M3}/witness2") == 0
        text = (v / _FIX).read_text(encoding="utf-8")
    assert (_p(f"{_M3}/witness1"), _p(f"{_M3}/witness2")) in _moves(text)
    assert (_p(gone), address.absorbed("geni_profile", gone)) in _moves(text)
    assert [m["frm"] for m in _REMOVED.finditer(text)] == [address.absorbed("geni_profile", gone)]


# --- terraform ----------------------------------------------------------------------------------------------------

@pytest.mark.skipif(_TERRAFORM is None or not _PROVIDER,
                    reason="terraform plan needs terraform on PATH and VERSO_TERRAFORM_PROVIDER")
def test_r1_forget_plans_no_destroy(tmp_path: Path):
    """`terraform plan -refresh=false` (0.26.8 offline, a fake token, no apply): the tree of № 5 settled over an
    invented state; the marriage gone and `r1-forget` written for its keys, nothing is destroyed or created — its four
    resources are moved out and forgotten."""
    with _second_gone(tmp_path / "forget") as v:
        geni = v / "terraform" / "geni"
        state = _settle(_workdir(geni, tmp_path / "tf" / "five"))     # the tree of № 5, as it stood
        gone = [f"{_M5}#couple", _M5, f"{_M5}/groom", f"{_M5}/bride"]
        assert r1_forget.main(["--village", str(v), *gone, "--write"]) == 0
        assert generate_tf.main(["--village", str(v)]) == 0
        after = _workdir(geni, tmp_path / "tf" / "forgotten")
        (after / "terraform.tfstate").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        plan = _plan(after)
    actions = [c["change"]["actions"] for c in plan["resource_changes"] if c["mode"] == "managed"]
    assert not any("delete" in a or "create" in a for a in actions), actions
    assert sorted(c["previous_address"] for c in plan["resource_changes"] if c.get("previous_address")) == sorted(
        [_u(f"{_M5}#couple"), _d(_M5), _p(f"{_M5}/groom"), _p(f"{_M5}/bride")])
    assert sum(1 for a in actions if a == ["forget"]) == 4
