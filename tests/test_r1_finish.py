"""`verso r1-finish`: a keyed village's folds taken off res_names — `legacy=[…]` gone, its keepers and its union side
written in keys — with its output byte for byte the same. Заманиловка (`tests/ru/folds_fixture.py`, invented: its people,
numbers and archive are made up), migrated by `verso r1-migrate` over a state invented from its res_name tree, the
batch applied and removed."""
from __future__ import annotations

import json
import shutil
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.ru import folds_fixture
from tests.test_geni_keys import _minted
from tests.test_r1_folds_by_mentions import _HINTS, _LEGACY_REVERSED, _MEMBER2, _GODPARENT
from tests.test_r1_migrate import _PROVIDER, _TERRAFORM, _moved_state, _plan, _run, _settle, _settled, _workdir
from tests.test_r1_migrate import _zamanilovka as _res_name_village
from verso.ru.cli import generate_tf, r1_finish
from verso.ru.cli.generate_familio_tf import main as familio_main
from verso.ru.cli.r1_migrate import MAP_FILE, MOVED_FILE, REVERSE_FILE

_GENI = (folds_fixture.RU / "new" / "geni.py").read_text(encoding="utf-8")
_FATHER = "r1:Заманиловка/12-3-46/1850/birth/m7/father"
_FATHER_LABEL = "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"
_COUPLE = "r1:Заманиловка/12-3-45/1849/marriage/3#couple"
_PARENTS = "r1:Заманиловка/12-3-46/1850/birth/m7#parents"
_R1 = 'schema = 1\n[geni]\naddresses = "r1"\n'
# A note inside the legacy list, one beside it: both stay.
_NOTED = _GENI.replace('''geni("agafija_petrovna_brjukvina",
     legacy=["_1849_01_20_agafija_petrovna_brjukvina_mk_marriages_3_bride",''', '''geni("agafija_petrovna_brjukvina",
     # Невеста 1849 года и мать 1850-го.
     legacy=["_1849_01_20_agafija_petrovna_brjukvina_mk_marriages_3_bride",  # венчание''')


@pytest.fixture(autouse=True)
def _no_fmt(monkeypatch: pytest.MonkeyPatch) -> None:
    def unformatted(_directory: Path) -> None:
        return None
    monkeypatch.setattr(generate_tf, "_terraform_fmt", unformatted)


@contextmanager
def _migrated(tmp_path: Path, geni: str = _GENI) -> Generator[Path]:
    """Заманиловка migrated: `r1-migrate --write` over the state of its res_name tree, the keyed tree written, the batch
    applied and removed — its `geni.py` still writing `legacy`."""
    with _res_name_village(tmp_path, geni) as v:
        assert _run(v, _settled(v), tmp_path, "--write") == 0
        (_geni_dir(v) / MOVED_FILE).unlink()
        assert generate_tf.main(["--village", str(v)]) == 0
        yield v


def _geni_dir(v: Path) -> Path:
    return v / "terraform" / "geni"


def _finish(v: Path, *more: str) -> int:
    return r1_finish.main(["--village", str(v), *more])


def _tree(v: Path, out: Path) -> dict[str, bytes]:
    assert generate_tf.main(["--village", str(v), "--output-dir", str(out)]) == 0
    return {p.name: p.read_bytes() for p in sorted(out.iterdir()) if p.is_file()}


def _files(v: Path) -> dict[str, bytes]:
    return {p.relative_to(v).as_posix(): p.read_bytes() for p in sorted(v.rglob("*")) if p.is_file()}


