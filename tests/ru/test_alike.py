"""`verso alike`: one form for the pairs of every discovery channel, and `different(…)` heard by each of them. An
invented village: the people, the days, the numbers and the archive are made up."""
from __future__ import annotations

import json
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from tests.ru.folds_fixture import village
from verso.core import i18n
from verso.ru.consolidation import alike as al
from verso.ru.consolidation import candidates, name_variants, split_couples, union_duplicates
from verso.ru.consolidation.apart import Apart, says_apart, village_folds

HEAD = "from verso.ru.dsl import CensusRole, Gender, Month, birth, birth_month, birth_records, census_records, \\\n" \
       "    death, death_month, death_records, household, member, page, person\n\n"

GROOM = "r1:Заманиловка/12-3-45/1849/marriage/3/groom"
BRIDE = "r1:Заманиловка/12-3-45/1849/marriage/3/bride"
FATHER = "r1:Заманиловка/12-3-46/1850/birth/m7/father"
MOTHER = "r1:Заманиловка/12-3-46/1850/birth/m7/mother"
FOMA_52 = "r1:Заманиловка/12-3-48/1852/birth/m2/father"


@contextmanager
def _zamanilovka(tmp: Path, *, births: str = "", deaths: str = "", folds: str = "") -> Generator[Path]:
    """The folds' fixture village without its folds; `births` a book of 1852, `deaths` one of 1853, `folds` a file of
    `persons/`."""
    with village(tmp, new=False) as v:
        for year, archive, kind, body in ((1852, "48", "births", births), (1853, "49", "deaths", deaths)):
            if not body:
                continue
            (v / str(year)).mkdir()
            month = f"{kind[:-1]}_month(Month.MAY,\n{body}\n)"
            (v / str(year) / f"zamanilovka_{kind}_{year}.py").write_text(
                f'{HEAD}zamanilovka_{kind}_{year} = {kind[:-1]}_records(\n    "ГА Глуповской области", "12", "3", '
                f'"{archive}", "Заманиловка", "Никольская", {year},\n    *{month},\n)\n', encoding="utf-8")
        (v / "village.toml").write_text('schema = 1\n\n[geni]\naddresses = "r1"\n', encoding="utf-8")
        if folds:
            (v / "persons").mkdir()
            (v / "persons" / "folds.py").write_text(
                "from verso.ru.dsl.persons import different, mention, person\n\n" + folds, encoding="utf-8")
            if "person(" in folds:
                (v / "geni.py").write_text(
                    "from verso.core.targets.geni.layer import geni\n\n"
                    f'geni("foma_lukich_brjukvin", keeper="{GROOM}", moved=True)\n', encoding="utf-8")
        yield v


def _between(found: al.Alike, one: str, other: str) -> al.AlikePair | None:
    return next((p for p in found.pairs if {p.a.mention, p.b.mention} == {one, other}), None)


def _codes(reasons: tuple[al.Reason, ...]) -> list[str]:
    return [r.code for r in reasons]


def _birth(num: int, *, father: str, mother: str, child: str = "Нилъ", sex: str = "MALE", more: str = "") -> str:
    return (f'birth({num}, Gender.{sex}, 4, 5, child=person("{child}"), father=person({father}), '
            f"mother=person({mother}){more})")


FOMA = '"Фома", "Лукинъ", "Брюквинъ"'
AGAFJA = '"Агафья", "Петрова"'


def test_a_couple_met_twice_is_two_pairs_each_naming_the_other(tmp_path: Path) -> None:
    """A wedding and a child's birth: the husband's pair holds on the wife, the wife's on the husband, and each says
    whose two halves stand unfolded — folding one of them alone would leave two marriages."""
    with _zamanilovka(tmp_path) as v:
        found = al.alike(v)
    his, hers = _between(found, GROOM, FATHER), _between(found, BRIDE, MOTHER)
    assert his is not None and hers is not None
    assert _codes(his.agree) == ["spouse", "patronymic", "surname"] and his.differ == ()
    assert his.agree[0].params["name"] == "Агафия Петровна"
    assert {m["mention"] for m in his.agree[0].params["pair"]} == {BRIDE, MOTHER}
    assert {m["mention"] for m in hers.agree[0].params["pair"]} == {GROOM, FATHER}
    assert {his.a.person, his.b.person} == {None} and his.a.slug == "foma_lukich_brjukvin"
    assert "relatives" in his.channels


