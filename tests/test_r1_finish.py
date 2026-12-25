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
from tests.test_r1_folds_by_mentions import _GODPARENT, _HINTS, _LEGACY_REVERSED, _MEMBER2, _UNIONS, _without_legacy
from tests.test_r1_migrate import _FOMA, _PIN, _PROVIDER, _TERRAFORM, _labels, _moved_state, _plan, _run, _settle, _settled
from tests.test_r1_migrate import _state, _workdir
from tests.test_r1_migrate import _zamanilovka as _res_name_village
from verso.core.targets.geni import address
from verso.ru.cli import generate_tf, r1_finish
from verso.ru.cli.generate_familio_tf import main as familio_main
from verso.ru.cli.r1_migrate import MAP_FILE, MOVED_FILE, REVERSE_FILE

_GENI = (folds_fixture.RU / "new" / "geni.py").read_text(encoding="utf-8")
_FATHER = "r1:Заманиловка/12-3-46/1850/birth/m7/father"
_FATHER_LABEL = "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"
_COUPLE = "r1:Заманиловка/12-3-45/1849/marriage/3#couple"
_PARENTS = "r1:Заманиловка/12-3-46/1850/birth/m7#parents"
_R1 = 'schema = 1\n[geni]\naddresses = "r1"\n'
_GROOM = "r1:Заманиловка/12-3-45/1849/marriage/3/groom"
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


def _unread_birth(v: Path) -> None:
    """The folded couple's birth unread, on Familio's list alone; and a scribe's repeat of another couple's, whose two
    unions meet under one label."""
    from verso.core import ratchet
    births = "1850/zamanilovka_births_1850.py"
    repeat = "".join(f"""                 birth(8, Gender.MALE, 6, 7{tag},
                       child=person("Нилъ"),
                       father=person("Антипъ", "Саввинъ", "Чернилкинъ"),
                       mother=person("Мавра", "Захарова")),
""" for tag in ("", ', tag="b"'))
    text = (v / births).read_text(encoding="utf-8")
    text = text.replace("birth(7, Gender.MALE, 4, 5,", "birth(7, Gender.MALE, 4, 5, reviewed=False,")
    text = text.replace('"Брюквина"))),\n', '"Брюквина")),\n' + repeat.rstrip(",\n") + "),\n")
    (v / births).write_text(text, encoding="utf-8")
    held = [ratchet.Entry(births, p.fingerprint, p.label) for p in ratchet.record_prints(text)[:1]]
    (v / ratchet.FAMILIO.file).write_text(ratchet.format_list(held, ratchet.FAMILIO.header), encoding="utf-8")


