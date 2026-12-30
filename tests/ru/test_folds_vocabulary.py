"""The fold's vocabulary and facade (`verso.ru.dsl.persons`), and the Russian books' fold rules: the slug, who is
a person, what a household implies. Every person here is invented."""
from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from verso.core import plugins
from verso.core.folds import FoldError, Implied, Mention, Person
from verso.core.folds.load import collecting, run_file
from verso.ru.domain import person as record_person
from verso.ru.dsl.persons import (Baptism, Birth, Burial, CauseOfDeath, Date, Death, Gender, Known, Name,
                                  Occupation, Reject, Residence, Sex, implied, person)
from verso.ru.dsl.persons import Accepted
from verso.ru.dsl.records.census import CensusRole, household, member
from verso.ru.folds.calls import options_of
from verso.ru.folds.rules import implies, is_person, name_part, slug_of
from verso.ru.folds.vocabulary import READERS, Mode, read_by
from verso.ru.linters import dsllint
from verso.ru.targets.geni.translator.res_names import generate_res_name_2

M = "r1:Заманиловка/1-2-3/1850/birth/m4/father"


def _run(tmp_path: Path, text: str) -> tuple[list[Person], list[FoldError]]:
    folder = tmp_path / "persons"
    folder.mkdir(exist_ok=True)
    path = folder / "a.py"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    with collecting(tmp_path) as c:
        errors = run_file(path, c)
    return c.persons, errors


def test_person_from_facade_registers(tmp_path: Path):
    persons, errors = _run(tmp_path, """\
        from verso.ru.dsl.persons import Death, Known, Name, mention, person

        person("foma_brjukvin",
               mention("r1:Заманиловка/1-2-3/1850/birth/m4/father", "foma_lukich_brjukvin"),
               name=Name(surname="Брюквин", aliases=["Брюквинъ"]),
               known=[Known(Death(after=1894))])
        """)
    assert errors == []
    [p] = persons
    assert p.id == "foma_brjukvin" and p.site is not None and p.site.line == 3
    options = options_of(p)
    assert options.name == Name(surname="Брюквин", aliases=("Брюквинъ",))
    assert options.known == (Known(Death(date=Date(1894, range="after"))),)
    assert isinstance(p.mentions[0], Mention) and p.mentions[0].site is not None and p.mentions[0].site.line == 4


def test_place_must_be_corpus_place(tmp_path: Path):
    assert Residence("Заманиловка").place == "Заманиловка"
    assert Death(place="Заманиловка").place == "Заманиловка"
    _, errors = _run(tmp_path, """\
        from verso.ru.dsl.persons import Residence, mention, person

        person("x", mention("r1:Заманиловка/1-2-3/1850/birth/m4/father", "x"),
               fixed=[Residence("Тридевятое царство")])
        """)
    assert [str(e) for e in errors] == ["persons/a.py:4: нет такого места: Тридевятое царство — место корпуса по "
                                        "имени (places.toml)"]


def test_unread_fact_is_refused():
    with pytest.raises(FoldError, match="не читает ни одна цель"):
        person("x", Mention(M, "x"), fixed=[Sex(Gender.MALE)])
    with pytest.raises(FoldError, match=r"Burial\.place"):
        person("x", Mention(M, "x"), reject=[Reject(Burial(place="Заманиловка"))])
    with pytest.raises(FoldError, match="CauseOfDeath"):
        person("x", Mention(M, "x"), fixed=[CauseOfDeath("горячка")])


def test_modes_take_their_own_kinds():
    with pytest.raises(FoldError, match="Known"):
        person("x", Mention(M, "x"), known=[Death(after=1890)])  # type: ignore[list-item]
    with pytest.raises(FoldError, match="дважды"):
        person("x", Mention(M, "x"), known=[Known(Name(surname="А"), Name(surname="Б"))])
    with pytest.raises(FoldError, match="Name"):
        person("x", Mention(M, "x"), name="Иван")  # type: ignore[arg-type]
    with pytest.raises(FoldError):
        Death(after=1890, before=1900)
    with pytest.raises(FoldError):
        Date(1890, range="around")


def test_groups_keep_their_order():
    first = Known(Name(surname="Брюквина", maiden="Чернилкина"))
    second = Known(Residence("Горюхино"))
    p = person("x", Mention(M, "x"), known=[first, second], reject=[Reject(Name(given="Агапия"), Birth(Date(1801)))],
               fixed=[Baptism(Date(1802, 3, 4)), Occupation("пономарь")])
    assert options_of(p).known == (first, second)
    assert len(options_of(p).reject[0].facts) == 2


@pytest.mark.parametrize(("given", "patronymic", "surname"), [
    ("Фома", "Лукич", "Брюквин"), ("Агафья", "Пахомовна", ""), ("Савва", "", ""), ("Иов", "Ильич", "Чернилкин")])
def test_slug_equals_res_name_name_part(given: str, patronymic: str, surname: str):
    p = record_person(given, patronymic or None, surname or None)
    expected = generate_res_name_2(None, None, None, p.get_canonical_name() or p.name_modern, p.patr_modern or "",
                                   p.last_name_modern or "").strip("_")
    assert slug_of(None, "father", None, p) == expected == name_part(
        p.get_canonical_name() or p.name_modern or "", p.patr_modern or "", p.last_name_modern or "")
    full = generate_res_name_2(1850, 3, 4, p.get_canonical_name() or p.name_modern, p.patr_modern or "",
                               p.last_name_modern or "", "mk_births", "father", 12)
    assert f"_{expected}_" in full