def test_finish_drops_legacy_keeps_notes(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Every `legacy=[…]` dropped; a `#` note beside it and one inside its list both kept."""
    with _migrated(tmp_path, _NOTED) as v:
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
    assert "legacy" not in text
    for note in ("# Проект держит Geni.", "# Невеста 1849 года и мать 1850-го.", "# венчание"):
        assert note in text, note
    assert 'geni("ignatij_brjukvin")' in text
    compile(text, "geni.py", "exec")


def test_finish_keeper_to_r1(tmp_path: Path):
    """The keeper written as its res_name becomes its mention's id; a pending fold keeps `moved=True` and its state
    blocks byte for byte."""
    with _migrated(tmp_path) as v:
        moved_before = (_geni_dir(v) / "_moved_consolidated_profiles.tf").read_bytes()
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        moved_after = (_geni_dir(v) / "_moved_consolidated_profiles.tf").read_bytes()
    assert f'keeper="{_FATHER}"' in text and _FATHER_LABEL not in text
    assert "moved=True" in text
    assert moved_after == moved_before and b"absorbed_" in moved_after


def test_finish_writes_an_implicit_keeper(tmp_path: Path):
    """A pending fold with no keeper keeps the first legacy string's profile: written as its mention's id."""
    with _migrated(tmp_path, _LEGACY_REVERSED) as v:
        moved_before = (_geni_dir(v) / "_moved_consolidated_profiles.tf").read_bytes()
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        moved_after = (_geni_dir(v) / "_moved_consolidated_profiles.tf").read_bytes()
    assert f'keeper="{_FATHER}"' in text
    assert moved_after == moved_before


def test_finish_union_fold_and_hints_to_keys(tmp_path: Path):
    """A union fold's names and its hints' profiles become keys; the tree is the one before, byte for byte."""
    with _res_name_village(tmp_path / "labels", _GENI) as probe:
        labels = _minted(probe)[0]
    geni = _GENI + _HINTS.format(partner=labels[_GODPARENT], child=labels[_MEMBER2])
    with _migrated(tmp_path, geni) as v:
        before = _tree(v, tmp_path / "before")
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        after = _tree(v, tmp_path / "after")
    assert f'"{_COUPLE}"' in text and f'"{_PARENTS}"' in text and "_m3_1849" not in text
    assert f'undocumented_partner="{_GODPARENT}"' in text and f'exclude_children=["{_MEMBER2}"]' in text
    assert after == before


def test_finish_names_a_folded_profile_of_a_hint_by_its_person(tmp_path: Path):
    """A hint naming a profile a fold gathers (a `legacy` string) names the fold's person id: what its res_name resolved
    to."""
    groom = "_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom"
    with _res_name_village(tmp_path / "labels", _GENI) as probe:
        labels = _minted(probe)[0]
    geni = _GENI + _HINTS.format(partner=labels[_GODPARENT], child=groom)
    with _migrated(tmp_path, geni) as v:
        before = _tree(v, tmp_path / "before")
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        after = _tree(v, tmp_path / "after")
    assert 'exclude_children=["foma_lukich_brjukvin"]' in text and groom not in text
    assert after == before


def test_finish_tree_familio_and_records_byte_for_byte(tmp_path: Path):
    """generate-tf's tree, Familio's output and the records JSON: the same bytes before and after; folds-check finds
    nothing either side."""
    from verso.ru.cli.export_records import main as export_records
    from verso.ru.folds.check import main as folds_check
    with _migrated(tmp_path) as v:
        (v / "familio_kin.py").write_text("KIN = {}\n", encoding="utf-8")
        tree = _tree(v, tmp_path / "tree-before")
        assert familio_main(["--village", str(v), "--output-dir", str(tmp_path / "familio-before")]) == 0
        assert export_records(["--village", str(v), "--out", str(tmp_path / "records-before")]) == 0
        assert folds_check(["--village", str(v), "--translate"]) == 0
        assert _finish(v, "--write") == 0
        assert _tree(v, tmp_path / "tree-after") == tree
        assert familio_main(["--village", str(v), "--output-dir", str(tmp_path / "familio-after")]) == 0
        assert export_records(["--village", str(v), "--out", str(tmp_path / "records-after")]) == 0
        assert folds_check(["--village", str(v), "--translate"]) == 0

    def read(root: Path) -> dict[str, bytes]:
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}
    assert read(tmp_path / "familio-after") == read(tmp_path / "familio-before") != {}
    assert read(tmp_path / "records-after") == read(tmp_path / "records-before") != {}


def test_finish_deletes_the_map_and_keeps_the_batch_back(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`--write` deletes `r1-map.tsv`; the batch back, the pins, the state blocks and every other file stay."""
    with _migrated(tmp_path) as v:
        before = _files(v)
        assert f"terraform/geni/{MAP_FILE}" in before and f"terraform/geni/{REVERSE_FILE}" in before
        assert _finish(v, "--write") == 0
        after = _files(v)
    assert set(before) - set(after) == {f"terraform/geni/{MAP_FILE}"}
    assert {k for k in after if after[k] != before[k]} == {"geni.py"}


def test_finish_without_write_prints_the_diff_and_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _migrated(tmp_path) as v:
        before = _files(v)
        capsys.readouterr()
        assert _finish(v) == 0
        assert _files(v) == before
    said = capsys.readouterr()
    assert "--- geni.py" in said.out and "-     legacy=[" in said.out and f'+     keeper="{_FATHER}",' in said.out
    assert MAP_FILE in said.err


def test_finish_twice_is_a_no_op(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _migrated(tmp_path) as v:
        assert _finish(v, "--write") == 0
        before = _files(v)
        capsys.readouterr()
        assert _finish(v, "--write") == 0
        assert _files(v) == before
    assert "уже завершено" in capsys.readouterr().err


def test_finish_a_village_without_terraform(tmp_path: Path):
    """A keyed village with no `terraform/geni/` (its folds alone): finished as well, its translation the same."""
    from verso.ru.pipeline.translate import translate_village
    with folds_fixture.village(tmp_path / "village") as v:
        (v / "village.toml").write_text(_R1, encoding="utf-8")
        before = dict(translate_village(v)[0].iter_outputs())
        assert _finish(v, "--write") == 0
        assert "legacy" not in (v / "geni.py").read_text(encoding="utf-8")
        assert dict(translate_village(v)[0].iter_outputs()) == before
        assert not (v / "terraform").exists()


def test_finish_refuses_unmigrated(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A village with a res_name tree, not keyed: refused, nothing written."""
    with _res_name_village(tmp_path, _GENI) as v:
        before = _files(v)
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    assert "r1-migrate" in capsys.readouterr().err


def test_finish_refuses_a_village_without_terraform_not_keyed(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """With no tree to migrate, the switch is still needed: only a keyed village folds by its mentions."""
    with folds_fixture.village(tmp_path / "village") as v:
        before = _files(v)
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    assert 'addresses = "r1"' in capsys.readouterr().err


def test_finish_refuses_a_pending_migration(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _res_name_village(tmp_path, _GENI) as v:
        assert _run(v, _settled(v), tmp_path, "--write") == 0
        before = _files(v)
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    assert MOVED_FILE in capsys.readouterr().err


def test_finish_takes_an_empty_batch_for_applied(tmp_path: Path):
    """`_moved_r1.tf` with no block left: the migration is applied."""
    with _migrated(tmp_path) as v:
        (_geni_dir(v) / MOVED_FILE).write_text("# applied\n", encoding="utf-8")
        assert _finish(v, "--write") == 0


def test_finish_refuses_a_pending_fold_whose_mentions_stand_otherwise(tmp_path: Path,
                                                                      capsys: pytest.CaptureFixture[str]):
    """A pending fold that adopts its profiles (every source absorbed, in order) with its legacy in another order than
    its mentions: without legacy the absorbed pairs would change order — refused, the order to write said."""
    geni = _LEGACY_REVERSED.replace("     moved=True,\n", "     moved=True, adopt_external=True,\n")
    assert geni != _LEGACY_REVERSED
    with _migrated(tmp_path, geni) as v:
        before = _files(v)
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    err = capsys.readouterr().err
    assert "foma_lukich_brjukvin" in err and f"{_FATHER}" in err and "порядке" in err


def test_finish_refuses_a_map_that_disagrees(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`r1-map.tsv` says a profile the union side names moved to another key than the translation's: refused."""
    with _res_name_village(tmp_path / "labels", _GENI) as probe:
        labels = _minted(probe)[0]
    geni = _GENI + _HINTS.format(partner=labels[_GODPARENT], child=labels[_MEMBER2])
    with _migrated(tmp_path, geni) as v:
        path = _geni_dir(v) / MAP_FILE
        text = path.read_text(encoding="utf-8")
        assert f'geni_profile.{labels[_GODPARENT]}\tgeni_profile.p["{_GODPARENT}"]' in text
        path.write_text(text.replace(f'geni_profile.p["{_GODPARENT}"]', 'geni_profile.p["r1:Заманиловка/x"]'),
                        encoding="utf-8")
        before = _files(v)
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    err = capsys.readouterr().err
    assert labels[_GODPARENT] in err and MAP_FILE in err


def test_finish_refuses_and_restores_when_the_tree_would_move(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                              monkeypatch: pytest.MonkeyPatch):
    """A rewrite whose translation moves a byte of the tree: refused, `geni.py` and the map as they were."""
    rewrite = r1_finish.rewrite

    def wrong(text: str, plan: r1_finish.Finish) -> str:
        return rewrite(text, plan).replace("Из записок семьи.", "Из других записок.")
    monkeypatch.setattr(r1_finish, "rewrite", wrong)
    with _migrated(tmp_path) as v:
        before = _files(v)
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    assert "consolidated_profiles_1.tf" in capsys.readouterr().err


def test_finish_refuses_what_the_translation_refuses(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A village whose folds do not translate (a union name that folds nothing): refused, nothing written."""
    geni = _GENI.replace('"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",',
                         '"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849", "nobody_and_noone_m9_1849",')
    with _migrated(tmp_path) as v:
        (v / "geni.py").write_text(geni, encoding="utf-8")
        before = _files(v)
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    assert "nobody_and_noone_m9_1849" in capsys.readouterr().err


@pytest.mark.parametrize(("labels", "name", "said"), [
    ({}, "_1850_x", "ни один ключ"),
    ({"_1850_x": ["r1:a/1/child", "r1:a/2/child"]}, "_1850_x", "два ключа"),
], ids=["none", "twice"])
def test_a_res_name_no_key_or_two_answer_is_refused(labels: dict[str, list[str]], name: str, said: str):
    problems: list[str] = []
    assert r1_finish.profile_key(name, labels, frozenset(), "keeper", problems) is None
    assert len(problems) == 1 and said in problems[0] and name in problems[0]


def test_a_union_name_takes_every_key_it_answers():
    """A union res_name two unions of the translation were minted as (by a coincidence of records): both keys, so the
    fold gathers what its res_name gathered."""
    import libcst  # noqa: F401 — the rewrite's
    text = 'geni_union("u", union_names=["a_and_b_1"])\n'
    plan = r1_finish.Finish(union_names={"a_and_b_1": ["r1:x/1#couple", "r1:x/2#couple"]})
    assert r1_finish.rewrite(text, plan) == 'geni_union("u", union_names=["r1:x/1#couple", "r1:x/2#couple"])\n'


# --- terraform ----------------------------------------------------------------------------------------------------

@pytest.mark.skipif(_TERRAFORM is None or not _PROVIDER,
                    reason="terraform plan needs terraform on PATH and VERSO_TERRAFORM_PROVIDER")
def test_a_plan_after_finish_has_no_changes(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`terraform plan -refresh=false` (0.26.8 offline, a fake token, no apply): the res_name tree settled over an
    invented state, migrated, the state moved as the apply would; after `r1-finish` the keyed tree plans nothing."""
    with _res_name_village(tmp_path, _GENI) as v:
        geni = _geni_dir(v)
        state = _settle(_workdir(geni, tmp_path / "tf" / "res_name"))
        assert _run(v, state, tmp_path, "--write") == 0
        rows = dict(line.split("\t") for line in capsys.readouterr().out.splitlines())
        (geni / MOVED_FILE).unlink()
        assert _finish(v, "--write") == 0
        assert generate_tf.main(["--village", str(v)]) == 0
        after = _workdir(geni, tmp_path / "tf" / "finished")
        (after / "terraform.tfstate").write_text(json.dumps(_moved_state(state, rows), ensure_ascii=False),
                                                 encoding="utf-8")
        plan = _plan(after)
    actions = {c["change"]["actions"][0] for c in plan["resource_changes"] if c["mode"] == "managed"}
    assert actions == {"no-op"}
    assert not [c for c in plan["resource_changes"] if c.get("previous_address")]
    shutil.rmtree(tmp_path / "tf", ignore_errors=True)
