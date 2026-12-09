"""The codemod `verso folds-migrate`: a village's `generate_config_names.py` written as `persons/*.py` and `geni.py`,
then held to the old config by `--check`."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.ru.folds_fixture import RU, village
from verso.core.folds.identity import Identity
from verso.core.folds.load import read_folds
from verso.core.pipeline.folds import village_index
from verso.ru.folds import migrate

CONFIG = "generate_config_names.py"


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def _partition(v: Path) -> set[frozenset[str]]:
    folds, errors = read_folds(v)
    assert not errors
    identity = Identity(folds, village_index(v))
    return {frozenset(identity.members(p.id)) for p in identity.persons()}


def test_migrate_roundtrip_fixture(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path / "a", legacy=True, new=False) as v:
        assert migrate.main(["--village", str(v), "--report", str(tmp_path / "report.md")]) == 0
        assert not (v / CONFIG).exists()
        assert (v / (CONFIG + ".legacy")).is_file()
        assert sorted(p.name for p in (v / "persons").glob("*.py")) == ["_bez_familii.py", "brjukvin.py"]
        assert migrate.main(["--village", str(v), "--check"]) == 0, capsys.readouterr().err
        ours = _partition(v)
        report = (tmp_path / "report.md").read_text(encoding="utf-8")
        assert "- persons: 3, of them explicit (D5): 0" in report
    with village(tmp_path / "b") as w:
        assert ours == _partition(w)  # the hand-written new form folds the same personas


def _copy_of_the_birth(v: Path) -> None:
    """A second copy of the 1850 birth, in another delo: its personas mint the first copy's res_names."""
    births = v / "1850" / "zamanilovka_births_1850.py"
    births.with_name("zamanilovka_births_1850_copy.py").write_text(
        births.read_text(encoding="utf-8").replace('"12", "3", "46"', '"12", "3", "47"')
        .replace("zamanilovka_births_1850 =", "zamanilovka_births_1850_copy ="), encoding="utf-8")


def test_migrate_d5_person_leaves_loose_as_it_was(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A second copy of the birth (another delo) mints the same res_names: those the config does not fold become
    explicit persons (D5), named by their res_name. The old config never wrote that name, so the adapter's text must
    not show it either — a reader (`LooseIndex.is_loose`) asks the text whether the config names a res_name."""
    with village(tmp_path, legacy=True, new=False) as v:
        _copy_of_the_birth(v)
        assert migrate.main(["--village", str(v), "--report", str(tmp_path / "r.md")]) == 0
        report = (tmp_path / "r.md").read_text(encoding="utf-8")
        shared = "_1850_03_04_savva_kuzmich_chernilkin_mk_births_7_god_parent_1"
        assert "of them explicit (D5): 0" not in report
        assert f'person("{shared}",' in (v / "persons" / "chernilkin.py").read_text(encoding="utf-8")
        assert migrate.main(["--village", str(v), "--check"]) == 0, capsys.readouterr().err
        from verso.core.pipeline.config import config_text
        assert shared not in config_text(v)


def test_migrate_d5_apart_writes_different_and_checks(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """The same copy, the shared res_name ruled two people (`--apart`): `different(…)` of its mentions, and the text
    still does not name it."""
    with village(tmp_path, legacy=True, new=False) as v:
        _copy_of_the_birth(v)
        shared = "_1850_03_04_savva_kuzmich_chernilkin_mk_births_7_god_parent_1"
        assert migrate.main(["--village", str(v), "--apart", shared]) == 0
        persons = "".join(p.read_text(encoding="utf-8") for p in (v / "persons").glob("*.py"))
        assert "different(mention(" in persons and f'person("{shared}"' not in persons
        assert migrate.main(["--village", str(v), "--check", "--apart", shared]) == 0, capsys.readouterr().err


_LOOP = """for union_new_name, union_data in profiles_to_consolidate.items():
    _names = union_data["profile_names"]
    assert isinstance(_names, list)  # heterogeneous entry dict; profile_names is always a list
    for union_name in _names:
        profile_move_list[union_name] = union_new_name
"""


@pytest.mark.parametrize("by_hand", ["{}", '{"_1850_03_04_foma_lukich_brjukvin_mk_births_7_father": "foma_lukich_brjukvin"}'])
def test_check_holds_the_move_list_as_the_translator_merges_it(tmp_path: Path, by_hand: str,
                                                                capsys: pytest.CaptureFixture[str]):
    """A config that writes `profile_move_list` by hand, in part or not at all: the translator adds every
    `profile_names` string to it, and the adapter writes them all — the same folds in another order and number."""
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, _LOOP, "")
        _edit(v / CONFIG, "profile_move_list = {}", f"profile_move_list = {by_hand}")
        assert migrate.main(["--village", str(v)]) == 0
        assert migrate.main(["--village", str(v), "--check"]) == 0, capsys.readouterr().err


def test_check_still_finds_a_hand_written_move_it_lost(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A hand-written move no `profile_names` string carries is not in the folds: the merged lists differ."""
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, "profile_move_list = {}",
              'profile_move_list = {"_1850_03_04_savva_mk_births_7_child": "foma_lukich_brjukvin"}')
        assert migrate.main(["--village", str(v)]) == 0
        assert migrate.main(["--village", str(v), "--check"]) == 1
        assert "profile_move_list" in capsys.readouterr().err


