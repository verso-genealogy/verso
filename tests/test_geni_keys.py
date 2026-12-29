"""The keys of the Geni resources from the records' ids (`verso.ru.targets.geni.translator.keys`), behind a village's
`[geni] addresses = "r1"`: computed beside today's translation, nothing rendered, no byte of the tree moved.

The villages are invented: `tests/fixtures/geni_keys/Обломовка` holds one record of every shape a resource is minted
from; the folds' Заманиловка (`tests/ru/folds_fixture.py`) folds by `legacy`; the small ones are written here.
`tests/golden/geni` is the translation of the two fixtures as it stood before the keys (origin/main).
"""
from __future__ import annotations

import json
import shutil
import textwrap
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from tests import village_fixture
from tests.ru import folds_fixture
from verso.core import workspace
from verso.core.pipeline.folds import village_identity, village_index
from verso.core.pipeline.records import export_village
from verso.core.records.ids import RecordIds
from verso.ru.cli.generate_tf import main as generate_tf_main
from verso.ru.pipeline.translate import translate_village
from verso.ru.targets.geni.legacy_config import translated_objects
from verso.ru.targets.geni.translator.keys import (UNION_KEYS_FILE, GenerationError, GeniKeys, _Keyed,
                                                   check_declarations, read_union_keys, unique_labels)
from verso.ru.targets.geni.translator.provenance import Declaration

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "geni_keys"
GOLDEN = Path(__file__).resolve().parent / "golden" / "geni"
OBLOMOVKA = "Обломовка"
SONLIVKA = "Сонливка"


@contextmanager
def _oblomovka(tmp: Path) -> Generator[Path]:
    root = tmp / "root"
    shutil.copytree(FIXTURE, root)
    village_fixture.workspace(tmp, root)
    with workspace.use(root):
        yield root / OBLOMOVKA


@contextmanager
def _village(tmp: Path, files: Mapping[str, str]) -> Generator[Path]:
    """Сонливка of `files` (paths in the village → text) in a workspace of its own."""
    root = tmp / "root"
    for rel, text in files.items():
        path = root / SONLIVKA / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")
    village_fixture.workspace(tmp, root)
    with workspace.use(root):
        yield root / SONLIVKA


def _pins(village: Path) -> dict[str, tuple[str, ...]]:
    """The village's own `terraform/geni/union_keys.tsv` (Обломовка pins its scribe's repeat)."""
    return read_union_keys(village / "terraform" / "geni" / UNION_KEYS_FILE)


def _keys(village: Path, union_keys: Mapping[str, tuple[str, ...]] | None = None) -> tuple[Any, GeniKeys]:
    """The translation of `village` and its keys; `union_keys` the pins, the village's own when not given."""
    ids = RecordIds.for_village(village)
    gen, skipped = translate_village(village, strict=True, ids=ids)
    assert not skipped
    return gen, GeniKeys.build(gen, ids, village_identity(village), _pins(village) if union_keys is None else union_keys)


def _key_of(keys: GeniKeys, rtype: str, label: str) -> str:
    """The key of the declaration written as `label`."""
    found = [key for _, t, written, key in keys.declared() if t == rtype and written == label]
    assert len(found) == 1, (label, found)
    return found[0]


def _minted(village: Path) -> tuple[dict[str, str], dict[str, str]]:
    """(persona id → the label the res_name translation minted for it, persona id → its slug) of `village`."""
    ids = RecordIds.for_village(village)
    gen, _ = translate_village(village, strict=True, ids=ids)
    personas, _records = translated_objects(gen, ids)
    labels = {persona: label for persona, who in personas.items()
              if (label := gen.profile_minted_for(who)) is not None}
    index = village_index(village)
    return labels, {persona: index[persona].slug for persona in index}


_BIRTHS_HEAD = '''\
    from verso.ru.dsl import Gender, Month, birth, birth_month, birth_records, person

    # An invented book: the people, the days, the numbers and the archive are made up.
    sonlivka_births_1860 = birth_records(
        "ГА Глуповской области", "40", "2", "11", "Сонливка", "Ильинская", 1860,
        *birth_month(Month.MAY,
'''
_M3 = '''\
                     birth(3, Gender.MALE, 6, 7,
                           child=person("Ефим"),
                           father=person("Захар", "Лукин", "Пустобрехов"),
                           mother=person("Марфа", "Петрова")),
'''
_M7 = '''\
                     birth(7, Gender.MALE, 20, 21,
                           child=person("Лука"),
                           father=person("Захар", "Лукин", "Пустобрехов"),
                           mother=person("Марфа", "Петрова")),
'''
_BIRTHS = "1860/sonlivka_births_1860.py"
_BOOK = "r1:Сонливка/40-2-11/1860/birth"


def _births(*entries: str) -> str:
    return _BIRTHS_HEAD + "".join(entries) + "                     ),\n    )\n"


def _persons(slugs: Mapping[str, str], **persons: list[str]) -> str:
    """`persons/*.py`: one `person(id, mention(…)…)` a keyword, its personas listed."""
    lines = ["from verso.ru.dsl.persons import mention, person", ""]
    for person, personas in persons.items():
        mentions = ", ".join(f'mention("{p}", "{slugs[p]}")' for p in personas)
        lines.append(f'person("{person}", {mentions})')
    return "\n".join(lines) + "\n"


