"""A keyed village's folds (`[geni] addresses = "r1"`) from its persons' mentions, not from `legacy=[…]`: the fold of
a person with a `geni(…)` call is the profiles of its mentions' personas (an implied head: its household's stub),
whatever `legacy` says or does not say. The res_name addresses fold by `legacy` as before.

The village is the folds' Заманиловка (`tests/ru/folds_fixture.py`), invented."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.test_geni_foreach import R1, _BLOCKS, _FATHER, _FATHER_LABEL, _GENI, _GROOM, _MOVED_FILE, _generate, _p, \
    _zamanilovka
from tests.test_geni_foreach import no_fmt  # noqa: F401 — the fixture, by its name
from tests.test_geni_keys import _keys, _minted
from verso.core.records.ids import RecordIds
from verso.ru.pipeline.translate import translate_village
from verso.ru.targets.geni.legacy_config import geni_layer_findings
from verso.ru.targets.geni.translator import Consolidation
from verso.ru.targets.geni.translator.keys import GenerationError

_PERSON = "foma_lukich_brjukvin"
_BRIDE = "r1:Заманиловка/12-3-45/1849/marriage/3/bride"
_MOTHER = "r1:Заманиловка/12-3-46/1850/birth/m7/mother"
_HEAD = "r1:Заманиловка/12-3-47/1850/household/4/head"
_CHILD = "r1:Заманиловка/12-3-46/1850/birth/m7/child"
_CHILD_LABEL = "_1850_03_04_savva_fomich_mk_births_7_child"
_LEGACY = re.compile(r"legacy=\[[^\]]*\],?\s*", re.S)


def _without_legacy(geni: str, keeper: str | None = _FATHER) -> str:
    """`geni.py` with every `legacy=[…]` gone and the res_name keeper written as its mention's id (or gone)."""
    text = _LEGACY.sub("", geni)
    replaced = f'keeper="{keeper}"' if keeper else ""
    return text.replace(f'keeper="{_FATHER_LABEL}",\n     ' if not keeper else f'keeper="{_FATHER_LABEL}"', replaced)


def _tree(out: Path) -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(out.iterdir()) if p.is_file()}


def _declared(out: Path, key: str) -> list[str]:
    """The files whose locals declare `key`."""
    return [name for name, text in _tree(out).items() if f'    "{key}" = {{' in text]


@pytest.mark.usefixtures("no_fmt")
def test_r1_no_legacy_lookup(tmp_path: Path):
    """No `legacy` anywhere: each fold is assembled from its person's mentions — its profile is the person's id, the
    mentions' per-record profiles (an implied head's stub too) are gone into it."""
    out = tmp_path / "out"
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        assert "legacy" not in (v / "geni.py").read_text(encoding="utf-8")
        assert _generate(v, out) == 0
    for person in (_PERSON, "agafija_petrovna_brjukvina", "ignatij_brjukvin"):
        assert _declared(out, person) == ["consolidated_profiles_1.tf"], person
    for persona in (_GROOM, _FATHER, _BRIDE, _MOTHER, _HEAD):
        assert _declared(out, persona) == [], persona
    assert _declared(out, _CHILD) != []                  # a persona no person names keeps its own profile
    assert ("moved", _p(_FATHER), _p(_PERSON)) in _blocks(out)


def _blocks(out: Path) -> list[tuple[str, ...]]:
    text = (out / _MOVED_FILE).read_text(encoding="utf-8")
    return [("moved", m["frm"], m["to"]) if m["frm"] else ("removed", m["gone"]) for m in _BLOCKS.finditer(text)]


@pytest.mark.usefixtures("no_fmt")
def test_r1_tree_with_and_without_legacy_is_one(tmp_path: Path):
    """The same village with `legacy=[…]` and without: every generated file byte for byte the same."""
    with _zamanilovka(tmp_path) as v:
        assert _generate(v, tmp_path / "legacy") == 0
        (v / "geni.py").write_text(_without_legacy(_GENI), encoding="utf-8")
        assert _generate(v, tmp_path / "mentions") == 0
    assert _tree(tmp_path / "legacy") == _tree(tmp_path / "mentions")
    assert _MOVED_FILE in _tree(tmp_path / "mentions")


