import tempfile
import unittest
from pathlib import Path
from typing import Any

import verso.ru.linters.checks.relative_attachment as check
from verso.ru.gender import Gender
from verso.ru.naming import names_registry
from verso.ru.naming.layer_files import base
from verso.ru.naming.lexicon import Layer, Lexicon, PatronymicEntry


def _birth(records: str) -> str:
    """Wrap `birth()` calls in a `birth_records(...)`. The checker only parses
    (never executes) the DSL, so constants need not be real imports."""
    return (
        "from verso.ru.dsl import birth, birth_records\n"
        "from verso.ru.dsl import Gender, person\n"
        "from verso.ru.dsl import Relationship, relative\n"
        "mk = birth_records(\n"
        '    "ЦГАРМ", "57", "6", "1", "Горюхино", "Николаевская", 1842,\n'
        f"{records}\n"
        ")\n"
    )


def _marriage(records: str) -> str:
    return (
        "from verso.ru.dsl import marriage, marriage_records\n"
        "from verso.ru.dsl import person\n"
        "from verso.ru.dsl import Relationship, relative\n"
        "mk = marriage_records(\n"
        '    "ЦГАРМ", "57", "6", "1", "Горюхино", "Николаевская", 1842,\n'
        f"{records}\n"
        ")\n"
    )


class _Harness(unittest.TestCase):
    def _check(self, src: str) -> list[str]:
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8")
        try:
            f.write(src)
            f.close()
            return check.check_file(Path(f.name))
        finally:
            Path(f.name).unlink()

    def _structured(self, src: str) -> list[dict[str, Any]]:
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8")
        try:
            f.write(src)
            f.close()
            return check.check_file_structured(Path(f.name))
        finally:
            Path(f.name).unlink()


class TestUnwiredRef(_Harness):
    def test_vospriemnica_is_flagged_with_the_numbered_form_to_use(self):
        errs = self._check(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          child=person("Иванъ"),\n'
            '          god_parent1=person("Тарасъ", "Ивановъ"),\n'
            '          god_parent2=person("Матрена", "Степанова"),\n'
            '          relatives=[relative(person("Никита", "Ивановъ"),\n'
            '                              Relationship.HUSBAND, "восприемница")]),'
        ))
        self.assertTrue(
            any("[RLA001]" in e and "восприемница" in e and "восприемника №2" in e
                for e in errs), errs)

    def test_godparent_ref_without_that_slot_is_flagged_as_no_subject(self):
        errs = self._check(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          god_parent1=person("Тарасъ", "Ивановъ"),\n'
            '          relatives=[relative(person("Никита", "Ивановъ"),\n'
            '                              Relationship.FATHER, "восприемника №3")]),'
        ))
        self.assertTrue(
            any("[RLA001]" in e and "никого не называет" in e for e in errs), errs)

    def test_mat_ref_is_silent_now_that_it_is_wired(self):
        # «мать» attaches a relative to the mother — the shape a
        # незаконнорождённый birth takes when the entry names her father or
        # husband instead of a father for the child. The translator builds
        # that union, so the ref is not a finding.
        errs = self._check(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          mother=person("Анна", "Ильина"),\n'
            '          relatives=[relative(person("Илья", "Абрамовъ"),\n'
            '                              Relationship.FATHER, "мать")]),'
        ))
        self.assertEqual(errs, [], errs)

    def test_mat_ref_without_a_mother_is_flagged(self):
        errs = self._check(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          father=person("Тарасъ", "Ивановъ"),\n'
            '          relatives=[relative(person("Илья", "Абрамовъ"),\n'
            '                              Relationship.FATHER, "мать")]),'
        ))
        self.assertTrue(any("[RLA001]" in e and "никого не называет" in e for e in errs), errs)

    def test_witness_ref_attaches_in_a_marriage(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             witness6=person("Дарья", "Григорьева"),\n'
            '             relatives=[relative(person("Григорій", "Ефимовъ"),\n'
            '                                 Relationship.HUSBAND, "поручитель №6")]),'
        ))
        self.assertEqual(errs, [], errs)

    def test_witness_ref_without_that_witness_is_flagged(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             witness1=person("Дарья", "Григорьева"),\n'
            '             relatives=[relative(person("Григорій", "Ефимовъ"),\n'
            '                                 Relationship.HUSBAND, "поручитель №6")]),'
        ))
        self.assertTrue(any("[RLA001]" in e and "никого не называет" in e for e in errs), errs)

    def test_marriage_using_a_birth_style_ref_is_flagged(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Семенъ", "Антиповъ"),\n'
            '             witness6=person("Дарья", "Григорьева"),\n'
            '             relatives=[relative(person("Григорій", "Ефимовъ"),\n'
            '                                 Relationship.HUSBAND, "восприемника №6")]),'
        ))
        self.assertTrue(
            any("[RLA001]" in e and "никого не называет" in e for e in errs), errs)

    def test_wired_refs_are_silent(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Семенъ", "Антиповъ"),\n'
            '             bride=person("Мария", "Миронова"),\n'
            '             relatives=[relative(person("Антипъ", "Кирилловъ"),\n'
            '                                 Relationship.FATHER, "жених"),\n'
            '                        relative(person("Миронъ", "Лукинъ"),\n'
            '                                 Relationship.FATHER, "невеста")]),'
        ))
        self.assertEqual(errs, [], errs)

    def test_numbered_godparent_ref_with_the_slot_present_is_silent(self):
        errs = self._check(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          god_parent1=person("Тарасъ", "Ивановъ"),\n'
            '          god_parent2=person("Матрена", "Степанова"),\n'
            '          relatives=[relative(person("Никита", "Ивановъ"),\n'
            '                              Relationship.HUSBAND, "восприемника №2")]),'
        ))
        self.assertEqual(errs, [], errs)