def test_slug_of_a_member_keeps_her_maiden_surname():
    hh = household("5", member(1, record_person("Нил", "Игнатьев", "Брюквин"), CensusRole.HEAD, age=40),
                   member(2, record_person("Анна"), CensusRole.DAUGHTER, age=8))
    daughter = hh.members[1].person
    slug = slug_of(hh, "member", 2, daughter)
    assert slug.startswith("anna_nilovna")
    assert slug_of(hh, "member", 1, hh.members[0].person) == "nil_ignatevich_brjukvin"


def test_is_person_leaves_out_the_clergy():
    hh = household("5", member(1, record_person("Нил", "Игнатьев"), CensusRole.HEAD, age=40))
    assert is_person(hh, "member", 1)
    assert not is_person(hh, "priest", None) and not is_person(hh, "dyachok", None)


def test_a_household_without_its_head_implies_one():
    without = household("7", member(1, record_person("Нил", "Игнатьев", "Брюквин"), CensusRole.HEAD, age=40),
                        member(2, record_person("Фома", "Игнатьев", "Брюквин"), CensusRole.BROTHER, age=30))
    assert implies(without) == {"head": "nil_ignatevich_brjukvin"}
    plain = household("8", member(1, record_person("Нил", "Игнатьев"), CensusRole.HEAD, age=40),
                      member(2, record_person("Фома"), CensusRole.SON, age=10))
    assert implies(plain) == {}
    assert isinstance(implied("r1:Заманиловка/1-2-3/1850/household/7", "head", "nil_ignatevich_brjukvin"), Implied)


def test_imp001_covers_persons_dir(tmp_path: Path):
    folder = tmp_path / "persons"
    folder.mkdir()
    path = folder / "a.py"
    path.write_text('import os\nfrom verso.ru.dsl.persons import mention, person\n\nperson("x", '
                    'mention("r1:Заманиловка/1-2-3/1850/birth/m4/father", "x"))\n', encoding="utf-8")
    linters = dsllint.linters_for(path)
    assert [lt.name for lt in linters] == ["dsl_imports", "folds"]
    found = [issue for lt in linters for issue in lt.structured(path)]  # no cache: PRS001 is silent
    assert [(i["line"], i["message"].code) for i in found] == [(1, "IMP001")]


def test_the_plugin_gives_the_rules():
    rules = plugins.folds()
    assert rules is not None and rules.slug_of is slug_of and rules.implies is implies


# Table A1, row by row: where each of today's options goes, and that a target reads it there.
A1_NEUTRAL = [
    ("preference.first_name", Mode.NAME, "Name.given"), ("preference.middle_name", Mode.NAME, "Name.patronymic"),
    ("preference.last_name", Mode.NAME, "Name.surname"), ("preference.birth_last_name", Mode.NAME, "Name.maiden"),
    ("preference.nicknames", Mode.NAME, "Name.aliases"),
    ("ignore.first_name", Mode.REJECT, "Name.given"), ("ignore.middle_name", Mode.REJECT, "Name.patronymic"),
    ("ignore.last_name", Mode.REJECT, "Name.surname"), ("ignore.birth_last_name", Mode.REJECT, "Name.maiden"),
    ("ignore.birth", Mode.REJECT, "Birth.date"), ("ignore.baptism", Mode.REJECT, "Baptism.date"),
    ("override.first_name", Mode.FIXED, "Name.given"), ("override.nicknames", Mode.FIXED, "Name.aliases"),
    ("override.birth", Mode.FIXED, "Birth.date"), ("override.birth", Mode.FIXED, "Birth.place"),
    ("override.baptism", Mode.FIXED, "Baptism.date"), ("override.death", Mode.FIXED, "Death.date"),
    ("override.burial", Mode.FIXED, "Burial.date"), ("override.current_residence", Mode.FIXED, "Residence"),
    ("override.occupation", Mode.FIXED, "Occupation"),
    ("additional_info.first_name", Mode.KNOWN, "Name.given"), ("additional_info.last_name", Mode.KNOWN, "Name.surname"),
    ("additional_info.birth_last_name", Mode.KNOWN, "Name.maiden"),
    ("additional_info.nicknames", Mode.KNOWN, "Name.aliases"), ("additional_info.birth", Mode.KNOWN, "Birth.date"),
    ("additional_info.baptism", Mode.KNOWN, "Baptism.date"), ("additional_info.death", Mode.KNOWN, "Death.date"),
    ("additional_info.death", Mode.KNOWN, "Death.place"), ("additional_info.burial", Mode.KNOWN, "Burial.date"),
    ("additional_info.cause_of_death", Mode.KNOWN, "CauseOfDeath"),
    ("additional_info.current_residence", Mode.KNOWN, "Residence"),
]
# The inert values of today (D3): no home in the neutral layer.
A1_INERT = [("override.gender", Mode.FIXED, "Sex"), ("preference.about", Mode.NAME, "about")]


@pytest.mark.parametrize(("row", "mode", "name"), A1_NEUTRAL)
def test_every_a1_row_has_a_home(row: str, mode: Mode, name: str):
    assert read_by(mode, name), row


@pytest.mark.parametrize(("row", "mode", "name"), A1_INERT)
def test_inert_rows_have_none(row: str, mode: Mode, name: str):
    assert not read_by(mode, name), row
    assert set(READERS) == {"geni"}


@pytest.mark.parametrize("why", ["", "  ", "две\nстроки", 5])
def test_a_reason_is_words_on_one_line(why: object):
    with pytest.raises(FoldError):
        Accepted("born", M, why=why)  # pyright: ignore[reportArgumentType]
    assert Accepted("born", M, why="описка").why == "описка"