@pytest.mark.usefixtures("no_fmt")
def test_r1_follows_the_mentions_where_legacy_disagrees(tmp_path: Path):
    """A legacy string naming a record the person does not mention: r1 folds the mentions alone and holds the string
    to nothing; the res_name addresses fold by the string and refuse the disagreement."""
    geni = _GENI.replace('legacy=["_1849_01_20_agafija_petrovna_brjukvina_mk_marriages_3_bride",',
                         f'legacy=["{_CHILD_LABEL}",')
    assert geni != _GENI
    with _zamanilovka(tmp_path, geni) as v:
        assert _generate(v, tmp_path / "r1") == 0
        assert _findings(v) == []
        (v / "village.toml").unlink()
        assert _findings(v) != []
    out = tmp_path / "r1"
    assert _declared(out, _CHILD) != [] and _declared(out, _BRIDE) == [] and _declared(out, _MOTHER) == []
    assert _declared(out, "agafija_petrovna_brjukvina") == ["consolidated_profiles_1.tf"]


def _findings(v: Path) -> list[str]:
    ids = RecordIds.for_village(v)
    gen, _ = translate_village(v, ids=ids)
    return [str(f) for f in geni_layer_findings(v, gen, ids)]


@pytest.mark.usefixtures("no_fmt")
def test_r1_default_keeper_is_the_first_mention(tmp_path: Path):
    """No keeper and no legacy: the fold's `moved` starts at its person's first mention the translation produced."""
    with _zamanilovka(tmp_path, _without_legacy(_GENI, keeper=None)) as v:
        assert "keeper" not in (v / "geni.py").read_text(encoding="utf-8")
        assert _generate(v, tmp_path / "out") == 0
    assert _blocks(tmp_path / "out")[0] == ("moved", _p(_GROOM), _p(_PERSON))


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_fold_whose_mentions_the_translation_does_not_produce_is_refused(tmp_path: Path,
                                                                                capsys: pytest.CaptureFixture[str]):
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        births = v / "1850" / "zamanilovka_births_1850.py"
        census = v / "1850" / "zamanilovka_census_1850.py"
        for path in (births, census):
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace(', 1850,\n', ', 1850, reviewed=False,\n')
                            .replace('\n    1850,\n', '\n    1850, reviewed=False,\n'), encoding="utf-8")
        assert _generate(v, tmp_path / "out") == 2
    err = capsys.readouterr().err
    assert "лицо ignatij_brjukvin: перевод не даёт профиля ни одному его упоминанию" in err and "geni.py:" in err


def test_res_name_consolidation_reads_no_mention():
    """The res_name addresses' consolidation: a move list of res_names, no mention claimed or asked for."""
    c = Consolidation(profile_move_list={"a_1850": "a"})
    assert not c.by_mentions
    assert c.move_to_new_name("a_1850") == "a"


