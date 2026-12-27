"""How a proposal stands against its record: `verso.core.proposals.state`. Every person is invented."""
from __future__ import annotations

import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import pytest

from verso.core.proposals.spec import Kept, Proposal, Set, Who, place
from verso.core.proposals.state import ABSENT, CHANGED, KEPT, TAKEN, WAITING, Standing, standing

FATHER = "father/patronymic.original"


@dataclass
class Record:
    """A record of plain fields; the people of a numbered role are read off their name fields."""
    fields: Mapping[str, str]
    numbers: Mapping[int, int] = field(default_factory=dict[int, int])

    def value(self, path: str) -> str | None:
        return self.fields.get(path)

    def slots(self, role: str) -> Sequence[tuple[int, Who]]:
        found = sorted({p.slot for key in self.fields if (p := place(key)).role == role and p.slot is not None})
        inner = "person/" if role == "members" else ""

        def part(n: int, name: str) -> str:
            return self.fields.get(f"{role}/{n}/{inner}{name}.original", "")
        return [(n, Who(part(n, "given"), part(n, "patronymic"), part(n, "surname"), self.numbers.get(n)))
                for n in found]

    def plain(self, path: str, text: str) -> str:
        return text.removesuffix(" лет") if path.endswith("age") else text


def ask(*sets: Set, who: Who | None = None, comment: tuple[str, str] | None = None) -> Proposal:
    return Proposal("sheet", "p", "r1:x", who, "why", sets, comment)


def refuse(path: str, value: str | None, who: Who | None = None, *, gone: bool = False) -> Kept:
    return Kept("r1:x", who, path, value, "other/q", "2027-01-05", gone)


def test_one_field() -> None:
    p = ask(Set(FATHER, "Ефимовъ", "Филатовъ"))
    assert standing(p, Record({FATHER: "Ефимовъ"})) == Standing(WAITING, p.sets)
    assert standing(p, Record({FATHER: "Филатовъ"})).state == TAKEN
    assert standing(p, Record({FATHER: "Фроловъ"})).state == CHANGED
    assert standing(p, Record({})).state == CHANGED
    assert standing(p, None).state == ABSENT
    assert standing(p, Record({FATHER: "Ефимовъ"}), [refuse(FATHER, "Филатовъ")]).state == KEPT


def test_a_refusal_is_of_its_field_and_value_whatever_sheet_asked() -> None:
    p, record = ask(Set(FATHER, "Ефимовъ", "Филатовъ")), Record({FATHER: "Ефимовъ"})
    assert standing(p, record, [refuse(FATHER, "Филиповъ")]).state == WAITING
    assert standing(p, record, [refuse("father/given.original", "Филатовъ")]).state == WAITING
    assert standing(p, record, [refuse(FATHER, None)]).state == WAITING
    assert standing(p, record, [refuse(FATHER, "Филатовъ", gone=True)]).state == WAITING


def test_two_fields_wait_together_and_apart() -> None:
    given = "father/given.original"
    p = ask(Set(given, "Иванъ", "Иовъ"), Set(FATHER, "Ефимовъ", "Филатовъ"))
    assert standing(p, Record({given: "Иванъ", FATHER: "Ефимовъ"})).waiting == p.sets
    # One corrected by hand, one taken: the other still waits.
    assert standing(p, Record({given: "Илья", FATHER: "Ефимовъ"})) == Standing(WAITING, p.sets[1:])
    assert standing(p, Record({given: "Иовъ", FATHER: "Ефимовъ"})) == Standing(WAITING, p.sets[1:])
    # One refused: the other waits; both refused: kept; refused and changed otherwise: nothing left to ask.
    record = Record({given: "Иванъ", FATHER: "Ефимовъ"})
    assert standing(p, record, [refuse(given, "Иовъ")]).waiting == p.sets[1:]
    assert standing(p, record, [refuse(given, "Иовъ"), refuse(FATHER, "Филатовъ")]).state == KEPT
    assert standing(p, Record({given: "Илья", FATHER: "Ефимовъ"}), [refuse(FATHER, "Филатовъ")]).state == KEPT
    assert standing(p, Record({given: "Иовъ", FATHER: "Фроловъ"})).state == CHANGED


