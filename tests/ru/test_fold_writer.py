"""The consolidation tools' writers on a village that writes its folds (`persons/`, `geni.py`): what
`verso.ru.consolidation.fold_writer` writes loads, passes `folds-check --translate`, and folds what the old config's
entry would have folded."""
from __future__ import annotations

import ast
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.ru.folds_fixture import RU, village
from verso.core.pipeline.config import consolidation_state_blocks, village_config
from verso.ru.consolidation import fold_writer as fw
from verso.ru.folds.check import findings

WITNESS = "_1849_01_20_savva_kuzmich_chernilkin_mk_marriages_3_witness_1"
GODPARENT = "_1850_03_04_savva_kuzmich_chernilkin_mk_births_7_god_parent_1"
NIL = "_1850_00_00_nil_ignatevich_brjukvin_rs_4_1_family_member"
FOMA_RS = "_1850_00_00_foma_ignatevich_brjukvin_rs_4_2_family_member"
ANNA = "_1850_03_04_anna_ivanovna_brjukvina_mk_births_7_god_parent_2"
CHILD = "_1850_03_04_savva_fomich_brjukvin_mk_births_7_child"
GROOM = "_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom"
HEAD = "_1850_00_00_unknown_rs_4_not_recorded_head_of_family"


def clean(v: Path) -> None:
    errors, _ = findings(v, translate=True)
    assert [str(e) for e in errors] == []


def moves(v: Path) -> dict[str, str]:
    from verso.ru.pipeline.translate import make_consolidation
    return {k: c for k, c in make_consolidation(village_config(v)).profile_move_list.items() if k != c}


def blocks(v: Path, key: str) -> list[tuple[str, str]]:
    return [(b.kind, b.frm) for b in consolidation_state_blocks(village_config(v)) if b.canonical == key]


def add(v: Path, rel: str, src: str) -> None:
    path = v / rel
    path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n\n" + src + "\n", encoding="utf-8")


def test_a_new_fold_is_a_person_and_its_geni_entry(tmp_path: Path) -> None:
    """Two records of one man, folded by no one: a person in persons/<surname>.py, a geni() entry, moved=True."""
    with village(tmp_path) as v:
        written = fw.write_folds(v, {"savva_kuzmich_chernilkin": [WITNESS, GODPARENT]})
        assert written.errors == [] and written.notes == []
        assert written.status == {"savva_kuzmich_chernilkin": "created"}
        assert sorted(written.files) == ["geni.py", "persons/chernilkin.py"]
        text = (v / "persons" / "chernilkin.py").read_text(encoding="utf-8")
        assert text.startswith("# Заманиловка: person folds.\nfrom verso.ru.dsl.persons import mention, person\n")
        clean(v)
        assert moves(v)[WITNESS] == moves(v)[GODPARENT] == "savva_kuzmich_chernilkin"
        assert blocks(v, "savva_kuzmich_chernilkin") == [("moved", WITNESS), ("removed", GODPARENT)]


def test_a_fold_extends_a_person_with_a_geni_entry(tmp_path: Path) -> None:
    """The mention after the person's own, the res_name at the END of its legacy: the keeper and comments stay."""
    with village(tmp_path) as v:
        written = fw.write_folds(v, {"foma_lukich_brjukvin": [FOMA_RS]})
        assert written.status == {"foma_lukich_brjukvin": "extended"} and written.errors == []
        clean(v)
        geni = (v / "geni.py").read_text(encoding="utf-8")
        assert "# Проект держит Geni." in geni
        legacy = village_config(v).profiles_to_consolidate["foma_lukich_brjukvin"]["profile_names"]
        assert legacy[-1] == FOMA_RS
        assert ("moved", "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father") in blocks(v, "foma_lukich_brjukvin")
        assert moves(v)[FOMA_RS] == "foma_lukich_brjukvin"


def test_a_record_res_name_as_key_takes_a_new_id(tmp_path: Path) -> None:
    """The survivor still under its own res_name (tree-conflicts): `moved` from X to X is a Terraform error, so the
    person takes an id of its own, the survivor first in legacy — the keeper."""
    with village(tmp_path) as v:
        written = fw.write_folds(v, {WITNESS: [GODPARENT]})
        assert written.status == {WITNESS: "created as savva_kuzmich_chernilkin"}
        clean(v)
        assert blocks(v, "savva_kuzmich_chernilkin") == [("moved", WITNESS), ("removed", GODPARENT)]


def test_a_person_without_geni_entry_is_carried(tmp_path: Path) -> None:
    """A person no geni() call carries (its mentions share one res_name, its resource): the fold gives it an entry,
    its own res_name first."""
    with village(tmp_path) as v:
        add(v, "persons/brjukvin.py", 'person("nil_ignatevich_brjukvin",\n'
                                      '       mention("r1:Заманиловка/12-3-47/1850/household/4/member1", '
                                      '"nil_ignatevich_brjukvin"))')
        clean(v)
        written = fw.write_folds(v, {"nil_ignatevich_brjukvin": [ANNA]})
        assert written.status == {"nil_ignatevich_brjukvin": "carried"} and written.errors == []
        clean(v)
        assert blocks(v, "nil_ignatevich_brjukvin") == [("moved", NIL), ("removed", ANNA)]