def test_an_empty_preference_is_none(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`preference=GeniProfile()` pins nothing — the translator reads it as no preference — so the codemod writes no
    `name=`, and the check holds the two alike."""
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, '"additional_info": [GeniProfile(first_name="Игнатий")],',
              '"additional_info": [GeniProfile(first_name="Игнатий")],\n        "preference": GeniProfile(),')
        assert migrate.main(["--village", str(v)]) == 0, capsys.readouterr().err
        persons = "".join(p.read_text(encoding="utf-8") for p in sorted((v / "persons").glob("*.py")))
        assert "name=" not in persons.split('person("ignatij_brjukvin"')[1].split("person(")[0]
        assert migrate.main(["--village", str(v), "--check"]) == 0, capsys.readouterr().err


@pytest.mark.parametrize("option", ['"undocumented_children": []', '"exclude_children": []',
                                    '"undocumented_partner": ""'])
def test_an_empty_union_option_is_none(tmp_path: Path, option: str, capsys: pytest.CaptureFixture[str]):
    """A union option that says nothing — the translator adds no child and excludes none — the codemod does not write,
    and the check holds the two alike."""
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, '"foma_lukich_brjukvin_and_agafija_petrovna_brjukvina": {',
              '"foma_lukich_brjukvin_and_agafija_petrovna_brjukvina": {\n        ' + option + ",")
        assert migrate.main(["--village", str(v)]) == 0, capsys.readouterr().err
        assert option.split(":")[0].strip('"') not in (v / "geni.py").read_text(encoding="utf-8")
        assert migrate.main(["--village", str(v), "--check"]) == 0, capsys.readouterr().err


def test_the_codemod_writes_the_config_as_the_file_says(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """An `additional_info` item gives a burial its date, and the override its place. The translator writes the
    override's place into the very event the item gave the profile — so the codemod translates a copy of its own, and
    writes the known burial as the file says it: without the place, which stays the override's (`fixed=`)."""
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, 'GeniProfile(death=GeniEvent(date=GeniDate(year=1890, date_range="after"))),',
              'GeniProfile(death=GeniEvent(date=GeniDate(year=1890, date_range="after"))),\n'
              '            GeniProfile(burial=GeniEvent(date=GeniDate(day=16, month=12, year=1890))),')
        _edit(v / CONFIG, '"override": GeniProfile(current_residence=locations["Заманиловка"], about="Из записок семьи."),',
              '"override": GeniProfile(current_residence=locations["Заманиловка"], about="Из записок семьи.",\n'
              '                            burial=GeniEvent(location=locations["Заманиловка"])),')
        assert migrate.main(["--village", str(v)]) == 0, capsys.readouterr().err
        persons = (v / "persons" / "brjukvin.py").read_text(encoding="utf-8")
        assert "Known(Burial(Date(1890, 12, 16)))" in persons
        assert 'fixed=[Burial(place="Заманиловка"), Residence("Заманиловка")]' in persons
        assert migrate.main(["--village", str(v), "--check"]) == 0, capsys.readouterr().err