def _geni(**legacy: list[str]) -> str:
    lines = ["from verso.core.targets.geni.layer import geni", ""]
    lines += [f"geni({person!r}, legacy={labels!r})" for person, labels in legacy.items()]
    return "\n".join(lines) + "\n"


# --- profiles ---------------------------------------------------------------------------------------------------

def test_a_profile_takes_its_persona_id(tmp_path: Path):
    with _village(tmp_path, {_BIRTHS: _births(_M3)}) as v:
        gen, keys = _keys(v)
        labels, _ = _minted(v)
        assert _key_of(keys, "geni_profile", labels[f"{_BOOK}/m3/child"]) == f"{_BOOK}/m3/child"
        b = gen.fed_sources[0][1].records[0]
        assert keys.profile(b.father) == f"{_BOOK}/m3/father"


def test_a_mention_a_person_names_keeps_its_persona_id(tmp_path: Path):
    # Naming a mention in `persons/` moves no label today (only a fold of a geni(…) entry does): nor its key.
    with _village(tmp_path, {_BIRTHS: _births(_M3)}) as v:
        labels, slugs = _minted(v)
        before = _key_of(_keys(v)[1], "geni_profile", labels[f"{_BOOK}/m3/father"])
        (v / "persons").mkdir()
        (v / "persons" / "x.py").write_text(
            _persons(slugs, ivan_petrovich_x=[f"{_BOOK}/m3/father"]), encoding="utf-8")
        _, keys = _keys(v)
        assert _key_of(keys, "geni_profile", labels[f"{_BOOK}/m3/father"]) == before == f"{_BOOK}/m3/father"
        assert _key_of(keys, "geni_profile", labels[f"{_BOOK}/m3/mother"]) == f"{_BOOK}/m3/mother"


def test_a_persons_declarations_under_one_label_keep_their_persona_ids(tmp_path: Path):
    # The scribe's repeat (m5, m5~repeat) mints one label twice: N and N_2. A person with no geni(…) entry folding both
    # fathers folds nothing: each keeps its persona's id, and the references reach the first.
    with _oblomovka(tmp_path) as v:
        labels, slugs = _minted(v)
        book = "r1:Обломовка/21-4-62/1850/birth"
        (v / "persons").mkdir()
        (v / "persons" / "x.py").write_text(
            _persons(slugs, antip_savvich_x=[f"{book}/m5/father", f"{book}/m5~repeat/father"]), encoding="utf-8")
        _, keys = _keys(v)
        label = labels[f"{book}/m5/father"]
        assert _key_of(keys, "geni_profile", label) == f"{book}/m5/father"
        assert _key_of(keys, "geni_profile", f"{label}_2") == f"{book}/m5~repeat/father"
        assert keys.ref("geni_profile", label) == f"{book}/m5/father"


