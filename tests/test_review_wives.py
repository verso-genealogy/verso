"""verso.ru.persons.people — a husband's wife on the day of a record, from the pairs the facts layer reads."""
from __future__ import annotations

import unittest

from verso.ru.facts.checks.births import BirthSpan
from verso.ru.persons.lives import Clue, record_days, year_days
from verso.ru.persons.people import PeopleIndex, RecordContext, Seen, Sighting, spouse_pairs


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
    return [Sighting("Маниловка", year, husband, _clue(husband, year), (file, 0), spouse=1),
            Sighting("Маниловка", year, wife, _clue(wife, year, died=wife_died), (file, 0), spouse=-1)]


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
        other = [Sighting("Маниловка", 1852, PETR2, _clue(PETR2, 1852), ("b1852", 0), spouse=1),
                 Sighting("Маниловка", 1852, AGAFIA, _clue(AGAFIA, 1852), ("b1852", 0), spouse=-1)]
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
        self.assertEqual({id(rec.father): id(rec.mother), id(rec.mother): id(rec.father)}, pairs)


if __name__ == "__main__":
    unittest.main()