def test_emptying_and_filling() -> None:
    empty = ask(Set("comment", "неясно", None))
    assert standing(empty, Record({"comment": "неясно"})).state == WAITING
    assert standing(empty, Record({})).state == TAKEN
    assert standing(empty, Record({"comment": "неясно"}), [refuse("comment", None)]).state == KEPT
    fill = ask(Set("comment", "", "вписано"))
    assert standing(fill, Record({})).state == WAITING
    assert standing(fill, Record({"comment": "вписано"})).state == TAKEN


def test_spelling_of_a_value() -> None:
    composed = unicodedata.normalize("NFC", "Андрей")
    p = ask(Set("father/given.original", unicodedata.normalize("NFD", "Андрей"), "Андроникъ"))
    assert standing(p, Record({"father/given.original": composed})).state == WAITING
    age = ask(Set("age", "5 лет", "6"))
    assert standing(age, Record({"age": "5"})).state == WAITING
    assert standing(age, Record({"age": "6 лет"})).state == TAKEN
    assert standing(age, Record({"age": "5"}), [refuse("age", "6 лет")]).state == KEPT


def test_a_single_role_is_not_checked_for_who_stands_in_it() -> None:
    p = ask(Set(FATHER, "Ефимовъ", "Филатовъ"), who=Who("Иванъ", "Ефимовъ", ""))
    assert standing(p, Record({"father/given.original": "Илья", FATHER: "Ефимовъ"})).state == WAITING


def _godparents(*people: tuple[str, str, str]) -> Record:
    return Record({f"godparent/{n}/{part}.original": value for n, person in enumerate(people, 1)
                   for part, value in zip(("given", "patronymic", "surname"), person, strict=True) if value})


SURNAME = Set("godparent/2/surname.original", "Образцовъ", "Образовъ")
NIKIFOR = ("Никифоръ", "Андреевъ", "Образцовъ")
FEKLA = ("Ѳекла", "Семенова", "Опытова")


def test_a_numbered_slot_follows_its_person() -> None:
    p = ask(SURNAME, who=Who(*NIKIFOR))
    assert standing(p, _godparents(FEKLA, NIKIFOR)) == Standing(WAITING, (SURNAME,), 2)
    moved = standing(p, _godparents(NIKIFOR, FEKLA))
    assert moved == Standing(WAITING, (Set("godparent/1/surname.original", "Образцовъ", "Образовъ"),), 1)
    # The one before them taken off: slot 2 is no more.
    assert standing(p, _godparents(NIKIFOR)).slot == 1
    assert standing(p, _godparents(FEKLA)).state == ABSENT
    assert standing(p, _godparents(FEKLA, ("Ѳома", "Лукинъ", "Образцовъ"))).state == ABSENT
    # A given name corrected by hand: the patronymic still tells them.
    assert standing(p, _godparents(FEKLA, ("Никита", "Андреевъ", "Образцовъ"))).slot == 2


def test_another_slot_that_agrees_better_or_as_well() -> None:
    p = ask(SURNAME, who=Who(*NIKIFOR))
    brother = ("Николай", "Андреевъ", "Образцовъ")
    assert standing(p, _godparents(NIKIFOR, brother)).slot == 1               # agrees better
    assert standing(p, _godparents(brother, NIKIFOR)).slot == 2
    assert standing(p, _godparents(brother, brother)).slot == 2               # as well: stays
    assert standing(p, _godparents(NIKIFOR, FEKLA, NIKIFOR)).state == ABSENT  # two agree better: which?


