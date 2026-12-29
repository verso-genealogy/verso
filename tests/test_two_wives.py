"""A man of two wives in a household's roll has two unions: each wife his, each child in its own mother's union. The
people, their ages, the numbers and the archive are made up."""
from __future__ import annotations

from typing import Any

import pytest

from verso.ru.dsl import CensusRole as R, census_records, household, member, person
from verso.ru.targets.geni.translator import Consolidation, TerraformGenerator
from verso.ru.targets.geni.translator.provenance import UnionSource


def _head():
    return member(1, person("Савелий", "Карпов", "Небывалов"), R.HEAD, age=48, record_number=31)


_HEADS_WIFE = member(9, person("Анна", "Лукина"), R.WIFE, ref_member=1, age=50, record_number=39)


def _brother():
    return member(2, person("Мокей", "Карпов", "Небывалов"), R.BROTHER, ref_member=1, age=36, record_number=32)


def _kind(source: object) -> str | None:
    assert isinstance(source, UnionSource)
    return source.role


def _kid(number: int, name: str, mother: int | None = None, **kw: Any):
    named: dict[str, Any] = {"secondary_role": R.SON, "secondary_ref_member": mother} if mother is not None else {}
    kw = {"ref_member": 2, **kw}
    return member(number, person(name), kw.pop("role", R.SON), age=12, record_number=30 + number, **named, **kw)


def _wife(number: int, name: str, patr: str, **kw: Any):
    kw = {"ref_member": 2, **kw}
    return member(number, person(name, patr), kw.pop("role", R.WIFE), **kw)


def _translated(*members, folds: dict[str, str] | None = None) -> tuple[TerraformGenerator, dict[int, str]]:
    """The translation of the household of these members, and each member's profile as minted, by number."""
    roll = census_records("ГА Глуповской области", "40", "3", "12", "Сонливка", 1850, household("3", *members))
    gen = TerraformGenerator(village_dir=None, consolidation=Consolidation(profile_move_list=folds or {}))
    gen.add_census_records(roll)
    return gen, {m.number: label for m in roll.households[0].members if (label := gen.profile_minted_for(m.person))}


def _unions(*members, folds: dict[str, str] | None = None) -> dict[str, tuple[set[str], list[str | None]]]:
    """Мокей's unions by his wife's first name (`-` where one names none): the first names of the children and the
    kinds of the sources. No child is in two unions of the household, whosever they are."""
    gen, minted = _translated(*members, folds=folds)
    names = {m.number: m.person.name_modern for m in members}
    first = {gen.resolve_canonical(label): names[n] for n, label in minted.items()}
    out: dict[str, tuple[set[str], list[str | None]]] = {}
    held = list(gen._union_registry.values()) + list(gen._consolidated_unions.values())
    for u in held:
        if u.partner_1 not in first or first[u.partner_1] != "Мокей":
            continue
        wife = first[u.partner_2] if u.partner_2 else "-"
        assert wife not in out, f"two unions of one couple: {wife}"
        out[wife] = ({first[c] for c in u.children}, list(dict.fromkeys(_kind(s) for s in u.key_sources)))
    siblings = {"head_of_family"}                       # the head's and his brothers' parents, whom the roll implies
    born = [c for u in held if siblings.isdisjoint(_kind(s) for s in u.key_sources) for c in u.children]
    assert len(born) == len(set(born)), sorted(first[c] for c in born)
    labels = [u.res_name for u in held]
    assert len(labels) == len(set(labels))
    return out


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
@pytest.mark.parametrize("hidden", [True, False])
def test_each_wife_of_the_heads_brother_has_her_union_and_her_children(house, hidden):
    unions = _unions(_head(), *house, _brother(), _kid(3, "Фока", 6), _kid(4, "Лука", 5),
                     _wife(5, "Арина", "Ильина", age=35), _wife(6, "Дарья", "Петрова", hidden=hidden))
    assert unions == {"Арина": ({"Лука"}, ["family-2"]), "Дарья": ({"Фока"}, ["family-2-6"])}


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
def test_a_child_who_names_no_mother_is_in_one_union(house):
    unions = _unions(_head(), *house, _brother(), _kid(3, "Фока", 6), _kid(4, "Лука"),
                     _wife(5, "Арина", "Ильина", age=35), _wife(6, "Дарья", "Петрова", age=30))
    assert unions == {"Арина": ({"Лука"}, ["family-2"]), "Дарья": ({"Фока"}, ["family-2-6"])}