def test_finish_a_village_without_terraform_reads_every_list(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """With no Geni tree the folds serve the other targets: one resting on an unread birth that Familio's list alone
    admits is finished as `folds-check` reads it, and a union of several records needs no pin."""
    from verso.core import ratchet
    from verso.ru.pipeline.translate import translate_village
    with folds_fixture.village(tmp_path / "village") as v:
        (v / "village.toml").write_text(_R1, encoding="utf-8")
        _unread_birth(v)
        listed = (v / ratchet.FAMILIO.file).read_text(encoding="utf-8")
        (v / ratchet.FAMILIO.file).unlink()
        assert _finish(v) == 1                                   # on no list: the folds name nobody
        (v / ratchet.FAMILIO.file).write_text(listed, encoding="utf-8")
        before = dict(translate_village(v, lists=("geni", "familio"))[0].iter_outputs())
        capsys.readouterr()
        assert _finish(v, "--write") == 0
        said = capsys.readouterr().err
        assert "folds-check" in said and "generate-tf" not in said
        assert "legacy" not in (v / "geni.py").read_text(encoding="utf-8")
        assert dict(translate_village(v, lists=("geni", "familio"))[0].iter_outputs()) == before
        assert not (v / "terraform").exists()


def test_finish_a_village_with_a_tree_reads_genis_list_alone_and_asks_the_pin(tmp_path: Path,
                                                                              capsys: pytest.CaptureFixture[str]):
    """The same village with a Geni tree: Familio's list admits nothing there, and once Geni's does, the union of two
    records still needs its pin."""
    from verso.core import ratchet
    with folds_fixture.village(tmp_path / "village") as v:
        (v / "village.toml").write_text(_R1, encoding="utf-8")
        _geni_dir(v).mkdir(parents=True)
        _unread_birth(v)
        assert _finish(v) == 1
        said = capsys.readouterr().err
        assert "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father" in said and "union_keys.tsv" not in said
        (v / ratchet.FAMILIO.file).rename(v / ratchet.GENI.file)
        assert _finish(v) == 1
        assert "union_keys.tsv" in capsys.readouterr().err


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


@contextmanager
def _migrated_pinned(tmp_path: Path, geni: str = _PIN) -> Generator[Path]:
    """Заманиловка migrated with Фома held (`lifecycle_ignore_changes`) and his fold pending: the state holds him under
    his `legacy` label, whose row of the map ends at a resource of his own, `geni_profile.pinned_<hash>`."""
    with _res_name_village(tmp_path, geni) as v:
        state = _state([*(a for a in _labels(v) if a != _FOMA), f"geni_profile.{_FATHER_LABEL}"])
        assert _run(v, state, tmp_path, "--write") == 0
        (_geni_dir(v) / MOVED_FILE).unlink()
        assert generate_tf.main(["--village", str(v)]) == 0
        row = f"geni_profile.{_FATHER_LABEL}\t{address.pinned('foma_lukich_brjukvin')}\n"
        assert row in (_geni_dir(v) / MAP_FILE).read_text(encoding="utf-8")
        yield v


def test_finish_reads_a_map_row_to_a_pinned_profile(tmp_path: Path):
    """The address of a held profile says its key by a hash alone: the row agrees with the translation, and the finish
    writes, the tree byte for byte the same."""
    with _migrated_pinned(tmp_path) as v:
        tree = _tree(v, tmp_path / "tree-before")
        assert _finish(v, "--write") == 0
        assert "legacy" not in (v / "geni.py").read_text(encoding="utf-8")
        assert not (_geni_dir(v) / MAP_FILE).exists()
        assert _tree(v, tmp_path / "tree-after") == tree


def test_finish_reads_a_map_row_to_a_pinned_profile_a_hint_names(tmp_path: Path):
    """A hint of the union side naming the held fold by a folded res_name: written as the fold's person, its row to
    the person's own resource agreeing."""
    with _res_name_village(tmp_path / "labels", _GENI) as probe:
        partner = _minted(probe)[0][_GODPARENT]
    with _migrated_pinned(tmp_path, _PIN + _HINTS.format(partner=partner, child=_FATHER_LABEL)) as v:
        tree = _tree(v, tmp_path / "tree-before")
        assert _finish(v, "--write") == 0
        assert _FATHER_LABEL not in (v / "geni.py").read_text(encoding="utf-8")
        assert _tree(v, tmp_path / "tree-after") == tree


@pytest.mark.parametrize("other", [address.pinned("agafija_petrovna_brjukvina"),
                                   address.absorbed("geni_profile", "foma_lukich_brjukvin"),
                                   "geni_profile.foma_lukich_brjukvin"], ids=["another", "absorbed", "label"])
def test_finish_refuses_a_map_row_to_what_is_not_the_profile(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                             other: str):
    """A row that ends at another profile's own resource, or at an address no key answers, is refused as before."""
    with _migrated_pinned(tmp_path) as v:
        path = _geni_dir(v) / MAP_FILE
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace(address.pinned("foma_lukich_brjukvin"), other), encoding="utf-8")
        before = _files(v)
        capsys.readouterr()
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    err = capsys.readouterr().err
    assert _FATHER_LABEL in err and other in err and MAP_FILE in err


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


