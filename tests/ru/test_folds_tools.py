"""The folds' tools: `verso folds-check`, `folds-repin`, `folds-index` (the cache) and the editor's rule PRS001."""
from __future__ import annotations

import json
import os
from collections.abc import Iterable
from pathlib import Path

import pytest

from tests.ru.folds_fixture import village
from verso.core.folds.cache import cache_path, read_index_cache, stale
from verso.core.pipeline.folds import village_index
from verso.ru.folds import check, index_cli, slugs
from verso.ru.linters.checks import folds as prs001

PERSONS = Path("persons") / "brjukvin.py"
WRONG = '"r1:Заманиловка/12-3-46/1850/birth/m7/mother", "agafija_petrovna_brjukvina"'
RENAMED = '"r1:Заманиловка/12-3-46/1850/birth/m7/mother", "agafija_brjukvina"'


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_folds_check_clean(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        assert check.main(["--village", str(v)]) == 0
        assert check.main(["--village", str(v), "--translate"]) == 0, capsys.readouterr().err


def test_folds_check_translate_flags_unknown_union(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _edit(v / "geni.py", '"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",',
              '"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849", "nobody_and_noone_m9_1849",')
        assert check.main(["--village", str(v)]) == 0
        assert check.main(["--village", str(v), "--translate"]) == 1
        assert "nobody_and_noone_m9_1849" in capsys.readouterr().err


def test_folds_check_reports_a_stale_slug(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _edit(v / PERSONS, WRONG, RENAMED)
        assert check.main(["--village", str(v)]) == 1
        assert "persons/brjukvin.py:" in capsys.readouterr().err


def test_slugs_rewrite_lists_then_applies(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _edit(v / PERSONS, WRONG, RENAMED)
        before = (v / PERSONS).read_text(encoding="utf-8")
        assert slugs.main(["--village", str(v)]) == 0
        out = capsys.readouterr()
        assert "persons/brjukvin.py:14: r1:Заманиловка/12-3-46/1850/birth/m7/mother: было «agafija_brjukvina» → " \
            "стало «agafija_petrovna_brjukvina»" in out.out
        assert (v / PERSONS).read_text(encoding="utf-8") == before  # listing changes nothing
        assert slugs.main(["--village", str(v), "--yes"]) == 0
        after = (v / PERSONS).read_text(encoding="utf-8")
        assert after == before.replace(RENAMED, WRONG)  # that literal and nothing else
        assert slugs.stale_slugs(v) == []
        assert check.main(["--village", str(v)]) == 0


def test_slugs_rewrite_never_touches_an_unknown_id(tmp_path: Path):
    with village(tmp_path) as v:
        _edit(v / PERSONS, "birth/m7/mother", "birth/m8/mother")
        assert slugs.stale_slugs(v) == []


def test_index_cache_roundtrip_and_staleness(tmp_path: Path):
    with village(tmp_path) as v:
        assert stale(v) and read_index_cache(v) is None
        assert index_cli.main(["--village", str(v)]) == 0
        assert cache_path(v).is_file() and not stale(v)
        cached = read_index_cache(v)
        index = village_index(v)
        assert cached is not None and dict(cached) == dict(index) and dict(cached.records) == dict(index.records)
        dsl = next(v.glob("1850/*.py"))
        later = cache_path(v).stat().st_mtime + 10
        os.utime(dsl, (later, later))
        assert stale(v)


def test_prs001(tmp_path: Path):
    with village(tmp_path) as v:
        path = v / PERSONS
        assert prs001.check_file(path) == []  # no cache: silent
        index_cli.main(["--village", str(v)])
        assert prs001.check_file(path) == []
        _edit(path, WRONG, RENAMED)
        _edit(path, "1849/marriage/3/groom", "1849/marriage/4/groom")
        found = prs001.check_file(path)
        assert len(found) == 2, found
        assert any("marriage/4/groom" in f for f in found)
        assert any("agafija_petrovna_brjukvina" in f for f in found)
        _edit(path, '"head", "nil_ignatevich_brjukvin"', '"father", "nil_ignatevich_brjukvin"')
        assert len(prs001.check_file(path)) == 3


def test_prs001_stale_cache_says_so(tmp_path: Path):
    with village(tmp_path) as v:
        index_cli.main(["--village", str(v)])
        dsl = next(v.glob("1850/*.py"))
        later = cache_path(v).stat().st_mtime + 10
        os.utime(dsl, (later, later))
        found = prs001.check_file_structured(v / PERSONS)
        assert [d["line"] for d in found] == [1]
        assert "индекс устарел" in str(found[0]["message"])


# ── folds-repin --person: a person's id renamed (В8: frozen once applied, changed only here) ─────────────────────

AGAFIJA, CHERNILKINA = "agafija_petrovna_brjukvina", "agafija_petrovna_chernilkina"
R1 = 'schema = 1\n[geni]\naddresses = "r1"\n'
PERSON_IDS = Path("terraform") / "geni" / "_moved_person_ids.tf"
_MOVED = ('moved {\n  from = geni_profile.p["agafija_petrovna_brjukvina"]\n'
          '  to   = geni_profile.p["agafija_petrovna_chernilkina"]\n}\n')


def _keyed(v: Path) -> None:
    """The village keyed by its records' ids, and a `different` that names Агафья by her id."""
    (v / "village.toml").write_text(R1, encoding="utf-8")
    with (v / PERSONS).open("a", encoding="utf-8") as f:
        f.write('\ndifferent("agafija_petrovna_brjukvina", "ignatij_brjukvin")\n')
    text = (v / PERSONS).read_text(encoding="utf-8")
    (v / PERSONS).write_text(text.replace("Residence, implied", "Residence, different, implied"), encoding="utf-8")


def _rename(v: Path, argument: str, held: Iterable[str] = ()) -> int:
    """`folds-repin --person OLD=NEW --yes` over a state that holds `held` (addresses as written) beside the village."""
    from tests.test_r1_migrate import _state
    path = v.parent / "state.json"
    path.write_text(json.dumps(_state(sorted(held), data=False), ensure_ascii=False), encoding="utf-8")
    return slugs.main(["--village", str(v), "--person", argument, "--state", str(path), "--yes"])


def _texts(v: Path) -> dict[str, str]:
    return {str(p.relative_to(v)): p.read_text(encoding="utf-8") for p in sorted(v.rglob("*"))
            if p.is_file() and p.suffix in (".py", ".tf", ".toml", ".tsv")}


def _literals(text: str, value: str) -> int:
    return text.count(f'"{value}"')


def test_person_rename_r1_requires_confirm(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _keyed(v)
        before = _texts(v)
        assert slugs.main(["--village", str(v), "--person", f"{AGAFIJA}={CHERNILKINA}"]) == 0
        out = capsys.readouterr()
        assert _texts(v) == before
        assert not (v / PERSON_IDS).exists()
        assert f"persons/brjukvin.py:12: {AGAFIJA} → {CHERNILKINA}" in out.out
        assert f"persons/brjukvin.py:22: {AGAFIJA} → {CHERNILKINA}" in out.out  # different(…)
        assert f"geni.py:13: {AGAFIJA} → {CHERNILKINA}" in out.out and "--yes" in out.err


def test_person_rename_r1_writes_moved(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _keyed(v)
        persons_before = (v / PERSONS).read_text(encoding="utf-8")
        assert _rename(v, f"{AGAFIJA}={CHERNILKINA}") == 0
        out = capsys.readouterr().out
        persons = (v / PERSONS).read_text(encoding="utf-8")
        geni = (v / "geni.py").read_text(encoding="utf-8")
        # Every reference by id is rewritten — person(…), different(…), geni(…) —, a mention's slug never.
        assert f'person("{CHERNILKINA}",' in persons and f'different("{CHERNILKINA}", "ignatij_brjukvin")' in persons
        assert f'geni("{CHERNILKINA}",' in geni
        assert _literals(persons, AGAFIJA) == 1 == _literals(persons_before, AGAFIJA) - 2
        assert f'birth/m7/mother", "{AGAFIJA}")' in persons
        assert _literals(geni, AGAFIJA) == 0
        tf = (v / PERSON_IDS).read_text(encoding="utf-8")
        assert tf.endswith("\n\n" + _MOVED) and tf.startswith("# ")
        assert "_moved_person_ids.tf" in out
        assert check.main(["--village", str(v)]) == 0
        after = _texts(v)
        # Run again: the rename is done, nothing moves.
        assert _rename(v, f"{AGAFIJA}={CHERNILKINA}") == 0
        assert _texts(v) == after


def test_person_rename_r1_of_a_person_keyed_by_its_persona_writes_no_moved(tmp_path: Path,
                                                                    capsys: pytest.CaptureFixture[str]):
    """Игнатий without a geni(…) entry: his profile is keyed by the persona (`…/household/4/head`), not by his id —
    the id is rewritten, no key moves, and the output says so."""
    with village(tmp_path) as v:
        _keyed(v)
        _edit(v / "geni.py", 'geni("ignatij_brjukvin", legacy=["_1850_00_00_unknown_rs_4_not_recorded_head_of_family"])\n',
              "")
        assert _rename(v, "ignatij_brjukvin=ignatij_nilov_otec") == 0
        out = capsys.readouterr().out
        persons = (v / PERSONS).read_text(encoding="utf-8")
        assert 'person("ignatij_nilov_otec",' in persons and '"ignatij_brjukvin"' not in persons
        assert f'different("{AGAFIJA}", "ignatij_nilov_otec")' in persons
        assert not (v / PERSON_IDS).exists()
        assert "moved не пишется" in out


def test_person_rename_r1_of_a_stale_slug_moves_no_key(tmp_path: Path):
    """A mention's slug is no key: on a keyed village the slugs' rewrite writes no moved."""
    with village(tmp_path) as v:
        (v / "village.toml").write_text(R1, encoding="utf-8")
        _edit(v / PERSONS, WRONG, RENAMED)
        assert slugs.main(["--village", str(v), "--yes"]) == 0
        assert slugs.stale_slugs(v) == [] and not (v / PERSON_IDS).exists()


def test_person_rename_r1_chains_a_second_rename(tmp_path: Path):
    with village(tmp_path) as v:
        _keyed(v)
        assert _rename(v, f"{AGAFIJA}={CHERNILKINA}") == 0
        assert _rename(v, f"{CHERNILKINA}=agafija_chernilkina") == 0
        tf = (v / PERSON_IDS).read_text(encoding="utf-8")
        assert _MOVED in tf
        assert ('moved {\n  from = geni_profile.p["agafija_petrovna_chernilkina"]\n'
                '  to   = geni_profile.p["agafija_chernilkina"]\n}\n') in tf
        assert check.main(["--village", str(v)]) == 0


@pytest.mark.parametrize(("why", "argument", "said"), [
    ("res_name", f"{AGAFIJA}={CHERNILKINA}", "res_name"),
    ("unknown", f"nobody={CHERNILKINA}", "нет лица"),
    ("taken", f"{AGAFIJA}=ignatij_brjukvin", "уже есть"),
    ("not_a_word", f"{AGAFIJA}=agafija petrovna", "без пробелов"),
    ("form", AGAFIJA, "СТАРЫЙ=НОВЫЙ"),
    ("pending_fold", "foma_lukich_brjukvin=foma_brjukvin", "moved=True"),
    ("migration", f"{AGAFIJA}={CHERNILKINA}", "_moved_r1.tf"),
    ("familio", f"{AGAFIJA}={CHERNILKINA}", "familio_kin.py"),
    ("conflict", f"{AGAFIJA}={CHERNILKINA}", "не сцепить"),
    ("pinned", f"{AGAFIJA}={CHERNILKINA}", "lifecycle_ignore_changes"),
    ("left", f"{AGAFIJA}={CHERNILKINA}", "из него ведёт ожидающий moved"),
    ("held", f"{AGAFIJA}={CHERNILKINA}", "он есть в стейте"),
    ("no_state", f"{AGAFIJA}={CHERNILKINA}", "--state"),
])
def test_person_rename_refuses(tmp_path: Path, capsys: pytest.CaptureFixture[str], why: str, argument: str,
                              said: str):
    with village(tmp_path) as v:
        _keyed(v)
        geni_dir = v / "terraform" / "geni"
        geni_dir.mkdir(parents=True, exist_ok=True)
        if why == "res_name":
            (v / "village.toml").unlink()
        elif why == "migration":
            (geni_dir / "_moved_r1.tf").write_text(
                'moved {\n  from = geni_profile.agafija_petrovna_brjukvina\n'
                '  to   = geni_profile.p["agafija_petrovna_brjukvina"]\n}\n', encoding="utf-8")
        elif why == "familio":
            (v / "familio_kin.py").write_text('KIN = {"agafija_petrovna_brjukvina": "mother"}\n', encoding="utf-8")
        elif why == "conflict":
            (geni_dir / "_moved_manual_profiles.tf").write_text(
                'moved {\n  from = geni_profile.p["agafija_petrovna_brjukvina"]\n  to   = geni_profile.p["x"]\n}\n',
                encoding="utf-8")
        elif why == "left":                     # a rename of CHERNILKINA's pending: NEW its moved's from
            (geni_dir / "_moved_person_ids.tf").write_text(
                f'moved {{\n  from = geni_profile.p["{CHERNILKINA}"]\n  to   = geni_profile.p["agafija_ch"]\n}}\n',
                encoding="utf-8")
        elif why == "pinned":
            _edit(v / "geni.py", '"_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother"])',
                  '"_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother"], '
                  'lifecycle_ignore_changes=["projects"])')
        before = _texts(v)
        if why == "no_state":
            assert slugs.main(["--village", str(v), "--person", argument, "--yes"]) == 1
        else:
            assert _rename(v, argument, [f'geni_profile.p["{CHERNILKINA}"]'] if why == "held" else ()) == 1
        assert said in capsys.readouterr().err
        assert _texts(v) == before