def test_by_mentions_a_res_name_asked_before_it_is_minted_is_settled_by_a_second_translation():
    """A res_name the translation asked of the fold before the appearance it folds was minted: the answer given (not
    folded) is not the finished move list's — noted, and the move list known to a second translation, which holds
    every appearance it mints to it."""
    c = Consolidation(mentions={"r1:x/1/child": "a"})
    who = object()
    c.claim(who, "r1:x/1/child")
    assert not c.in_profile_move_list("a_1850")
    c.minted(who, "a_1850")
    assert c.late == {"a_1850"}
    again = Consolidation(mentions={"r1:x/1/child": "a"}, known=dict(c.profile_move_list))
    assert again.move_to_new_name("a_1850") == "a"          # answered from the start
    again.claim(who, "r1:x/1/child")
    with pytest.raises(GenerationError, match="a_1850"):
        again.check_known()                                 # not minted again
    again.minted(who, "a_1850")
    again.check_known()
    assert not again.late
    with pytest.raises(GenerationError, match="a_1851"):
        again.minted(who, "a_1851")                         # minted otherwise than the first time


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_union_folds_child_minted_later_is_its_fold(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A union fold's `undocumented_children` naming a res_name a later record mints, folded by a person: the fold
    is asked of it before it is minted, and the tree is the one a move list known in advance makes — the child is
    the person's profile, with `legacy` and without."""
    member = "r1:Заманиловка/12-3-47/1850/household/4/member1"
    with _zamanilovka(tmp_path) as v:
        labels, slugs = _minted(v)
        label = labels[member]
        persons = v / "persons" / "brjukvin.py"
        persons.write_text(persons.read_text(encoding="utf-8").replace(
            "from verso.ru.dsl.persons import Death,", "from verso.ru.dsl.persons import Burial, Date, Death,") +
            f'\nperson("nil_ignatevich_x", mention("{member}", "{slugs[member]}"),\n'
            '       fixed=[Burial(Date(1870, month=5, day=2))], known=[Known(Burial(place="Заманиловка"))])\n',
            encoding="utf-8")
        geni = _GENI.replace('union_names=["foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",',
                             f'undocumented_children=["{label}"],\n           '
                             'union_names=["foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",') + \
            f'\ngeni("nil_ignatevich_x", legacy=["{label}"])\n'
        (v / "geni.py").write_text(geni, encoding="utf-8")
        (v / "village.toml").unlink()
        (v / "geni.py").write_text(geni, encoding="utf-8")
        assert _generate(v, tmp_path / "res_name") == 0
        said = capsys.readouterr().err
        (v / "village.toml").write_text(R1, encoding="utf-8")
        assert _generate(v, tmp_path / "legacy") == 0
        assert capsys.readouterr().err == said             # the reports of one translation, made again
        (v / "geni.py").write_text(_without_legacy(geni), encoding="utf-8")
        assert _generate(v, tmp_path / "mentions") == 0
        assert capsys.readouterr().err == said
    assert _tree(tmp_path / "legacy") == _tree(tmp_path / "mentions")
    unions = (tmp_path / "mentions" / "consolidated_unions.tf").read_text(encoding="utf-8")
    assert '"nil_ignatevich_x"' in unions and member not in unions


def test_by_mentions_refuses_a_res_name_of_a_folded_and_an_unfolded_appearance():
    c = Consolidation(mentions={"r1:x/1/child": "a"})
    folded, other = object(), object()
    c.claim(folded, "r1:x/1/child")
    c.minted(folded, "a_1850")
    with pytest.raises(GenerationError, match="a_1850"):
        c.minted(other, "a_1850")
    c = Consolidation(mentions={"r1:x/1/child": "a"})
    c.claim(folded, "r1:x/1/child")
    c.minted(other, "a_1850")
    with pytest.raises(GenerationError, match="a_1850"):
        c.minted(folded, "a_1850")


def test_r1_keys_build_on_the_mentions_fold(tmp_path: Path):
    """`GeniKeys` of a fold by mentions: the canonical is the person's id, reached by its mentions."""
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        gen, keys = _keys(v)
    assert gen.consolidation.by_mentions
    assert keys.ref("geni_profile", _PERSON) == _PERSON
    assert keys.minted_key(gen.profile_minted_for(_appearance(gen, _GROOM))) == _GROOM
    assert (Path(v) / "village.toml").read_text(encoding="utf-8") == R1


def _appearance(gen: object, persona: str) -> object:
    from verso.ru.targets.geni.legacy_config import translated_objects
    ids = RecordIds()
    for _, record_set in gen.fed_sources:  # type: ignore[attr-defined]
        ids.walk({"s": record_set})
    return translated_objects(gen, ids)[0][persona]


def _household_before(v: Path) -> None:
    """A household 3 before household 4 of the roll, its head's father the person 4's implied head is
    (`father_ref`): the father's fold is minted after household 3's union is routed."""
    p = v / "1850" / "zamanilovka_census_1850.py"
    text = p.read_text(encoding="utf-8")
    assert '*page("5об-6",\n          household("4",' in text
    p.write_text(text.replace('''    *page("5об-6",
          household("4",''', '''    *page("5об-6",
          household("3",
                    member(1, person("Сидоръ", "Игнатьевъ", "Брюквинъ"), CensusRole.HEAD, age=35,
                           father_ref="ignatij_brjukvin")),
          household("4",'''), encoding="utf-8")


@pytest.mark.usefixtures("no_fmt")
@pytest.mark.parametrize("legacy", [True, False], ids=["legacy", "mentions"])
def test_r1_a_father_ref_to_a_later_household_is_consolidated(tmp_path: Path, legacy: bool):
    """A roll's `father_ref` union to a fold whose mentions a later household mints is a fold's union, as the
    res_name addresses make it: in `consolidated_unions.tf`, not the household's file."""
    union = "r1:Заманиловка/12-3-47/1850/household/3#father-1"
    with _zamanilovka(tmp_path, _GENI if legacy else _without_legacy(_GENI)) as v:
        _household_before(v)
        assert _generate(v, tmp_path / "out") == 0
    assert _declared(tmp_path / "out", union) == ["consolidated_unions.tf"]


# The fold of Фома with its legacy written in the order its mentions are not (the father's string first) and no keeper.
_LEGACY_REVERSED = _GENI.replace(
    '''     legacy=["_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom",
             "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"],
     keeper="_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",
''', '''     legacy=["_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",
             "_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom"],
''')


@pytest.mark.usefixtures("no_fmt")
def test_r1_default_keeper_while_legacy_stands_is_its_first_string(tmp_path: Path):
    """No keeper, a legacy: the fold's `moved` starts at the mention of its first string, as the res_name
    addresses keep it — not at the person's first mention."""
    assert _LEGACY_REVERSED != _GENI
    with _zamanilovka(tmp_path, _LEGACY_REVERSED) as v:
        assert _generate(v, tmp_path / "out") == 0
    blocks = _blocks(tmp_path / "out")
    assert blocks[0] == ("moved", _p(_FATHER), _p(_PERSON))
    assert ("moved", _p(_GROOM), _p(_PERSON)) not in blocks


@pytest.mark.usefixtures("no_fmt")
@pytest.mark.parametrize("geni", [_LEGACY_REVERSED, _GENI], ids=["legacy-reversed", "keeper"])
def test_r1_migrate_and_generate_tf_write_one_folds_file(tmp_path: Path, geni: str):
    """The folds' state blocks `verso r1-migrate` chains with (the village translated by its res_names, keyed) are
    the ones `verso generate-tf` writes once the village is keyed — the keeper and the absorbed sources alike."""
    from verso.core.pipeline.config import village_config
    from verso.core.pipeline.folds import village_identity
    from verso.ru.cli import generate_tf
    from verso.ru.targets.geni.translator import foreach
    from verso.ru.targets.geni.translator.keys import GeniKeys

    with _zamanilovka(tmp_path, geni, r1=False) as v:
        ids = RecordIds.for_village(v)
        gen, _ = translate_village(v, strict=True, ids=ids)
        keys = GeniKeys.build(gen, ids, village_identity(v), {})
        tree = foreach.render_files(dict(gen.iter_outputs()).items(), keys)
        before, _, _ = generate_tf.keyed_state_blocks(village_config(v), keys, tree, tmp_path)
        (v / "village.toml").write_text(R1, encoding="utf-8")
        assert _generate(v, tmp_path / "out") == 0
    assert before is not None and "moved" in before
    assert (tmp_path / "out" / _MOVED_FILE).read_text(encoding="utf-8") == before