def test_no_name_part_to_go_by() -> None:
    """`who` holds only what the proposal changes: the slot is theirs while every field holds `was` or the offer."""
    given = Set("godparent/2/given.original", "Никифоръ", "Никита")
    p = ask(given, who=Who("Никифоръ", "", ""))
    assert standing(p, _godparents(FEKLA, ("Никифоръ", "", ""))).state == WAITING
    assert standing(p, _godparents(FEKLA, ("Никита", "", ""))).state == TAKEN
    assert standing(p, _godparents(("Никифоръ", "", ""), FEKLA)).state == ABSENT


def _members(*people: tuple[int, str, str]) -> Record:
    fields = {f"members/{n}/person/{part}.original": value for n, (_, *names) in enumerate(people, 1)
              for part, value in zip(("given", "patronymic"), names, strict=True) if value}
    fields |= {f"members/{n}/age": "40" for n in range(1, len(people) + 1)}
    return Record(fields, {n: number for n, (number, _, _) in enumerate(people, 1)})


def test_a_member_is_known_by_the_number_and_a_name() -> None:
    p = ask(Set("members/2/age", "40", "42"), who=Who("Анна", "Петрова", "", 2))
    assert standing(p, _members((1, "Петръ", "Ивановъ"), (2, "Анна", "Петрова"))).slot == 2
    # A member put in before her moves the place, not the number.
    inserted = _members((1, "Петръ", "Ивановъ"), (7, "Анна", "Петрова"), (2, "Анна", "Петрова"))
    assert standing(p, inserted).slot == 3
    # The numbers written anew: the name finds her.
    assert standing(p, _members((1, "Петръ", "Ивановъ"), (2, "Ѳекла", "Ильина"), (3, "Анна", "Петрова"))).slot == 3
    # A number alone is no person.
    assert standing(p, _members((1, "Петръ", "Ивановъ"), (2, "Ѳекла", "Ильина"))).state == ABSENT


def test_a_member_of_a_given_name_alone() -> None:
    given = Set("members/2/person/given.original", "Іоаннъ", "Іона")
    p = ask(given, who=Who("Іоаннъ", "", "", 2))
    assert standing(p, _members((1, "Петръ", ""), (2, "Іоаннъ", ""))).state == WAITING
    assert standing(p, _members((1, "Петръ", ""), (2, "Іона", ""))).state == TAKEN
    assert standing(p, _members((1, "Петръ", ""), (3, "Анна", ""), (2, "Іоаннъ", ""))).slot == 3
    # Corrected by hand to another word: the place and the number are both theirs still.
    assert standing(p, _members((1, "Петръ", ""), (2, "Іовъ", ""))).state == CHANGED


def test_a_refusal_in_a_numbered_slot() -> None:
    nikifor, fekla = Who(*NIKIFOR), Who(*FEKLA)
    p = ask(SURNAME, who=nikifor)
    here = _godparents(FEKLA, NIKIFOR)
    assert standing(p, here, [refuse(SURNAME.path, "Образовъ", fekla)]).state == KEPT     # the slot, whoever stood
    moved = "godparent/1/surname.original"
    assert standing(p, here, [refuse(moved, "Образовъ", nikifor)]).state == KEPT          # the person, elsewhere
    assert standing(p, here, [refuse(moved, "Образовъ", fekla)]).state == WAITING
    assert standing(p, here, [refuse(moved, "Образовъ")]).state == WAITING


def test_the_comment_is_asked_about_while_it_stands() -> None:
    p = ask(SURNAME, who=Who(*NIKIFOR), comment=("godparent/2/comment", "неуверенно"))
    record = _godparents(NIKIFOR, FEKLA)
    assert standing(p, record).comment is None
    noted = Record({**record.fields, "godparent/1/comment": "неуверенно"})
    assert standing(p, noted).comment == ("godparent/1/comment", "неуверенно")


@pytest.mark.parametrize("value", ["Ефимовъ", "Филатовъ"])
def test_gone(value: str) -> None:
    p = Proposal("s", "p", "r1:x", None, "why", (Set(FATHER, "Ефимовъ", "Филатовъ"),), None, gone=True)
    assert standing(p, Record({FATHER: value})).state == ABSENT


