"""`verso stale` on a village keyed by its records' ids (`[geni] addresses = "r1"`): it regenerates the tree into an
empty directory, and a tree regenerated where it stands is what it must find there — whatever `verso generate-tf`
reads beside the files it writes: the hand-written `managed.tf`, the hand batches (`_moved_*.tf`), the pins its last
run carried. The village is the folds' Заманиловка (`tests/ru/folds_fixture.py`, invented)."""
from __future__ import annotations

import subprocess
from pathlib import Path


from tests.test_geni_foreach import _PIN, _rewrite, _zamanilovka
from tests.test_r1_move import _keyed
from tests.test_r1_move import _no_fmt  # noqa: F401 — the fixture, by its name
from verso.core.targets.geni import address
from verso.ru.cli import generate_tf, stale
from verso.ru.targets.geni.translator import foreach

_MANAGED = '''\
locals {
  geni_union_managed = {
    "nil_and_anna_managed#managed" = {
      partners = ["profile-1001", "profile-1002"]
    }
  }
}
'''


def _stale(v: Path, fresh: Path) -> list[str]:
    """What the check says of a tree regenerated where it stands, over a fresh one in the empty `fresh`."""
    tree = v / "terraform" / "geni"
    assert generate_tf.main(["--village", str(v)]) == 0
    assert generate_tf.main(["--village", str(v), "--output-dir", str(fresh)]) == 0
    return stale.tf_stale(str(v), tree, fresh, {p.name for p in tree.glob("*.tf")})


def test_the_unions_of_a_hand_written_managed_tf(tmp_path: Path):
    with _keyed(tmp_path) as v:
        (v / "terraform" / "geni" / "managed.tf").write_text(_MANAGED, encoding="utf-8")
        assert _stale(v, tmp_path / "fresh") == []
        assert "local.geni_union_managed," in (tmp_path / "fresh" / foreach.RESOURCES_FILE).read_text(encoding="utf-8")
        assert not (tmp_path / "fresh" / "managed.tf").exists()


def test_a_hand_batch_the_folds_moves_are_chained_after(tmp_path: Path):
    # A person's id renamed by hand: the fold moves its keeper onto the same profile, so onto the old id's.
    old, new = (address.render("geni_profile", key) for key in ("foma_lukich", "foma_lukich_brjukvin"))
    with _keyed(tmp_path) as v:
        (v / "terraform" / "geni" / "_moved_person_ids.tf").write_text(
            f"moved {{\n  from = {old}\n  to   = {new}\n}}\n", encoding="utf-8")
        assert _stale(v, tmp_path / "fresh") == []
        folds = (tmp_path / "fresh" / "_moved_consolidated_profiles.tf").read_text(encoding="utf-8")
        assert f"to   = {old}" in folds and f"to   = {new}" not in folds
        assert not (tmp_path / "fresh" / "_moved_person_ids.tf").exists()


def test_a_pin_lifted_beside_another(tmp_path: Path):
    # Агафья's pin stays, so a run with no memory of Фома's writes the file too — without his way back.
    both = _PIN.replace('geni("agafija_petrovna_brjukvina",\n',
                        'geni("agafija_petrovna_brjukvina", lifecycle_ignore_changes=["projects"],\n')
    assert both != _PIN
    own = address.pinned("foma_lukich_brjukvin")
    with _zamanilovka(tmp_path, both) as v:
        assert generate_tf.main(["--village", str(v)]) == 0
        _rewrite(v, both.replace('moved=True, lifecycle_ignore_changes=["projects"]', "moved=True"))
        assert _stale(v, tmp_path / "fresh") == []
        assert f"from = {own}" in (tmp_path / "fresh" / foreach.PINNED_MOVED_FILE).read_text(encoding="utf-8")


def test_a_directory_with_no_tf_of_its_own_is_a_fresh_one(tmp_path: Path):
    tree, out = tmp_path / "tree", tmp_path / "out"
    (out / "nested").mkdir(parents=True)
    (out / "README.md").write_text("", encoding="utf-8")
    (out / "nested" / "main.tf").write_text("", encoding="utf-8")
    assert generate_tf.kept_beside(out, tree) == tree
    (out / "main.tf").write_text("", encoding="utf-8")
    assert generate_tf.kept_beside(out, tree) == out


def test_a_hand_written_file_git_does_not_hold_is_named(tmp_path: Path):
    # CI's checkout has no such file, and generates another tree than the one that passes here.
    with _keyed(tmp_path) as v:
        tree = v / "terraform" / "geni"
        subprocess.run(["git", "init", "-q"], cwd=v, check=True)
        for name in ("managed.tf", "_moved_person_ids.tf"):
            (tree / name).write_text("", encoding="utf-8")
        said = stale.uncommitted_inputs(str(v), tree)
        assert [m.removeprefix(f"{v}: ") for m in said] == [
            "_moved_person_ids.tf is read by the generator but NOT committed",
            "managed.tf is read by the generator but NOT committed"]
        subprocess.run(["git", "add", "-A"], cwd=v, check=True)
        assert stale.uncommitted_inputs(str(v), tree) == []
        (v / "village.toml").write_text("schema = 1\n", encoding="utf-8")    # res_name addresses: it reads neither
        assert stale.uncommitted_inputs(str(v), tree, set()) == []