def test_a_restored_first_wife_listed_before_the_living_one_leaves_her_the_mans_own_label():
    # The union already on Geni keeps its key when a hidden row restores the first wife, wherever it is written.
    before = _unions(_head(), _brother(), _kid(4, "Лука"), _wife(5, "Арина", "Ильина", age=35))
    after = _unions(_head(), _brother(), _wife(3, "Дарья", "Петрова", hidden=True), _kid(4, "Лука"),
                    _wife(5, "Арина", "Ильина", age=35))
    assert before == {"Арина": ({"Лука"}, ["family-2"])}
    assert after == {**before, "Дарья": (set(), ["family-2-3"])}


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
def test_a_wife_another_document_names_beside_the_rolls_one(house):
    # Дарья is the head's sister by the roll and Мокей's first wife by her marriage's record.
    unions = _unions(_head(), *house, _brother(), _kid(3, "Фока", 6), _kid(4, "Лука", 5),
                     _wife(5, "Арина", "Ильина", age=35),
                     _wife(6, "Дарья", "Петрова", role=R.LODGER,
                           ref_member=None, age=34, secondary_role=R.WIFE, secondary_ref_member=2))
    assert unions == {"Арина": ({"Лука"}, ["family-2"]), "Дарья": ({"Фока"}, ["family-2-6"])}


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
def test_two_wives_no_row_calls_his(house):
    one, two = (_wife(n, name, patr, role=R.LODGER, ref_member=None, age=34, secondary_role=R.WIFE,
                      secondary_ref_member=2) for n, name, patr in ((5, "Арина", "Ильина"), (6, "Дарья", "Петрова")))
    unions = _unions(_head(), *house, _brother(), _kid(3, "Фока", 6), _kid(4, "Лука", 5), one, two)
    assert {w: kids for w, (kids, _) in unions.items()} == {"Арина": {"Лука"}, "Дарья": {"Фока"}}
    assert unions["Дарья"][1] == ["family-2-6"]


def test_a_wifes_key_does_not_move_when_the_other_wife_is_folded():
    members = (_head(), _brother(), _kid(3, "Фока", 6), _kid(4, "Лука", 5), _wife(5, "Арина", "Ильина", age=35),
               _wife(6, "Дарья", "Петрова", age=30))
    folded = _unions(*members, folds={_translated(*members)[1][5]: "arina_x"})
    assert folded["Дарья"] == _unions(*members)["Дарья"] == ({"Фока"}, ["family-2-6"])


def test_a_foster_child_and_a_step_child_stay_out_of_the_other_wifes_union():
    gen, _ = _translated(_head(), _brother(), _wife(5, "Арина", "Ильина", age=35), _wife(6, "Дарья", "Петрова", age=30),
                         _kid(7, "Нил", role=R.FOSTER_SON), _kid(8, "Клим", 6, role=R.STEPSON))
    held = [(_kind(s), len(u.children), len(u.foster_children)) for u in gen._union_registry.values()
            for s in u.key_sources]
    assert ("family-2", 0, 1) in held
    assert ("family-2-6", 0, 0) in held


