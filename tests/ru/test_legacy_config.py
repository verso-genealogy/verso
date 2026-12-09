"""The Geni layer (`geni.py`) and the adapter that rebuilds today's consolidation structures from the folds."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.ru.folds_fixture import RU, village
from verso.core.folds import FoldError, FoldErrors
from verso.core.pipeline.config import config_text, has_folds, load_config, village_config
from verso.core.records.ids import RecordIds
from verso.ru.pipeline.translate import translate_village
from verso.ru.targets.geni.legacy_config import geni_layer_findings, structure


def _old() -> object:
    return load_config(RU / "legacy" / "generate_config_names.py")


def test_legacy_config_roundtrip_fixture(tmp_path: Path):
    with village(tmp_path) as v:
        new = village_config(v)
        old = _old()
        for name in ("profiles_to_consolidate", "unions_to_consolidate", "profile_move_list", "union_move_list_v2"):
            assert structure(getattr(new, name)) == structure(getattr(old, name)), name
            assert list(getattr(new, name)) == list(getattr(old, name)), name
        for key, entry in old.profiles_to_consolidate.items():  # type: ignore[attr-defined]
            assert [structure(i) for i in entry.get("additional_info", [])] == \
                [structure(i) for i in new.profiles_to_consolidate[key].get("additional_info", [])]


def test_both_forms_present_is_refused(tmp_path: Path):
    with village(tmp_path, legacy=True) as v, pytest.raises(FoldError, match="нужна одна форма"):
        village_config(v)


def test_load_config_missing_path_maps_to_village(tmp_path: Path):
    with village(tmp_path) as v:
        assert has_folds(v)
        missing = load_config(v / "generate_config_names.py")
        assert "foma_lukich_brjukvin" in missing.profiles_to_consolidate
        (v / "generate_config_names.py.legacy").write_text("raise SystemExit('never read')\n", encoding="utf-8")
        assert structure(load_config(v / "generate_config_names.py.legacy").profiles_to_consolidate) == \
            structure(missing.profiles_to_consolidate)


def test_keeper_must_be_in_legacy(tmp_path: Path):
    with village(tmp_path) as v:
        geni = v / "geni.py"
        geni.write_text(geni.read_text(encoding="utf-8").replace(
            'keeper="_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"', 'keeper="_1850_elsewhere"'),
            encoding="utf-8")
        with pytest.raises(FoldErrors, match=r"geni\.py:\d+: keeper _1850_elsewhere: его нет среди legacy"):
            village_config(v)


def test_unread_raw_field_in_geni_py_is_refused(tmp_path: Path):
    with village(tmp_path) as v:
        geni = v / "geni.py"
        text = geni.read_text(encoding="utf-8")
        geni.write_text(text.replace('override=GeniProfile(about="Из записок семьи.")',
                                     'override=GeniProfile(about="Из записок семьи.", source_date="1890")'),
                        encoding="utf-8")
        with pytest.raises(FoldErrors, match=r"override\.source_date: его не читает ни одна цель"):
            village_config(v)
        geni.write_text(text.replace('override=GeniProfile(about="Из записок семьи.")',
                                     'override=GeniProfile(about="Из записок семьи.", occupation="пономарь")'),
                        encoding="utf-8")
        with pytest.raises(FoldErrors, match="известное о персоне — в persons/"):
            village_config(v)


def test_is_loose_reads_new_text(tmp_path: Path):
    with village(tmp_path) as v:
        text = config_text(v)
        assert "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father" in text
        assert "Отец Нила и Фомы" in text and "Проект держит Geni" in text
    with village(tmp_path / "old", legacy=True, new=False) as v:
        assert "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father" in config_text(v)


def _findings(v: Path) -> list[str]:
    ids = RecordIds()
    gen, _ = translate_village(v, ids=ids)
    return [str(f) for f in geni_layer_findings(v, gen, ids)]


def test_check_geni_layer_passes_the_fixture(tmp_path: Path):
    with village(tmp_path) as v:
        assert _findings(v) == []


def test_check_geni_layer_flags_unknown_union_name(tmp_path: Path):
    with village(tmp_path) as v:
        geni = v / "geni.py"
        geni.write_text(geni.read_text(encoding="utf-8").replace(
            '"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",',
            '"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849", "nobody_and_nobody_9_1849",'), encoding="utf-8")
        found = _findings(v)
        assert len(found) == 1 and found[0].startswith("geni.py:") and "nobody_and_nobody_9_1849" in found[0]


def test_check_geni_layer_flags_legacy_mention_mismatch(tmp_path: Path):
    """A mention the person folds whose profile no legacy string of the person reaches, and a string that folds a
    persona the person does not mention: both named, never followed."""
    with village(tmp_path) as v:
        persons = v / "persons" / "brjukvin.py"
        persons.write_text(persons.read_text(encoding="utf-8").replace(
            '       mention("r1:Заманиловка/12-3-45/1849/marriage/3/groom", "foma_lukich_brjukvin"),\n', ""),
            encoding="utf-8")
        found = _findings(v)
        assert any("_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom" in f and "marriage/3/groom" in f
                   for f in found), found
    with village(tmp_path / "2") as v:
        geni = v / "geni.py"
        geni.write_text(geni.read_text(encoding="utf-8").replace(
            'legacy=["_1849_01_20_agafija_petrovna_brjukvina_mk_marriages_3_bride",\n             ', "legacy=["),
            encoding="utf-8")
        found = _findings(v)
        assert any(f.startswith("persons/brjukvin.py:") and "marriage/3/bride" in f for f in found), found


def test_the_fixture_translates_alike_in_both_forms(tmp_path: Path):
    with village(tmp_path / "new") as v:
        new, _ = translate_village(v)
        new_tf = dict(new._outputs)  # pyright: ignore[reportPrivateUsage]
    with village(tmp_path / "old", legacy=True, new=False) as v:
        old, _ = translate_village(v)
        old_tf = dict(old._outputs)  # pyright: ignore[reportPrivateUsage]
    assert new_tf == old_tf and any("consolidated" in name for name in new_tf)


def test_a_person_with_options_and_no_geni_entry_is_refused(tmp_path: Path):
    with village(tmp_path) as v:
        geni = v / "geni.py"
        geni.write_text(geni.read_text(encoding="utf-8").replace(
            'geni("ignatij_brjukvin", legacy=["_1850_00_00_unknown_rs_4_not_recorded_head_of_family"])\n', ""),
            encoding="utf-8")
        with pytest.raises(FoldErrors, match="ignatij_brjukvin: свойства без geni"):
            village_config(v)


def test_imp001_holds_geni_py_to_the_models_and_the_layer():
    from verso.ru.linters import dsllint
    path = RU / "new" / "geni.py"
    linters = dsllint.linters_for(path)
    assert [lt.name for lt in linters] == ["dsl_imports"]
    assert [i for lt in linters for i in lt.structured(path)] == []


def test_a_fold_with_no_geni_entry_must_share_a_res_name(tmp_path: Path):
    """Without a `geni(…)` entry a person reaches Geni by its res_name alone: two mentions of two profiles would stay
    apart there, and the fold would do nothing."""
    with village(tmp_path) as v:
        geni = v / "geni.py"
        text = geni.read_text(encoding="utf-8")
        start = text.index('geni("agafija_petrovna_brjukvina",')
        geni.write_text(text[:start] + text[text.index('geni("ignatij_brjukvin"'):], encoding="utf-8")
        persons = v / "persons" / "brjukvin.py"
        persons.write_text(persons.read_text(encoding="utf-8").replace(
            ',\n       known=[Known(Name(surname="Брюквина", maiden="Чернилкина"))])', ")"), encoding="utf-8")
        ids = RecordIds()
        gen, _ = translate_village(v, ids=ids)
        found = [str(e) for e in geni_layer_findings(v, gen, ids)]
        assert any("agafija_petrovna_brjukvina" in f and "geni(…)" in f for f in found), found


def test_raw_place_goes_to_the_one_event_with_no_place(tmp_path: Path):
    with village(tmp_path) as v:
        geni = v / "geni.py"
        geni.write_text(geni.read_text(encoding="utf-8").replace(
            'geni("agafija_petrovna_brjukvina",',
            'geni("agafija_petrovna_brjukvina", places={"death": "city = \\"Нигде\\""},'), encoding="utf-8")
        persons = v / "persons" / "brjukvin.py"
        text = persons.read_text(encoding="utf-8")
        persons.write_text(text.replace('known=[Known(Name(surname="Брюквина", maiden="Чернилкина"))])',
                                        'known=[Known(Name(surname="Брюквина", maiden="Чернилкина"), Death(after=1900))])'),
                           encoding="utf-8")
        entry = village_config(v).profiles_to_consolidate["agafija_petrovna_brjukvina"]
        death = entry["additional_info"][0].death
        assert death.location == 'city = "Нигде"' and death.date.year == 1900
        persons.write_text(text, encoding="utf-8")  # no death to take it
        with pytest.raises(FoldErrors, match="places: death"):
            village_config(v)


def test_raw_place_must_not_be_a_corpus_place(tmp_path: Path):
    with village(tmp_path) as v:
        geni = v / "geni.py"
        geni.write_text(geni.read_text(encoding="utf-8").replace(
            'geni("agafija_petrovna_brjukvina",',
            'geni("agafija_petrovna_brjukvina", places={"death": location("Заманиловка")},'), encoding="utf-8")
        with pytest.raises(FoldErrors, match="Заманиловка"):
            village_config(v)


def test_the_text_leaves_out_the_ids_no_geni_entry_carries(tmp_path: Path):
    """A person no `geni(…)` call carries is joined by its mentions' shared res_name (D5) — a name the old config
    never wrote. Its id is left out of the text where `person(…)` and `different(…)` say it; a comment keeps it, as
    the old config's comment did, and so does a carried person's id."""
    with village(tmp_path) as v:
        (v / "persons" / "chernilkin.py").write_text(
            'from verso.ru.dsl.persons import different, mention, person\n\n'
            '# savva_two_copies: одна запись в двух экземплярах.\n'
            'person("savva_two_copies",\n'
            '       mention("r1:Заманиловка/12-3-46/1850/birth/m7/godparent1", "savva_kuzmich_chernilkin"))\n'
            'different(mention("r1:Заманиловка/12-3-46/1850/birth/m7/godparent2", "anna_ivanovna"), '
            '"savva_two_copies")\n', encoding="utf-8")
        text = config_text(v)
        assert text.count("savva_two_copies") == 1  # the comment's
        assert 'person("",' in text and '"anna_ivanovna"), "")' in text
        assert 'person("foma_lukich_brjukvin",' in text


def test_the_text_blanks_by_lines_as_ast_counts_them(tmp_path: Path):
    """A form feed in a comment ends a line for `str.splitlines`, not for `ast`: the blanked literal stays in place."""
    with village(tmp_path) as v:
        (v / "persons" / "chernilkin.py").write_text(
            'from verso.ru.dsl.persons import mention, person\n\n'
            '# лист\x0cоборот\n'
            'person("savva_two_copies",\n'
            '       mention("r1:Заманиловка/12-3-46/1850/birth/m7/godparent1", "savva_kuzmich_chernilkin"))\n',
            encoding="utf-8")
        text = config_text(v)
        assert '# лист\x0cоборот\nperson("",\n' in text
        assert "savva_two_copies" not in text