def test_migrate_places_comments(tmp_path: Path):
    with village(tmp_path, legacy=True, new=False) as v:
        assert migrate.main(["--village", str(v)]) == 0
        persons = (v / "persons" / "brjukvin.py").read_text(encoding="utf-8")
        geni = (v / "geni.py").read_text(encoding="utf-8")
        assert "# Фома: жених 1849 года и отец 1850-го.\nperson(\"foma_lukich_brjukvin\"," in persons
        assert "# Проект держит Geni.\ngeni(\"foma_lukich_brjukvin\"," in geni  # about Geni alone
        assert "Проект" not in persons
        assert "# An invented consolidation config" in geni  # the file's own notes, kept in the private side
        assert "# Отец Нила и Фомы" in (v / "persons" / "_bez_familii.py").read_text(encoding="utf-8")


def test_migrate_drops_dead_and_lists(tmp_path: Path):
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, '"_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother",\n        ],',
              '"_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother",\n            "_1851_nobody_at_all",\n        ],')
        _edit(v / CONFIG, '"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",',
              '"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",\n            "nobody_and_noone_m9_1849",')
        assert migrate.main(["--village", str(v), "--report", str(tmp_path / "r.md")]) == 0
        geni = (v / "geni.py").read_text(encoding="utf-8")
        assert "_1851_nobody_at_all" not in geni and "nobody_and_noone_m9_1849" not in geni
        report = (tmp_path / "r.md").read_text(encoding="utf-8")
        assert "- `agafija_petrovna_brjukvina`: `_1851_nobody_at_all`" in report
        assert "- `foma_lukich_brjukvin_and_agafija_petrovna_brjukvina`: `nobody_and_noone_m9_1849`" in report
        assert migrate.main(["--village", str(v), "--check"]) == 0


def test_migrate_stops_on_a_dead_string_with_state_blocks(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Dropping it would drop its `removed{destroy=false}` (or move the keeper): for an address in state, a destroy."""
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, '"_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",\n        ],',
              '"_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",\n            "_1851_nobody_at_all",\n        ],')
        assert migrate.main(["--village", str(v)]) == 2
        assert "_1851_nobody_at_all" in capsys.readouterr().err
        assert (v / CONFIG).is_file() and not (v / "geni.py").exists()


def test_migrate_stops_on_an_ignored_event_with_a_place(tmp_path: Path):
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, '"ignore": [GeniProfile(middle_name="Игнатьевич")],',
              '"ignore": [GeniProfile(birth=GeniEvent(date=GeniDate(year=1800), location=locations["Заманиловка"]))],')
        assert migrate.main(["--village", str(v)]) == 2


def test_check_compares_the_state_blocks(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path, legacy=True, new=False) as v:
        assert migrate.main(["--village", str(v)]) == 0
        _edit(v / "geni.py", '     keeper="_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",\n', "")
        assert migrate.main(["--village", str(v), "--check"]) == 1
        assert "keeper" in capsys.readouterr().err


RAW = '''city    = "деревня Нигде"
                              country = "Заморье"'''


def test_migrate_keeps_a_place_not_of_the_corpus_raw_in_geni_py(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """The owner's choice (09.12.2026): the place goes raw to `geni.py`, the event stays in `persons/` without it."""
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, '"additional_info": [GeniProfile(last_name="Брюквина", birth_last_name="Чернилкина")],',
              '"additional_info": [GeniProfile(last_name="Брюквина", death=GeniEvent(date=GeniDate(day=20, month=7, '
              "year=1915), location='''" + RAW + "'''), cause_of_death=\"пропала без вести\")],")
        _edit(v / CONFIG, 'about="Из записок семьи."', 'about="""Из записок семьи.\n        Вторая строка."""')
        assert migrate.main(["--village", str(v)]) == 0, capsys.readouterr().err
        persons = (v / "persons" / "brjukvin.py").read_text(encoding="utf-8")
        geni = (v / "geni.py").read_text(encoding="utf-8")
        assert "Death(Date(1915, 7, 20))" in persons and "Нигде" not in persons
        assert "places={\"death\": '''" + RAW + "'''}" in geni
        assert "Из записок семьи.\n        Вторая строка." in geni  # a string's own line break is not re-indented
        assert migrate.main(["--village", str(v), "--check"]) == 0, capsys.readouterr().err