def test_a_named_wife_of_the_dead_son_leaves_no_widow_to_infer():
    # A сноха of the head's is taken for his one dead son's widow, but Дарья's marriage names her his wife.
    son = member(2, person("Мокей"), R.SON, ref_member=1, previous_age=30, departure_reason="умер", departure_year=1848,
                 record_number=32)
    unions = _unions(_head(), _HEADS_WIFE, son, _kid(3, "Фока", 6), _kid(4, "Лука"),
                     _wife(5, "Арина", "Ильина", role=R.DAUGHTER_IN_LAW, ref_member=1, age=35),
                     _wife(6, "Дарья", "Петрова", role=R.LODGER, ref_member=None, age=34, secondary_role=R.WIFE,
                           secondary_ref_member=2))
    assert unions == {"Дарья": ({"Лука", "Фока"}, ["family-2"])}


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
def test_a_restored_husband_of_two_wives(house):
    # Мокей is in no row: a hidden one restores him beside Арина (`ref_member`), Дарья's marriage names her his.
    mokej = member(2, person("Мокей", "Карпов", "Небывалов"), None, ref_member=5, hidden=True)
    unions = _unions(_head(), *house, mokej, _kid(3, "Фока", 6), _kid(4, "Лука"),
                     _wife(5, "Арина", "Ильина", role=R.LODGER, ref_member=None, age=35),
                     _wife(6, "Дарья", "Петрова", role=R.LODGER, ref_member=None, age=30, secondary_role=R.WIFE,
                           secondary_ref_member=2))
    assert {w: kids for w, (kids, _) in unions.items()} == {"Арина": {"Лука"}, "Дарья": {"Фока"}}


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
def test_the_heads_father_of_two_wives(house):
    # The head names no mother and is in his father's first union; his brother names the second wife his mother.
    father = member(2, person("Мокей", "Нилов", "Небывалов"), R.FATHER, ref_member=1, age=70, record_number=32)
    wives = _wife(5, "Арина", "Ильина", age=60), _wife(6, "Дарья", "Петрова", age=40)
    unions = _unions(_head(), *house, father, _kid(3, "Фока", 6), *wives)
    assert unions == {"Арина": ({"Савелий"}, ["family-2"]), "Дарья": ({"Фока"}, ["family-2-6"])}


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
def test_a_head_who_names_the_second_wife_of_his_father(house):
    head = member(1, person("Савелий", "Мокеев", "Небывалов"), R.HEAD, age=48, record_number=31, parent_member=2,
                  secondary_role=R.SON, secondary_ref_member=6)
    father = member(2, person("Мокей", "Нилов", "Небывалов"), R.FATHER, ref_member=1, age=70, record_number=32)
    wives = _wife(5, "Арина", "Ильина", age=60), _wife(6, "Дарья", "Петрова", age=40)
    unions = _unions(head, *house, father, _kid(4, "Лука"), *wives)
    assert unions == {"Арина": ({"Лука"}, ["family-2"]), "Дарья": ({"Савелий"}, ["family-2-6"])}


def test_a_hidden_daughter_is_not_her_fathers_wife():
    # With no wife of the head's a hidden DAUGHTER may be a son-in-law's wife; Зиновия is Мокей's own child.
    unions = _unions(_head(), _brother(), _wife(3, "Арина", "Ильина", age=35), _kid(4, "Лука"),
                     member(5, person("Зиновия"), R.DAUGHTER, ref_member=2, hidden=True))
    assert unions == {"Арина": ({"Лука", "Зиновия"}, ["family-2"])}


