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
from tests.test_r1_move import _BIRTHS, _BIRTHS_FILE, _BOOK, _M3, _M4, _MARRIAGES, _all_moves, _d, _edit, _follow
from tests.test_r1_move import _instances, _moves, _texts, _write
from tests.test_r1_move import _FIX as _FIX_FILE
from tests.test_r1_move import _keyed as _moving
from tests.test_r1_move import _state_file as _state_json
from tests.test_r1_move import _no_fmt  # noqa: F401 — the fixture, by its name
from verso.core.targets.geni import address
from verso.ru.cli import generate_tf
from verso.ru.cli import stale_moved
from verso.ru.folds import slugs

_GENI_DIR = Path("terraform") / "geni"
_FOMA = "foma_lukich_brjukvin"
_COUPLE = f"{_M3}#couple"
_PARENTS = f"{_BIRTHS}/m7#parents"
_PERSON_IDS_FILE = _GENI_DIR / "_moved_person_ids.tf"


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


# --- what the state reaches ---------------------------------------------------------------------------------------

def _pending(v: Path) -> set[str]:
    """The state of Заманиловка's tree applied but Фома's fold: his profiles still at the father's and the groom's keys."""
    return (_instances(v) - {_p(_FOMA)}) | {_p(f"{_BIRTHS}/m7/father"), _p(f"{_M3}/groom")}