class TestPatronymicAlignment(_Harness):
    def test_patronymic_contradicting_the_father_is_flagged(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Михаилъ", "Ивановъ", "Ушастиковъ"),\n'
            '             relatives=[relative(person("Михаилъ", "Семеновъ"),\n'
            '                                 Relationship.FATHER, "жених")]),'
        ))
        self.assertTrue(
            any("[RLA002]" in e and "Ивановъ" in e and "Михаил" in e for e in errs), errs)

    def test_suffix_variant_of_the_same_stem_is_silent(self):
        # derive_patronymic("Иона", FEMALE) is "Ионична", but the source writes
        # "Іонова" — one stem, two suffix conventions, not a contradiction.
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             bride=person("Ксенія", "Іонова"),\n'
            '             relatives=[relative(person("Іона", "Тимофеевъ"),\n'
            '                                 Relationship.FATHER, "невеста")]),'
        ))
        self.assertEqual([e for e in errs if "RLA002" in e], [], errs)

    def test_matfej_matfej_spelling_pair_is_silent(self):
        # The base keeps Матвеева and Матфеева apart; a layer says the books' Матвеева
        # is Матфей's, and then the pair is one patronymic, not a contradiction.
        pins = Layer("corpus", {}, {}, {
            (Gender.FEMALE, "Матвеева"): PatronymicEntry(Gender.FEMALE, "Матвеева", "Матфей", "Матфеевна"),
            (Gender.MALE, "Матвеев"): PatronymicEntry(Gender.MALE, "Матвеев", "Матфей", "Матфеевич")})
        with names_registry.answering(Lexicon.of([base().load(), pins])):
            errs = self._check(_marriage(
                "    marriage(1, 11,\n"
                '             bride=person("Анна", "Матвѣева"),\n'
                '             relatives=[relative(person("Матфей", "Ивановъ"),\n'
                '                                 Relationship.FATHER, "невеста")]),'
            ))
        self.assertEqual([e for e in errs if "RLA002" in e], [], errs)

    def test_step_father_is_never_compared(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             bride=person("Анна", "Иванова"),\n'
            '             relatives=[relative(person("Матфей", "Ивановъ"),\n'
            '                                 Relationship.STEP_FATHER, "невеста")]),'
        ))
        self.assertEqual([e for e in errs if "RLA002" in e], [], errs)

    def test_subject_without_a_patronymic_is_silent(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             bride=person("Анна"),\n'
            '             relatives=[relative(person("Матфей", "Ивановъ"),\n'
            '                                 Relationship.FATHER, "невеста")]),'
        ))
        self.assertEqual([e for e in errs if "RLA002" in e], [], errs)

    def test_matching_patronymic_is_silent(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Семенъ", "Антиповъ"),\n'
            '             relatives=[relative(person("Антипъ", "Кирилловъ"),\n'
            '                                 Relationship.FATHER, "жених")]),'
        ))
        self.assertEqual([e for e in errs if "RLA002" in e], [], errs)