def test_of_two_daughters_in_law_the_first_is_the_dead_sons_widow():
    son = member(2, person("Мокей"), R.SON, ref_member=1, previous_age=30, departure_reason="умер", departure_year=1848,
                 record_number=32)
    unions = _unions(_head(), _HEADS_WIFE, son, _kid(3, "Фока"), _kid(4, "Лука", 5),
                     *(_wife(n, name, patr, role=R.DAUGHTER_IN_LAW, ref_member=1, age=35)
                       for n, name, patr in ((5, "Арина", "Ильина"), (6, "Дарья", "Петрова"))))
    assert unions == {"Арина": ({"Фока", "Лука"}, ["family-2"])}


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
def test_a_hidden_brother_of_two_wives_is_no_husband_of_the_head(house):
    brother = member(2, person("Мокей", "Карпов", "Небывалов"), R.BROTHER, ref_member=1, hidden=True, record_number=32)
    unions = _unions(_head(), *house, brother, _kid(3, "Фока", 6), _kid(4, "Лука", 5),
                     _wife(5, "Арина", "Ильина", age=35), _wife(6, "Дарья", "Петрова", age=30))
    assert set(unions) == {"Арина", "Дарья"}
    assert unions["Дарья"] == ({"Фока"}, ["family-2-6"])
    assert "Лука" in unions["Арина"][0]


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
def test_two_later_wives_of_one_name(house):
    unions, minted = _translated(_head(), *house, _brother(), _kid(3, "Фока", 6), _kid(4, "Лука", 8),
                                 _wife(5, "Арина", "Ильина", age=35), _wife(6, "Дарья", "Петрова", hidden=True),
                                 _wife(8, "Дарья", "Петрова", hidden=True))
    held = {_kind(s): u for u in unions._union_registry.values() for s in u.key_sources}
    assert held["family-2-6"].children == {minted[3]}
    assert held["family-2-8"].children == {minted[4]}


def test_the_child_of_a_brothers_wife_is_no_child_of_the_heads():
    # The head has a wife of his own; Дарья is Мокей's by another record, so her row refers to no husband.
    unions = _unions(_head(), _HEADS_WIFE, _brother(), _kid(3, "Фока", 6),
                     _wife(6, "Дарья", "Петрова", role=R.LODGER, ref_member=None, age=34, secondary_role=R.WIFE,
                           secondary_ref_member=2))
    assert unions == {"Дарья": ({"Фока"}, ["family-2"])}


def test_a_brother_who_names_his_mother_is_hers():
    # The head and Фока are Мокей's; Фока's row, a BROTHER's, names Дарья his mother.
    father = member(2, person("Мокей", "Нилов", "Небывалов"), R.FATHER, ref_member=1, age=70, record_number=32)
    unions = _unions(_head(), father, _kid(3, "Фока", 6, role=R.BROTHER, ref_member=1),
                     _wife(5, "Арина", "Ильина", age=60), _wife(6, "Дарья", "Петрова", age=40))
    assert unions == {"Арина": ({"Савелий"}, ["family-2"]), "Дарья": ({"Фока"}, ["family-2-6"])}


@pytest.mark.parametrize("folded", [(), (1, 2)], ids=["unfolded", "father and head folded"])
def test_the_heads_mother_and_his_stepmother(folded):
    mother = member(4, person("Арина", "Ильина"), R.MOTHER, ref_member=1, age=60, record_number=34)
    father = member(5, person("Мокей", "Нилов", "Небывалов"), R.FATHER, ref_member=1, age=70, record_number=32,
                    secondary_role=R.HUSBAND, secondary_ref_member=4)
    members = (_head(), mother, father, _wife(6, "Дарья", "Петрова", ref_member=5, age=40))
    minted = _translated(*members)[1]
    gen, _ = _translated(*members, folds={minted[{1: 1, 2: 5}[n]]: f"fold_{n}" for n in folded})
    husband, head = (gen.resolve_canonical(minted[n]) for n in (5, 1))
    held = {u.partner_2: u.children for u in [*gen._union_registry.values(), *gen._consolidated_unions.values()]
            if u.partner_1 == husband}
    assert held == {minted[4]: {head}, minted[6]: set()}


@pytest.mark.parametrize("house", [[], [_HEADS_WIFE]], ids=["head alone", "head and wife"])
def test_a_foster_child_of_two_wives_another_document_names(house):
    # Every child of his own is the later wife's: the foster child still has a union.
    one, two = (_wife(n, name, patr, role=R.LODGER, ref_member=None, age=34, secondary_role=R.WIFE,
                      secondary_ref_member=2) for n, name, patr in ((5, "Арина", "Ильина"), (6, "Дарья", "Петрова")))
    gen, minted = _translated(_head(), *house, _brother(), one, two, _kid(3, "Фока", 6), _kid(7, "Нил", role=R.FOSTER_SON))
    fostered = [u for u in gen._union_registry.values() if minted[7] in u.foster_children]
    assert [(u.partner_1, u.partner_2) for u in fostered] == [(minted[2], minted[5])]


