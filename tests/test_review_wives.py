"""verso.ru.persons.people — a husband's wife on the day of a record, from the pairs the facts layer reads."""
from __future__ import annotations

import unittest

from verso.ru.facts.checks.births import BirthSpan
from verso.ru.persons.lives import Clue, record_days, year_days
from verso.ru.persons.people import PeopleIndex, RecordContext, Seen, Sighting, sightings_of, spouse_pairs


def _seen(name: str, patr: str, surname: str, sex: str, status: str = "", residence: str = "Маниловка") -> Seen:
    return Seen(name, patr, surname, status, residence, sex, ("", "", ""))


def _clue(s: Seen, year: int, *, died: int | None = None, born: int | None = None) -> Clue:
    span = record_days(born) if born else None
    return Clue((s.residence, s.name, s.patr, s.surname), year_days(year),
                BirthSpan(span[0], span[1], 30.0) if span else None,
                year_days(died) if died else None, died is None)


PETR = _seen("Петръ", "Ивановъ", "Пробинъ", "м", "крестьянинъ")
ANNA = _seen("Анна", "Семенова", "Пробина", "ж", "крестьянская жена")
MARIA = _seen("Марія", "Кузьмина", "Пробина", "ж", "крестьянская жена")
# A namesake of Петръ, of a place Маниловка's books also write.
PETR2 = _seen("Петръ", "Ивановъ", "Пробинъ", "м", "солдатъ", "Хлестаково")
AGAFIA = _seen("Агафія", "Лукина", "Пробина", "ж", "солдатка", "Хлестаково")


def _couple(husband: Seen, wife: Seen, year: int, file: str, *, wife_died: int | None = None) -> list[Sighting]:
    """One record naming a husband and his wife (a birth's parents, a burial with the widower)."""
    return [Sighting("Маниловка", year, husband, _clue(husband, year), (file, 0), spouses=(1,)),
            Sighting("Маниловка", year, wife, _clue(wife, year, died=wife_died), (file, 0), spouses=(-1,))]


def _index(*couples: list[Sighting]) -> PeopleIndex:
    return PeopleIndex(s for c in couples for s in c)


def _wives(index: PeopleIndex, year: int | None, husband=("Петръ", "Ивановъ", "Пробинъ"), **kw):
    found = index.wives_for(husband, RecordContext("Маниловка", year, **kw))
    return [(w.name, w.patr, w.surname) for w in found]


FIRST = [_couple(PETR, ANNA, 1850, "b1850"), _couple(PETR, ANNA, 1853, "b1853")]
WIDOWED = [*FIRST, _couple(PETR, ANNA, 1856, "d1856", wife_died=1856), _couple(PETR, MARIA, 1858, "m1858"),
           _couple(PETR, MARIA, 1860, "b1860")]