def test_a_person_keyed_by_its_res_name_is_folded_under_a_new_id(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        add(v, "persons/brjukvin.py", f'person("{NIL}",\n'
                                      '       mention("r1:Заманиловка/12-3-47/1850/household/4/member1", '
                                      '"nil_ignatevich_brjukvin"))')
        clean(v)
        written = fw.write_folds(v, {NIL: [ANNA]})
        assert written.status == {NIL: "created as nil_ignatevich_brjukvin"}
        clean(v)
        text = (v / "persons" / "brjukvin.py").read_text(encoding="utf-8")
        assert f'person("{NIL}"' not in text and 'person("nil_ignatevich_brjukvin"' in text
        assert blocks(v, "nil_ignatevich_brjukvin") == [("moved", NIL), ("removed", ANNA)]


def test_a_bare_person_holding_a_name_joins_the_fold(tmp_path: Path) -> None:
    """A res_name of a person with no geni() entry: that person's mentions move into the fold, its call goes."""
    with village(tmp_path) as v:
        add(v, "persons/brjukvin.py", 'person("nil_b",\n'
                                      '       mention("r1:Заманиловка/12-3-47/1850/household/4/member1", '
                                      '"nil_ignatevich_brjukvin"))')
        written = fw.write_folds(v, {"foma_lukich_brjukvin": [NIL]})
        assert written.errors == [] and 'person("nil_b"' not in (v / "persons/brjukvin.py").read_text("utf-8")
        clean(v)


def test_absorbing_a_canonical_takes_its_mentions_and_legacy(tmp_path: Path) -> None:
    """detector's canonical→canonical merge: the source's mentions and legacy go to the target, its calls go."""
    with village(tmp_path) as v:
        add(v, "persons/brjukvin.py", 'person("savva_fomich_brjukvin",\n'
                                      '       mention("r1:Заманиловка/12-3-46/1850/birth/m7/child", '
                                      '"savva_fomich_brjukvin"))')
        add(v, "geni.py", f'geni("savva_fomich_brjukvin", legacy=["{CHILD}"], moved=True)')
        clean(v)
        refused = fw.write_folds(v, {"savva_kuzmich_chernilkin": [WITNESS, CHILD]})
        assert refused.files == [] and "already folded into savva_fomich_brjukvin" in refused.notes[0]
        written = fw.write_folds(v, {"savva_kuzmich_chernilkin": [WITNESS, CHILD]},
                                 absorb={"savva_fomich_brjukvin"})
        assert written.errors == [] and written.notes == []
        assert 'geni("savva_fomich_brjukvin"' not in (v / "geni.py").read_text(encoding="utf-8")
        clean(v)
        assert moves(v)[CHILD] == "savva_kuzmich_chernilkin"


def test_refusals_are_notes_and_write_nothing(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        before = {p: p.read_text(encoding="utf-8") for p in [v / "geni.py", *sorted((v / "persons").iterdir())]}
        written = fw.write_folds(v, {
            "x": [GROOM],                                    # Фома's, and he is not absorbed
            "y": ["_1900_01_01_nobody_mk_births_1_child"],    # no record mints it
        }, absorb={"foma_lukich_brjukvin"})
        assert written.files == []
        assert any("foma_lukich_brjukvin: it has options" in n for n in written.notes)
        assert any("no record mints it" in n for n in written.notes)
        assert {p: p.read_text(encoding="utf-8") for p in before} == before


def test_a_person_that_keeps_its_own_res_name_is_refused(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        add(v, "persons/brjukvin.py", f'person("{NIL}",\n'
                                      '       mention("r1:Заманиловка/12-3-47/1850/household/4/member1", '
                                      '"nil_ignatevich_brjukvin"))')
        add(v, "geni.py", f'geni("{NIL}", legacy=["{NIL}"])')
        clean(v)
        written = fw.write_folds(v, {NIL: [ANNA]})
        assert written.files == [] and "keeps its own res_name in its legacy" in written.notes[0]


def test_a_write_that_does_not_load_is_undone(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        add(v, "persons/brjukvin.py", 'person("nil_b",\n'
                                      '       mention("r1:Заманиловка/12-3-47/1850/household/4/member1", '
                                      '"nil_ignatevich_brjukvin"))\n\n'
                                      'different("nil_b", "agafija_petrovna_brjukvina")')
        text = (v / "persons" / "brjukvin.py").read_text(encoding="utf-8")
        (v / "persons" / "brjukvin.py").write_text(text.replace("Residence, implied", "Residence, different, implied"),
                                                   encoding="utf-8")
        clean(v)
        before = (v / "persons" / "brjukvin.py").read_text(encoding="utf-8")
        written = fw.write_folds(v, {"savva_kuzmich_chernilkin": [WITNESS, NIL]})
        assert written.errors and written.files == [] and written.persons == {}
        assert (v / "persons" / "brjukvin.py").read_text(encoding="utf-8") == before
        assert not (v / "persons" / "chernilkin.py").exists()


def test_household_head_stub(tmp_path: Path) -> None:
    """An unrecorded household head's stub folds as `implied(…)`."""
    with village(tmp_path) as v:
        (v / "geni.py").write_text((v / "geni.py").read_text("utf-8").replace(
            'geni("ignatij_brjukvin", legacy=["_1850_00_00_unknown_rs_4_not_recorded_head_of_family"])\n', ""),
            encoding="utf-8")
        text = (v / "persons/brjukvin.py").read_text("utf-8")
        (v / "persons/brjukvin.py").write_text(text.replace(
            '       implied("r1:Заманиловка/12-3-47/1850/household/4", "head", "nil_ignatevich_brjukvin"),\n'
            '       known=[Known(Name(given="Игнатий"))])',
            '       implied("r1:Заманиловка/12-3-47/1850/household/4", "head", "nil_ignatevich_brjukvin"))'),
            encoding="utf-8")
        clean(v)
        written = fw.write_folds(v, {"ignatij_brjukvin": [ANNA]})
        assert written.status == {"ignatij_brjukvin": "carried"} and written.errors == []
        clean(v)
        assert blocks(v, "ignatij_brjukvin") == [("moved", HEAD), ("removed", ANNA)]


# ── conflict-capture and stale-moved ────────────────────────────────────────────────────────────────────────────

NOTE = 'GeniProfile(about="[слияние Geni] данные — смерть: 1890")'


def test_additional_info_note(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        written = fw.add_additional_info(v, {"foma_lukich_brjukvin": NOTE, "agafija_petrovna_brjukvina": NOTE,
                                             GROOM: NOTE})
        assert written.status == {"foma_lukich_brjukvin": "appended", "agafija_petrovna_brjukvina": "created",
                                  GROOM: "no-entry"}
        clean(v)
        profiles = village_config(v).profiles_to_consolidate
        for key in ("foma_lukich_brjukvin", "agafija_petrovna_brjukvina"):
            assert profiles[key]["additional_info"][-1].about == "[слияние Geni] данные — смерть: 1890"
        again = fw.add_additional_info(v, {"foma_lukich_brjukvin": NOTE})
        assert again.status == {"foma_lukich_brjukvin": "duplicate"} and again.files == []


def test_prune_moved(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        written = fw.prune_moved(v, ["foma_lukich_brjukvin", "nobody"])
        assert written.status == {"foma_lukich_brjukvin": "pruned"} and written.errors == []
        assert written.notes == ["nobody: no geni(…) entry"]
        clean(v)
        entry = village_config(v).profiles_to_consolidate["foma_lukich_brjukvin"]
        assert "generate_moved_block" not in entry and "keeper" not in entry
        assert "# Проект держит Geni." in (v / "geni.py").read_text(encoding="utf-8")
        assert len(entry["profile_names"]) == 2


# ── the tools ──────────────────────────────────────────────────────────────────────────────────────────────────

def test_detector_write_on_a_fold_village(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                          capsys: pytest.CaptureFixture[str]) -> None:
    from verso.ru.consolidation import detector
    with village(tmp_path) as v:
        plan = {"resource_changes": [
            {"address": f"geni_profile.{name}", "type": "geni_profile",
             "change": {"actions": ["update"], "before": {"id": "profile-1"}, "after": {"id": "profile-1"}}}
            for name in (WITNESS, GODPARENT)]}
        (v / "_plan.json").write_text(json.dumps(plan), encoding="utf-8")
        monkeypatch.chdir(v)
        monkeypatch.setattr(sys, "argv", ["detector", "--write"])
        detector.main()
        out = capsys.readouterr().out
        assert "savva_kuzmich_chernilkin: created" in out
        clean(v)
        assert moves(v)[GODPARENT] == "savva_kuzmich_chernilkin"


def test_tree_conflicts_reads_a_fold_village_by_its_default_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                    capsys: pytest.CaptureFixture[str]) -> None:
    """`--config` keeps its default where the village has no generate_config_names.py: the path names the village,
    and its folds answer — the persons tree-conflicts maps a duplicate to are the folds' `geni()` entries."""
    from verso.ru.consolidation import tree_conflicts as tc
    seen: dict[str, Any] = {}

    def build_reports(_shows: Any, _guids: Any, config_keys: set[str], folded_index: dict[str, str]) -> list[Any]:
        seen.update(config_keys=config_keys, folded_index=folded_index)
        return []

    def guid_to_resource(_tf_dir: Path) -> dict[str, str]:
        return {"600A": GROOM}

    def gather(_collection: str, _limit: int) -> tuple[list[dict[str, Any]], int, int]:
        return [], 0, 0

    for stub in (guid_to_resource, gather, build_reports):
        monkeypatch.setattr(tc, stub.__name__, stub)
    with village(tmp_path) as v:
        assert not (v / "generate_config_names.py").exists()
        monkeypatch.setattr(sys, "argv", ["tree-conflicts", "--village", str(v)])
        assert tc.main() == 0
    assert "not found" not in capsys.readouterr().err
    assert "foma_lukich_brjukvin" in seen["config_keys"]
    assert seen["folded_index"][GROOM] == "foma_lukich_brjukvin"


def test_tree_conflicts_writes_the_folds_it_read_by_a_legacy_config(tmp_path: Path,
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """`--config generate_config_names.py.legacy` on a fold village: the folds are read, and `--write` writes the
    folds — the `.legacy`, kept for the codemod alone, is not written."""
    from verso.ru.consolidation import tree_conflicts as tc
    from verso.ru.consolidation.fold_writer import Written
    seen: dict[str, Any] = {}

    def guid_to_resource(_tf_dir: Path) -> dict[str, str]:
        return {"600A": GROOM}

    def gather(_collection: str, _limit: int) -> tuple[list[dict[str, Any]], int, int]:
        return [], 0, 0

    def build_reports(_shows: Any, _guids: Any, config_keys: set[str], _folded: dict[str, str]) -> list[Any]:
        seen["config_keys"] = config_keys
        return []

    def build_new_entries(_reports: Any, exclude_absorbed: set[str]) -> dict[str, dict[str, Any]]:
        assert not exclude_absorbed  # no report, so no merge left to verify
        return {"foma_lukich_brjukvin": {"profile_names": [CHILD], "generate_moved_block": True}}

    def write_folds(village_dir: Path, entries: dict[str, list[str]], *, held: set[str] | None = None) -> Written:  # noqa: ARG001
        seen.update(village=village_dir, entries=entries)
        return Written()

    def write_new_entries_to_file(_entries: Any, path: str) -> None:
        raise AssertionError(f"wrote {path}")

    for stub in (guid_to_resource, gather, build_reports, build_new_entries, write_folds, write_new_entries_to_file):
        monkeypatch.setattr(tc, stub.__name__, stub)
    with village(tmp_path) as v:
        legacy = v / "generate_config_names.py.legacy"
        shutil.copy(RU / "legacy" / "generate_config_names.py", legacy)
        before = legacy.read_bytes()
        monkeypatch.setattr(sys, "argv", ["tree-conflicts", "--village", str(v), "--config", legacy.name, "--write"])
        assert tc.main() == 0
        assert legacy.read_bytes() == before
    assert "foma_lukich_brjukvin" in seen["config_keys"]
    assert seen["village"] == v.resolve()
    assert seen["entries"] == {"foma_lukich_brjukvin": [CHILD]}


def test_stale_stubs_and_lint_config_give_way_to_folds_check(tmp_path: Path,
                                                             capsys: pytest.CaptureFixture[str]) -> None:
    from verso.ru.consolidation import lint_config, stale_stubs
    with village(tmp_path) as v:
        assert stale_stubs.main(["--village", str(v)]) == 2
        assert lint_config.main(["lint-config", str(v / "generate_config_names.py")]) == 2
    assert capsys.readouterr().err.count("folds-check") == 2


# ── the text edits ─────────────────────────────────────────────────────────────────────────────────────────────

def _call(text: str, func: str, key: str) -> ast.Call:
    return fw.calls(text, func)[key][1]


def test_edits_keep_comments_and_count_columns_in_characters() -> None:
    text = ('# Сводка.\nfrom verso.core.targets.geni.layer import geni\n\n'
            'geni("ё", legacy=["а"],  # примечание\n     moved=True)\n')
    text = fw.extend_list(text, _call(text, "geni", "ё"), "legacy", ['"б"'])
    assert 'legacy=["а",\n                  "б"],  # примечание' in text
    text = fw.drop_keyword(text, _call(text, "geni", "ё"), "moved")
    assert text.endswith('# примечание\n)\n')
    text = fw.set_keyword(text, _call(text, "geni", "ё"), "moved", "True")
    assert ast.parse(text) and "moved=True" in text
    text = fw.ensure_import(text, "verso.core.targets.geni", ["GeniProfile"])
    assert "from verso.core.targets.geni.layer import geni\nfrom verso.core.targets.geni import GeniProfile\n" in text
    assert fw.ensure_import(text, "verso.core.targets.geni.layer", ["geni"]) == text
    text = fw.ensure_import(text, "verso.core.targets.geni.layer", ["KNOWN"])
    assert "from verso.core.targets.geni.layer import KNOWN, geni\n" in text


def test_folds_village(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        assert fw.folds_village(v / "generate_config_names.py") == v.resolve()
    with village(tmp_path / "old", legacy=True, new=False) as v:
        assert fw.folds_village(v / "generate_config_names.py") is None


def test_folds_village_answers_by_the_rule_the_config_is_read_by(tmp_path: Path) -> None:
    """A `.legacy` beside the folds is read as the folds (`load_config`), so the writers write the folds, not the
    `.legacy`; a missing config of another name names no file, and is no fold village either."""
    with village(tmp_path) as v:
        shutil.copy(RU / "legacy" / "generate_config_names.py", v / "generate_config_names.py.legacy")
        assert fw.folds_village(v / "generate_config_names.py.legacy") == v.resolve()
        assert fw.folds_village(v / "other_config.py") is None


def test_stale_moved_prune_on_a_fold_village(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An entry none of whose addresses is in state is inert: --prune takes moved=/keeper= off its geni()."""
    from verso.ru.consolidation import stale_moved
    with village(tmp_path) as v:
        state = tmp_path / "state.txt"
        state.write_text("geni_profile.foma_lukich_brjukvin\n", encoding="utf-8")
        assert stale_moved.main(["--village", str(v), "--state-file", str(state), "--prune"]) == 0
        assert "foma_lukich_brjukvin: pruned" in capsys.readouterr().out
        clean(v)
        assert "generate_moved_block" not in village_config(v).profiles_to_consolidate["foma_lukich_brjukvin"]


def test_conflict_capture_write_on_a_fold_village(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from verso.ru.consolidation import conflict_capture as cc
    with village(tmp_path) as v:
        capture = cc.Capture(canonical="foma_lukich_brjukvin", guid="g", manager="Пётр Тестов",
                             geni_field="death", attr="death", kind="event", classification="external_added",
                             primary="", external="1890")
        assert cc._apply_writes(str(v / "generate_config_names.py"), [capture])  # pyright: ignore[reportPrivateUsage]
        assert "--write summary: appended=1" in capsys.readouterr().out
        clean(v)
        about = village_config(v).profiles_to_consolidate["foma_lukich_brjukvin"]["additional_info"][-1].about
        assert about.startswith("[слияние Geni] данные из профиля Пётр Тестов")


@pytest.mark.parametrize(("res_name", "key"), [
    ("_1850_03_04_savva_fomich_brjukvin_mk_births_7_child", "savva_fomich_brjukvin"),
    ("_1850_00_00_nil_ignatevich_brjukvin_rs_4_1_family_member", "nil_ignatevich_brjukvin"),
    ("_1785_00_00_evdokija_grigorevna_ir_51_4_family_member", "evdokija_grigorevna"),
    ("_1915_08_24_foma_lukich_brjukvin_ext_gwar_1_external", "foma_lukich_brjukvin_2"),
    ("_1917_foma_lukich_brjukvin_list_1_listed", "foma_lukich_brjukvin_2"),
])
def test_a_fresh_id_is_the_name_without_date_and_record(tmp_path: Path, res_name: str, key: str) -> None:
    with village(tmp_path) as v:
        writer = fw._Writer(v, fw.VillageMap(), ())  # pyright: ignore[reportPrivateUsage]
        assert writer.fresh(res_name) == key


def test_a_nameless_persona_is_refused(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        vm = fw.village_map(v)
        vm.slug["r1:Заманиловка/12-3-45/1849/marriage/3/witness1"] = ""
        written = fw.write_folds(v, {"savva_kuzmich_chernilkin": [WITNESS, GODPARENT]}, vmap=vm)
        assert written.files == [] and "has no name for a mention" in written.notes[0]


def test_a_fresh_id_never_takes_another_key_of_the_batch(tmp_path: Path) -> None:
    """A person keyed by its own res_name gets a new id: never one a namesake's fold of the same batch is keyed by."""
    with village(tmp_path) as v:
        add(v, "persons/brjukvin.py", f'person("{NIL}",\n'
                                      '       mention("r1:Заманиловка/12-3-47/1850/household/4/member1", '
                                      '"nil_ignatevich_brjukvin"))')
        written = fw.write_folds(v, {NIL: [ANNA], "nil_ignatevich_brjukvin": [WITNESS, GODPARENT]})
        assert written.status == {NIL: "created as nil_ignatevich_brjukvin_2", "nil_ignatevich_brjukvin": "created"}
        clean(v)
        assert moves(v)[ANNA] == "nil_ignatevich_brjukvin_2" and moves(v)[WITNESS] == "nil_ignatevich_brjukvin"


def test_extending_an_entry_without_moved_sets_it(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        written = fw.write_folds(v, {"agafija_petrovna_brjukvina": [ANNA]})
        assert written.status == {"agafija_petrovna_brjukvina": "extended"}
        clean(v)
        assert village_config(v).profiles_to_consolidate["agafija_petrovna_brjukvina"]["generate_moved_block"]


def test_a_comment_after_the_last_item_stays_with_it() -> None:
    text = 'person("p",\n       mention("a", "a"),  # венчание\n       name=None)\n'
    text = fw.append_args(text, _call(text, "person", "p"), ['mention("b", "b")'])
    assert text == 'person("p",\n       mention("a", "a"),  # венчание\n       mention("b", "b"),\n       name=None)\n'
    text = 'geni("k", legacy=["a"  # с Geni\n                  ])\n'
    text = fw.extend_list(text, _call(text, "geni", "k"), "legacy", ['"b"'])
    assert text == 'geni("k", legacy=["a",  # с Geni\n                  "b",\n                  ])\n'


@pytest.mark.parametrize(("before", "after"), [
    ('geni("k",\n     legacy=["a"],  # c\n     moved=True,\n)\n', 'geni("k",\n     legacy=["a"],  # c\n)\n'),
    ('geni("k",\n     moved=True,\n     keeper="a",\n     legacy=["a"])\n',
     'geni("k",\n     keeper="a",\n     legacy=["a"])\n'),
    ('geni("k", legacy=["a"], moved=True, keeper="a")\n', 'geni("k", legacy=["a"], keeper="a")\n'),
    ('geni("k", legacy=["a"], moved=True)\n', 'geni("k", legacy=["a"])\n'),
    ('geni("k", legacy=["a"],\n     moved=True)\n', 'geni("k", legacy=["a"])\n'),
])
def test_drop_keyword(before: str, after: str) -> None:
    assert fw.drop_keyword(before, _call(before, "geni", "k"), "moved") == after


def test_a_multiline_import_is_left_as_written() -> None:
    text = "from m import (a,  # first\n               b)\n\nx = 1\n"
    assert fw.ensure_import(text, "m", ["c"]) == "from m import (a,  # first\n               b)\nfrom m import c\n\nx = 1\n"


def test_a_head_stub_keeps_its_record_in_a_fresh_id(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        writer = fw._Writer(v, fw.VillageMap(), ())  # pyright: ignore[reportPrivateUsage]
        assert writer.fresh(HEAD) == "unknown_rs_4_not_recorded_head_of_family"


# ── a village keyed by its records' ids ([geni] addresses = "r1") ─────────────────────────────────────────────────
# While a `legacy` string stands it folds by the strings, and the writer writes them as on a res_name village. Once
# none stands it folds by the mentions: a new fold is its mentions and a `geni(…)` entry with `moved=True` and its
# `keeper` — the survivor's mention, whose profile the state holds — and no `legacy`. A plan of such a village names
# its profiles by their keys: a mention's id (`r1:…`), a household's implied head `<household>/head`, a person's id.

R1_WITNESS = "r1:Заманиловка/12-3-45/1849/marriage/3/witness1"
R1_GODPARENT = "r1:Заманиловка/12-3-46/1850/birth/m7/godparent1"
R1_ANNA = "r1:Заманиловка/12-3-46/1850/birth/m7/godparent2"
R1_FOMA_RS = "r1:Заманиловка/12-3-47/1850/household/4/member2"
R1_BRIDE = "r1:Заманиловка/12-3-45/1849/marriage/3/bride"
R1_HEAD = "r1:Заманиловка/12-3-47/1850/household/4/head"
R1_FATHER = "r1:Заманиловка/12-3-46/1850/birth/m7/father"


def _r1(v: Path, *, legacy: bool) -> None:
    from tests.test_geni_foreach import R1, _GENI
    from tests.test_r1_folds_by_mentions import _without_legacy
    (v / "village.toml").write_text(R1, encoding="utf-8")
    (v / "geni.py").write_text(_GENI if legacy else _without_legacy(_GENI), encoding="utf-8")


def _keyed_blocks(v: Path, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, ...]]:
    """`verso generate-tf` of the village, and the blocks of its `_moved_consolidated_profiles.tf`."""
    from tests.test_geni_foreach import _blocks as parse
    from verso.ru.cli import generate_tf

    def unformatted(_directory: Path) -> None:
        return None
    monkeypatch.setattr(generate_tf, "_terraform_fmt", unformatted)
    assert generate_tf.main(["--village", str(v)]) == 0
    return parse((v / "terraform" / "geni" / "_moved_consolidated_profiles.tf").read_text(encoding="utf-8"))


def _p(key: str) -> str:
    from verso.core.targets.geni import address
    return address.render("geni_profile", key)


def _absorbed(key: str) -> list[tuple[str, ...]]:
    from verso.core.targets.geni import address
    label = address.absorbed("geni_profile", key)
    return [("moved", _p(key), label), ("removed", label)]


def test_fold_writer_r1_no_legacy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A new fold of a village folding by its mentions, named by the keys a keyed plan gives: the survivor's person
    takes an id from its name, its entry the survivor's mention for keeper, and no legacy; the tree's state blocks move
    the keeper onto the person and the other profile out."""
    with village(tmp_path) as v:
        _r1(v, legacy=False)
        written = fw.write_folds(v, {R1_WITNESS: [R1_GODPARENT]})
        assert written.errors == [] and written.notes == []
        assert written.status == {R1_WITNESS: "created as savva_kuzmich_chernilkin"}
        geni = (v / "geni.py").read_text(encoding="utf-8")
        assert "legacy" not in geni
        assert (f'geni("savva_kuzmich_chernilkin",\n     keeper="{R1_WITNESS}",\n     moved=True)\n') in geni
        persons = (v / "persons" / "chernilkin.py").read_text(encoding="utf-8")
        assert (f'person("savva_kuzmich_chernilkin",\n       mention("{R1_WITNESS}", "savva_kuzmich_chernilkin"),\n'
                f'       mention("{R1_GODPARENT}", "savva_kuzmich_chernilkin"))') in persons
        clean(v)
        found = _keyed_blocks(v, monkeypatch)
    assert ("moved", _p(R1_WITNESS), _p("savva_kuzmich_chernilkin")) in found
    assert all(b in found for b in _absorbed(R1_GODPARENT))


def test_fold_writer_r1_no_legacy_takes_res_names_too(tmp_path: Path) -> None:
    """A fold named by res_names, as a plan of labels names it: the same fold."""
    with village(tmp_path / "keys") as v:
        _r1(v, legacy=False)
        fw.write_folds(v, {R1_WITNESS: [R1_GODPARENT]})
        by_keys = {p: (v / p).read_text(encoding="utf-8") for p in ("geni.py", "persons/chernilkin.py")}
    with village(tmp_path / "labels") as v:
        _r1(v, legacy=False)
        written = fw.write_folds(v, {WITNESS: [GODPARENT]})
        assert written.status == {WITNESS: "created as savva_kuzmich_chernilkin"}
        assert {p: (v / p).read_text(encoding="utf-8") for p in by_keys} == by_keys


def test_fold_writer_r1_extends_a_fold(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A fold pending (Фома, its keeper written) gets the mention and keeps its keeper; one applied (Агафья: no
    moved=, no keeper) gets the mention, moved=True and a keeper: the first of its own mentions, whose profile the
    applied fold moved to the person's key — a moved no state holds the source of, which no fold of two profiles goes
    without."""
    with village(tmp_path) as v:
        _r1(v, legacy=False)
        written = fw.write_folds(v, {"foma_lukich_brjukvin": [R1_FOMA_RS], "agafija_petrovna_brjukvina": [R1_ANNA]})
        assert written.errors == [] and written.notes == []
        assert written.status == {"foma_lukich_brjukvin": "extended", "agafija_petrovna_brjukvina": "extended"}
        geni = (v / "geni.py").read_text(encoding="utf-8")
        assert "legacy" not in geni and geni.count(f'keeper="{R1_FATHER}"') == 1
        assert f'geni("agafija_petrovna_brjukvina", moved=True, keeper="{R1_BRIDE}",' in geni
        persons = (v / "persons" / "brjukvin.py").read_text(encoding="utf-8")
        assert f'mention("{R1_FOMA_RS}", "foma_ignatevich_brjukvin")' in persons
        assert f'mention("{R1_ANNA}", "anna_ivanovna_brjukvina")' in persons
        clean(v)
        found = _keyed_blocks(v, monkeypatch)
    assert ("moved", _p(R1_FATHER), _p("foma_lukich_brjukvin")) in found
    assert ("moved", _p(R1_BRIDE), _p("agafija_petrovna_brjukvina")) in found
    for key in (R1_FOMA_RS, R1_ANNA):
        assert all(b in found for b in _absorbed(key)), key


def test_fold_writer_r1_a_pending_fold_of_one_profile_takes_it_for_keeper(tmp_path: Path) -> None:
    """Игнатий's fold pending, of one profile (the household's head) and no keeper: extended, it is of two, and its
    keeper is the one its pending moved carries — the head's."""
    with village(tmp_path) as v:
        _r1(v, legacy=False)
        geni = v / "geni.py"
        geni.write_text(geni.read_text(encoding="utf-8").replace('geni("ignatij_brjukvin", )',
                                                                 'geni("ignatij_brjukvin", moved=True)'),
                        encoding="utf-8")
        written = fw.write_folds(v, {"ignatij_brjukvin": [R1_ANNA]})
        assert written.errors == [] and written.notes == []
        assert f'geni("ignatij_brjukvin", moved=True, keeper="{R1_HEAD}")' in geni.read_text(encoding="utf-8")
        clean(v)


def test_fold_writer_r1_fresh_is_the_persons_name(tmp_path: Path) -> None:
    """A new person's id is its survivor's name as the folds' ids are made (`slug_of`: the slug of its mention), not a
    res_name stripped of its date and record; an id taken is numbered."""
    res_name = "_1850_03_04_marfa_ivanovna_brjukvina_mk_births_9_god_parent_2"
    vm = fw.VillageMap(personas={res_name: ["r1:Заманиловка/12-3-46/1850/birth/m9/godparent2"]},
                       slug={"r1:Заманиловка/12-3-46/1850/birth/m9/godparent2": "marfa_ivanovna"})
    with village(tmp_path) as v:
        _r1(v, legacy=False)
        writer = fw._Writer(v, vm, ())  # pyright: ignore[reportPrivateUsage]
        assert writer.fresh(res_name) == "marfa_ivanovna"
        writer.state.persons["marfa_ivanovna"] = writer.state.persons["ignatij_brjukvin"]
        assert writer.fresh(res_name) == "marfa_ivanovna_2"


def test_fold_writer_r1_fresh_is_no_key_a_pending_moved_leaves(tmp_path: Path) -> None:
    """An id a pending `moved` still leads out of (`geni_profile.p["<id>"]`, a rename not yet applied, in any hand
    batch) is taken: the key declared again, Terraform would refuse the plan (the moved object still exists)."""
    res_name = "_1850_03_04_marfa_ivanovna_brjukvina_mk_births_9_god_parent_2"
    vm = fw.VillageMap(personas={res_name: ["r1:Заманиловка/12-3-46/1850/birth/m9/godparent2"]},
                       slug={"r1:Заманиловка/12-3-46/1850/birth/m9/godparent2": "marfa_ivanovna"})
    with village(tmp_path) as v:
        _r1(v, legacy=False)
        geni_dir = v / "terraform" / "geni"
        geni_dir.mkdir(parents=True, exist_ok=True)
        (geni_dir / "_moved_person_ids.tf").write_text(
            '# by hand\nmoved {\n  from = geni_profile.p["marfa_ivanovna"]\n  to   = geni_profile.p["marfa_ivanovna_st"]\n}\n',
            encoding="utf-8")
        (geni_dir / "_moved_r1_fix.tf").write_text(
            '# a recipe\n# moved { from = geni_profile.p["marfa_ivanovna_3"] }\nmoved {\n'
            '  from = geni_profile.p["marfa_ivanovna_2"]\n  to   = geni_profile.absorbed_0123456789ab\n}\n',
            encoding="utf-8")
        writer = fw._Writer(v, vm, ())  # pyright: ignore[reportPrivateUsage]
        assert writer.fresh(res_name) == "marfa_ivanovna_3"         # a comment names no key


def test_fold_writer_r1_fresh_is_no_key_the_state_holds(tmp_path: Path) -> None:
    """A person struck from the folds while its profile lives (`p["marfa_ivanovna"]` still in the state, never
    forgotten): a new person of its id would take that live profile and give it another's data. The keys the state
    holds (`held`, the caller's) are taken; a caller with none, the keys the tree on disk declares stand for them."""
    res_name = "_1850_03_04_marfa_ivanovna_brjukvina_mk_births_9_god_parent_2"
    vm = fw.VillageMap(personas={res_name: ["r1:Заманиловка/12-3-46/1850/birth/m9/godparent2"]},
                       slug={"r1:Заманиловка/12-3-46/1850/birth/m9/godparent2": "marfa_ivanovna"})
    with village(tmp_path) as v:
        _r1(v, legacy=False)
        geni_dir = v / "terraform" / "geni"
        geni_dir.mkdir(parents=True, exist_ok=True)
        (geni_dir / "mk_1850_birth.tf").write_text(
            'locals {\n  geni_profile_mk_1850_birth = {\n    "marfa_ivanovna" = {\n      first_name = "Марфа"\n    }\n  }\n}\n',
            encoding="utf-8")
        writer = fw._Writer  # pyright: ignore[reportPrivateUsage]
        assert writer(v, vm, ()).fresh(res_name) == "marfa_ivanovna_2"              # the tree on disk
        assert writer(v, vm, (), held={"marfa_ivanovna_2"}).fresh(res_name) == "marfa_ivanovna"   # the state's
        assert writer(v, vm, (), held={"marfa_ivanovna", "marfa_ivanovna_2"}).fresh(res_name) == "marfa_ivanovna_3"


def test_fold_writer_r1_legacy_standing_is_as_a_res_name_villages(tmp_path: Path) -> None:
    """While `legacy` stands a keyed village folds by its strings: a fold written there is byte for byte the one a
    village of labels gets, named by its res_names or by its keys."""
    folds = {"savva_kuzmich_chernilkin": [WITNESS, GODPARENT], "foma_lukich_brjukvin": [FOMA_RS]}

    def texts(v: Path) -> dict[str, str]:
        return {str(p.relative_to(v)): p.read_text(encoding="utf-8") for p in [v / "geni.py", *(v / "persons").iterdir()]}

    with village(tmp_path / "labels") as v:
        written = fw.write_folds(v, folds)
        assert written.errors == [] and written.notes == [] and written.files
        labels, status = texts(v), written.status
    with village(tmp_path / "keyed") as v:
        _r1(v, legacy=True)
        assert fw.write_folds(v, folds).status == status
        assert texts(v) == labels
    with village(tmp_path / "keys") as v:
        _r1(v, legacy=True)
        written = fw.write_folds(v, {"savva_kuzmich_chernilkin": [R1_WITNESS, R1_GODPARENT],
                                     "foma_lukich_brjukvin": [R1_FOMA_RS]})
        assert written.errors == [] and written.notes == []
        assert texts(v) == labels


@pytest.mark.parametrize(("why", "folds", "said"), [
    ("two_candidates", {"savva_k": [R1_WITNESS, R1_GODPARENT]}, "savva_k: не сказано, какой профиль остаётся"),
    ("unknown_key", {"savva_k": ["r1:Заманиловка/12-3-46/1850/birth/m9/child"]}, "no record mints it"),
    ("nameless_survivor", {R1_HEAD: [R1_ANNA]}, f"{R1_HEAD}: выживший безымянен"),
    ("pending_two_profiles", {"agafija_petrovna_brjukvina": [R1_ANNA]},
     "agafija_petrovna_brjukvina: не сказано, какой профиль остаётся"),
    ("absorbed_entry", {R1_WITNESS: [R1_GODPARENT, "r1:Заманиловка/12-3-46/1850/birth/m7/child"]},
     "verso r1-forget savva_fomich_brjukvin"),
])
def test_fold_writer_r1_refuses(tmp_path: Path, why: str, folds: dict[str, list[str]], said: str) -> None:
    """What cannot be decided is refused, never guessed: two profiles and no survivor named, a key no record mints, a
    survivor with no name to make an id of (a household's implied head), a pending fold of two profiles with no keeper
    — which of its profiles survives the fold is not written —, a person with a `geni(…)` entry absorbed."""
    with village(tmp_path) as v:
        _r1(v, legacy=False)
        geni = v / "geni.py"
        text = geni.read_text(encoding="utf-8")
        if why == "nameless_survivor":
            text = text.replace('geni("ignatij_brjukvin", )\n', "")
            persons = v / "persons" / "brjukvin.py"
            person = ('person("ignatij_brjukvin",\n'
                      '       implied("r1:Заманиловка/12-3-47/1850/household/4", "head", "nil_ignatevich_brjukvin"),\n'
                      '       known=[Known(Name(given="Игнатий"))])')
            persons.write_text(persons.read_text(encoding="utf-8").replace(person, ""), encoding="utf-8")
        elif why == "absorbed_entry":
            add(v, "persons/brjukvin.py", 'person("savva_fomich_brjukvin",\n'
                                          '       mention("r1:Заманиловка/12-3-46/1850/birth/m7/child", '
                                          '"savva_fomich_brjukvin"))')
            text += '\ngeni("savva_fomich_brjukvin", moved=True)\n'
        elif why == "pending_two_profiles":
            text = text.replace('geni("agafija_petrovna_brjukvina",\n     )',
                                'geni("agafija_petrovna_brjukvina", moved=True)')
        geni.write_text(text, encoding="utf-8")
        before = texts_of(v)
        written = fw.write_folds(v, folds, absorb={"savva_fomich_brjukvin"} if why == "absorbed_entry" else ())
        assert written.files == [] and len(written.notes) == 1, written.notes
        assert said in written.notes[0]
        assert texts_of(v) == before


def texts_of(v: Path) -> dict[str, str]:
    return {str(p.relative_to(v)): p.read_text(encoding="utf-8") for p in sorted(v.rglob("*.py"))}