FAMILY = ((1, "Петръ", ""), (2, "Ѳома", "Петровъ"), (3, "Степанъ", "Петровъ"))
GREW = ((1, "Петръ", ""), (2, "Ѳома", "Петровъ"), (3, "Иванъ", "Петровъ"), (4, "Степанъ", "Петровъ"))


def test_brothers_numbered_anew() -> None:
    """A brother put in before Степанъ takes his number and place and shares his patronymic: the proposal is
    Степанъ's still, about his age and about his name."""
    who = Who("Степанъ", "Петровъ", "", 3)
    age = ask(Set("members/3/age", "40", "42"), who=who)
    given = ask(Set("members/3/person/given.original", "Степанъ", "Стефанъ"), who=who)
    for p in (age, given):
        assert standing(p, _members(*FAMILY)).slot == 3
        found = standing(p, _members(*GREW))
        assert (found.state, found.slot) == (WAITING, 4)
    # His name corrected by hand, nobody moved: still his.
    assert standing(age, _members(*FAMILY[:2], (3, "Стефанъ", "Петровъ"))) == Standing(WAITING, age.sets, 3)
    assert standing(given, _members(*FAMILY[:2], (3, "Стахій", "Петровъ"))).state == CHANGED
    assert standing(given, _members(*FAMILY[:2], (3, "Стефанъ", "Петровъ"))).state == TAKEN


def test_a_godparent_put_in_before_a_namesake_of_the_patronymic() -> None:
    p = ask(Set("godparent/1/given.original", "Никифоръ", "Никита"), who=Who("Никифоръ", "Андреевъ", ""))
    assert standing(p, _godparents(("Николай", "Андреевъ", ""), ("Никифоръ", "Андреевъ", ""))).slot == 2


def _named(*people: tuple[str, str]) -> Record:
    return _members(*((n, *person) for n, person in enumerate(people, 1)))


def test_a_son_of_a_given_name_alone_numbered_anew() -> None:
    """Sons are written with no patronymic: a proposal about the name itself has no other part to go by."""
    p = ask(Set("members/3/person/given.original", "Степанъ", "Стефанъ"), who=Who("Степанъ", "", "", 3))
    petr, foma, ivan, stepan = ("Петръ", "Ивановъ"), ("Ѳома", ""), ("Иванъ", ""), ("Степанъ", "")
    for people, slot in (((petr, foma, stepan), 3), ((petr, foma, ivan, stepan), 4), ((petr, stepan, ivan), 2),
                         ((petr, stepan), 2)):
        found = standing(p, _named(*people))
        assert (found.state, found.slot) == (WAITING, slot), people
    # Taken off before him, and a namesake of a longer name where he stood.
    assert standing(p, _named(petr, stepan, ("Степанъ", "Петровъ"))).slot == 2
    # Corrected by hand, a grandfather of the old name at the head: it is not about the grandfather.
    assert standing(p, _named(("Степанъ", "Ивановъ"), foma, ("Стахій", ""))).state == CHANGED


def test_a_namesake_with_a_longer_name_is_another() -> None:
    age = ask(Set("members/2/age", "40", "42"), who=Who("Иванъ", "", "", 2))
    assert standing(age, _named(("Иванъ", ""), ("Иванъ", "Петровъ"))).slot == 1
    last = ask(Set("members/4/age", "40", "42"), who=Who("Иванъ", "", "", 4))
    grown = _named(("Иванъ", "Петровъ"), ("Ѳома", ""), ("Марья", ""), ("Лука", ""), ("Иванъ", ""))
    assert standing(last, grown) == Standing(WAITING, (Set("members/5/age", "40", "42"),), 5)
    # A patronymic written in since, and no other so named: still him.
    assert standing(age, _named(("Ѳома", ""), ("Иванъ", "Петровъ"))).slot == 2
