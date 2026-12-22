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


# The union fold's res_names and the keys of the unions they name.
_UNIONS = {"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849": "r1:Заманиловка/12-3-45/1849/marriage/3#couple",
           "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_7_1850": "r1:Заманиловка/12-3-46/1850/birth/m7#parents"}


def _without_legacy(geni: str, keeper: str | None = _FATHER, v: Path | None = None) -> str:
    """`geni.py` with every `legacy=[…]` gone, the res_name keeper written as its mention's id (or gone), and the union
    side in keys: the union fold's names, and (`v` given) every other label of the village's translation as the key of
    its persona."""
    text = _LEGACY.sub("", geni)
    replaced = f'keeper="{keeper}"' if keeper else ""
    text = text.replace(f'keeper="{_FATHER_LABEL}",\n     ' if not keeper else f'keeper="{_FATHER_LABEL}"', replaced)
    for name, key in _UNIONS.items():
        text = text.replace(f'"{name}"', f'"{key}"')
    for persona, label in (_minted(v)[0] if v is not None else {}).items():
        text = text.replace(f'"{label}"', f'"{persona}"')
    return text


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
def test_r1_refuses_a_legacy_that_disagrees_with_the_mentions(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """While `legacy` stands, a keyed village folds by it as the res_name addresses do, and holds it to the mentions:
    a string naming a record the person does not mention is refused, not followed nor dropped."""
    geni = _GENI.replace('legacy=["_1849_01_20_agafija_petrovna_brjukvina_mk_marriages_3_bride",',
                         f'legacy=["{_CHILD_LABEL}",')
    assert geni != _GENI
    with _zamanilovka(tmp_path, geni) as v:
        assert _findings(v) != []
        assert _generate(v, tmp_path / "r1") == 2
    err = capsys.readouterr().err
    assert f"legacy {_CHILD_LABEL} сводит {_CHILD}, а персона agafija_petrovna_brjukvina его не упоминает" in err


def _findings(v: Path) -> list[str]:
    ids = RecordIds.for_village(v)
    gen, _ = translate_village(v, ids=ids)
    return [str(f) for f in geni_layer_findings(v, gen, ids)]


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


_MEMBER = "r1:Заманиловка/12-3-47/1850/household/4/member1"


def _a_child_minted_later(v: Path) -> str:
    """A union fold's `undocumented_children` naming the res_name of household 4's member 1, whom a person
    `nil_ignatevich_x` folds: the union is built before the roll mints it. The `geni.py` written, returned."""
    labels, slugs = _minted(v)
    label = labels[_MEMBER]
    persons = v / "persons" / "brjukvin.py"
    persons.write_text(persons.read_text(encoding="utf-8").replace(
        "from verso.ru.dsl.persons import Death,", "from verso.ru.dsl.persons import Burial, Date, Death,") +
        f'\nperson("nil_ignatevich_x", mention("{_MEMBER}", "{slugs[_MEMBER]}"),\n'
        '       fixed=[Burial(Date(1870, month=5, day=2))], known=[Known(Burial(place="Заманиловка"))])\n',
        encoding="utf-8")
    geni = _GENI.replace('union_names=["foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",',
                         f'undocumented_children=["{label}"],\n           '
                         'union_names=["foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",') + \
        f'\ngeni("nil_ignatevich_x", legacy=["{label}"])\n'
    (v / "geni.py").write_text(geni, encoding="utf-8")
    return geni


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_union_folds_child_minted_later_is_its_fold(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A union fold's `undocumented_children` naming a res_name a later record mints, folded by a person: the fold
    is asked of it before it is minted, and the tree is the one a move list known in advance makes — the child is
    the person's profile, with `legacy` and without."""
    with _zamanilovka(tmp_path) as v:
        geni = _a_child_minted_later(v)
        (v / "village.toml").unlink()
        (v / "geni.py").write_text(geni, encoding="utf-8")
        assert _generate(v, tmp_path / "res_name") == 0
        said = capsys.readouterr().err
        (v / "village.toml").write_text(R1, encoding="utf-8")
        assert _generate(v, tmp_path / "legacy") == 0
        assert capsys.readouterr().err == said             # the reports of one translation, made again
        (v / "geni.py").write_text(_without_legacy(geni, v=v), encoding="utf-8")
        assert _generate(v, tmp_path / "mentions") == 0
        assert capsys.readouterr().err == said
    assert _tree(tmp_path / "legacy") == _tree(tmp_path / "mentions")
    unions = (tmp_path / "mentions" / "consolidated_unions.tf").read_text(encoding="utf-8")
    assert '"nil_ignatevich_x"' in unions and _MEMBER not in unions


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


def _a_second_roll(v: Path) -> None:
    """A second roll of the year, numbered apart, whose household 4 has an implied head no person names: its stub
    takes the res_name the first roll's does, which `ignatij_brjukvin` folds — a fold by mentions refuses it."""
    src = (v / "1850" / "zamanilovka_census_1850.py").read_text(encoding="utf-8")
    copy = src.replace('"47"', '"48"').replace("zamanilovka_census_1850 =", "zamanilovka_census_1850_b =") \
        .replace('"Нилъ"', '"Лука"').replace('"Фома"', '"Савва"')
    assert copy.count("zamanilovka_census_1850_b =") == 1 and '"48"' in copy
    (v / "1850" / "zamanilovka_census_1850_b.py").write_text(copy, encoding="utf-8")


_SHARED = "_1850_00_00_unknown_rs_4_not_recorded_head_of_family: это res_name и упоминания, которое сводит " \
          "ignatij_brjukvin, и упоминания вне сводов"


def test_folds_check_translate_says_a_fold_it_cannot_make(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`verso folds-check --translate`: a fold by mentions the translation refuses is a finding — said, exit 1."""
    from verso.ru.folds.check import main as folds_check
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        _a_second_roll(v)
        assert folds_check(["--village", str(v), "--translate"]) == 1
    assert _SHARED in capsys.readouterr().err


@pytest.mark.parametrize("command", [["generate-timeline"], ["facts"], ["date-order"]])
def test_a_fold_refused_out_of_a_command_is_said(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                 command: list[str]):
    """Any `verso <command>` that translates a village: a fold by mentions the translation refuses is said in the
    catalog's words, not a traceback; exit non-zero."""
    from verso.core.cli import main as verso
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        _a_second_roll(v)
        assert verso([command[0], *command[1:], "--village", str(v)]) != 0
    err = capsys.readouterr().err
    assert _SHARED in err and "Traceback" not in err


def _a_mention_in_two_persons(v: Path, *, entry: bool) -> None:
    """A second person, `foma_vtoroj`, who mentions Фома's groom too (with a `geni(…)` entry of its own when
    `entry`)."""
    persons = v / "persons" / "brjukvin.py"
    persons.write_text(persons.read_text(encoding="utf-8") +
                       f'\nperson("foma_vtoroj", mention("{_GROOM}", "foma_lukich_brjukvin"))\n', encoding="utf-8")
    if entry:
        geni = v / "geni.py"
        geni.write_text(geni.read_text(encoding="utf-8") + '\ngeni("foma_vtoroj")\n', encoding="utf-8")


@pytest.mark.usefixtures("no_fmt")
@pytest.mark.parametrize("entry", [True, False], ids=["entry", "no-entry"])
def test_r1_generate_tf_says_a_mention_in_two_persons(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                      entry: bool):
    """`verso generate-tf`: a mention two persons claim is the folds' error, said with its site — exit 2."""
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        _a_mention_in_two_persons(v, entry=entry)
        assert _generate(v, tmp_path / "out") == 2
    err = capsys.readouterr().err
    assert "persons/brjukvin.py:" in err and f"{_GROOM} уже в персоне foma_lukich_brjukvin" in err


@pytest.mark.parametrize("entry", [True, False], ids=["entry", "no-entry"])
def test_by_mentions_a_mention_in_two_persons_folds_neither(tmp_path: Path, entry: bool):
    """A reader that never loads the identity (the translation of `verso facts`, of `verso timeline`): the folds
    by mentions refuse a mention two persons claim, as the identity does, rather than give it to the first."""
    from verso.core.folds.model import FoldErrors
    from verso.core.pipeline.config import village_config
    with _zamanilovka(tmp_path, _without_legacy(_GENI)) as v:
        _a_mention_in_two_persons(v, entry=entry)
        with pytest.raises(FoldErrors, match="уже в персоне foma_lukich_brjukvin"):
            village_config(v)


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_second_translation_says_nothing_twice(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A fold by mentions translated again (`settle`): a file the walk skips is said once, as one translation says
    it — by `verso generate-tf` and by every reader that calls `translate_village`."""
    with _zamanilovka(tmp_path) as v:
        broken = v / "1850" / "zamanilovka_broken_1850.py"
        broken.write_text("raise ValueError('сломано')\n", encoding="utf-8")
        assert _generate(v, tmp_path / "once") == 0
        said = capsys.readouterr().err.count("warning: skipping")
        assert said >= 1
        broken.unlink()
        (v / "geni.py").write_text(_without_legacy(_a_child_minted_later(v), v=v), encoding="utf-8")
        broken.write_text("raise ValueError('сломано')\n", encoding="utf-8")
        capsys.readouterr()
        assert _generate(v, tmp_path / "out") == 0
        assert capsys.readouterr().err.count("warning: skipping") == said
        gen, skipped = translate_village(v)
        assert gen.consolidation.known is not None and len(skipped) == 1
        assert capsys.readouterr().err.count("warning: skipping") == 1


def test_by_mentions_a_second_translation_keeps_the_config_given(tmp_path: Path):
    """`translate_village(config=…)` of a fold by mentions translated again: the second translation is the given
    config's too, not the village's own read again."""
    from verso.core.pipeline.config import village_config
    from verso.core.targets.geni import GeniProfile
    with _zamanilovka(tmp_path) as v:
        (v / "geni.py").write_text(_without_legacy(_a_child_minted_later(v), v=v), encoding="utf-8")
        config = village_config(v)
        config.profiles_to_consolidate[_PERSON]["override"] = GeniProfile(about="Из другого списка.")
        gen, _ = translate_village(v, config=config)
    assert gen.consolidation.known is not None
    assert "Из другого списка." in (gen.canonical_profiles()[_PERSON].about or "")


_HOUSEHOLD = "r1:Заманиловка/12-3-47/1850/household/4"
_STUB_LABEL = "_1850_00_00_unknown_rs_4_not_recorded_head_of_family"


def test_r1_while_legacy_stands_folds_by_legacy(tmp_path: Path):
    """A keyed village with `legacy` folds by it — the res_name addresses' consolidation, its spelling aliases and
    stripped surnames too; with none left, by the persons' mentions."""
    from verso.core.pipeline.config import village_config
    from verso.ru.pipeline.translate import make_consolidation
    with _zamanilovka(tmp_path) as v:
        assert not make_consolidation(village_config(v)).by_mentions
        (v / "geni.py").write_text(_without_legacy(_GENI), encoding="utf-8")
        assert make_consolidation(village_config(v)).by_mentions


def _stub_in_foma(v: Path) -> None:
    """Household 4's head stub folded by Фома's legacy, and no person's `implied(…)` naming it."""
    geni = _GENI.replace('''             "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"],''',
                         f'''             "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",
             "{_STUB_LABEL}"],''').replace(f'geni("ignatij_brjukvin", legacy=["{_STUB_LABEL}"])\n', "")
    assert geni.count(_STUB_LABEL) == 1
    (v / "geni.py").write_text(geni, encoding="utf-8")
    persons = v / "persons" / "brjukvin.py"
    text = persons.read_text(encoding="utf-8")
    start = text.index("# Отец Нила и Фомы")
    persons.write_text(text[:start], encoding="utf-8")


@pytest.mark.usefixtures("no_fmt")
def test_r1_refuses_a_legacy_stub_no_implied_names(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """While `legacy` stands, a string folding a household's head stub needs the person's `implied(…)` of it — the
    fold a mention keeps once `legacy` is gone: refused, saying what to write, by generate-tf and folds-check."""
    from verso.ru.folds.check import main as folds_check
    implied = f'implied("{_HOUSEHOLD}", "head", "nil_ignatevich_brjukvin")'
    with _zamanilovka(tmp_path) as v:
        _stub_in_foma(v)
        assert _generate(v, tmp_path / "out") == 2
        assert implied in capsys.readouterr().err
        assert folds_check(["--village", str(v), "--translate"]) == 1
        err = capsys.readouterr().err
    assert implied in err and _STUB_LABEL in err and _PERSON in err


@pytest.mark.usefixtures("no_fmt")
def test_res_name_addresses_keep_a_legacy_stub_no_implied_names(tmp_path: Path):
    """The res_name addresses fold such a stub by its string, as before."""
    with _zamanilovka(tmp_path, r1=False) as v:
        _stub_in_foma(v)
        assert _generate(v, tmp_path / "out") == 0


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_keeper_and_a_hint_in_an_older_spelling_resolve_while_legacy_stands(tmp_path: Path):
    """A keeper, a legacy string and a union fold's `undocumented_children` written with the surname the res_name
    no longer carries: they fold, keep and point as the res_name addresses resolve them — the tree of the names
    written as minted."""
    mother = "_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother"
    hint = '\ngeni_union("head_of_family_4_1850_fold", union_names=["head_of_family_4_1850"],\n' \
           '           undocumented_children=["{}"])\n'
    old_father, old_mother = "_1850_03_04_foma_lukich_mk_births_7_father", "_1850_03_04_agafija_petrovna_mk_births_7_mother"
    with _zamanilovka(tmp_path, _GENI + hint.format(mother)) as v:
        assert _generate(v, tmp_path / "minted") == 0
        (v / "geni.py").write_text(_GENI.replace(_FATHER_LABEL, old_father).replace(mother, old_mother) +
                                   hint.format(old_mother), encoding="utf-8")
        assert _generate(v, tmp_path / "older") == 0
    unions = (tmp_path / "minted" / "consolidated_unions.tf").read_text(encoding="utf-8")
    assert 'local.profile_id["agafija_petrovna_brjukvina"]' in unions.split("#head_of_family")[1]
    assert _tree(tmp_path / "older") == _tree(tmp_path / "minted")


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_mention_legacy_drops_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A mention whose string `legacy` lost: the translation, FKN001 and merge-plan would read the folds alike, but
    the mention would fold nothing — refused, by generate-tf and folds-check."""
    from verso.ru.folds.check import main as folds_check
    geni = _GENI.replace(',\n             "_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother"]', ']')
    assert geni != _GENI
    with _zamanilovka(tmp_path, geni) as v:
        assert _generate(v, tmp_path / "out") == 2
        assert f"{_MOTHER}: его профиль" in capsys.readouterr().err
        assert folds_check(["--village", str(v), "--translate"]) == 1
    assert f"{_MOTHER}: его профиль" in capsys.readouterr().err


# --- the no-legacy state and the move to it

_NOLEGACY = _without_legacy(_GENI)


@pytest.mark.usefixtures("no_fmt")
def test_r1_refuses_a_village_mixing_legacy_and_mentions(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A keyed village whose folds are some by `legacy` and some by mentions alone is refused wherever its folds are
    read — the translation of every producer, generate-tf as `verso facts` — naming both groups."""
    from verso.core.cli import main as verso
    from verso.core.folds.model import FoldErrors
    from verso.core.pipeline.config import village_config
    from verso.ru.folds.check import main as folds_check
    mixed = _NOLEGACY.replace('geni("ignatij_brjukvin", )', f'geni("ignatij_brjukvin", legacy=["{_STUB_LABEL}"])')
    assert mixed != _NOLEGACY
    with _zamanilovka(tmp_path, mixed) as v:
        with pytest.raises(FoldErrors, match="ignatij_brjukvin") as raised:
            village_config(v)
        assert "foma_lukich_brjukvin" in str(raised.value) and "agafija_petrovna_brjukvina" in str(raised.value)
        assert _generate(v, tmp_path / "out") == 2
        capsys.readouterr()
        assert verso(["facts", "--village", str(v)]) == 1
        assert folds_check(["--village", str(v)]) == 1
    err = capsys.readouterr().err
    assert err.count("ignatij_brjukvin") == 2
    assert "ignatij_brjukvin" in err and "foma_lukich_brjukvin" in err and "Traceback" not in err


def _stale_bride(v: Path) -> None:
    """Агафья's bride mention names marriage 9, which the book does not hold (an id shifted)."""
    persons = v / "persons" / "brjukvin.py"
    text = persons.read_text(encoding="utf-8")
    assert _BRIDE in text
    persons.write_text(text.replace(_BRIDE, "r1:Заманиловка/12-3-45/1849/marriage/9/bride"), encoding="utf-8")


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_stale_mention_is_refused_by_every_producer(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """With no legacy, a mention whose persona no record holds would fold nothing: every translation refuses it."""
    from verso.core.cli import main as verso
    from verso.core.folds.model import FoldError
    stale = "r1:Заманиловка/12-3-45/1849/marriage/9/bride"
    with _zamanilovka(tmp_path, _NOLEGACY) as v:
        _stale_bride(v)
        with pytest.raises(FoldError, match="marriage/9/bride"):
            translate_village(v)
        assert verso(["generate-timeline", "--village", str(v)]) == 1
        assert stale in capsys.readouterr().err
        assert _generate(v, tmp_path / "out") == 2
    assert stale in capsys.readouterr().err


@pytest.mark.usefixtures("no_fmt")
def test_r1_without_legacy_a_moved_fold_needs_its_keeper(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """With no legacy, a `moved=True` fold that names no `keeper` is refused — removing `legacy` would otherwise move
    its default keeper where the legacy order was not the mentions' — by generate-tf and folds-check."""
    from verso.ru.folds.check import main as folds_check
    with _zamanilovka(tmp_path, _without_legacy(_GENI, keeper=None)) as v:
        assert _generate(v, tmp_path / "out") == 2
        assert "foma_lukich_brjukvin" in capsys.readouterr().err
        assert folds_check(["--village", str(v), "--translate"]) == 1
    err = capsys.readouterr().err
    assert "foma_lukich_brjukvin" in err and "keeper" in err


def test_r1_without_legacy_merge_plan_and_fkn001_say_they_cannot_read_the_folds(tmp_path: Path,
                                                                                capsys: pytest.CaptureFixture[str]):
    """With no legacy the folds are known only to a translation: `verso merge-plan` refuses the village, FKN001
    says once that it did not check it — neither reads an empty move list in silence."""
    import json
    from verso.ru.consolidation import merge_plan as mp
    from verso.ru.familio.lint_kin import lint_file
    with _zamanilovka(tmp_path, _NOLEGACY) as v:
        with pytest.raises(SystemExit, match="merge-plan"):
            mp.load_move_list(v)
        (v / "_plan.json").write_text(json.dumps({"resource_changes": []}), encoding="utf-8")
        with pytest.raises(SystemExit):
            mp.main(["--village", str(v), "--json"])
        kin = v / "familio_kin.py"
        kin.write_text(f'KIN: dict[str, str | None] = {{\n    "{_CHILD_LABEL}": None,\n}}\n', encoding="utf-8")
        capsys.readouterr()
        assert lint_file(kin) == [] and lint_file(kin) == []
    err = capsys.readouterr().err
    assert err.count("FKN001") == 1


def test_r1_without_legacy_a_res_name_keeper_is_said_to_be_a_mention(tmp_path: Path):
    """With no legacy, a keeper written as a res_name: it must be the id of one of the person's mentions."""
    from verso.core.folds.model import FoldErrors
    from verso.core.pipeline.config import village_config
    geni = _without_legacy(_GENI, keeper=_FATHER_LABEL)
    with _zamanilovka(tmp_path, geni) as v:
        with pytest.raises(FoldErrors) as raised:
            village_config(v)
    assert _FATHER_LABEL in str(raised.value) and "legacy" not in str(raised.value)


# --- the union side by keys, once legacy is gone

_GODPARENT = "r1:Заманиловка/12-3-46/1850/birth/m7/godparent2"
_MEMBER2 = "r1:Заманиловка/12-3-47/1850/household/4/member2"
_HINTS = '\ngeni_union("ignatij_brjukvin", undocumented_partner="{partner}", exclude_children=["{child}"])\n'


@pytest.mark.usefixtures("no_fmt")
def test_r1_union_side_by_keys_is_the_legacy_tree(tmp_path: Path):
    """No legacy: a union fold names its unions by their keys (`<record>#<kind>`), its hints their profiles by theirs (a
    mention's id) — the tree the village gives with legacy and res_names, byte for byte, the hints acting as before."""
    with _zamanilovka(tmp_path) as v:
        labels = _minted(v)[0]
        assert _generate(v, tmp_path / "bare") == 0
        hints = _HINTS.format(partner=labels[_GODPARENT], child=labels[_MEMBER2])
        (v / "geni.py").write_text(_GENI + hints, encoding="utf-8")
        assert _generate(v, tmp_path / "legacy") == 0
        keyed = _without_legacy(_GENI + hints, v=v)
        assert all(f'"{name}"' not in keyed for name in (*_UNIONS, labels[_GODPARENT], labels[_MEMBER2]))
        assert f'undocumented_partner="{_GODPARENT}"' in keyed and f'"{_UNIONS[next(iter(_UNIONS))]}"' in keyed
        (v / "geni.py").write_text(keyed, encoding="utf-8")
        assert _generate(v, tmp_path / "keys") == 0
    assert _tree(tmp_path / "keys") == _tree(tmp_path / "legacy")
    head = (tmp_path / "keys" / "consolidated_unions.tf").read_text(encoding="utf-8").split("#head_of_family")[1]
    assert f'local.profile_id["{_GODPARENT}"]' in head and _MEMBER2 not in head
    assert _tree(tmp_path / "bare") != _tree(tmp_path / "keys")


@pytest.mark.usefixtures("no_fmt")
def test_r1_union_side_by_keys_reads_in_every_translation(tmp_path: Path):
    """The union side by keys is the translation's, whoever asks: `translate_village` folds the unions as generate-tf
    does, and `verso folds-check --translate` finds nothing."""
    from verso.ru.folds.check import main as folds_check
    with _zamanilovka(tmp_path) as v:
        legacy, _ = translate_village(v)
        (v / "geni.py").write_text(_without_legacy(_GENI), encoding="utf-8")
        keyed, _ = translate_village(v)
        assert keyed.consolidation.keyed_unions and not legacy.consolidation.keyed_unions
        assert folds_check(["--village", str(v), "--translate"]) == 0
    assert {k: (u.partner_1, u.partner_2, sorted(u.children or ())) for k, u in keyed.canonical_unions().items()} == \
        {k: (u.partner_1, u.partner_2, sorted(u.children or ())) for k, u in legacy.canonical_unions().items()}


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_union_side_in_res_names_without_legacy_reads_as_before(tmp_path: Path):
    """`legacy` gone by hand, the union side left in res_names: read as before keys were (`verso r1-finish` writes it in
    keys) — the tree the village gives with legacy, byte for byte."""
    from verso.core.pipeline.config import village_config
    plain = _without_legacy(_GENI)
    for name, key in _UNIONS.items():
        plain = plain.replace(f'"{key}"', f'"{name}"')
    assert "legacy" not in plain and all(f'"{name}"' in plain for name in _UNIONS)
    with _zamanilovka(tmp_path) as v:
        assert _generate(v, tmp_path / "legacy") == 0
        (v / "geni.py").write_text(plain, encoding="utf-8")
        assert not village_config(v).keyed_unions
        assert _generate(v, tmp_path / "plain") == 0
    assert _tree(tmp_path / "plain") == _tree(tmp_path / "legacy")


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_union_key_beside_legacy_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """While `legacy` stands the union side is res_names: a key there is refused wherever the folds are read, with its
    site."""
    from verso.core.folds.model import FoldErrors
    from verso.core.pipeline.config import village_config
    said = "ключ, а legacy ещё стоит"
    one, name = "foma_lukich_brjukvin_and_agafija_petrovna_m3_1849", _UNIONS["foma_lukich_brjukvin_and_agafija_petrovna_m3_1849"]
    assert f'"{one}"' in _GENI
    with _zamanilovka(tmp_path, _GENI.replace(f'"{one}"', f'"{name}"')) as v:
        with pytest.raises(FoldErrors, match=said) as raised:
            village_config(v)
        assert "geni.py:" in str(raised.value.errors[0].site) or raised.value.errors[0].site is not None
        assert _generate(v, tmp_path / "out") == 2
    err = capsys.readouterr().err
    assert said in err and name in err and "geni.py:" in err


def test_r1_a_union_side_mixing_keys_and_res_names_is_refused(tmp_path: Path):
    """A village with no `geni(…)` entry: its union side is of one form or the other, never both."""
    from verso.core.folds.model import FoldErrors
    from verso.core.pipeline.config import village_config
    only = 'from verso.core.targets.geni.layer import geni_union\n\n' \
           'geni_union("u", union_names=["{}", "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_7_1850"])\n'
    with _zamanilovka(tmp_path, only.format(_UNIONS["foma_lukich_brjukvin_and_agafija_petrovna_m3_1849"])) as v:
        (v / "persons" / "brjukvin.py").write_text("", encoding="utf-8")
        with pytest.raises(FoldErrors, match="одно или другое"):
            village_config(v)


@pytest.mark.usefixtures("no_fmt")
@pytest.mark.parametrize(("old", "new", "said"), [
    ("r1:Заманиловка/12-3-46/1850/birth/m7#parents", "r1:Заманиловка/99-9-999/1850/birth/m7#parents",
     "не называет записи села"),
    ("r1:Заманиловка/12-3-46/1850/birth/m7#parents", "r1:Заманиловка/12-3-46/1850/birth/m7#couple",
     "такого союза не даёт ни одна запись"),
    (f'"{_GODPARENT}"', '"r1:Заманиловка/12-3-46/1850/birth/m7/sister1"', "не называет персоны записи села"),
], ids=["no-record", "no-union", "no-persona"])
def test_r1_an_unknown_key_of_the_union_side_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                        old: str, new: str, said: str):
    """A key of the union side no record of the village answers is refused as a stale mention is; one of a record that
    holds no such union folds nothing — a dead name, refused by generate-tf."""
    with _zamanilovka(tmp_path) as v:
        geni = _without_legacy(_GENI + _HINTS.format(partner=_minted(v)[0][_GODPARENT], child=_MEMBER2), v=v)
        assert old in geni
        (v / "geni.py").write_text(geni.replace(old, new), encoding="utf-8")
        assert _generate(v, tmp_path / "out") == 2
    err = capsys.readouterr().err
    assert said in err and new.strip('"') in err