class TestSurnameAlignment(_Harness):
    def test_male_subject_with_a_different_surname_is_flagged(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Семенъ", "Антиповъ", "Пустопорожнинъ"),\n'
            '             relatives=[relative(person("Антипъ", "Кирилловъ", "Подколесинъ"),\n'
            '                                 Relationship.FATHER, "жених")]),'
        ))
        self.assertTrue(
            any("[RLA003]" in e and "Пустопорожнин" in e and "Подколесин" in e for e in errs), errs)

    def test_female_subject_is_compared_against_the_feminized_surname(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             bride=person("Агафья", "Егорова", "Егорова"),\n'
            '             relatives=[relative(person("Егоръ", "Никифоровъ", "Разиняевъ"),\n'
            '                                 Relationship.FATHER, "невеста")]),'
        ))
        self.assertTrue(any("[RLA003]" in e for e in errs), errs)

    def test_matching_feminized_surname_is_silent(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             bride=person("Агафья", "Егорова", "Разиняева"),\n'
            '             relatives=[relative(person("Егоръ", "Никифоровъ", "Разиняевъ"),\n'
            '                                 Relationship.FATHER, "невеста")]),'
        ))
        self.assertEqual([e for e in errs if "RLA003" in e], [], errs)

    def test_one_sided_surname_is_silent(self):
        # Derivation territory, not a contradiction.
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Семенъ", "Антиповъ"),\n'
            '             relatives=[relative(person("Антипъ", "Кирилловъ", "Подколесинъ"),\n'
            '                                 Relationship.FATHER, "жених")]),'
        ))
        self.assertEqual([e for e in errs if "RLA003" in e], [], errs)


class TestSpouseSurnameIsNotChecked(_Harness):
    """A married woman is routinely recorded under her MAIDEN surname in these
    books — a wedding names a widow by her maiden surname beside her late
    husband's, and a birth names two sisters by theirs, one of them married to a
    man of another surname. A husband/wife surname comparison cannot tell that
    convention apart from a real error, so it is deliberately not made."""

    def test_husband_with_a_different_surname_is_silent(self):
        errs = self._check(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          god_parent1=person("Тарасъ", "Ивановъ"),\n'
            '          god_parent2=person("Фекла", "Кириллова", "Ежевикина"),\n'
            '          relatives=[relative(person("Андрей", "Лукинъ", "Подушкинъ"),\n'
            '                              Relationship.HUSBAND, "восприемника №2")]),'
        ))
        self.assertEqual(errs, [], errs)