def test_finish_refuses_a_keeper_the_committed_blocks_pin(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A fold applied with the groom kept (the committed `_moved_consolidated_profiles.tf`) whose first legacy string is
    now the father: generate-tf warns «keeper-pin». Written out, the default would silence the warning for good — so it
    is refused, the warning said, the keeper the committed blocks pin named."""
    with _migrated(tmp_path, _LEGACY_REVERSED) as v:
        path = _geni_dir(v) / "_moved_consolidated_profiles.tf"
        text = path.read_text(encoding="utf-8")
        assert _FATHER in text and _GROOM in text
        path.write_text(text.replace(_FATHER, "@@").replace(_GROOM, _FATHER).replace("@@", _GROOM), encoding="utf-8")
        before = _files(v)
        capsys.readouterr()
        assert _finish(v, "--write") == 1
        assert _files(v) == before
        err = capsys.readouterr().err
        assert "keeper-pin" in err and f'keeper="{_GROOM}"' in err and "foma_lukich_brjukvin" in err
        # The owner writes the keeper the blocks pin (legacy still standing): the warning gone, the finish goes on.
        geni = (v / "geni.py").read_text(encoding="utf-8").replace("     moved=True,\n",
                                                                    f'     keeper="{_GROOM}",\n     moved=True,\n', 1)
        (v / "geni.py").write_text(geni, encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        assert "keeper-pin" not in capsys.readouterr().err
        assert _finish(v, "--write") == 0
        assert f'keeper="{_GROOM}"' in (v / "geni.py").read_text(encoding="utf-8")


def test_finish_converts_a_union_side_left_in_res_names(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`legacy` removed by hand, the union side left in res_names (read as before): not finished — r1-finish writes it
    in keys, the tree the same."""
    plain = _without_legacy(_GENI)
    for name, key in _UNIONS.items():
        plain = plain.replace(f'"{key}"', f'"{name}"')
    with _migrated(tmp_path) as v:
        (v / "geni.py").write_text(plain, encoding="utf-8")
        before = _tree(v, tmp_path / "before")
        capsys.readouterr()
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        after = _tree(v, tmp_path / "after")
    assert "уже завершено" not in capsys.readouterr().err
    assert all(f'"{key}"' in text and f'"{name}"' not in text for name, key in _UNIONS.items())
    assert after == before


def test_finish_converts_a_village_with_no_geni_entry(tmp_path: Path):
    """No `geni(…)` entry at all, a union fold by res_names: written in keys, the translation the same."""
    from verso.ru.pipeline.translate import translate_village
    only = ("from verso.core.targets.geni import GeniDate, GeniEvent, GeniUnion\n"
            "from verso.core.targets.geni.layer import geni_union, location\n\n" + _GENI[_GENI.index("geni_union("):])
    with folds_fixture.village(tmp_path / "village") as v:
        (v / "village.toml").write_text(_R1, encoding="utf-8")
        (v / "geni.py").write_text(only, encoding="utf-8")
        (v / "persons" / "brjukvin.py").write_text("", encoding="utf-8")     # no person of a geni(…) entry
        before = dict(translate_village(v)[0].iter_outputs())
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        assert dict(translate_village(v)[0].iter_outputs()) == before
    assert all(f'"{key}"' in text for key in _UNIONS.values())


def test_finish_refuses_a_union_side_it_cannot_rewrite(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`union_names` given by a name, not written as literals: refused, the res_names left said."""
    written = ('union_names=["foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",\n'
               '                        "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_7_1850"],')
    assert written in _GENI
    names = ('_NAMES = ["foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",\n'
             '          "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_7_1850"]\n\n')
    geni = _GENI.replace(written, "union_names=_NAMES,").replace('geni_union("foma', names + 'geni_union("foma', 1)
    with _migrated(tmp_path, geni) as v:
        before = _files(v)
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    err = capsys.readouterr().err
    assert "foma_lukich_brjukvin_and_agafija_petrovna_m3_1849" in err and "union_names" in err


@pytest.mark.parametrize("command", ["r1_finish", "r1_move"])
def test_a_rewriting_command_without_libcst_says_so(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                    monkeypatch: pytest.MonkeyPatch, command: str):
    """libcst is the extra `[dsl-tools]`: without it the command says so, exit 1, no traceback."""
    import importlib
    import sys
    monkeypatch.setitem(sys.modules, "libcst", None)
    main = importlib.import_module(f"verso.ru.cli.{command}").main
    args = ["--village", str(tmp_path)] + (["r1:a/1/2/birth/1", "r1:a/1/2/birth/2"] if command == "r1_move" else [])
    assert main(args) == 1
    assert "dsl-tools" in capsys.readouterr().err


_REWRITES = {
    "legacy-first": ('geni(legacy=["a", "b"], person_id="x", moved=True)\n',
                     'geni(keeper="r1:k/a", person_id="x", moved=True)\n'),
    "legacy-first-dropped": ('geni(legacy=["a"], person_id="y", moved=True)\n', 'geni(person_id="y", moved=True)\n'),
    "person-keyword": ('geni(person_id="x", legacy=["a", "b"], moved=True)\n',
                       'geni(person_id="x", keeper="r1:k/a", moved=True)\n'),
    "legacy-first-noted": ('geni(\n     # first\n     legacy=["a",  # inside\n             "b"],\n     person_id="y")\n',
                           'geni(\n     # first\n     # inside\n     person_id="y")\n'),
    "last-noted": ('geni("y",\n     legacy=["a",  # inside\n             "b"])\n', 'geni("y",\n     # inside\n)\n'),
    "last-noted-before": ('geni("y",\n     # before\n     legacy=["a"])\n', 'geni("y",\n     # before\n)\n'),
    "last-plain": ('geni("y",\n     legacy=["a"])\n', 'geni("y")\n'),
    "union-tuple": ('geni_union("u", union_names=("n1", "n2"))\n',
                    'geni_union("u", union_names=("r1:u#1", "r1:u#2", "r1:u#3"))\n'),
    "union-noted": ('geni_union("u", union_names=["n1",  # one\n                        "n2"])\n',
                    'geni_union("u", union_names=["r1:u#1",  # one\n                        "r1:u#2", "r1:u#3"])\n'),
}


@pytest.mark.parametrize("name", list(_REWRITES))
def test_the_rewrite(name: str):
    """The rewrite's edges: the person by keyword, `legacy` first or last, its notes kept, a tuple of union names."""
    text, expected = _REWRITES[name]
    plan = r1_finish.Finish(keepers={"x": "r1:k/a"}, union_names={"n1": ["r1:u#1"], "n2": ["r1:u#2", "r1:u#3"]})
    out = r1_finish.rewrite(text, plan)
    compile(out, name, "exec")
    assert out == expected


def test_finish_without_the_map(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """No `r1-map.tsv` (deleted, or never written): nothing to hold the plan to, nothing to delete — finished all the
    same."""
    with _migrated(tmp_path) as v:
        (_geni_dir(v) / MAP_FILE).unlink()
        capsys.readouterr()
        assert _finish(v, "--write") == 0
        assert "legacy" not in (v / "geni.py").read_text(encoding="utf-8")
    assert MAP_FILE not in capsys.readouterr().err


def test_finish_refuses_a_partner_named_by_a_folded_res_name(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`undocumented_partner` naming a profile a fold gathers, by its res_name: the keyed tree refuses it (the name is
    declared nowhere), and so does the finish, nothing written."""
    groom = "_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom"
    with _res_name_village(tmp_path / "labels", _GENI) as probe:
        labels = _minted(probe)[0]
    with _migrated(tmp_path) as v:
        (v / "geni.py").write_text(_GENI + _HINTS.format(partner=groom, child=labels[_MEMBER2]), encoding="utf-8")
        before = _files(v)
        capsys.readouterr()
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    assert groom in capsys.readouterr().err


_STUB = "_1850_00_00_unknown_rs_4_not_recorded_head_of_family"
_NO_IGNATIJ = _GENI.replace(f'geni("ignatij_brjukvin", legacy=["{_STUB}"])\n', "")


@contextmanager
def _migrated_without_ignatij(tmp_path: Path, geni: str) -> Generator[Path]:
    """Заманиловка migrated with no fold of the household's head (his person gone): its stub a profile of its own."""
    assert geni != _GENI
    with folds_fixture.village(tmp_path / "village") as v:
        (v / "geni.py").write_text(geni, encoding="utf-8")
        persons = v / "persons" / "brjukvin.py"
        text = persons.read_text(encoding="utf-8")
        persons.write_text(text[:text.index("# Отец Нила")], encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        assert _run(v, _settled(v), tmp_path, "--write") == 0
        (_geni_dir(v) / MOVED_FILE).unlink()
        assert generate_tf.main(["--village", str(v)]) == 0
        yield v


@pytest.mark.parametrize("geni", [
    _NO_IGNATIJ + f'\ngeni_union("hh", union_names=["head_of_family_4_1850"], undocumented_partner="{_STUB}", '
                  'exclude_children=["_1850_00_00_foma_ignatevich_brjukvin_rs_4_2_family_member"])\n',
    _NO_IGNATIJ.replace("           override=GeniUnion(", f'           undocumented_children=["{_STUB}"],\n'
                                                         "           override=GeniUnion("),
], ids=["partner", "children"])
def test_finish_names_a_head_stub_by_its_household(tmp_path: Path, geni: str):
    """A hint naming the household's head stub no fold gathers: its key `<household>/head`, the tree the same."""
    with _migrated_without_ignatij(tmp_path, geni) as v:
        before = _tree(v, tmp_path / "before")
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        after = _tree(v, tmp_path / "after")
    assert '"r1:Заманиловка/12-3-47/1850/household/4/head"' in text and _STUB not in text
    assert after == before


_NOTED_CALLS = [
    'geni("x",\n     legacy=["a"],  # after\n)\n',
    'geni("x",\n     legacy=["a", "b"], moved=True, keeper="a")\n',
    'geni("x",\n     legacy=["a",  # first\n             "b"],  # tail\n     moved=True)\n',
    'geni("x",\n     legacy=[\n         "a",\n         # trailing note in list\n     ],\n     moved=True)\n',
    'geni(legacy=["a",  # one\n             "b"], person_id="x", moved=True)\n',
]


@pytest.mark.parametrize("text", _NOTED_CALLS)
def test_the_rewrite_keeps_every_note(text: str):
    """Whatever the shape of the call, the rewrite parses, drops `legacy` and keeps every `#` note."""
    import re
    out = r1_finish.rewrite(text, r1_finish.Finish(keepers={"x": "r1:k/a"}))
    compile(out, "geni.py", "exec")
    assert "legacy" not in out
    assert all(note in out for note in re.findall(r"#[^\n]*", text))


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



# Twins of 1850: a girl of the same day, number, parents and godfather as Савва. Their res_names are one for the two
# births (the record's number, not its sex), so each answers two keys.
_TWIN_OLD = '                       god_parent2=person("Анна", "Иванова", "Брюквина"))),'
_TWIN_NEW = '''                       god_parent2=person("Анна", "Иванова", "Брюквина")),
                 birth(7, Gender.FEMALE, 4, 5,
                       child=person("Марфа"),
                       father=person("Фома", "Лукинъ", "Брюквинъ"),
                       mother=person("Агафья", "Петрова"),
                       god_parent1=person("Савва", "Кузьминъ", "Чернилкинъ"))),'''
_GODFATHER = "savva_kuzmich_chernilkin"
_GODFATHER_LABEL = "_1850_03_04_savva_kuzmich_chernilkin_mk_births_7_god_parent_1"
_GODFATHER_PERSON = f'''
person("{_GODFATHER}",
       mention("r1:Заманиловка/12-3-46/1850/birth/m7/godparent1", "{_GODFATHER}"),
       mention("r1:Заманиловка/12-3-46/1850/birth/f7/godparent1", "{_GODFATHER}"))
'''
_GODFATHER_FOLD = f'''
geni("{_GODFATHER}", legacy=["{_GODFATHER_LABEL}"], moved=True)
'''


def _twin_mention(role: str, name: str) -> tuple[str, str]:
    line = f'       mention("r1:Заманиловка/12-3-46/1850/birth/m7/{role}", "{name}"),\n'
    return line, line + line.replace("/m7/", "/f7/")


@contextmanager
def _migrated_twins(tmp_path: Path, *, godfather: bool = False) -> Generator[Path]:
    """Заманиловка with Савва's twin sister, migrated as `_migrated`: Фома's person and Агафья's mention both births
    (generate-tf refuses a `legacy` string that folds a key its person does not mention); with `godfather`, the twins'
    godfather a pending fold of his one res_name."""
    with folds_fixture.village(tmp_path / "village") as v:
        births = v / "1850" / "zamanilovka_births_1850.py"
        text = births.read_text(encoding="utf-8")
        assert _TWIN_OLD in text
        births.write_text(text.replace(_TWIN_OLD, _TWIN_NEW), encoding="utf-8")
        persons = v / "persons" / "brjukvin.py"
        text = persons.read_text(encoding="utf-8")
        for role, name in (("father", "foma_lukich_brjukvin"), ("mother", "agafija_petrovna_brjukvina")):
            old, new = _twin_mention(role, name)
            assert old in text
            text = text.replace(old, new)
        persons.write_text(text + (_GODFATHER_PERSON if godfather else ""), encoding="utf-8")
        (v / "geni.py").write_text(_GENI + (_GODFATHER_FOLD if godfather else ""), encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        assert _run(v, _settled(v), tmp_path, "--write") == 0
        (_geni_dir(v) / MOVED_FILE).unlink()
        assert generate_tf.main(["--village", str(v)]) == 0
        yield v


def test_finish_takes_a_res_name_of_twins_as_its_first_key(tmp_path: Path):
    """A `legacy` res_name and a keeper the twins' births share answer two keys, and fold both (each a mention of the
    fold's person, as generate-tf holds it): the profile is the first key, as the tree takes it — the keeper written
    as it, `legacy` dropped, the tree byte for byte the same."""
    with _migrated_twins(tmp_path) as v:
        tree = _tree(v, tmp_path / "tree-before")
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        assert "legacy" not in text and f'keeper="{_FATHER}"' in text
        assert _tree(v, tmp_path / "tree-after") == tree


def test_finish_writes_the_keeper_of_a_pending_fold_of_one_res_name_of_twins(tmp_path: Path):
    """A pending fold whose one `legacy` string is the twins' godfather's: two mentions fold, so the keeper is written
    out (the first key), as for a fold of two strings — the tree byte for byte the same."""
    with _migrated_twins(tmp_path, godfather=True) as v:
        tree = _tree(v, tmp_path / "tree-before")
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        assert 'keeper="r1:Заманиловка/12-3-46/1850/birth/m7/godparent1"' in text
        assert _tree(v, tmp_path / "tree-after") == tree


def test_finish_refuses_a_map_row_to_a_twins_second_key(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A row of `r1-map.tsv` taking the twins' res_name to the second key: the state would hold a profile the tree
    does not — refused, nothing written."""
    label = "_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother"
    with _migrated_twins(tmp_path) as v:
        rows = _geni_dir(v) / MAP_FILE
        rows.write_text(rows.read_text(encoding="utf-8") + f"geni_profile.{label}\t"
                        'geni_profile.p["r1:Заманиловка/12-3-46/1850/birth/f7/mother"]\n', encoding="utf-8")
        before = _files(v)
        capsys.readouterr()
        assert _finish(v, "--write") == 1
        assert _files(v) == before
    assert label in capsys.readouterr().err
