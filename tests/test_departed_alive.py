"""A member who left the household alive was alive when they left.

A revision keeps the rows of those who went since the last one: transferred, married out, sent for a soldier,
fled. The current-age column is blank for them, so the «after {census year}» bound of a counted member is not
theirs. The year they left is, and without a year the previous revision, which counted them.
"""
from __future__ import annotations

import unittest
from typing import Any
from unittest.mock import patch

from verso.core.targets.geni.date import GeniDate
from verso.ru.domain import person
from verso.ru.dsl.records.census import CensusRole, census_records, household, member
from verso.ru.targets.geni.translator import TerraformGenerator


def _death(year: int = 1858, *, book_prior: int | None = None, prev_revision: dict[int, int | None] | None = None,
           **fields: Any) -> GeniDate | None:
    """The death date the translator gives one member of a roll of `year`."""
    gen = TerraformGenerator(prev_revision=prev_revision)
    with patch.object(gen, "_emit_profile", wraps=gen._emit_profile) as emit:
        gen.add_census_records(census_records(
            "ГА Глуповской области", "10", "4", "4044", "Тестовка", year,
            household("1", member(1, person("Фока", "Герасимовъ"), CensusRole.HEAD, **fields)),
            prev_revision_year=book_prior))
    seen = [call.args[1] for call in emit.call_args_list]
    assert len(seen) == 1, seen
    return seen[0].death.date if seen[0].death else None


def _after(year: int) -> GeniDate:
    return GeniDate(year=year, circa=True, date_range="after")


class ALivingDepartureBoundsTheDeath(unittest.TestCase):
    def test_every_living_reason_dates_the_bound_by_the_year_they_left(self):
        for reason in ("переведёнъ въ деревню Заманиловку", "отдан в рекруты", "выдана замуж", "сослан в Сибирь",
                       "в бегах", "продан коллежскому асессору", "выбыл"):
            with self.subTest(reason=reason):
                self.assertEqual(_after(1853), _death(previous_age=37, departure_year=1853, departure_reason=reason))

    def test_the_importers_copy_of_the_previous_age_is_no_current_age(self):
        self.assertEqual(_after(1853), _death(age=37, previous_age=37, departure_year=1853,
                                              departure_reason="отдан в рекруты"))

    def test_a_year_or_a_destination_alone_is_a_departure(self):
        self.assertEqual(_after(1853), _death(previous_age=37, departure_year=1853))
        self.assertEqual(_after(1850), _death(previous_age=37, destination="Заманиловка"))

    def test_a_current_age_still_bounds_by_the_roll(self):
        self.assertEqual(GeniDate(year=1858, date_range="after"),
                         _death(age=44, previous_age=37, departure_year=1853, departure_reason="отдан в рекруты"))


class WithoutAYearThePreviousRevisionCounts(unittest.TestCase):
    def test_the_previous_age_was_told_at_the_previous_revision(self):
        self.assertEqual(_after(1850), _death(previous_age=17, departure_reason="выдана замуж"))

    def test_no_previous_age_no_bound(self):
        self.assertIsNone(_death(departure_reason="выдана замуж"))
        self.assertIsNone(_death(previous_age="?", departure_reason="выдана замуж"))

    def test_the_villages_exception_to_the_chain_holds(self):
        """The birth is dated by the same revision, or by nothing where the village says so."""
        left: dict[str, Any] = {"previous_age": 17, "departure_reason": "выдана замуж"}
        self.assertEqual(_after(1849), _death(prev_revision={1858: 1849}, **left))
        self.assertIsNone(_death(prev_revision={1858: None}, book_prior=1850, **left))

    def test_the_books_own_year_where_the_chain_has_none(self):
        self.assertEqual(_after(1763), _death(1782, book_prior=1763, previous_age=8, departure_reason="выдана замуж"))
        self.assertIsNone(_death(1782, previous_age=8, departure_reason="выдана замуж"))


class NothingIsSaidOfTheRest(unittest.TestCase):
    def test_a_death_is_no_living_departure(self):
        for reason in ("умер", "умеръ", "умерла"):
            with self.subTest(reason=reason):
                self.assertEqual(GeniDate(year=1853, circa=True),
                                 _death(previous_age=37, departure_year=1853, departure_reason=reason))
                self.assertEqual(GeniDate(year=1858, circa=True, date_range="before"),
                                 _death(previous_age=37, departure_reason=reason))
        for reason in ("померъ", "скончался", "убитъ", "утонулъ", "погибъ", "исключён за смертью",
                       "преставился", "убіенъ", "казнёнъ"):
            with self.subTest(reason=reason):
                self.assertIsNone(_death(previous_age=37, departure_year=1853, departure_reason=reason))

    def test_an_age_told_before_the_death_is_no_age_at_the_roll(self):
        for reason in ("умер", "умерла"):
            with self.subTest(reason=reason):
                gen = TerraformGenerator()
                gen.add_census_records(census_records(
                    "ГА Глуповской области", "10", "4", "4044", "Тестовка", 1858,
                    household("1", member(1, person("Фока", "Герасимовъ"), CensusRole.HEAD, age=37, previous_age=37,
                                          departure_year=1853, departure_reason=reason))))
                gen.finalize()
                text = "\n".join(text for _, text in gen.iter_outputs())
                self.assertIn(f"Причина, основание убытия: {reason} (1853)", text)
                self.assertNotIn("Возраст: 37", text)

    def test_an_empty_household_does_not_say_its_people_lived(self):
        for reason in ("Двор пуст", "дворъ пустъ", "дворъ запустѣлъ"):
            with self.subTest(reason=reason):
                self.assertIsNone(_death(previous_age=37, departure_year=1853, departure_reason=reason))

    def test_another_mans_death_is_not_the_members(self):
        for reason in ("проданъ наследниками умершаго помещика", "взят в рекруты под нумером 12"):
            with self.subTest(reason=reason):
                self.assertEqual(_after(1853), _death(previous_age=37, departure_year=1853, departure_reason=reason))

    def test_a_member_who_did_not_leave_has_no_bound_without_an_age(self):
        self.assertIsNone(_death(previous_age=37))

    def test_a_member_the_roll_does_not_name_has_none(self):
        self.assertIsNone(_death(hidden=True, previous_age=37, departure_year=1853,
                                 departure_reason="отдан в рекруты"))


class TheBoundInAFold(unittest.TestCase):
    pick = staticmethod(TerraformGenerator._pick_best_date)

    def test_the_later_bound_wins_in_either_order(self):
        seen = GeniDate(day=20, month=3, year=1838, date_range="after")
        self.assertEqual(_after(1858), self.pick(seen, _after(1858)))
        self.assertEqual(_after(1858), self.pick(_after(1858), seen))

    def test_an_exact_burial_wins_in_either_order(self):
        for year in (1852, 1861):
            burial = GeniDate(day=5, month=2, year=year)
            with self.subTest(year=year):
                self.assertEqual(burial, self.pick(burial, _after(1853)))
                self.assertEqual(burial, self.pick(_after(1853), burial))

    def test_in_one_year_a_date_that_says_more_wins_in_either_order(self):
        for better in (GeniDate(year=1853, circa=True), GeniDate(year=1853), GeniDate(year=1853, date_range="after")):
            with self.subTest(better=better.to_terraform()):
                self.assertIs(better, self.pick(_after(1853), better))
                self.assertIs(better, self.pick(better, _after(1853)))


if __name__ == "__main__":
    unittest.main()
