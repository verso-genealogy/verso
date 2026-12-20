"""`verso stale-moved` on a village keyed by its records' ids (`[geni] addresses = "r1"`): the folds' state blocks it
holds to the state are the keyed tree's (`verso generate-tf`'s), the state's addresses read keyed; the hand batches
(`_moved_r1.tf`, `_moved_r1_fix.tf`, `_moved_person_ids.tf`) are inert block by block; `--prune` pins the unions of
several sources the state holds. The village is the folds' Заманиловка (`tests/ru/folds_fixture.py`, invented: its
people, numbers and archive are made up), its folds by their mentions."""
from __future__ import annotations

import json
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.test_geni_foreach import _BLOCKS, _FATHER, _GENI, _GROOM, _MOVED_FILE, _zamanilovka
from tests.test_r1_folds_by_mentions import _without_legacy
from tests.test_r1_move import _BIRTHS, _M3, _texts
from tests.test_r1_move import _no_fmt  # noqa: F401 — the fixture, by its name
from verso.core.targets.geni import address
from verso.ru.cli import generate_tf
from verso.ru.cli import stale_moved

_GENI_DIR = Path("terraform") / "geni"
_FOMA = "foma_lukich_brjukvin"
_COUPLE = f"{_M3}#couple"
_PARENTS = f"{_BIRTHS}/m7#parents"


def _p(key: str) -> str:
    return address.render("geni_profile", key)


def _u(key: str) -> str:
    return address.render("geni_union", key)


@contextmanager
def _keyed(tmp_path: Path) -> Generator[Path]:
    """Заманиловка keyed, folding by its mentions (Фома's fold pending, its keeper the father's mention), its tree
    written."""
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        assert generate_tf.main(["--village", str(v)]) == 0
        yield v


def _tree_keys(v: Path, rtype: str) -> list[str]:
    """Every key the tree declares of a type: the state after an apply."""
    from verso.ru.cli.r1_migrate import keyed_tree
    built, refused = keyed_tree(v)
    assert built is not None, refused
    return [key for _, t, _, key in built.keys.declared() if t == rtype]


def _state(tmp_path: Path, addresses: Iterable[str]) -> Path:
    """A `terraform state list` dump, a data source among its lines."""
    path = tmp_path / "state.txt"
    path.write_text("data.geni_project.zamanilovka\n" + "".join(f"{a}\n" for a in addresses), encoding="utf-8")
    return path


def _applied(v: Path) -> list[str]:
    """The state once the tree is applied: every profile, union and document it declares under its key."""
    return [address.render(rtype, key) for rtype in ("geni_profile", "geni_union", "geni_document")
            for key in _tree_keys(v, rtype)]


def _run(v: Path, state: Path, *more: str) -> int:
    return stale_moved.main(["--village", str(v), "--state-file", str(state), *more])


def test_r1_state_keeps_keys_apart():
    """A keyed state's addresses are read whole: two instances of `geni_profile.p` are two, not one `p`; a data
    source, a module's resource, a line of no address are none; a key Terraform prints with Go's escapes is read back."""
    read = stale_moved.state_addresses([
        'geni_profile.p["a"]', 'geni_profile.p["b"]', "geni_profile.absorbed_0123456789ab", 'geni_union.u["c#couple"]',
        "data.geni_profile.x", 'module.m.geni_profile.p["d"]', "", 'geni_document.d["r1:x\\u00a0y"]'])
    assert read == {'geni_profile.p["a"]', 'geni_profile.p["b"]', "geni_profile.absorbed_0123456789ab",
                    'geni_union.u["c#couple"]', 'geni_document.d["r1:x\u00a0y"]'}