def test_two_people_said_different_are_offered_by_nobody(tmp_path: Path) -> None:
    """The answer once given is not asked again: neither the list nor a channel's own report offers the pair."""
    said = f'different(mention("{GROOM}", "foma_lukich_brjukvin"),\n          mention("{FATHER}", "foma_lukich_brjukvin"))\n'
    with _zamanilovka(tmp_path, folds=said) as v:
        assert says_apart(v)
        found = al.alike(v)
        assert _between(found, GROOM, FATHER) is None
        # …while the wife's pair stands, on the patronymic now: her husbands are two men.
        hers = _between(found, BRIDE, MOTHER)
        assert hers is not None and _codes(hers.agree) == ["patronymic"]
        out = tmp_path / "sweep.json"
        assert candidates.main(["--sweep", "--village", str(v), "--out", str(out)]) == 0
        swept: list[dict[str, Any]] = json.loads(out.read_text(encoding="utf-8"))
    pairs = {frozenset((t["target"]["role"], s["cand"]["role"])) for t in swept for s in t["local"]}
    assert frozenset(("groom", "father")) not in pairs


def test_a_village_that_says_nothing_hears_nothing(tmp_path: Path) -> None:
    with _zamanilovka(tmp_path) as v:
        assert not says_apart(v) and village_folds(v).different == ()


FOLD = (f'person("foma_lukich_brjukvin",\n       mention("{GROOM}", "foma_lukich_brjukvin"),\n'
        f'       mention("{FATHER}", "foma_lukich_brjukvin"))\n')
BIRTH_52 = _birth(2, father=FOMA, mother='"Анна", "Кузьмина"')


def test_a_record_beside_a_fold(tmp_path: Path) -> None:
    """The fold stands second, by its id and the count of its mentions."""
    with _zamanilovka(tmp_path, births=BIRTH_52, folds=FOLD) as v:
        pair = _between(al.alike(v), FOMA_52, GROOM)
    assert pair is not None
    assert (pair.a.mention, pair.a.person, pair.b.person, pair.b.mentions) == (FOMA_52, None, "foma_lukich_brjukvin", 2)
    assert pair.channels == ("names",)


def test_an_answer_reaches_the_whole_fold(tmp_path: Path) -> None:
    """`different` names one mention of the fold: the record is kept from the person, not from that mention alone."""
    said = f'\ndifferent(mention("{FOMA_52}", "foma_lukich_brjukvin"), mention("{FATHER}", "foma_lukich_brjukvin"))\n'
    with _zamanilovka(tmp_path, births=BIRTH_52, folds=FOLD + said) as v:
        assert _between(al.alike(v), FOMA_52, GROOM) is None