def test_migrate_stops_on_a_place_not_of_the_corpus_in_a_residence(tmp_path: Path,
                                                                   capsys: pytest.CaptureFixture[str]):
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, 'current_residence=locations["Заманиловка"]', 'current_residence="деревня Нигде"')
        assert migrate.main(["--village", str(v)]) == 2
        assert "деревня Нигде" in capsys.readouterr().err
        assert (v / CONFIG).is_file()
        assert not (v / "persons").exists() and not (v / "geni.py").exists()


def test_migrate_stops_on_interleaved_additional_info(tmp_path: Path):
    with village(tmp_path, legacy=True, new=False) as v:
        _edit(v / CONFIG, '"additional_info": [\n            GeniProfile(projects',
              '"additional_info": [\n            GeniProfile(occupation="мельник"),\n            GeniProfile(projects')
        assert migrate.main(["--village", str(v)]) == 2


def test_migrate_geni_first_order_is_kept(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path, legacy=True, new=False) as v:
        assert migrate.main(["--village", str(v)]) == 0
        assert 'additional_info=[GeniProfile(projects=["data.geni_project.zamanilovka.id"]), KNOWN]' in \
            (v / "geni.py").read_text(encoding="utf-8")
        assert migrate.main(["--village", str(v), "--check"]) == 0, capsys.readouterr().err


def test_migrate_refuses_written_folds(tmp_path: Path):
    with village(tmp_path, legacy=True) as v:
        assert migrate.main(["--village", str(v)]) == 2


def test_check_names_the_first_difference(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path, legacy=True, new=False) as v:
        assert migrate.main(["--village", str(v)]) == 0
        _edit(v / "geni.py", "     moved=True,\n", "")
        assert migrate.main(["--village", str(v), "--check"]) == 1
        assert "profiles_to_consolidate['foma_lukich_brjukvin']['generate_moved_block']" in capsys.readouterr().err


def _map(shared: dict[str, list[str]]) -> migrate.Map:
    m = migrate.Map()
    for res_name, personas in shared.items():
        for pid in personas:
            m.order.append(pid)
            m.minted[pid] = res_name
            m.slug[pid] = "petr"
            m.surname[pid] = "Брюквин"
    return m


def test_shared_res_name_becomes_an_explicit_person_or_different():
    m = _map({"_shared": ["r1:V/1/1850/birth/1/father", "r1:V/1/1851/birth/2/father"],
              "_alone": ["r1:V/1/1852/birth/3/father"]})
    result = migrate.Result()
    migrate.implicit_folds(m, result, set())
    assert [p.key for p in result.persons] == ["_shared"] and result.explicit == ["_shared"]
    assert len(result.persons[0].mentions) == 2
    apart = migrate.Result()
    migrate.implicit_folds(m, apart, {"_shared"})
    assert not apart.persons and [k for k, _ in apart.different] == ["_shared"]
    out = migrate.render(apart, "V")
    assert "different(mention(" in out["persons/_bez_familii.py"]
    taken = migrate.Result()
    taken.persons.append(migrate.Person("_shared", [], [], []))
    migrate.implicit_folds(m, taken, set())
    assert len(taken.persons) == 1 and taken.unresolved


def test_file_of_folds_feminine_surnames():
    assert migrate.file_of("Брюквина") == migrate.file_of("Брюквин") == "brjukvin"
    assert migrate.file_of("") == "_bez_familii"


def test_about_geni():
    assert migrate.about_geni(["Слит на Geni с profile-123."])
    assert not migrate.about_geni(["Фома: жених 1849 года.", "На Geni слит."])
    assert migrate.mentions_geni(["Фома: жених 1849 года.", "На Geni слит."])


def test_spans_of_fixture():
    spans = migrate.spans_of((RU / "legacy" / CONFIG).read_text(encoding="utf-8"))
    assert list(spans.profiles) == ["foma_lukich_brjukvin", "agafija_petrovna_brjukvina", "ignatij_brjukvin"]
    assert list(spans.unions) == ["foma_lukich_brjukvin_and_agafija_petrovna_brjukvina"]