def test_prune_r1_keeps_a_fold_a_pending_move_reaches(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Фома's fold pending, and two corrections written before the apply (№ 3 is № 4; the birth № 7 is a girl's: the
    fold's keeper moves `…/m7/father` → `…/f7/father`). The fold's own addresses are not in the state — its keeper's is
    reached from it through `_moved_r1_fix.tf` —: it is load-bearing, and `--prune` leaves it and the batch; every
    address of the state still lands on an instance the tree declares, or on the label an absorbed source is let go
    of at."""
    old, new = f"{_BIRTHS}/m7", f"{_BIRTHS}/f7"
    with _moving(tmp_path) as v:
        state = _pending(v)
        written = _state_json(tmp_path / "pending.json", state)
        _edit(v / _MARRIAGES, "marriage(3, 20,", "marriage(4, 20,")
        _edit(v / "geni.py", "agafija_petrovna_m3_1849", "agafija_petrovna_m4_1849")
        assert _write(v, _M3, _M4, written) == 0
        _edit(v / _BIRTHS_FILE, "birth(7, Gender.MALE, 4, 5,\n                       child=person(\"Савва\"),",
              "birth(7, Gender.FEMALE, 4, 5,\n                       child=person(\"Анна\"),")
        assert _write(v, old, new, written) == 0
        before = _texts(v)
        capsys.readouterr()
        assert _run(v, _state(tmp_path, sorted(state)), "--prune") == 0
        assert _FOMA in capsys.readouterr().out
        assert _texts(v) == before
        instances = _instances(v)
        everything = _all_moves(v)
    for at in sorted(state):                    # an absorbed source let go of (`removed`, its Geni profile kept)
        landing = _follow(everything, at)
        assert landing in instances or address.parse(landing).form == "absorbed", at


def test_prune_r1_keeps_a_chain_the_state_reaches(tmp_path: Path):
    """`r1-move 3 4`, and before the apply `r1-move 4 5`: the state holds № 3's keys, and the `4 → 5` links lead on from
    the `3 → 4` ones. None is inert though their `from` is not in the state: `--prune` keeps them all, and № 3's
    document lands on № 5's."""
    m5 = f"{_BOOK}/5"
    with _moving(tmp_path) as v:
        state = _pending(v)
        written = _state_json(tmp_path / "pending.json", state)
        _edit(v / _MARRIAGES, "marriage(3, 20,", "marriage(4, 20,")
        _edit(v / "geni.py", "agafija_petrovna_m3_1849", "agafija_petrovna_m4_1849")
        assert _write(v, _M3, _M4, written) == 0
        _edit(v / _MARRIAGES, "marriage(4, 20,", "marriage(5, 20,")
        _edit(v / "geni.py", "agafija_petrovna_m4_1849", "agafija_petrovna_m5_1849")
        assert _write(v, _M4, m5, written) == 0
        before = _moves((v / _FIX_FILE).read_text(encoding="utf-8"))
        assert (_d(_M4), _d(m5)) in before
        assert _run(v, _state(tmp_path, sorted(state)), "--prune") == 0
        after = _moves((v / _FIX_FILE).read_text(encoding="utf-8"))
        instances = _instances(v)
        everything = _all_moves(v)
    assert after == before
    assert _follow(everything, _d(_M3)) == _d(m5) and _d(m5) in instances


def test_prune_r1_keeps_two_renames_the_state_reaches(tmp_path: Path):
    """A person's id renamed twice before an apply (A → B, B → C): the state holds A, and B → C leads on from A → B.
    `--prune` keeps both; A lands on C. Applied — the state holds C —, both go."""
    with _moving(tmp_path) as v:
        state = _pending(v)
        assert _p("ignatij_brjukvin") in state
        written = str(_state_json(tmp_path / "pending.json", state))
        for rename in ("ignatij_brjukvin=ignatij_brjukvin_st", "ignatij_brjukvin_st=ignatij_brjukvin_old"):
            assert slugs.main(["--village", str(v), "--person", rename, "--state", written, "--yes"]) == 0
        before = _moves((v / _PERSON_IDS_FILE).read_text(encoding="utf-8"))
        assert len(before) == 2
        assert _run(v, _state(tmp_path, sorted(state)), "--prune") == 0
        assert _moves((v / _PERSON_IDS_FILE).read_text(encoding="utf-8")) == before
        instances = _instances(v)
        assert _follow(_all_moves(v), _p("ignatij_brjukvin")) == _p("ignatij_brjukvin_old") in instances
        assert _run(v, _state(tmp_path, sorted(instances)), "--prune") == 0
        assert not (v / _PERSON_IDS_FILE).exists()


def test_prune_r1_follows_a_hand_file_it_never_rewrites(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A `_moved_manual_profiles.tf` written by hand (the file the keyed tree's own header points at) carries the
    witness's live profile from an older address to its key, and `r1-move 3 4` carries that key on. The state reaches
    the fix's link through the hand file: `--prune` keeps it, and the witness lands on № 4's. The hand file is read for
    reach alone: once applied, its block is inert, and it stays as written."""
    manual = _GENI_DIR / "_moved_manual_profiles.tf"
    older = _p("zz_hand_old")
    with _moving(tmp_path) as v:
        applied = _instances(v)
        w3, w4 = _p(f"{_M3}/witness1"), _p(f"{_M4}/witness1")
        hand = f"# by hand\nmoved {{\n  from = {older}\n  to   = {w3}\n}}\n"
        (v / manual).write_text(hand, encoding="utf-8")
        state = (applied - {w3}) | {older}
        assert generate_tf.main(["--village", str(v)]) == 0
        _edit(v / _MARRIAGES, "marriage(3, 20,", "marriage(4, 20,")
        _edit(v / "geni.py", "agafija_petrovna_m3_1849", "agafija_petrovna_m4_1849")
        assert _write(v, _M3, _M4, _state_json(tmp_path / "s.json", state)) == 0
        before = _moves((v / _FIX_FILE).read_text(encoding="utf-8"))
        assert (w3, w4) in before
        assert _run(v, _state(tmp_path, sorted(state)), "--prune") == 0
        assert (w3, w4) in _moves((v / _FIX_FILE).read_text(encoding="utf-8"))
        instances = _instances(v)
        assert _follow(_all_moves(v), older) == w4 and w4 in instances
        capsys.readouterr()
        landed = _state(tmp_path, sorted(instances))
        assert _run(v, landed) == 0
        assert "_moved_manual_profiles.tf" not in capsys.readouterr().out
        assert _run(v, landed, "--prune") == 0
        assert (v / manual).read_text(encoding="utf-8") == hand
