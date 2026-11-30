from __future__ import annotations

import ast
import textwrap
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from verso.ru.linters import fixes


def src(text: str) -> str:
    return textwrap.dedent(text).lstrip("\n")


WRAPPED = src('''
    from verso.ru.dsl import person
    a = person(
        "Николай",
        "Феодоров",
        last_name_orig="Бекешев",
    )
''')


class JoinLines(unittest.TestCase):
    def test_keeps_the_indentation_of_the_first_line(self):
        joined = fixes.join_lines(["        person(", '            "Пётр",', '            "Иоаннов")'])
        self.assertTrue(joined.startswith("        person("))

    def test_tightens_brackets_and_commas(self):
        joined = fixes.join_lines(["person(", '  "Пётр" ,', '  "Иоаннов" )'])
        self.assertEqual('person("Пётр", "Иоаннов")', joined)

    def test_drops_the_magic_trailing_comma(self):
        joined = fixes.join_lines(["person(", '  "Пётр",', ")"])
        self.assertEqual('person("Пётр")', joined)


class FixSource(unittest.TestCase):
    def test_wrapped_call_is_joined(self):
        new, joined, skipped = fixes.fix_source(WRAPPED)
        self.assertEqual(1, joined)
        self.assertEqual([], skipped)
        self.assertIn('person("Николай", "Феодоров", last_name_orig="Бекешев")', new)

    def test_the_parse_tree_is_unchanged(self):
        new, _, _ = fixes.fix_source(WRAPPED)
        self.assertEqual(ast.dump(ast.parse(WRAPPED)), ast.dump(ast.parse(new)))

    def test_already_single_line_is_left_alone(self):
        source = src('''
            from verso.ru.dsl import person
            a = person("Николай", "Феодоров")
        ''')
        new, joined, skipped = fixes.fix_source(source)
        self.assertEqual((source, 0, []), (new, joined, skipped))

    def test_call_with_a_comment_is_skipped(self):
        source = src('''
            from verso.ru.dsl import person
            b = person("Пётр",  # scribal variant
                       "Иоаннов")
        ''')
        new, joined, skipped = fixes.fix_source(source)
        self.assertEqual(0, joined)
        self.assertEqual(source, new)
        self.assertEqual(1, len(skipped))
        self.assertIn("comment", skipped[0])

    def test_several_calls_are_all_joined(self):
        source = src('''
            from verso.ru.dsl import person
            a = person(
                "Николай",
                "Феодоров")
            b = person(
                "Пётр",
                "Иоаннов")
        ''')
        new, joined, _ = fixes.fix_source(source)
        self.assertEqual(2, joined)
        self.assertIn('person("Николай", "Феодоров")', new)
        self.assertIn('person("Пётр", "Иоаннов")', new)

    def test_syntax_error_rewrites_nothing(self):
        source = "person(\n"
        new, joined, skipped = fixes.fix_source(source)
        self.assertEqual((source, 0), (new, joined))
        self.assertIn("SyntaxError", skipped[0])

    def test_trailing_newline_is_preserved(self):
        new, _, _ = fixes.fix_source(WRAPPED)
        self.assertTrue(new.endswith("\n"))


class FixFile(unittest.TestCase):
    def _write(self, tmp: str, text: str) -> Path:
        p = Path(tmp) / "year.py"
        p.write_text(text, encoding="utf-8")
        return p

    def test_dry_run_leaves_the_file_alone(self):
        with TemporaryDirectory() as tmp:
            p = self._write(tmp, WRAPPED)
            result = fixes.fix_file(p, dry_run=True)
            self.assertEqual(1, result.joined)
            self.assertEqual(WRAPPED, p.read_text(encoding="utf-8"))

    def test_write_mode_rewrites(self):
        with TemporaryDirectory() as tmp:
            p = self._write(tmp, WRAPPED)
            fixes.fix_file(p)
            self.assertIn('person("Николай", "Феодоров", last_name_orig="Бекешев")',
                          p.read_text(encoding="utf-8"))

    def test_run_exits_non_zero_only_on_a_skip(self):
        with TemporaryDirectory() as tmp:
            clean = self._write(tmp, WRAPPED)
            _, code = fixes.run([clean], dry_run=True)
            self.assertEqual(0, code)

            skipped = Path(tmp) / "commented.py"
            skipped.write_text(src('''
                from verso.ru.dsl import person
                b = person("Пётр",  # note
                           "Иоаннов")
            '''), encoding="utf-8")
            _, code = fixes.run([skipped], dry_run=True)
            self.assertEqual(1, code)