def test_prune_r1_clears_moved_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Фома's fold pending — the father's and the groom's profiles still in the state under their mentions' keys: it is
    load-bearing, and `--prune` leaves it. Applied — the state holds his profile under his id alone —: inert, and
    `--prune` takes moved= and keeper= off his `geni(…)`; the tree then translates (a fold no longer pending needs no
    keeper) and writes none of his blocks."""
    with _keyed(tmp_path) as v:
        applied = [a for a in _applied(v) if a != _p(_FOMA) and a != _u(_COUPLE)]   # the union: its pin's test
        pending = _state(tmp_path, [*applied, _p(_FATHER), _p(_GROOM)])
        assert _run(v, pending) == 0
        out = capsys.readouterr().out
        assert _FOMA in out and _p(_FATHER) in out
        before = _texts(v)
        assert _run(v, pending, "--prune") == 0
        assert _texts(v) == before
        capsys.readouterr()
        state = _state(tmp_path, [*applied, _p(_FOMA)])
        assert _run(v, state, "--json") == 0
        report = json.loads(capsys.readouterr().out)
        assert [e["canonical"] for e in report["inert"]] == [_FOMA] and report["live"] == []
        assert report["inert"][0]["addresses"][0] == _p(_FATHER)
        assert _run(v, state, "--strict") == 1
        assert _run(v, state, "--prune") == 0
        geni = (v / "geni.py").read_text(encoding="utf-8")
        assert 'geni("foma_lukich_brjukvin",\n     # Проект держит Geni.' in geni and "keeper=" not in geni
        assert generate_tf.main(["--village", str(v)]) == 0
        tree = (v / _GENI_DIR / _MOVED_FILE).read_text(encoding="utf-8")
        assert _BLOCKS.search(tree) is None
        assert _run(v, state, "--prune") == 0
        assert "нечего" in capsys.readouterr().out


_FIX = ('# GENERATED by verso r1-move and verso r1-forget — keys carried to corrected ids, keys gone let go of. '
        'DO NOT EDIT.\n\n'
        f'moved {{\n  from = {_p("r1:Заманиловка/12-3-45/1849/marriage/9/groom")}\n'
        f'  to   = {_p("r1:Заманиловка/12-3-45/1849/marriage/8/groom")}\n}}\n\n'
        f'moved {{\n  from = {_u("r1:Заманиловка/12-3-45/1849/marriage/5#couple")}\n'
        f'  to   = {address.absorbed("geni_union", "r1:Заманиловка/12-3-45/1849/marriage/5#couple")}\n}}\n\n'
        f'removed {{\n  from = {address.absorbed("geni_union", "r1:Заманиловка/12-3-45/1849/marriage/5#couple")}\n'
        '  lifecycle {\n    destroy = false\n  }\n}\n')
_GONE = f'moved {{\n  from = {_u("r1:Заманиловка/12-3-45/1849/marriage/5#couple")}'
_PERSON_IDS = ("# GENERATED by verso folds-repin — a person's id renamed, its profile's key moved. DO NOT EDIT.\n\n"
               f'moved {{\n  from = {_p("agafija_brjukvina")}\n  to   = {_p("agafija_petrovna_brjukvina")}\n}}\n')
_BATCH = ("# GENERATED by verso r1-migrate — the state's labels to the records' ids. DO NOT EDIT.\n\n"
          f'moved {{\n  from = geni_profile._1849_01_20_x_mk_marriages_3_witness_1\n  to   = {_p(_GROOM)}\n}}\n\n'
          f'moved {{\n  from = geni_union.x_and_y_m3_1849\n  to   = {_u(_COUPLE)}\n}}\n')


def test_prune_r1_drops_the_inert_blocks_of_the_hand_batches(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A batch's block is inert once its `moved`'s source has left the state (an absorbed pair: its label too):
    a plain run lists them; `--prune` drops them, a file emptied is deleted, one with a block still load-bearing
    keeps it — and the way back and the map the migration wrote are never touched."""
    with _keyed(tmp_path) as v:
        geni_dir = v / _GENI_DIR
        (geni_dir / "_moved_r1_fix.tf").write_text(_FIX, encoding="utf-8")
        (geni_dir / "_moved_person_ids.tf").write_text(_PERSON_IDS, encoding="utf-8")
        (geni_dir / "_moved_r1.tf").write_text(_BATCH, encoding="utf-8")
        (geni_dir / "_moved_r1_reverse.tf.off").write_text("# the way back\n", encoding="utf-8")
        (geni_dir / "r1-map.tsv").write_text("a\tb\n", encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        kept = {name: (geni_dir / name).read_bytes() for name in ("_moved_r1_reverse.tf.off", "r1-map.tsv")}
        # The union r1-forget let go of is still in the state under its key; the rest has landed.
        state = _state(tmp_path, [*_applied(v), _u("r1:Заманиловка/12-3-45/1849/marriage/5#couple")])
        before = _texts(v)
        assert _run(v, state) == 0
        out = capsys.readouterr().out
        assert "_moved_r1.tf" in out and "_moved_person_ids.tf" in out and "_moved_r1_fix.tf" in out
        assert "marriage/9/groom" in out and "marriage/5#couple" not in out
        assert _texts(v) == before
        assert _run(v, state, "--prune") == 0
        assert not (geni_dir / "_moved_r1.tf").exists() and not (geni_dir / "_moved_person_ids.tf").exists()
        fix = (geni_dir / "_moved_r1_fix.tf").read_text(encoding="utf-8")
        assert "marriage/9/groom" not in fix and _GONE in fix and "removed {" in fix
        assert {name: (geni_dir / name).read_bytes() for name in kept} == kept
        assert generate_tf.main(["--village", str(v)]) == 0
        # The union let go of has left the state too: the file empties, and goes.
        assert _run(v, _state(tmp_path, _applied(v)), "--prune") == 0
        assert not (geni_dir / "_moved_r1_fix.tf").exists()
        assert {name: (geni_dir / name).read_bytes() for name in kept} == kept


def test_prune_writes_union_keys(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """The union of Фома and Агафья is built from two sources (the marriage's couple and the birth's parents) and keyed
    by the smaller: a source joining it later with a smaller key would move it. Once the state holds it, `--prune` pins
    it in `union_keys.tsv` (a plain run says it would); a pin already there wins."""
    pins = Path("terraform") / "geni" / "union_keys.tsv"
    line = f"{_COUPLE}\t{_COUPLE};{_PARENTS}\n"
    with _keyed(tmp_path) as v:
        unapplied = _state(tmp_path, [a for a in _applied(v) if a != _u(_COUPLE)])
        assert _run(v, unapplied, "--prune") == 0
        assert not (v / pins).exists()
        state = _state(tmp_path, _applied(v))
        assert _run(v, state) == 0
        assert line.strip() in capsys.readouterr().out
        assert not (v / pins).exists()
        assert _run(v, state, "--prune") == 0
        text = (v / pins).read_text(encoding="utf-8")
        assert text.endswith(line) and text.startswith("# ")
        assert generate_tf.main(["--village", str(v)]) == 0
        assert _run(v, state, "--prune") == 0
        assert (v / pins).read_text(encoding="utf-8") == text
        held = f"# by hand\n{_COUPLE}\t{_COUPLE};{_PARENTS};r1:Заманиловка/12-3-45/1849/marriage/9#couple\n"
        (v / pins).write_text(held, encoding="utf-8")
        assert _run(v, state, "--prune") == 0
        assert (v / pins).read_text(encoding="utf-8") == held


def test_r1_a_tree_that_cannot_be_built_is_said(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _keyed(tmp_path) as v:
        (v / "geni.py").write_text(_without_legacy(_GENI, keeper=None), encoding="utf-8")
        assert _run(v, _state(tmp_path, [])) == 2
    assert "foma_lukich_brjukvin: moved=True без keeper" in capsys.readouterr().err
