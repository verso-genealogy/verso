"""NOR001: one person's name written in two orthographies, in a book before the reform.

The people, books and places are invented.
"""
import ast
import unittest
from typing import Any

import verso.ru.linters.checks.name_orthography as check
from verso.core import i18n


def _book(*persons: str, year: str = "1890", kind: str = "birth_records", civil: bool = False) -> str:
    year_at = 6 if kind in ("birth_records", "death_records", "marriage_records", "divorce_records") else 5
    head = ['"Архив"', '"1"', '"2"', '"3"', '"Примерово"', '"Небывалая"'][:year_at]
    flag = ", civil=True" if civil else ""
    rows = ", ".join(f"birth({n}, father={p})" for n, p in enumerate(persons, 1))
    return f"x = {kind}({', '.join(head)}, {year}, {rows}{flag})\n"


def _found(src: str) -> list[dict[str, Any]]:
    return check._collect(ast.parse(src))


class TestNor001(unittest.TestCase):
    def test_a_word_without_its_hard_sign_beside_one_with_it(self):
        issues = _found(_book('person("Иванъ", "Петров", "Небываловъ")'))
        self.assertEqual(len(issues), 1, issues)
        message = issues[0]["message"]
        self.assertEqual(message.code, "NOR001")
        self.assertEqual(message.token, "Петров")
        self.assertEqual(dict(message.params), {"full": "Иванъ Петров Небываловъ", "old": "Иванъ Петровъ Небываловъ"})
        self.assertEqual(issues[0]["level"], "warn")
        self.assertEqual(issues[0]["line"], 1)

    def test_an_old_letter_is_the_old_orthography_too(self):
        issues = _found(_book('person("Алексѣй", "Петров")'))
        self.assertEqual([dict(i["message"].params) for i in issues],
                         [{"full": "Алексѣй Петров", "old": "Алексѣй Петровъ"}])

    def test_every_word_without_its_sign_is_in_the_old_form_one_finding_a_person(self):
        issues = _found(_book('person("Иван", "Петровъ", "Небывалов")'))
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["message"].token, "Иван")
        self.assertEqual(issues[0]["message"].params["old"], "Иванъ Петровъ Небываловъ")

    def test_a_name_all_in_the_new_orthography_is_no_finding(self):
        self.assertEqual(_found(_book('person("Иван", "Петров", "Небывалов")')), [])

    def test_a_name_all_in_the_old_orthography_is_no_finding(self):
        self.assertEqual(_found(_book('person("Іоаннъ", "Петровъ", "Небываловъ")')), [])

    def test_a_vowel_a_soft_sign_and_i_kratkoe_say_nothing(self):
        for name in ('person("Марія", "Петрова")', 'person("Андрей", "Петровъ")', 'person("Лазарь", "Петровъ")',
                     'person("Игнатій", "Лазарь")'):
            self.assertEqual(_found(_book(name)), [], name)

    def test_a_doubtful_word_an_initial_an_abbreviation_and_latin_say_nothing(self):
        for name in ('person("Ив?", "Петровъ")', 'person("Иванъ", "Петров?")', 'person("Иванъ", "П")',
                     'person("Иванъ", "Петр.")', 'person("Ivan", "Петровъ")'):
            self.assertEqual(_found(_book(name)), [], name)

    def test_a_double_surname_is_read_word_by_word(self):
        issues = _found(_book('person("Иванъ", "Петровъ", "Небываловъ-Вымыслов")'))
        self.assertEqual(issues[0]["message"].params["old"], "Иванъ Петровъ Небываловъ-Вымысловъ")
        self.assertEqual(_found(_book('person("Иванъ", "Петровъ", "Небываловъ-Вымысловъ")')), [])

    def test_a_surname_the_book_does_not_write_says_nothing(self):
        self.assertEqual(_found(_book('person("Иванъ", "Петровъ", "Небывалов", last_name_in_book=False)')), [])

    def test_keywords_are_read_as_their_places(self):
        issues = _found(_book('person(name_orig="Иванъ", patr_orig="Петров")'))
        self.assertEqual(len(issues), 1)

    def test_the_modern_spellings_are_not_the_books(self):
        self.assertEqual(_found(_book('person("Иванъ", None, None, "Иван", "Петров", "Небывалов")')), [])

    def test_a_census_and_a_name_list_are_read_by_their_year(self):
        for kind in ("census_records", "name_list_records"):
            self.assertEqual(len(_found(_book('person("Иванъ", "Петров")', kind=kind))), 1, kind)

    def test_a_book_of_the_reform_or_after_is_not_read(self):
        self.assertEqual(_found(_book('person("Иванъ", "Петров")', year="1918")), [])

    def test_a_civil_book_is_zgs005s(self):
        self.assertEqual(_found(_book('person("Иванъ", "Петров")', year="1916", civil=True)), [])

    def test_a_year_the_book_does_not_write_as_a_number_is_not_read(self):
        self.assertEqual(_found(_book('person("Иванъ", "Петров")', year="YEAR")), [])

    def test_a_person_outside_a_book_is_not_read(self):
        self.assertEqual(_found('x = person("Иванъ", "Петров")\n'), [])

    def test_the_message_names_the_old_form(self):
        message = _found(_book('person("Иванъ", "Петров")'))[0]["message"]
        self.assertIn("[NOR001]", str(message))
        self.assertIn("«Иванъ Петровъ»", str(message))
        with i18n.use("en"):
            self.assertIn("«Иванъ Петровъ»", str(message))

    def test_an_old_letter_in_a_word_without_its_hard_sign_is_both(self):
        """«Ѳедор»: an old letter and no final ъ — the word contradicts itself, and its old form takes the sign."""
        issues = _found(_book('person("Ѳедор", "Лукич")'))
        self.assertEqual([(i["message"].token, i["message"].params["old"]) for i in issues],
                         [("Ѳедор", "Ѳедоръ Лукичъ")])
        issues = _found(_book('person("Иванъ", "Петровъ", "Небывалѣв")'))
        self.assertEqual([i["message"].params["old"] for i in issues], ["Иванъ Петровъ Небывалѣвъ"])

    def test_a_part_with_a_doubt_anywhere_says_nothing(self):
        self.assertEqual(_found(_book('person("Иванъ", "Петров ?")')), [])
        self.assertEqual(_found(_book('person("Иванъ", "Петров (?)")')), [])

    def test_capitals_keep_their_case(self):
        issues = _found(_book('person("ИВАНЪ", "ПЕТРОВ")'))
        self.assertEqual([i["message"].params["old"] for i in issues], ["ИВАНЪ ПЕТРОВЪ"])

    def test_two_letters_on_a_consonant_are_no_word_without_its_sign(self):
        """«Ив» is cut short, not a word the scribe closed."""
        self.assertEqual(_found(_book('person("Иванъ", "Ив")')), [])

    def test_a_civil_flag_held_in_a_name_is_read(self):
        src = "CIVIL = True\n" + _book('person("Иванъ", "Петров")', year="1916").replace(")\n", ", civil=CIVIL)\n")
        self.assertEqual(_found(src), [])
        src = "CIVIL = False\n" + _book('person("Иванъ", "Петров")', year="1916").replace(")\n", ", civil=CIVIL)\n")
        self.assertEqual(len(_found(src)), 1)


class TestOldForm(unittest.TestCase):
    def test_a_word_on_a_consonant_takes_the_hard_sign(self):
        self.assertEqual(check.old_form("Петров"), "Петровъ")
        self.assertEqual(check.old_form("Небываловъ-Вымыслов"), "Небываловъ-Вымысловъ")
        self.assertEqual(check.old_form("Ѳедор"), "Ѳедоръ")
        self.assertEqual(check.old_form("ПЕТРОВ"), "ПЕТРОВЪ")

    def test_anything_else_is_left_as_written(self):
        for word in ("Петровъ", "Марія", "Андрей", "Лазарь", "Ив?", "П", "Ив", "Петр.", "Ivan", "Петров ?"):
            self.assertEqual(check.old_form(word), word)


if __name__ == "__main__":
    unittest.main()