class Wives(unittest.TestCase):
    def test_the_wife_of_the_years_about(self):
        self.assertEqual([("Анна", "Семенова", "Пробина")], _wives(_index(*FIRST), 1855))

    def test_the_last_marriage_before_the_day(self):
        index = _index(*WIDOWED)
        self.assertEqual([("Анна", "Семенова", "Пробина")], _wives(index, 1854))
        self.assertEqual([("Марія", "Кузьмина", "Пробина")], _wives(index, 1861))

    def test_a_wife_dead_by_the_day_is_not_offered(self):
        # Between the burial and the next wife's first record: not the dead one — the next, as a widower's next wife
        # whose wedding the books may lack (a year of the books lost).
        self.assertEqual([("Марія", "Кузьмина", "Пробина")], _wives(_index(*WIDOWED), 1857))

    def test_a_widower_with_no_wife_after_is_offered_none(self):
        self.assertEqual([], _wives(_index(*FIRST, _couple(PETR, ANNA, 1856, "d1856", wife_died=1856)), 1857))

    def test_a_wife_first_seen_after_the_day_when_none_was_before(self):
        self.assertEqual([("Анна", "Семенова", "Пробина")], _wives(_index(*FIRST), 1848))

    def test_namesakes_give_every_wife_a_row(self):
        other = [Sighting("Маниловка", 1852, PETR2, _clue(PETR2, 1852), ("b1852", 0), spouses=(1,)),
                 Sighting("Маниловка", 1852, AGAFIA, _clue(AGAFIA, 1852), ("b1852", 0), spouses=(-1,))]
        found = _wives(_index(*FIRST, other), 1855)
        self.assertEqual({("Анна", "Семенова", "Пробина"), ("Агафія", "Лукина", "Пробина")}, set(found))

    def test_two_wives_seen_across_each_other_are_both_rows(self):
        # Seen with Анна after Марія's wedding: the pairs do not tell which — both are offered.
        index = _index(*FIRST, _couple(PETR, MARIA, 1852, "m1852"), _couple(PETR, ANNA, 1854, "b1854"))
        self.assertEqual({("Анна", "Семенова", "Пробина"), ("Марія", "Кузьмина", "Пробина")}, set(_wives(index, 1855)))

    def test_the_husband_typed_must_be_the_one(self):
        self.assertEqual([], _wives(_index(*FIRST), 1855, husband=("Петръ", "Сидоровъ", "Пробинъ")))
        self.assertEqual([], _wives(_index(*FIRST), 1855, husband=("", "", "")))

    def test_orthography_aside(self):
        self.assertEqual(1, len(_wives(_index(*FIRST), 1855, husband=("петр", "иванов", "пробин"))))

    def test_the_husband_is_found_by_his_name_s_base_form(self):
        # One book's «Ѳеодоръ» is another's «Федоръ», by the names table.
        from verso.ru.dsl import Gender, birth, birth_records, person
        book = birth_records("ГАВО", "1", "2", "3", "Маниловка", "", 1850,
                             birth(1, Gender.MALE, 2, 3, child=person("Лука"), father=person("Ѳеодоръ", "Игнатьевъ"),
                                   mother=person("Анна", "Семенова")))
        index = PeopleIndex(sightings_of({"births": book}, village="Маниловка", year=1850, file="b"))
        for name, patr, found in (("Федоръ", "Игнатьевъ", 1), ("Ѳедаръ", "Игнатьевичъ", 1), ("Филиппъ", "Игнатьевъ", 0),
                                  ("Федоръ", "Петровъ", 0), ("Федоръ", "Небывалыйчь", 0)):
            with self.subTest(name=name, patr=patr):
                self.assertEqual(found, len(_wives(index, 1855, husband=(name, patr, ""))))

    def test_one_wife_written_two_ways_is_one_row(self):
        written = [_seen("Параскева", "Семенова", "Пробина", "ж"), _seen("Праскева", "Семенова", "Пробина", "ж")]
        couples = []
        for year, wife in zip((1850, 1853), written, strict=True):
            couples.append([
                Sighting("Маниловка", year, PETR, _clue(PETR, year), (f"b{year}", 0), spouses=(1,)),
                Sighting("Маниловка", year, wife, Clue(("Маниловка", "прасковья", "семеновна", "пробина"), year_days(year)),
                         (f"b{year}", 0), spouses=(-1,))])
        self.assertEqual([("Праскева", "Семенова", "Пробина")], _wives(_index(*couples), 1855))

    def test_a_roll_lists_the_wife_of_a_man_dead_by_its_day(self):
        buried = Sighting("Маниловка", 1856, PETR, _clue(PETR, 1856, died=1856), ("d1856", 0))
        index = _index(*FIRST, [buried])
        self.assertEqual([], _wives(index, 1858, slot="mother"))
        self.assertEqual([("Анна", "Семенова", "Пробина")], _wives(index, 1858, slot="@3"))

    def test_both_wives_of_one_household_are_rows(self):
        both = [Sighting("Маниловка", 1850, PETR, _clue(PETR, 1850), ("r1850", 0), spouses=(1, 2)),
                Sighting("Маниловка", 1850, ANNA, _clue(ANNA, 1850), ("r1850", 0), spouses=(-1,)),
                Sighting("Маниловка", 1850, MARIA, _clue(MARIA, 1850), ("r1850", 0), spouses=(-2,))]
        self.assertEqual({"Анна", "Марія"}, {n for n, _, _ in _wives(_index(both), 1855)})

    def test_the_record_edited_is_no_evidence(self):
        # The 1850 and 1853 births are all there is: leaving one out, the other still pairs them.
        self.assertEqual(1, len(_wives(_index(*FIRST), 1855, exclude=("b1850", 0))))
        self.assertEqual([], _wives(_index(FIRST[0]), 1855, exclude=("b1850", 0)))

    def test_without_a_day_every_wife_latest_first(self):
        self.assertEqual(["Марія", "Анна"], [n for n, _, _ in _wives(_index(*WIDOWED), None)])

    def test_counts_and_years_are_the_pairs(self):
        [anna] = _index(*FIRST).wives_for(("Петръ", "Ивановъ", "Пробинъ"), RecordContext("Маниловка", 1855))
        self.assertEqual((2, 2, "1850–1853", "крестьянская жена"), (anna.count, anna.total, anna.years, anna.status))


class Pairs(unittest.TestCase):
    def test_spouse_pairs_of_a_birth_are_its_parents(self):
        from verso.ru.dsl import Gender, birth, birth_records, person
        book = birth_records("ГАВО", "1", "2", "3", "Маниловка", "", 1850,
                             birth(1, Gender.MALE, 2, 3, child=person("Лука"),
                                   father=person("Петръ", "Ивановъ", "Пробинъ"),
                                   mother=person("Анна", "Семенова")))
        rec = book.records[0]
        pairs = spouse_pairs({"births": book}, village="Маниловка")
        self.assertEqual({id(rec.father): (id(rec.mother),), id(rec.mother): (id(rec.father),)}, pairs)

    def test_spouse_pairs_of_a_household_give_a_man_both_his_wives(self):
        from verso.ru.dsl import CensusRole, census_records, household, member, person
        roll = census_records(
            "ГА Глуповской области", "40", "3", "12", "Маниловка", 1850,
            household("3", member(1, person("Петръ", "Ивановъ"), CensusRole.HEAD, age=50),
                      member(2, person("Анна", "Семенова"), CensusRole.WIFE, ref_member=1, age=48),
                      member(3, person("Марія", "Кузьмина"), CensusRole.WIFE, ref_member=1, age=30)))
        he, anna, maria = (id(m.person) for m in roll.households[0].members)
        self.assertEqual({he: (anna, maria), anna: (he,), maria: (he,)}, spouse_pairs({"roll": roll}, village="Маниловка"))


if __name__ == "__main__":
    unittest.main()
