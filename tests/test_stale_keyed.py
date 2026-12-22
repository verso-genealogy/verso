"""`verso stale` on a village keyed by its records' ids (`[geni] addresses = "r1"`): it regenerates the tree into an
empty directory, and a tree regenerated where it stands is what it must find there — whatever `verso generate-tf`
reads beside the files it writes: the hand-written `managed.tf`, the hand batches (`_moved_*.tf`), the pins its last
run carried. The village is the folds' Заманиловка (`tests/ru/folds_fixture.py`, invented)."""
from __future__ import annotations

from pathlib import Path


from tests.test_geni_foreach import _GENI, _PIN, _rewrite, _zamanilovka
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


def test_a_pin_lifted(tmp_path: Path):
    own = address.pinned("foma_lukich_brjukvin")
    with _zamanilovka(tmp_path, _PIN) as v:
        assert generate_tf.main(["--village", str(v)]) == 0
        _rewrite(v, _GENI)
        assert _stale(v, tmp_path / "fresh") == []                 # the profile carried back, in both
        assert f"from = {own}" in (tmp_path / "fresh" / foreach.PINNED_MOVED_FILE).read_text(encoding="utf-8")