class TestHighlightSpan(_Harness):
    """Findings must pin the offending literal, not leave the IDE to paint the
    whole line (char columns — ast col_offset is in UTF-8 BYTES)."""

    def _span(self, src: str, issue: dict[str, Any]) -> str:
        line = src.splitlines()[issue["line"] - 1]
        return line[issue["col"]:issue["end_col"]]

    def test_surname_finding_pins_the_relatives_surname(self):
        src = _marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Семенъ", "Антиповъ", "Пустопорожнинъ"),\n'
            '             relatives=[relative(person("Антипъ", "Кирилловъ", "Подколесинъ"),\n'
            '                                 Relationship.FATHER, "жених")]),'
        )
        issue = next(i for i in self._structured(src) if "RLA003" in str(i["message"]))
        self.assertEqual(self._span(src, issue), '"Подколесинъ"')

    def test_patronymic_finding_pins_the_fathers_given_name(self):
        src = _marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Михаилъ", "Ивановъ", "Ушастиковъ"),\n'
            '             relatives=[relative(person("Михаилъ", "Семеновъ"),\n'
            '                                 Relationship.FATHER, "жених")]),'
        )
        issue = next(i for i in self._structured(src) if "RLA002" in str(i["message"]))
        self.assertEqual(self._span(src, issue), '"Михаилъ"')

    def test_unattached_finding_pins_the_relationship_ref(self):
        src = _birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          god_parent1=person("Тарасъ", "Ивановъ"),\n'
            '          god_parent2=person("Матрена", "Степанова"),\n'
            '          relatives=[relative(person("Никита", "Ивановъ"),\n'
            '                              Relationship.HUSBAND, "восприемница")]),'
        )
        issue = next(i for i in self._structured(src) if "RLA001" in str(i["message"]))
        self.assertEqual(self._span(src, issue), '"восприемница"')


class TestSourceKinErrorDeclaration(_Harness):
    """When the SOURCE itself disagrees — a patronymic or surname that cannot
    come from the relative the same entry names — the transcription is faithful
    and there is nothing to fix. `source_kin_error=` records that verdict on the
    record, the way `source_date_error=` does for dates, so the finding stops
    being reported instead of sitting in the baseline as if it were debt."""

    def test_declared_patronymic_disagreement_is_silent(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             bride=person("Ульяна", "Иванова"),\n'
            '             relatives=[relative(person("Іона", "Степановъ"),\n'
            '                                 Relationship.FATHER, "невеста")],\n'
            '             source_kin_error="сверено со сканом — так в подлиннике"),'
        ))
        self.assertEqual(errs, [], errs)

    def test_declared_surname_disagreement_is_silent(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Семенъ", "Антиповъ", "Пустопорожнинъ"),\n'
            '             relatives=[relative(person("Антипъ", "Кирилловъ", "Подколесинъ"),\n'
            '                                 Relationship.FATHER, "жених")],\n'
            '             source_kin_error="сверено со сканом — так в подлиннике"),'
        ))
        self.assertEqual(errs, [], errs)

    def test_without_the_declaration_it_is_still_reported(self):
        errs = self._check(_marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Семенъ", "Антиповъ", "Пустопорожнинъ"),\n'
            '             relatives=[relative(person("Антипъ", "Кирилловъ", "Подколесинъ"),\n'
            '                                 Relationship.FATHER, "жених")]),'
        ))
        self.assertTrue(any("RLA003" in e for e in errs), errs)

    def test_the_declaration_does_not_silence_an_unattached_ref(self):
        # It speaks to the NAMES, not to whether the ref resolves.
        errs = self._check(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          father=person("Тарасъ", "Ивановъ"),\n'
            '          relatives=[relative(person("Илья", "Абрамовъ"),\n'
            '                              Relationship.FATHER, "мать")],\n'
            '          source_kin_error="так в подлиннике"),'
        ))
        self.assertTrue(any("RLA001" in e for e in errs), errs)


def _death(records: str) -> str:
    return (
        "from verso.ru.dsl import death, death_records\n"
        "from verso.ru.dsl import Gender, person\n"
        "from verso.ru.dsl import Relationship, relative\n"
        "mk = death_records(\n"
        '    "ЦГАРМ", "57", "6", "1", "Горюхино", "Николаевская", 1842,\n'
        f"{records}\n"
        ")\n"
    )