def test_name_variants_retires_the_pair_with_its_reason(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    said = f'\ndifferent(mention("{FOMA_52}", "foma_lukich_brjukvin"), "foma_lukich_brjukvin")\n'
    with _zamanilovka(tmp_path, births=BIRTH_52, folds=FOLD + said) as v:
        name_variants.main(["--village", str(v), "--json"])
    found: list[dict[str, Any]] = json.loads(capsys.readouterr().out)
    retired = [m["retired"] for r in found for m in r["matches"] if m["res_name"] == "foma_lukich_brjukvin"]
    assert retired == ["SAID_APART"]


def test_fathers_of_one_given_name_are_two_men(tmp_path: Path) -> None:
    """Лука Петров and Лука Кузьмин give their sons one patronymic: the pair differs by the father, though the
    patronymic is one."""
    births = ",\n".join((_birth(2, father='"Лука", "Петровъ", "Брюквинъ"', mother='"Анна", "Кузьмина"', child="Фока"),
                         _birth(3, father='"Лука", "Кузьминъ", "Брюквинъ"', mother='"Анна", "Кузьмина"', child="Фока")))
    with _zamanilovka(tmp_path, births=births) as v:
        people, of = _people(v)
        agrees, differs = people.compare(of[f"{R52}/m2/child"], of[f"{R52}/m3/child"])
    assert {r.code: r.params for r in differs}["father"] == {"a": "Лука Петрович", "b": "Лука Кузьмич"}
    assert not {"father", "patronymic"} & {r.code for r, _ in agrees}


def test_an_infant_buried_under_another_age(tmp_path: Path) -> None:
    """A birth and a burial of one child agree on the father and the birth."""
    births = _birth(2, father=FOMA, mother=AGAFJA, child="Нилъ")
    deaths = ('death(4, Gender.MALE, 9, 10, deceased=person("Нилъ"), age="1", '
              'relatives=[relative(person("Фома", "Лукинъ", "Брюквинъ"), Relationship.FATHER)])')
    with _zamanilovka(tmp_path, births=births) as v:
        (v / "1853").mkdir()
        (v / "1853" / "zamanilovka_deaths_1853.py").write_text(
            "from verso.ru.dsl import Gender, Month, Relationship, death, death_month, death_records, person, relative\n\n"
            'zamanilovka_deaths_1853 = death_records(\n    "ГА Глуповской области", "12", "3", "49", "Заманиловка", '
            f'"Никольская", 1853,\n    *death_month(Month.MAY,\n                 {deaths}),\n)\n', encoding="utf-8")
        found = al.alike(v)
    pair = _between(found, "r1:Заманиловка/12-3-48/1852/birth/m2/child", "r1:Заманиловка/12-3-49/1853/death/m4/deceased")
    assert pair is not None and pair.channels[0] == "infants"
    assert _codes(pair.agree) == ["father", "surname", "born"] and pair.differ == ()


def test_the_report_and_the_json_say_the_same_pairs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with _zamanilovka(tmp_path) as v:
        assert al.main(["--village", str(v), "--json"]) == 0
        doc = json.loads(capsys.readouterr().out)
        assert al.main(["--village", str(v)]) == 0
        text = capsys.readouterr().out
        out = tmp_path / "alike.json"
        assert al.main(["--village", str(v), "--json", "--out", str(out)]) == 0
        assert json.loads(out.read_text(encoding="utf-8")) == doc
    assert (doc["form"], doc["village"]) == (1, "Заманиловка")
    assert doc["pairs"] and text.count("■ ") == len(doc["pairs"])
    assert set(doc["pairs"][0]) == {"a", "b", "channels", "agree", "differ"}


# ── what differs, one code at a time ─────────────────────────────────────────────────────────────────────────────

def _people(v: Path) -> tuple[al.People, dict[str, str]]:
    """The village's people, and the canonical of every mention."""
    from verso.ru.consolidation.apart import canonical_personas, nobody
    from verso.ru.facts.projection import consolidated_identity
    from verso.ru.pipeline.facts import consolidated_facts
    facts, gen, slots = consolidated_facts(v)
    identity = consolidated_identity(gen, slots.object_of)
    of = {p: name for name, held in canonical_personas(facts, identity).items() for p in held}
    return al.People(facts.believed(), identity, nobody), of


def _differ(v: Path, a: str, b: str) -> dict[str, dict[str, Any]]:
    people, of = _people(v)
    return {r.code: dict(r.params) for r in people.compare(of[a], of[b])[1]}


R52 = "r1:Заманиловка/12-3-48/1852/birth"
ROLL = "r1:Заманиловка/12-3-47/1850/household/4"


def test_two_of_one_roll(tmp_path: Path) -> None:
    with _zamanilovka(tmp_path) as v:
        said = _differ(v, f"{ROLL}/member1", f"{ROLL}/member2")
    assert said["roll"] == {"year": 1850, "a": "4", "b": "4"}
    assert "given" in said and "record" not in said


def test_two_of_one_record_and_of_two_sexes(tmp_path: Path) -> None:
    with _zamanilovka(tmp_path) as v:
        said = _differ(v, FATHER, MOTHER)
    assert said["record"] == {"record": FATHER.rsplit("/", 1)[0]}
    assert {"sex", "given", "father"} <= set(said)


def test_a_father_and_a_patronymic_that_disagree(tmp_path: Path) -> None:
    with _zamanilovka(tmp_path) as v:
        assert _differ(v, GROOM, f"{ROLL}/member2")["father"] == {"a": "Лукич", "b": "Игнатьевич"}


def test_two_christenings_are_two_children(tmp_path: Path) -> None:
    births = ",\n".join((_birth(2, father=FOMA, mother=AGAFJA), _birth(3, father=FOMA, mother=AGAFJA).replace(
        "4, 5", "20, 21")))
    with _zamanilovka(tmp_path, births=births) as v:
        said = _differ(v, f"{R52}/m2/child", f"{R52}/m3/child")
    assert said == {"baptisms": {"a": "1852-05-04", "b": "1852-05-20"}}


def test_births_a_generation_apart_and_a_parent_too_young(tmp_path: Path) -> None:
    """The brother of the roll, thirty in 1850, against a child christened in 1852; and that child as the father of
    1850's: born after his son."""
    births = _birth(2, father=FOMA, mother=AGAFJA, child="Фома")
    with _zamanilovka(tmp_path, births=births) as v:
        born = _differ(v, f"{ROLL}/member2", f"{R52}/m2/child")["born"]
        young = _differ(v, f"{R52}/m2/child", FATHER)
    assert born["b"] == [1852, 1852] and 30 <= born["years"] <= 33
    assert young["parent_age"]["parent"] == "a" and young["parent_age"]["age"] < 0


def test_a_different_mother(tmp_path: Path) -> None:
    births = ",\n".join((_birth(2, father=FOMA, mother=AGAFJA), _birth(3, father=FOMA, mother='"Анна", "Кузьмина"')))
    with _zamanilovka(tmp_path, births=births) as v:
        said = _differ(v, f"{R52}/m2/child", f"{R52}/m3/child")
    assert said["mother"] == {"a": "Агафия Петровна", "b": "Анна Кузьминична"}


def test_a_death_and_a_life_after_it(tmp_path: Path) -> None:
    """Buried in May 1852 by a book of that year, and a father of a child born in 1853."""
    with _zamanilovka(tmp_path, births=_birth(2, father=FOMA, mother=AGAFJA)) as v:
        (v / "1851").mkdir()
        (v / "1851" / "zamanilovka_deaths_1851.py").write_text(
            "from verso.ru.dsl import Gender, Month, death, death_month, death_records, person\n\n"
            'zamanilovka_deaths_1851 = death_records(\n    "ГА Глуповской области", "12", "3", "50", "Заманиловка", '
            '"Никольская", 1851,\n    *death_month(Month.JANUARY,\n                 '
            f"death(1, Gender.MALE, 9, 10, deceased=person({FOMA}), age=30)),\n)\n", encoding="utf-8")
        dead = "r1:Заманиловка/12-3-50/1851/death/m1/deceased"
        late = _differ(v, dead, f"{R52}/m2/father")
        assert late["posthumous"] == {"dead": "a", "died": "1851-01-09", "born": "1852-05-04", "child": "Нил"}
        assert _differ(v, f"{R52}/m2/father", dead)["posthumous"]["dead"] == "b"
        assert _differ(v, dead, f"{R52}/m2/child")["order"] == {
            "dead": "a", "died": "1851-01-09", "alive": "1852-05-04"}


def test_every_code_has_its_sentence_in_both_languages() -> None:
    params: dict[str, Any] = {k: 1 for k in ("name", "names", "a", "b", "years", "year", "record", "died", "alive",
                                             "born", "child", "age", "parent", "dead", "since", "until")}
    for lang in ("en", "ru"):
        with i18n.use(lang):
            for kind, codes in (("agree", al.AGREES), ("differ", al.DIFFERS)):
                for code in codes:
                    assert "consolidation.alike" not in al._said(kind, al.Reason(code, params)), code  # pyright: ignore[reportPrivateUsage]


# ── the two channels over the tree ───────────────────────────────────────────────────────────────────────────────

def _said(*pairs: tuple[str, str]) -> Apart:
    kept = {frozenset(p) for p in pairs}

    def apart(a: str, b: str) -> bool:
        return frozenset((a, b)) in kept
    return apart


def test_union_duplicates_and_split_couples_hear_it() -> None:
    from tests.test_split_couples import _dvor3  # pyright: ignore[reportPrivateUsage]
    from tests.test_union_duplicates import _profile  # pyright: ignore[reportPrivateUsage]
    from verso.core.targets.geni.union import GeniUnion

    def same(name: str) -> str:
        return name

    profiles, unions = _dvor3()
    wives = _said(("ksenija_emeljanovna", "rs_3_2"))
    assert [c.verdict for c in split_couples.find_split_couples(profiles, unions, same, apart=wives)] == ["SAID_APART"]
    children = {k: _profile(k, "Степан", born=1841) for k in ("a", "b", "c")}
    family = {"u": GeniUnion(res_name="u", partner_1="dad", partner_2="mom", children=set(children))}
    one = _said(("a", "b"))
    every = _said(("a", "b"), ("a", "c"), ("b", "c"))
    # Two of three kept apart: the third may still be either.
    some = union_duplicates.find_union_duplicates(children, family, same, apart=one)[0]
    assert some.is_candidate and "a ≠ b" in some.reason and "a ≠ c" not in some.reason
    assert union_duplicates.find_union_duplicates(children, family, same, apart=every)[0].verdict == "SAID_APART"


SAID = (f'different(mention("{GROOM}", "foma_lukich_brjukvin"),\n'
        f'          mention("{FATHER}", "foma_lukich_brjukvin"))\n')
GROOM_NAME = "_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom"
FATHER_NAME = "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"


def test_split_couples_is_told_by_the_folds(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for folds, verdict in (("", "CANDIDATE"), (SAID, "SAID_APART")):
        with _zamanilovka(tmp_path / verdict, folds=folds) as v:
            split_couples.main(["--village", str(v), "--json"])
        found: list[dict[str, Any]] = json.loads(capsys.readouterr().out)
        assert [c["verdict"] for c in found] == [verdict]


def test_every_channel_and_the_snapshot_hand_the_folds_answer_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                 capsys: pytest.CaptureFixture[str]) -> None:
    """Each command asks its search with what the folds say: by a profile's name, or by the facts' key of it."""
    from verso.ru.cli import facts_snapshot
    from verso.ru.consolidation import reconcile
    told: dict[str, bool] = {}

    def by_name(where: str, real: Any) -> Any:
        def search(*args: Any, **kw: Any) -> Any:
            told[where] = kw["apart"](GROOM_NAME, FATHER_NAME) and not kw["apart"](GROOM_NAME, GROOM_NAME)
            return real(*args, **kw)
        return search

    def by_key(where: str, real: Any) -> Any:
        def search(facts: Any, identity: Any, *args: Any, **kw: Any) -> Any:
            keys = {a.subject.id: identity(record)(a.subject) for record in facts.records() for a in record.assertions}
            apart = kw["apart"] if "apart" in kw else args[-1]
            told[where] = apart(keys[GROOM], keys[FATHER]) and not apart(keys[GROOM], keys[BRIDE])
            return real(facts, identity, *args, **kw)
        return search

    monkeypatch.setattr(union_duplicates, "find_union_duplicates",
                        by_name("union-duplicates", union_duplicates.find_union_duplicates))
    monkeypatch.setattr(reconcile, "match", by_key("reconcile", reconcile.match))
    monkeypatch.setattr(name_variants, "match", by_key("name-variants", name_variants.match))
    monkeypatch.setattr(facts_snapshot, "find_union_duplicates",
                        by_name("snapshot: unions", facts_snapshot.find_union_duplicates))
    monkeypatch.setattr(facts_snapshot, "reconcile", by_key("snapshot: reconcile", facts_snapshot.reconcile))
    monkeypatch.setattr(facts_snapshot, "match", by_key("snapshot: names", facts_snapshot.match))
    with _zamanilovka(tmp_path, folds=SAID) as v:
        for channel in (union_duplicates, reconcile, name_variants):
            channel.main(["--village", str(v)])
        reconcile.main(["--village", str(v), "--parents"])
        facts_snapshot.findings_snapshot(v)
    capsys.readouterr()
    assert told == dict.fromkeys(("union-duplicates", "reconcile", "name-variants", "snapshot: unions",
                                  "snapshot: reconcile", "snapshot: names"), True)
