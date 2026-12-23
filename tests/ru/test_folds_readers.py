"""`verso merge-plan` and FKN001 (`verso lint-kin`) on a village that writes its folds in `persons/` and `geni.py`:
they read the folds as the translator reads them, where there is no `generate_config_names.py` any more."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tests.ru.folds_fixture import RU, village
from verso.core.targets.geni import address
from verso.ru.consolidation import merge_plan as mp
from verso.ru.familio.lint_kin import lint_file, main as lint_kin

GROOM = "_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom"


def test_merge_plan_reads_model(tmp_path: Path) -> None:
    """The move list of the folds is the old config's: the same records folded into the same canonicals."""
    with village(tmp_path / "new") as v:
        assert not (v / "generate_config_names.py").exists()
        folds = mp.load_move_list(v)
        old = mp.load_move_list(v, RU / "legacy" / "generate_config_names.py")
    assert folds and folds == old
    assert folds[GROOM] == "foma_lukich_brjukvin"


def test_merge_plan_runs_on_a_folds_village(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with village(tmp_path / "new") as v:
        (v / "_plan.json").write_text(json.dumps({"resource_changes": []}), encoding="utf-8")
        assert mp.main(["--village", str(v), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["merges"] == []


def test_merge_plan_reads_a_village_with_no_consolidation_as_folding_nothing(tmp_path: Path) -> None:
    """As the translator reads it: no folds and no config, no fold."""
    with village(tmp_path / "bare", new=False) as v:
        assert mp.load_move_list(v) == {}
    with pytest.raises(SystemExit, match="cannot load"):
        mp.load_move_list(tmp_path, tmp_path / "missing.py")


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root, check=True,
                   capture_output=True)


def test_history_reads_the_geni_layer(tmp_path: Path) -> None:
    """A key a `geni()` call declared, then dropped: its `legacy` records, from the revision before."""
    v = tmp_path / "village"
    v.mkdir()
    _git(tmp_path, "init", "-q")
    (v / "geni.py").write_text('geni("old_key", legacy=["r1", "r2"])\n', encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "add")
    (v / "geni.py").write_text('geni("new_key", legacy=["r1", "r2"])\n', encoding="utf-8")
    _git(tmp_path, "commit", "-qam", "dissolve")
    found = mp.declared_in_history(v / "generate_config_names.py", "old_key")
    assert found is not None and found[0] == ["r1", "r2"] and found[1].endswith("^")
    assert mp.declared_in_history(v / "generate_config_names.py", "new_key") == (["r1", "r2"], "HEAD")
    assert mp.declared_in_history(v / "generate_config_names.py", "never_there") is None


def test_history_reaches_past_the_codemod(tmp_path: Path) -> None:
    """A key the old config declared and the folds never did: found in the config's history, the file gone."""
    v = tmp_path / "village"
    v.mkdir()
    _git(tmp_path, "init", "-q")
    (v / "generate_config_names.py").write_text(
        "profiles_to_consolidate = {'old_key': {'profile_names': ['r1', 'r2']}}\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "config")
    (v / "generate_config_names.py").unlink()
    (v / "geni.py").write_text('geni("new_key", legacy=["r3"])\n', encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "codemod")
    found = mp.declared_in_history(v / "generate_config_names.py", "old_key")
    assert found is not None and found[0] == ["r1", "r2"] and found[1].endswith("^")


def test_legacy_in_reads_geni_without_running_it() -> None:
    source = ('from nowhere import geni\n'
              'geni("a", legacy=["x", "y"], keeper="x")\n'
              'geni("b")\n')
    assert mp.legacy_in(source, "a") == ["x", "y"]
    assert mp.legacy_in(source, "b") is None
    assert mp.legacy_in(source, "c") is None
    assert mp.legacy_in("geni(", "a") is None


def _kin(v: Path, keys: list[str]) -> Path:
    path = v / "familio_kin.py"
    path.write_text("KIN: dict[str, str | None] = {\n" + "".join(f"    {k!r}: None,\n" for k in keys) + "}\n",
                    encoding="utf-8")
    return path


def test_fkn001_reads_the_folds(tmp_path: Path) -> None:
    """A KIN key that is a record a `geni()` call folds: FKN001 names its canonical — with no config to parse."""
    with village(tmp_path / "new") as v:
        findings = lint_file(_kin(v, [GROOM, "foma_lukich_brjukvin", "agafija_petrovna_brjukvina"]))
    assert [(f.code, f.line) for f in findings] == [("FKN001", 2)]
    assert "'foma_lukich_brjukvin'" in findings[0].message


R1 = 'schema = 1\n[geni]\naddresses = "r1"\n'


def test_readers_of_the_move_list_in_a_keyed_village(tmp_path: Path) -> None:
    """A village addressed by its records' ids folds by its persons' mentions as it translates; a reader that does not
    translate reads the folds by `legacy`, as before the switch: FKN001 by that alone, `verso merge-plan` by what a
    keyed plan calls a profile too, its mention's id and the absorbed name made of it."""
    with village(tmp_path / "new") as v:
        res_names = mp.load_move_list(v)
        (v / "village.toml").write_text(R1, encoding="utf-8")
        keyed = mp.load_move_list(v)
        assert {name: keyed[name] for name in res_names} == res_names
        more = keyed.keys() - res_names.keys()
        ids = {name for name in more if name.startswith("r1:")}
        assert ids and more - ids == {address.loose_name(address.absorbed("geni_profile", id_)) for id_ in ids}
        findings = lint_file(_kin(v, [GROOM, "foma_lukich_brjukvin"]))
    assert [(f.code, f.line) for f in findings] == [("FKN001", 2)]


def test_fkn001_on_the_old_config_is_as_before(tmp_path: Path) -> None:
    """A village with the old config: its literal `profile_move_list`, as before the folds — the fixture writes it by
    a loop, so nothing literal folds; a literal entry does."""
    with village(tmp_path / "old", legacy=True, new=False) as v:
        assert lint_file(_kin(v, [GROOM])) == []
        config = v / "generate_config_names.py"
        config.write_text(config.read_text(encoding="utf-8").replace(
            "profile_move_list = {}", f'profile_move_list = {{"{GROOM}": "foma_lukich_brjukvin"}}'), encoding="utf-8")
        assert [f.code for f in lint_file(_kin(v, [GROOM]))] == ["FKN001"]


def test_history_falls_through_a_geni_call_without_legacy(tmp_path: Path) -> None:
    """`geni(key)` with no `legacy=` names no records: the old config's history still may."""
    v = tmp_path / "village"
    v.mkdir()
    _git(tmp_path, "init", "-q")
    (v / "generate_config_names.py").write_text(
        "profiles_to_consolidate = {'k': {'profile_names': ['r1']}}\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "config")
    (v / "generate_config_names.py").unlink()
    (v / "geni.py").write_text('geni("k", moved=True)\n', encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "codemod")
    found = mp.declared_in_history(v / "generate_config_names.py", "k")
    assert found is not None and found[0] == ["r1"]
    elsewhere = tmp_path / "elsewhere.py"
    found = mp.declared_in_history(elsewhere, "k", layer=v / "geni.py")
    assert found is None                                      # `geni("k")` names none, and `elsewhere` has no history


def test_merge_plan_refuses_a_village_that_is_no_directory(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="no village at"):
        mp.load_move_list(tmp_path / "Нигде")


def test_merge_plan_says_when_the_folds_do_not_load(tmp_path: Path) -> None:
    with village(tmp_path / "new") as v:
        (v / "persons" / "broken.py").write_text("person(\n", encoding="utf-8")
        with pytest.raises(SystemExit, match="cannot load"):
            mp.load_move_list(v)


def test_lint_kin_says_when_the_folds_do_not_load(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with village(tmp_path / "new") as v:
        (v / "persons" / "broken.py").write_text("person(\n", encoding="utf-8")
        assert lint_kin(["lint-kin", str(_kin(v, [GROOM]))]) == 2
    assert "lint-kin:" in capsys.readouterr().err