class Report(unittest.TestCase):
    def test_nothing_to_do(self):
        self.assertIn("nothing to join", fixes.format_report([]))

    def test_counts_files_and_calls(self):
        results = [fixes.FixResult(path=Path("1894/births.py"), joined=3, skipped=())]
        text = fixes.format_report(results)
        self.assertIn("joined 3 wrapped call(s)", text)
        self.assertIn("3 call(s) in 1 file(s)", text)

    def test_dry_run_wording(self):
        results = [fixes.FixResult(path=Path("x.py"), joined=1, skipped=())]
        self.assertIn("would join", fixes.format_report(results, dry_run=True))




FRACTIONS = src('''
    from verso.ru.dsl import Gender, death, marriage, person
    a = marriage(1, 7, None, person("Лука"), person("Дарья"), groom_age="20 ¾", bride_age='18 1/2')
    b = death(2, Gender.MALE, deceased=person("Пётр"), age="1/2")
    c = death(3, Gender.MALE, deceased=person("Пётр"), age="много")
''')


class FixFractions(unittest.TestCase):
    def test_each_age_is_written_as_it_is_read(self):
        new, rewritten, skipped = fixes.fix_fractions(FRACTIONS)
        self.assertEqual((3, []), (rewritten, skipped))
        self.assertIn('groom_age="20¾", bride_age=\'18½\'', new)
        self.assertIn('age="½")', new)
        self.assertIn('age="много")', new)          # no fraction: left to the finding

    def test_the_tree_changes_in_those_ages_alone(self):
        new, _, _ = fixes.fix_fractions(FRACTIONS)
        old_values = [n.value for n in ast.walk(ast.parse(FRACTIONS)) if isinstance(n, ast.Constant)]
        new_values = [n.value for n in ast.walk(ast.parse(new)) if isinstance(n, ast.Constant)]
        changed = [(o, n) for o, n in zip(old_values, new_values, strict=True) if o != n]
        self.assertEqual(changed, [("20 ¾", "20¾"), ("18 1/2", "18½"), ("1/2", "½")])

    def test_nothing_to_rewrite(self):
        source = src('''
            from verso.ru.dsl import Gender, death, person
            b = death(2, Gender.MALE, deceased=person("Пётр"), age="2½ мес")
        ''')
        self.assertEqual((source, 0, []), fixes.fix_fractions(source))

    def test_syntax_error_rewrites_nothing(self):
        source = 'death(2, age="20 ¾"\n'
        new, rewritten, skipped = fixes.fix_fractions(source)
        self.assertEqual((source, 0), (new, rewritten))
        self.assertTrue(skipped)

    def test_the_file_is_rewritten_and_the_report_says_so(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "marriages.py"
            path.write_text(FRACTIONS, encoding="utf-8")
            dry = fixes.fix_file(path, dry_run=True)
            self.assertEqual(FRACTIONS, path.read_text(encoding="utf-8"))
            self.assertIn("would rewrite 3 age(s) with a fraction", fixes.format_report([dry], dry_run=True))
            done = fixes.fix_file(path)
            self.assertEqual((0, 3, True), (done.joined, done.fractions, done.changed))
            self.assertIn('groom_age="20¾"', path.read_text(encoding="utf-8"))
            self.assertIn("rewrote 3 age(s) with a fraction in 1 file(s)", fixes.format_report([done]))

    def test_a_crlf_file_keeps_its_line_endings(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "deaths.py"
            path.write_bytes(FRACTIONS.replace("\n", "\r\n").encode("utf-8"))
            fixes.fix_file(path)
            written = path.read_bytes().decode("utf-8")
            self.assertEqual(written.count("\r\n"), FRACTIONS.count("\n"))
            self.assertIn('age="½")\r\n', written)

    def test_an_unparseable_file_is_said_once(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.py"
            path.write_text("def (\n", encoding="utf-8")
            self.assertEqual(1, len(fixes.fix_file(path).skipped))


if __name__ == "__main__":
    unittest.main()