def test_a_son_in_laws_wife_who_is_the_heads_hidden_daughter():
    # Анисья is the head's daughter by `parent_member` and Мокей's wife by `ref_member`; Дарья is his by her marriage.
    son_in_law = member(2, person("Мокей", "Карпов"), R.SON_IN_LAW, ref_member=1, age=36, record_number=32)
    unions = _unions(_head(), son_in_law, _kid(3, "Лука"),
                     member(5, person("Анисья"), R.DAUGHTER, ref_member=2, hidden=True, parent_member=1),
                     _wife(6, "Дарья", "Петрова", role=R.LODGER, ref_member=None, age=30, secondary_role=R.WIFE,
                           secondary_ref_member=2))
    assert {w: kids for w, (kids, _) in unions.items()} == {"Дарья": {"Лука"}, "Анисья": set()}


def test_two_brothers_of_one_name_and_their_second_wives_of_one_name():
    gen, minted = _translated(
        _head(), _brother(), member(3, person("Мокей", "Карпов", "Небывалов"), R.BROTHER, ref_member=1, age=30, record_number=33),
        _wife(4, "Арина", "Ильина", age=35), _wife(5, "Дарья", "Петрова", hidden=True),
        _wife(6, "Вера", "Ильина", ref_member=3, age=30), _wife(7, "Дарья", "Петрова", ref_member=3, hidden=True),
        _kid(8, "Фока", 5), _kid(9, "Лука", 7, ref_member=3))
    held = {(u.partner_1, u.partner_2): u.children for u in gen._union_registry.values() if u.partner_2}
    assert held == {(minted[2], minted[4]): set(), (minted[2], minted[5]): {minted[8]},
                    (minted[3], minted[6]): set(), (minted[3], minted[7]): {minted[9]}}


def test_a_folded_child_takes_his_mothers_union_to_the_folds_whole():
    # Дарья is Мокей's by her role and by `secondary_role`: two passes write their union, and it is one all the same.
    members = (_head(), _brother(), _kid(3, "Фока", 6), _wife(5, "Арина", "Ильина", age=35),
               _wife(6, "Дарья", "Петрова", age=30, secondary_role=R.WIFE, secondary_ref_member=2))
    assert _unions(*members, folds={_translated(*members)[1][3]: "foka_x"})["Дарья"][0] == {"Фока"}


@pytest.mark.parametrize("role, mother", [(R.FATHER, R.MOTHER), (R.SON_IN_LAW, R.DAUGHTER)])
def test_a_restored_kinsman_of_a_woman_head_is_not_her_husband(role, mother):
    # His row refers to her as whose kinsman he is; Арина is named his wife by her own.
    head = member(1, person("Агафья", "Мокеева", "Небывалова"), R.HEAD, age=48, record_number=31)
    mokej = member(2, person("Мокей", "Нилов", "Небывалов"), role, ref_member=1, hidden=True)
    unions = _unions(head, mokej, _kid(3, "Лука", role=R.GRANDSON, ref_member=1, parent_member=2),
                     _wife(5, "Арина", "Ильина", role=mother, ref_member=1, age=60, secondary_role=R.WIFE,
                           secondary_ref_member=2))
    assert set(unions) == {"Арина"}
    assert "Лука" in unions["Арина"][0]