class TestSingleRelation(_Harness):
    """RLA004 (hard): a second relative of a relation one person has one of, to the same person."""

    def _hard(self, src: str) -> list[str]:
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8")
        try:
            f.write(src)
            f.close()
            return check.check_file_hard(Path(f.name))
        finally:
            Path(f.name).unlink()

    def _hard_structured(self, src: str) -> list[dict[str, Any]]:
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8")
        try:
            f.write(src)
            f.close()
            return check.check_file_hard_structured(Path(f.name))
        finally:
            Path(f.name).unlink()

    def test_two_fathers_of_the_groom_flag_the_second(self):
        src = _marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Лука", "Ѳомичъ", "Примеровъ"),\n'
            '             relatives=[relative(person("Ѳома", "Ильинъ", "Примеровъ"), Relationship.FATHER, "жених"),\n'
            '                        relative(person("Сергій", "Петровъ"), Relationship.FATHER, "невеста"),\n'
            '                        relative(person("Ѳеодоръ", "Ильинъ", "Примеровъ"), Relationship.FATHER, "жених")]),')
        errs = self._hard(src)
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("[RLA004]", errs[0])
        self.assertIn("Relationship.FATHER", errs[0])
        self.assertIn("«жених»", errs[0])
        found = self._hard_structured(src)
        second = next(i for i, text in enumerate(src.splitlines(), 1) if "Ѳеодоръ" in text)
        self.assertEqual([(f["level"], f["line"]) for f in found], [("error", second)], found)
        # The span is the relation of the second father, not the whole call.
        line = src.splitlines()[second - 1]
        self.assertEqual(line[found[0]["col"]:found[0]["end_col"]], "Relationship.FATHER")
        # The advisory half says nothing of it.
        self.assertFalse(any("[RLA004]" in e for e in self._check(src)), self._check(src))

    def test_a_father_of_each_party_and_the_in_laws_stand(self):
        errs = self._hard(_marriage(
            "    marriage(1, 11,\n"
            '             witness1=person("Петр", "Ивановъ"), witness2=person("Иван", "Петровъ"),\n'
            '             relatives=[relative(person("Ѳома"), Relationship.FATHER, "жених"),\n'
            '                        relative(person("Сергій"), Relationship.FATHER, "невеста"),\n'
            '                        relative(person("Илья"), Relationship.FATHER, "поручитель №1"),\n'
            '                        relative(person("Лука"), Relationship.FATHER, "поручитель №2"),\n'
            '                        relative(person("Анна"), Relationship.MOTHER, "жених"),\n'
            '                        relative(person("Марія"), Relationship.MOTHER_IN_LAW, "невеста"),\n'
            '                        relative(person("Анфиса"), Relationship.MOTHER_IN_LAW, "невеста"),\n'
            '                        relative(person("Иван"), Relationship.SON, "жених"),\n'
            '                        relative(person("Петр"), Relationship.SON, "жених")]),'))
        self.assertEqual(errs, [])

    def test_one_godmother_by_two_references_has_one_husband(self):
        errs = self._hard(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          god_parent1=person("Тарасъ", "Ивановъ"),\n'
            '          god_parent2=person("Матрена", "Степанова"),\n'
            '          relatives=[relative(person("Никита"), Relationship.HUSBAND, "восприемника №2"),\n'
            '                     relative(person("Илья"), Relationship.HUSBAND, "восприемница")]),'))
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("«восприемница»", errs[0])

    def test_two_husbands_of_the_deceased(self):
        # DRL001 already refuses a death's second relative: this one only words it.
        errs = self._hard(_death(
            "    death(1, Gender.FEMALE, 3, 4,\n"
            '          deceased=person("Анна"),\n'
            '          relatives=[relative(person("Никита"), Relationship.HUSBAND),\n'
            '                     relative(person("Илья"), Relationship.HUSBAND)]),'))
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("у умершего", errs[0])

    def test_each_record_counts_its_own(self):
        errs = self._hard(_marriage(
            "    marriage(1, 11,\n"
            '             relatives=[relative(person("Ѳома"), Relationship.FATHER, "жених")]),\n'
            "    marriage(2, 12,\n"
            '             relatives=[relative(person("Ѳома"), Relationship.FATHER, "жених")]),'))
        self.assertEqual(errs, [])

    def test_a_third_is_a_second_finding(self):
        errs = self._hard(_marriage(
            "    marriage(1, 11,\n"
            '             relatives=[relative(person("Дарья"), Relationship.MOTHER, "жених"),\n'
            '                        relative(person("Анна"), Relationship.MOTHER, "жених"),\n'
            '                        relative(person("Марія"), Relationship.MOTHER, "жених")]),'))
        self.assertEqual(len(errs), 2, errs)

    def test_a_widow_names_her_late_husbands(self):
        # The owner's ruling (2026-12-20): one LIVING husband or wife. A marriage's bride's husbands and groom's wives
        # are late by construction — the living spouse is the other party.
        errs = self._hard(_marriage(
            "    marriage(1, 11,\n"
            '             groom=person("Лука", "Ѳомичъ", "Примеровъ"), bride=person("Анна", "Ильина"),\n'
            '             relatives=[relative(person("Никита", comment="умершій мужъ невѣсты"), Relationship.HUSBAND, "невеста"),\n'
            '                        relative(person("Илья", comment="умершій мужъ невѣсты"), Relationship.HUSBAND, "невеста"),\n'
            '                        relative(person("Дарья"), Relationship.WIFE, "жених"),\n'
            '                        relative(person("Марія"), Relationship.WIFE, "жених")]),'))
        self.assertEqual(errs, [])

    def test_a_surety_or_a_godmother_has_one_husband(self):
        errs = self._hard(_marriage(
            "    marriage(1, 11,\n"
            '             witness3=person("Дарья", "Григорьева"),\n'
            '             relatives=[relative(person("Никита"), Relationship.HUSBAND, "поручитель №3"),\n'
            '                        relative(person("Илья"), Relationship.HUSBAND, "поручитель №3")]),'))
        self.assertEqual(len(errs), 1, errs)
        errs = self._hard(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          god_parent2=person("Матрена", "Степанова"),\n'
            '          relatives=[relative(person("Никита"), Relationship.HUSBAND, "восприемника №2"),\n'
            '                     relative(person("Илья"), Relationship.HUSBAND, "восприемника №2")]),'))
        self.assertEqual(len(errs), 1, errs)

    def test_two_numberings_of_one_slot_are_one_godmother(self):
        errs = self._hard(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          god_parent2=person("Матрена", "Степанова"),\n'
            '          relatives=[relative(person("Никита"), Relationship.HUSBAND, "восприемника №02"),\n'
            '                     relative(person("Илья"), Relationship.HUSBAND, "восприемника №2")]),'))
        self.assertEqual(len(errs), 1, errs)

    def test_references_that_settle_on_no_one_are_not_compared(self):
        # No reference in a birth, a «восприемница» of two women godparents, a slot the record lacks, a reference
        # bound to a name: each is RLA001's, and two of them are not one person's two fathers.
        errs = self._hard(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          god_parent1=person("Анна"), god_parent2=person("Марія"),\n'
            '          relatives=[relative(person("Никита"), Relationship.FATHER),\n'
            '                     relative(person("Илья"), Relationship.FATHER),\n'
            '                     relative(person("Лука"), Relationship.HUSBAND, "восприемница"),\n'
            '                     relative(person("Петр"), Relationship.HUSBAND, "восприемница"),\n'
            '                     relative(person("Сергій"), Relationship.FATHER, "восприемника №3"),\n'
            '                     relative(person("Иван"), Relationship.FATHER, "восприемника №3"),\n'
            '                     relative(person("Ѳома"), Relationship.FATHER, REF),\n'
            '                     relative(person("Яковъ"), Relationship.FATHER, REF)]),'))
        self.assertEqual(errs, [])

    def test_the_mother_and_a_godmother_are_two_people(self):
        errs = self._hard(_birth(
            "    birth(1, Gender.MALE, 3, 5,\n"
            '          mother=person("Анна"), god_parent1=person("Тарасъ"), god_parent2=person("Марія"),\n'
            '          relatives=[relative(person("Никита"), Relationship.FATHER, "мать"),\n'
            '                     relative(person("Илья"), Relationship.FATHER, "восприемница")]),'))
        self.assertEqual(errs, [])