def test_a_roll_whose_head_is_implied_keys_its_stub_by_the_household(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        _, keys = _keys(v)
        household = "r1:Обломовка/21-5-70/1858/household/2"
        assert _key_of(keys, "geni_profile", "_1858_00_00_unknown_rs_2_not_recorded_head_of_family") == \
            f"{household}/head"
        assert _key_of(keys, "geni_union", "head_of_family_2_1858") == f"{household}#head_of_family"


def test_a_canonical_takes_the_id_of_the_person_its_mentions_reach(tmp_path: Path):
    with folds_fixture.village(tmp_path) as v:
        _, keys = _keys(v)
        assert _key_of(keys, "geni_profile", "foma_lukich_brjukvin") == "foma_lukich_brjukvin"
        # The implied head of household 4, folded by its legacy label: the person whose implied(…) names it.
        assert _key_of(keys, "geni_profile", "ignatij_brjukvin") == "ignatij_brjukvin"


def test_a_canonical_no_person_reaches_is_refused(tmp_path: Path):
    # Today's config folds by legacy alone: no person of the folds reaches its canonicals.
    with folds_fixture.village(tmp_path, legacy=True, new=False) as v, \
            pytest.raises(GenerationError, match=r"consolidated_profiles_1\.tf: agafija_petrovna_brjukvina"):
        _keys(v)


def test_an_appearance_minted_twice_is_refused(tmp_path: Path):
    with _village(tmp_path, {_BIRTHS: _births(_M3)}) as v:
        ids = RecordIds.for_village(v)
        gen, _ = translate_village(v, strict=True, ids=ids)
        gen._minted_twice.append(("a", "b"))
        with pytest.raises(GenerationError, match=r"a.*b"):
            GeniKeys.build(gen, ids, village_identity(v))


# --- unions -----------------------------------------------------------------------------------------------------

def test_a_christenings_parents_union_is_its_record_and_parents(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        _, keys = _keys(v)
        book = "r1:Обломовка/21-4-62/1850/birth"
        assert _key_of(keys, "geni_union", "zaharija_trofimovich_lezhebokin_and_anisija_ilinichna_lezhebokina_3_1850") \
            == f"{book}/m3#parents"
        # A union minted for a person of the record: the godmother's husband — that person's persona.
        assert _key_of(keys, "geni_union", "foma_ilich_sonin_and_pelagija_ivanovna_sonina_3_1850") == \
            f"{book}/m3#relative1"
        marriage = "r1:Обломовка/21-4-61/1849/marriage/8"
        kinds = {key.rpartition("#")[2] for _, t, _, key in keys.declared()
                 if t == "geni_union" and key.startswith(f"{marriage}#")}
        assert kinds == {"couple", "groom_parents", "bride_parents", "relative3", "relative4"}


def test_union_key_survives_fold(tmp_path: Path):
    with _village(tmp_path, {_BIRTHS: _births(_M3)}) as v:
        labels, slugs = _minted(v)
        _, before = _keys(v)
        union = [(label, key) for _, t, label, key in before.declared() if t == "geni_union"]
        assert [key for _, key in union] == [f"{_BOOK}/m3#parents"]
        # The father enters a fold, his profile now a canonical: the union is the consolidated one, its key is not.
        (v / "persons").mkdir()
        (v / "persons" / "x.py").write_text(
            _persons(slugs, zahar_lukich_x=[f"{_BOOK}/m3/father"]), encoding="utf-8")
        (v / "geni.py").write_text(_geni(zahar_lukich_x=[labels[f"{_BOOK}/m3/father"]]), encoding="utf-8")
        _, after = _keys(v)
        folded = [(f, key) for f, t, _, key in after.declared() if t == "geni_union"]
        assert folded == [("consolidated_unions.tf", f"{_BOOK}/m3#parents")]
        assert _key_of(after, "geni_profile", "zahar_lukich_x") == "zahar_lukich_x"


def test_roll_unions_by_member(tmp_path: Path):
    census = '''\
        from verso.ru.dsl import CensusRole, census_records, household, member, person

        # An invented roll: the people, their ages, the numbers and the archive are made up.
        sonlivka_census_1858 = census_records(
            "ГА Глуповской области", "40", "3", "12", "Сонливка", 1858,
            household("1",
                      member(1, person("Захар", "Лукин", "Пустобрехов"), CensusRole.HEAD, age=40, record_number=1),
                      member(2, person("Марфа", "Петрова"), CensusRole.WIFE, ref_member=1, age=38, record_number=2),
                      member(3, person("Ефим", "Лукин", "Пустобрехов"), CensusRole.BROTHER, ref_member=1, age=35,
                             record_number=3),
                      member(4, person("Анна", "Ильина"), CensusRole.WIFE, ref_member=3, age=30, record_number=4),
                      member(5, person("Лука", "Ефимов", "Пустобрехов"), CensusRole.SON, ref_member=3, age=6,
                             record_number=5),
                      member(6, person("Илья", "Захаров", "Пустобрехов"), CensusRole.SON, ref_member=1, age=10,
                             record_number=6)),
        )
    '''
    with _village(tmp_path, {"1858/sonlivka_census_1858.py": census}) as v:
        _, keys = _keys(v)
        unions = sorted(key for _, t, _, key in keys.declared() if t == "geni_union")
        # The brothers' parent the roll implies is a union of its own (`#head_of_family`).
        # Each union is labelled by its man's name and record number: the key is built from him alone.
        assert unions == ["r1:Сонливка/40-3-12/1858/household/1#family-1",
                          "r1:Сонливка/40-3-12/1858/household/1#family-3",
                          "r1:Сонливка/40-3-12/1858/household/1#head_of_family"]


def test_merged_union_key_pinned(tmp_path: Path):
    parents = {"zahar_lukich_x": "father", "marfa_petrovna_x": "mother"}
    with _village(tmp_path, {_BIRTHS: _births(_M3, _M7)}) as v:
        labels, slugs = _minted(v)

        def fold(*numbers: str) -> None:
            (v / "persons").mkdir(exist_ok=True)
            (v / "persons" / "x.py").write_text(_persons(slugs, **{
                person: [f"{_BOOK}/{n}/{role}" for n in numbers] for person, role in parents.items()}),
                encoding="utf-8")
            (v / "geni.py").write_text(_geni(**{
                person: [labels[f"{_BOOK}/{n}/{role}"] for n in numbers] for person, role in parents.items()}),
                encoding="utf-8")

        def union(keys: GeniKeys) -> list[str]:
            return [key for f, t, _, key in keys.declared() if t == "geni_union" and f == "consolidated_unions.tf"]

        # Before: the couple's one record, m7.
        (v / _BIRTHS).write_text(textwrap.dedent(_births(_M7)), encoding="utf-8")
        fold("m7")
        assert union(_keys(v)[1]) == [f"{_BOOK}/m7#parents"]
        # An earlier record joins: the smallest source's key would move to it...
        (v / _BIRTHS).write_text(textwrap.dedent(_births(_M3, _M7)), encoding="utf-8")
        fold("m3", "m7")
        assert union(_keys(v)[1]) == [f"{_BOOK}/m3#parents"]
        # ...unless union_keys.tsv pins it.
        tsv = v / "terraform" / "geni" / "union_keys.tsv"
        tsv.parent.mkdir(parents=True)
        tsv.write_text(f"# pinned after apply\n{_BOOK}/m7#parents\t{_BOOK}/m7#parents\n", encoding="utf-8")
        assert union(_keys(v, read_union_keys(tsv))[1]) == [f"{_BOOK}/m7#parents"]


_M10 = _M3.replace("birth(3,", "birth(10,").replace('"Ефим"', '"Лука"').replace(" 6, 7,", " 20, 21,")


def test_a_later_record_joining_a_fold_keeps_its_key(tmp_path: Path):
    # The couple's later child, No. 10: as strings "m10" < "m3"; the numbers in a key are compared as numbers.
    parents = {"zahar_x": "father", "marfa_x": "mother"}
    with _village(tmp_path, {_BIRTHS: _births(_M3, _M10)}) as v:
        labels, slugs = _minted(v)

        def fold(*numbers: str) -> list[str]:
            (v / "persons").mkdir(exist_ok=True)
            (v / "persons" / "x.py").write_text(_persons(slugs, **{
                p: [f"{_BOOK}/{n}/{r}" for n in numbers] for p, r in parents.items()}), encoding="utf-8")
            (v / "geni.py").write_text(_geni(**{
                p: [labels[f"{_BOOK}/{n}/{r}"] for n in numbers] for p, r in parents.items()}), encoding="utf-8")
            return [key for f, t, _, key in _keys(v)[1].declared()
                    if t == "geni_union" and f == "consolidated_unions.tf"]

        (v / _BIRTHS).write_text(textwrap.dedent(_births(_M3)), encoding="utf-8")
        assert fold("m3") == [f"{_BOOK}/m3#parents"]
        (v / _BIRTHS).write_text(textwrap.dedent(_births(_M3, _M10)), encoding="utf-8")
        assert fold("m3", "m10") == [f"{_BOOK}/m3#parents"]


_ROLL = '''\
    from verso.ru.dsl import CensusRole as R, census_records, household, member, person

    # An invented roll: the people, their ages, the numbers and the archive are made up.
    sonlivka_census_1858 = census_records(
        "ГА Глуповской области", "40", "3", "12", "Сонливка", 1858,
        household("3",
                  member(1, person("Савелий", "Карпов", "Небывалов"), R.HEAD, age=50, record_number=31),
                  member(2, person("Арина", "Ильина"), R.WIFE, ref_member=1, age=45, record_number=32),
                  member(7, person("Карп", "Савельев", "Небывалов"), R.SON, ref_member=1, age=17, record_number=37),
                  member(8, person("Василиса", "Петрова"), R.DAUGHTER, ref_member=1, age=16, record_number=38,
                         secondary_role=R.WIFE, secondary_ref_member=7)%s),
    )
'''
_GRANDSON = (',\n                  member(11, person("Петр", "Карпов", "Небывалов"), R.GRANDSON, parent_member=7, age=1,'
             ' record_number=41)')


def test_the_passes_over_one_household_key_one_mans_union_alike(tmp_path: Path):
    # Carp's union is written by the secondary marriage's pass alone, then by it and his children's pass under one
    # label: the key is his, whichever passes wrote it.
    roll = "1858/sonlivka_census_1858.py"
    with _village(tmp_path, {roll: _ROLL % ""}) as v:
        before = {label: key for _, t, label, key in _keys(v)[1].declared() if t == "geni_union"}
        (v / roll).write_text(textwrap.dedent(_ROLL % _GRANDSON), encoding="utf-8")
        after = {label: key for _, t, label, key in _keys(v)[1].declared() if t == "geni_union"}
    label = "karp_savelevich_nebyvalov_rs37_1858"
    assert before[label] == after[label] == "r1:Сонливка/40-3-12/1858/household/3#family-7"


_TWO_WIVES = '''\
    from verso.ru.dsl import CensusRole as R, census_records, household, member, person

    # An invented roll: the people, their ages, the numbers and the archive are made up.
    sonlivka_census_1897 = census_records(
        "ГА Глуповской области", "40", "3", "12", "Сонливка", 1897,
        household("6",
                  member(5, person("Ферапонт", "Мокеев", "Пустопорожнев"), R.HEAD, age=30, record_number=21),
                  member(6, person("Феврония", "Тихонова"), R.WIFE, ref_member=5, age=28, record_number=22),
                  member(8, person("Пелагея", "Мокеева"), R.SISTER, ref_member=5, age=25, record_number=24,
                         secondary_role=R.WIFE, secondary_ref_member=5)),
    )
'''


def test_one_mans_unions_with_two_wives_are_two_keys(tmp_path: Path):
    # Member 5's union with the wife of the roll and the one another document tells of, both folded: two unions under
    # two labels of his and a wife's names, each keyed by the members its label is built from.
    household = "r1:Сонливка/40-3-12/1897/household/6"
    with _village(tmp_path, {"1897/sonlivka_census_1897.py": _TWO_WIVES}) as v:
        labels, slugs = _minted(v)
        folds = {"ferapont_x": "member5", "fevronija_x": "member6", "pelageja_x": "member8"}
        (v / "persons").mkdir()
        (v / "persons" / "x.py").write_text(
            _persons(slugs, **{p: [f"{household}/{m}"] for p, m in folds.items()}), encoding="utf-8")
        (v / "geni.py").write_text(_geni(**{p: [labels[f"{household}/{m}"]] for p, m in folds.items()}),
                                   encoding="utf-8")
        _, keys = _keys(v)
    unions = {label: key for _, t, label, key in keys.declared() if t == "geni_union"}
    assert unions == {"ferapont_x_and_fevronija_x": f"{household}#family-5-6",
                      "ferapont_x_and_pelageja_x": f"{household}#family-5-8"}


_BROTHER_OF_TWO_WIVES = '''\
    from verso.ru.dsl import CensusRole as R, census_records, household, member, person

    # An invented roll: the people, their ages, the numbers and the archive are made up.
    sonlivka_census_1858 = census_records(
        "ГА Глуповской области", "40", "3", "12", "Сонливка", 1858,
        household("4",
                  member(1, person("Савелий", "Карпов", "Небывалов"), R.HEAD, age=50, record_number=31),
                  member(2, person("Мокей", "Карпов", "Небывалов"), R.BROTHER, ref_member=1, age=44, record_number=32),
                  member(3, person("Фока"), R.SON, ref_member=2, age=20, record_number=33, secondary_role=R.SON,
                         secondary_ref_member=6),
                  member(4, person("Лука"), R.SON, ref_member=2, age=9, record_number=34, secondary_role=R.SON,
                         secondary_ref_member=5),
                  member(5, person("Арина", "Ильина"), R.WIFE, ref_member=2, age=40, record_number=35)%s),
    )
'''
_FIRST_WIFE = ',\n                  member(6, person("Дарья", "Петрова"), R.WIFE, ref_member=2, hidden=True)'
_BROTHERS_HOUSE = "r1:Сонливка/40-3-12/1858/household/4"


def test_a_wife_other_than_the_first_listed_is_keyed_beside_her_husband(tmp_path: Path):
    # The union of the wife the roll lists keeps its key once the first wife is restored; hers is keyed by both.
    roll = "1858/sonlivka_census_1858.py"
    with _village(tmp_path, {roll: _BROTHER_OF_TWO_WIVES % ""}) as v:
        before = {key for _, t, _, key in _keys(v)[1].declared() if t == "geni_union"}
        (v / roll).write_text(textwrap.dedent(_BROTHER_OF_TWO_WIVES % _FIRST_WIFE), encoding="utf-8")
        after = {key for _, t, _, key in _keys(v)[1].declared() if t == "geni_union"}
    assert f"{_BROTHERS_HOUSE}#family-2" in before
    assert after == before | {f"{_BROTHERS_HOUSE}#family-2-6"}


@pytest.mark.parametrize(("first", "second", "unions"), [
    # The one key both wives' unions answered to gathers both still, as a fold written before said it did.
    (None, "family-2", {"arina_x": {"Фока", "Лука"}}),
    # Each named by her own: two folds.
    ("family-2-6", "family-2", {"arina_x": {"Лука"}, "darja_x": {"Фока"}}),
])
def test_a_fold_names_either_wifes_union(tmp_path: Path, first, second, unions):
    roll = "1858/sonlivka_census_1858.py"
    folds = {"mokej_x": "member2", "arina_x": "member5", "darja_x": "member6"}
    with _village(tmp_path, {roll: _BROTHER_OF_TWO_WIVES % _FIRST_WIFE,
                             "village.toml": 'schema = 1\n[geni]\naddresses = "r1"\n'}) as v:
        _, slugs = _minted(v)
        (v / "persons").mkdir()
        (v / "persons" / "x.py").write_text(
            _persons(slugs, **{p: [f"{_BROTHERS_HOUSE}/{m}"] for p, m in folds.items()}), encoding="utf-8")
        lines = ["from verso.core.targets.geni.layer import geni, geni_union", "", *(f"geni({p!r})" for p in folds)]
        for wife, key in (("arina_x", second), ("darja_x", first)):
            if key is not None:
                lines.append(f'geni_union("mokej_x_and_{wife}", union_names=["{_BROTHERS_HOUSE}#{key}"])')
        (v / "geni.py").write_text("\n".join(lines) + "\n", encoding="utf-8")
        gen, _ = _keys(v)
        members = gen.fed_sources[0][1].households[0].members
        names = {gen.profile_minted_for(m.person): m.person.name_modern for m in members}
        found = {u.partner_2: {names[c] for c in u.children} for u in gen._consolidated_unions.values()
                 if u.partner_1 == "mokej_x"}
    assert found == unions


_HEAD_AND_SON = '''\
    from verso.ru.dsl import CensusRole as R, census_records, household, member, person

    # An invented roll: the people, their ages, the numbers and the archive are made up.
    sonlivka_census_1858 = census_records(
        "ГА Глуповской области", "40", "3", "12", "Сонливка", 1858,
        household("5",
                  member(1, person("Нил", "Игнатьев", "Пустобрехов"), R.HEAD, age=40, record_number=1),
                  member(4, person("Иван", "Нилов", "Пустобрехов"), R.SON, ref_member=1, age=10, record_number=4)%s),
    )
'''
_WIFE = ',\n                  member(5, person("Марья", "Петрова"), R.WIFE, ref_member=1, age=35, record_number=5)'


def test_a_wife_appended_to_a_roll_keeps_the_heads_union_key(tmp_path: Path):
    # The head's union with his son is written under his own label; a wife appended joins it under that label: the
    # label is built from his name alone, and so is the key.
    roll = "1858/sonlivka_census_1858.py"
    with _village(tmp_path, {roll: _HEAD_AND_SON % ""}) as v:
        before = {label: key for _, t, label, key in _keys(v)[1].declared() if t == "geni_union"}
        (v / roll).write_text(textwrap.dedent(_HEAD_AND_SON % _WIFE), encoding="utf-8")
        after = {label: key for _, t, label, key in _keys(v)[1].declared() if t == "geni_union"}
    assert before == after == {"nil_ignatevich_pustobrehov_rs1_1858": "r1:Сонливка/40-3-12/1858/household/5#family-1"}


def test_a_union_of_several_records_by_a_coincidence_of_labels_needs_its_pin(tmp_path: Path):
    # The scribe's repeat m5, m5~repeat: its parents' unions meet under one label, one Geni union today.
    book = "r1:Обломовка/21-4-62/1850/birth"
    with _oblomovka(tmp_path) as v:
        with pytest.raises(GenerationError, match=rf"antipa_savvich_hrapov_and_mavra_zaharovna_hrapova_5_1850: .*"
                                                  rf"{book}/m5#parents;{book}/m5~repeat#parents"):
            _keys(v, {})
        # Addressing no resource (a village with no Geni tree), it takes its first key unpinned.
        ids = RecordIds.for_village(v)
        gen, _ = translate_village(v, strict=True, ids=ids)
        loose = GeniKeys.build(gen, ids, village_identity(v), addressed=False)
        assert _key_of(loose, "geni_union", "antipa_savvich_hrapov_and_mavra_zaharovna_hrapova_5_1850") == \
            f"{book}/m5#parents"
        _, keys = _keys(v)                                   # the fixture's union_keys.tsv pins it
        assert _key_of(keys, "geni_union", "antipa_savvich_hrapov_and_mavra_zaharovna_hrapova_5_1850") == \
            f"{book}/m5#parents"


def test_a_reference_resolves_as_terraform_resolves_it():
    # `x`, `x` and a natural `x_2` are written `x`, `x_2`, `x_2_2`: `geni_profile.x_2` is the second `x`.
    declarations = [Declaration("a.tf", "geni_profile", "x", object()), Declaration("a.tf", "geni_profile", "x", object()),
                    Declaration("b.tf", "geni_profile", "x_2", object())]
    written = unique_labels(declarations)
    assert written == ["x", "x_2", "x_2_2"]
    keys = GeniKeys([_Keyed(d, w, k) for d, w, k in zip(declarations, written, ["kA", "kB", "kC"], strict=True)],
                    {}, {}, None)
    assert [keys.ref("geni_profile", label) for label in written] == ["kA", "kB", "kC"]


@pytest.mark.parametrize(("text", "line", "first"), [("K\tS1\nK\tS2\n", 2, 1), ("K1\tS1;S2\n\nK2\tS2\n", 3, 1)])
def test_union_keys_conflicts_are_refused(tmp_path: Path, text: str, line: int, first: int):
    tsv = tmp_path / "union_keys.tsv"
    tsv.write_text(text, encoding="utf-8")
    with pytest.raises(GenerationError, match=rf"union_keys\.tsv:{line}: .* {first}$"):
        read_union_keys(tsv)


def test_a_pin_of_a_book_with_a_part_reads_each_source_whole(tmp_path: Path):
    # `;` is also an id's own, between a book's shelfmark and its part (a roll's `archive_suffix`).
    roll = "r1:Сонливка/40-2-11;part-2/1834/household"
    tsv = tmp_path / "union_keys.tsv"
    tsv.write_text(f"{roll}/1#family-1\t{roll}/1#family-1;{_BOOK}/m3#parents;{roll}/4#family-2\n", encoding="utf-8")
    assert read_union_keys(tsv) == {f"{roll}/1#family-1": (f"{roll}/1#family-1", f"{_BOOK}/m3#parents",
                                                          f"{roll}/4#family-2")}


def test_what_cannot_be_keyed_is_a_generation_error(tmp_path: Path):
    """No assert stands for a refusal: a resource of a type with no key, a document or union of no source."""
    class Gen:
        def __init__(self, rtype: str, obj: object) -> None:
            self.fed_sources: list[object] = []
            self._d = [Declaration("a.tf", rtype, "x", obj)]

        def minted_twice(self) -> list[object]:
            return []

        def declarations(self) -> list[Declaration]:
            return self._d

        def iter_outputs(self) -> list[tuple[str, str]]:
            return [("a.tf", f'resource "{self._d[0].rtype}" "x" {{\n}}\n')]

    with _village(tmp_path, {_BIRTHS: _births(_M3)}) as v:
        ids, identity = RecordIds.for_village(v), village_identity(v)
        for rtype, obj, message in (("geni_project", object(), "geni_project"), ("geni_document", object(), "a.tf: x"),
                                    ("geni_union", object(), "a.tf: x")):
            with pytest.raises(GenerationError, match=message):
                GeniKeys.build(Gen(rtype, obj), ids, identity)


def test_two_pins_for_one_union_are_refused(tmp_path: Path):
    # The scribe's repeat m5, m5~repeat merged into one union: each source pinned to a key of its own.
    with _oblomovka(tmp_path) as v:
        book = "r1:Обломовка/21-4-62/1850/birth"
        pins = {f"{book}/m5#parents": (f"{book}/m5#parents",), "elsewhere": (f"{book}/m5~repeat#parents",)}
        with pytest.raises(GenerationError, match="elsewhere"):
            _keys(v, pins)


def test_a_duplicate_key_is_refused(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        book = "r1:Обломовка/21-4-62/1850/birth"
        with pytest.raises(GenerationError, match=r"geni_union.*one\b|geni_union.*один"):
            _keys(v, {**_pins(v), "one": (f"{book}/m3#parents", f"{book}/f3#parents")})


def test_a_union_keys_line_without_a_tab_is_refused(tmp_path: Path):
    tsv = tmp_path / "union_keys.tsv"
    tsv.write_text("r1:x#parents r1:y#parents\n", encoding="utf-8")
    with pytest.raises(GenerationError, match=r"union_keys\.tsv:1"):
        read_union_keys(tsv)
    assert read_union_keys(tmp_path / "none.tsv") == {}


# --- documents --------------------------------------------------------------------------------------------------

def test_a_repeat_is_cited_by_its_tag(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        gen, keys = _keys(v)
        book = "r1:Обломовка/21-4-62/1850/birth"
        assert _key_of(keys, "geni_document", "birth_of_tit_antipovich_5_1850") == f"{book}/m5"
        assert _key_of(keys, "geni_document", "birth_of_tit_antipovich_5_1850_2") == f"{book}/m5~repeat"
        assert keys.legacy_name("geni_profile", f"{book}/m5~repeat/child") == \
            "_1850_04_02_tit_antipovich_hrapov_mk_births_5_child_2"
        assert keys.ref("geni_profile", "_1850_04_02_tit_antipovich_hrapov_mk_births_5_child") == f"{book}/m5/child"
        repeat = next(s for _, s in gen.fed_sources if hasattr(s, "records") and s.year == 1850).records[-1]
        assert keys.profile(repeat.child) == f"{book}/m5~repeat/child"


def test_a_sets_document_takes_the_records_jsons_document_id(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        _, keys = _keys(v)
        lists = [key for f, t, _, key in keys.declared() if t == "geni_document" and f == "list_1917.tf"]
        export_village(v, tmp_path / "export")
        doc = json.loads((tmp_path / "export" / OBLOMOVKA / "1917" / "oblomovka_list_1917.json").read_text("utf-8"))
        assert lists == [d["id"] for d in doc["documents"]] == ["r1:Обломовка/30-1-8/1917/listed",
                                                               "r1:Обломовка/30-1-8/1917/listed~district2"]
        cards = [key for f, t, _, key in keys.declared() if t == "geni_document" and f == "ext_1941.tf"]
        assert cards[:2] == [cards[0], f"{cards[0]}#scan-2"]


_LIST_HEAD = '''\
from verso.ru.dsl import listed_person, name_list_records, person

# An invented list: the people and the archive are made up.
'''
_LIST = '''\
{name} = name_list_records(
    "ГА Глуповской области", "30", "1", "9", "Сонливка", 1917,
    listed_person({number}, person("{given}", "Антипович", "Храпов"), age=60),
    document_type="Список избирателей",{tag}
)
'''


def _list(name: str, number: int, given: str, tag: str | None = None) -> str:
    return _LIST.format(name=name, number=number, given=given, tag="" if tag is None else f"\n    tag={tag!r},")


@pytest.mark.parametrize("where", ["one file", "a file sorted earlier"])
def test_a_name_lists_key_is_never_counted(tmp_path: Path, where: str):
    # A list of its book is keyed by the book (`…/listed`); a second inserted before it would take that key and move
    # the first's to `listed~2`: refused, the new one states its tag.
    old = "1917/sonlivka_list_1917.py"
    new = old if where == "one file" else "1917/a_list_1917.py"
    book = "r1:Сонливка/30-1-9/1917/listed"

    def files(tag: str | None) -> dict[str, str]:
        first, second = _list("new_list", 3, "Сидор", tag), _list("old_list", 7, "Нил")
        if new == old:
            return {old: _LIST_HEAD + first + "\n" + second}
        return {new: _LIST_HEAD + first, old: _LIST_HEAD + second}

    def lists(v: Path) -> list[str]:
        return [key for _, t, _, key in _keys(v)[1].declared() if t == "geni_document"]

    with _village(tmp_path / "a", {old: _LIST_HEAD + _list("old_list", 7, "Нил")}) as v:
        assert lists(v) == [book]
    with _village(tmp_path / "b", files(None)) as v:
        first, second = (f"{new}:4", f"{old}:10") if new == old else (f"{new}:4", f"{old}:4")
        with pytest.raises(GenerationError, match=rf"{first}\b.*{second}\b.*tag="):
            _keys(v)
    with _village(tmp_path / "c", files("d3")) as v:
        assert sorted(lists(v)) == [book, f"{book}~d3"]


def test_a_listed_person_counted_after_a_new_one_keys_nothing(tmp_path: Path):
    # A list's records share their book's numbering, the tagged set's too: a No. 4 added to the first list would take
    # Gleb's id (`listed/4`) and move his to `listed/4~2`, updating his live profile with the new man's data.
    with _oblomovka(tmp_path) as v:
        lists = v / "1917" / "oblomovka_list_1917.py"
        text = lists.read_text(encoding="utf-8")
        lists.write_text(text.replace('age=61),\n', 'age=61),\n    listed_person(4, person("Ефим", "Нилович", "Храпов"), age=30),\n',
                                      1), encoding="utf-8")
        book = "r1:Обломовка/30-1-8/1917/listed"
        with pytest.raises(GenerationError) as refused:
            _keys(v)
    said = str(refused.value)
    assert "tag=" in said and f"1917/oblomovka_list_1917.py:16: {book}/4~2, " in said
    assert said.endswith(f"1917/oblomovka_list_1917.py:9 ({book}/4)")


def test_a_birth_counted_after_one_inserted_before_keys_nothing(tmp_path: Path):
    # No. 3 entered again before the one that held `m3`: every record whose id is counted is named, once.
    repeat = _M3.replace('"Ефим"', '"Лука"')
    with _village(tmp_path, {_BIRTHS: _births(_M3)}) as v:
        assert _keys(v)[1]
        (v / _BIRTHS).write_text(textwrap.dedent(_births(repeat, _M3, _M3.replace('"Ефим"', '"Илья"'))),
                                 encoding="utf-8")
        with pytest.raises(GenerationError) as refused:
            _keys(v)
    said = str(refused.value)
    assert f"{_BIRTHS}:11: {_BOOK}/m3~2," in said and f"{_BIRTHS}:15: {_BOOK}/m3~3," in said
    assert said.count(f"{_BIRTHS}:7 ") == 2 and "tag=" in said


_NUMBERLESS = _M3.replace("birth(3,", "birth(None,")


def test_many_counted_records_are_refused_at_once(tmp_path: Path):
    # 800 numberless christenings: `_2` … `_800`, each named with its line — read once a file, not once a record.
    import time
    with _village(tmp_path, {_BIRTHS: _births(*[_NUMBERLESS] * 800)}) as v:
        ids = RecordIds.for_village(v)
        gen, _ = translate_village(v, strict=True, ids=ids)
        started = time.perf_counter()
        with pytest.raises(GenerationError) as refused:
            GeniKeys.build(gen, ids, village_identity(v))
        took = time.perf_counter() - started
    said = str(refused.value)
    assert said.count("\n") == 799 and f"{_BIRTHS}:3203: {_BOOK}/m_800, " in said
    assert took < 10, took


# --- the guard and the neutrality -------------------------------------------------------------------------------

def test_every_declaration_is_recorded_as_written(tmp_path: Path):
    """The declarations recorded are, file by file, the `resource` headers of the output — on a village of every
    shape, on one folded by legacy and on the mini corpus — so a site writing a resource it does not record fails."""
    with _oblomovka(tmp_path / "a") as v:
        gen, _ = translate_village(v, strict=True)
        assert len(check_declarations(gen)) > 100
    with folds_fixture.village(tmp_path / "b") as v:
        gen, _ = translate_village(v, strict=True)
        assert any(d.canonical for d in check_declarations(gen))
    root = village_fixture.root(tmp_path / "c")
    village_fixture.workspace(tmp_path / "c", root)
    with workspace.use(root):
        gen, _ = translate_village(root / "Маниловка", strict=True)
        assert check_declarations(gen)
    gen._declared["mk_1900_birth.tf"].pop()
    with pytest.raises(GenerationError, match=r"mk_1900_birth\.tf"):
        check_declarations(gen)


@pytest.mark.parametrize("village", [OBLOMOVKA, "Заманиловка"])
def test_the_tree_is_origin_mains_byte_for_byte(tmp_path: Path, village: str):
    """The keys are recorded beside the translation and move none of its bytes (`tests/golden/geni`, written by
    the translator before them)."""
    context = _oblomovka(tmp_path) if village == OBLOMOVKA else folds_fixture.village(tmp_path)
    with context as v:
        gen, _ = translate_village(v, strict=True)
        outputs = dict(gen.iter_outputs())
    golden = {p.name: p.read_text(encoding="utf-8") for p in (GOLDEN / village).iterdir()}
    assert outputs == golden


def test_generate_tf_in_r1_mode_stops_on_a_key_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _oblomovka(tmp_path) as v:
        (v / "village.toml").write_text('schema = 1\n[geni]\naddresses = "r1"\n', encoding="utf-8")
        tsv = v / "terraform" / "geni" / "union_keys.tsv"
        book = "r1:Обломовка/21-4-62/1850/birth"
        tsv.write_text(tsv.read_text(encoding="utf-8") + f"one\t{book}/m3#parents;{book}/f3#parents\n",
                       encoding="utf-8")
        assert generate_tf_main(["--village", str(v), "--output-dir", str(tmp_path / "out")]) == 2
    assert "geni_union" in capsys.readouterr().err
    assert not list((tmp_path / "out").glob("*.tf"))