def test_a_half_brother_is_no_child_of_the_heads_mother():
    # Арина's row gives her a union of her own with the head; Фока names Дарья his mother.
    father = member(2, person("Мокей", "Нилов", "Небывалов"), R.FATHER, ref_member=1, age=70, record_number=32)
    gen, minted = _translated(
        _head(), father, _kid(3, "Фока", 6, role=R.BROTHER, ref_member=1),
        member(5, person("Арина", "Ильина"), R.MOTHER, ref_member=1, age=60, record_number=35, secondary_role=R.WIFE,
               secondary_ref_member=2),
        _wife(6, "Дарья", "Петрова", age=40))
    held = [(u.partner_1, u.partner_2) for u in gen._union_registry.values() if u.partner_2 and minted[3] in u.children]
    assert held == [(minted[2], minted[6])]
    assert [u.children for u in gen._union_registry.values() if u.partner_1 == minted[5]] == [{minted[1]}]


@pytest.mark.parametrize("folded", [False, True], ids=["unfolded", "head folded"])
@pytest.mark.parametrize("restored, names", [(None, None), (None, 6), (R.FATHER, 6)])
def test_the_head_stays_with_his_mother_beside_a_wife_listed_before_her(restored, names, folded):
    head = member(1, person("Савелий", "Мокеев", "Небывалов"), R.HEAD, age=48, record_number=31, parent_member=2)
    mokej = member(2, person("Мокей", "Нилов", "Небывалов"), restored, ref_member=names, hidden=True)
    named: dict[str, Any] = {"secondary_role": R.WIFE, "secondary_ref_member": 2}
    members = (head, mokej, _wife(6, "Дарья", "Петрова", role=R.LODGER, ref_member=None, age=40, **named),
               member(7, person("Арина", "Ильина"), R.MOTHER, ref_member=1, age=70, record_number=37, **named))
    minted = _translated(*members)[1]
    gen, _ = _translated(*members, folds={minted[1]: "savelij_x"} if folded else {})
    held = {(u.partner_1, u.partner_2): u.children
            for u in [*gen._union_registry.values(), *gen._consolidated_unions.values()] if u.partner_1 == minted[2]}
    assert held == {(minted[2], minted[6]): set(), (minted[2], minted[7]): {gen.resolve_canonical(minted[1])}}


def test_a_restored_father_is_not_his_own_daughters_husband():
    # He refers to Зиновия, a сноха of the house, as her father; Арина is named his wife by her own row.
    mokej = member(2, person("Мокей", "Нилов"), R.FATHER, ref_member=3, hidden=True)
    unions = _unions(_head(), _HEADS_WIFE, mokej,
                     member(3, person("Зиновия"), R.DAUGHTER_IN_LAW, ref_member=1, age=25, record_number=33, parent_member=2),
                     _wife(5, "Арина", "Ильина", role=R.LODGER, ref_member=None, age=60, secondary_role=R.WIFE,
                           secondary_ref_member=2))
    assert unions == {"Арина": ({"Зиновия"}, ["family-2"])}


@pytest.mark.parametrize("folded", [(), (7,), (2, 7), (1, 2, 7)])
def test_the_mothers_second_husband_of_two_wives_is_not_the_heads_father(folded):
    # Арина, the head's mother, is married again, to Мокей, a lodger with another wife in the roll.
    members = (_head(), member(7, person("Арина", "Ильина"), R.MOTHER, ref_member=1, age=70, record_number=37,
                               secondary_role=R.WIFE, secondary_ref_member=2),
               member(2, person("Мокей", "Нилов"), R.LODGER, ref_member=1, age=60, record_number=32),
               _wife(6, "Дарья", "Петрова", age=40))
    minted = _translated(*members)[1]
    gen, _ = _translated(*members, folds={minted[n]: f"fold_{n}" for n in folded})
    head, mokej = (gen.resolve_canonical(minted[n]) for n in (1, 2))
    unions = [*gen._union_registry.values(), *gen._consolidated_unions.values()]
    assert not [u for u in unions if u.partner_1 == mokej and head in u.children]
    assert [u for u in unions if u.partner_1 == gen.resolve_canonical(minted[7]) and head in u.children]
