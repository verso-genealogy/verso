"""AST-based advisory linter (NOR001): one person's name written in two orthographies.

The DSL keeps the scribe's spelling of a name (`person()`'s `name_orig`, `patr_orig`, `last_name_orig`), and a
scribe before the 1918 reform closed a word on a consonant with a hard sign: «Иванъ Петровъ». A name whose words
disagree — one in the old orthography (a final ъ, or ѣ, і, ѳ, ѵ, ѯ, ѱ), another on a consonant with no ъ, «Иванъ
Петров», or one word in both, «Ѳедор» — contradicts itself: most often the hand that typed it dropped the sign, sometimes the scribe did. The
finding names the old form, a hard sign written to each such word; ѣ, і, ѳ, ѵ it does not guess — a word on a
vowel says nothing either way — and the message asks to check them against the scan.

A contradiction, not an omission: a name all in the new orthography is no finding. A part that carries «?» anywhere
says nothing; nor does a word with a letter that is not Cyrillic or a full stop, a single letter, or two letters on a
consonant (cut short: «Ив»); a double surname is read word by word, a word in capitals takes Ъ. A surname the book
does not write (`last_name_in_book=False`) is the transcriber's and says nothing.

Only a book before the reform: a record set (`birth_records` … `name_list_records`) whose year, written as a number,
is before 1918 and that is not `civil=True` (a literal or a constant the file binds; a flag the check cannot read
keeps the book unread) — a civil book's old letters are ZGS005's, the other way round. A
status's spelling is SOR001's. A person outside a record set, or in an external source's cards, is not read.

`dsllint --fix --hard-signs` writes the hard sign the finding names (`hard_signs`); a bare `--fix` does not: a
scribe's own inconsistency is the source's, and a corpus keeps it where it has checked it.

Measured on the corpus it was written for (2026-12-03): 642 findings in five villages of six, 511 of them in one
list of 1917 whose scribe wrote both forms on one page — advisory, under the baseline.

Run:
    python3 -m verso.ru.linters.checks.name_orthography FILE [FILE...]
"""
from __future__ import annotations

import ast
import re
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from verso.ru.domain.orthography import CONSONANTS
from verso.ru.linters.checks import shared_ast
from verso.ru.linters.checks.file_bindings import module_bindings
from verso.ru.linters.issue import as_dict, issue

#: The first year of the reformed orthography (decrees of December 1917 and October 1918).
REFORM_YEAR = 1918

#: The record sets read, and the place of the year among their positional arguments.
SETS: dict[str, int] = {"birth_records": 6, "death_records": 6, "marriage_records": 6, "divorce_records": 6,
                        "census_records": 5, "name_list_records": 5}

#: The parts of a name the book writes, by keyword and by place in `person()`.
NAME_PARTS: tuple[tuple[str, int], ...] = (("name_orig", 0), ("patr_orig", 1), ("last_name_orig", 2))

_OLD_LETTERS = "ѣѢіІѳѲѵѴѯѮѱѰ"  # i18n: content — the letters of the old orthography: vocabulary
_WORD = re.compile(rf"[а-яёА-ЯЁ{_OLD_LETTERS}]{{2,}}")  # i18n: content — a word of a name: vocabulary
_PARTS = re.compile(r"([\s\-]+)")


def spelling(word: str) -> frozenset[str]:
    """What a word says: `old` (an old letter, or a final ъ after a consonant), `new` (a word of three letters or more
    on a consonant with no ъ), both («Ѳедор») or nothing — a word on a vowel, ь or й, or no plain Cyrillic word of two
    letters or more («Ив?», «Петр.», «П»)."""
    if not _WORD.fullmatch(word):
        return frozenset()
    said: set[str] = set()
    if any(c in _OLD_LETTERS for c in word) or (word[-1] in "ъЪ" and word[-2] in CONSONANTS):  # i18n: content
        said.add("old")
    if word[-1] in CONSONANTS and len(word) > 2:
        said.add("new")
    return frozenset(said)


def _sign(word: str) -> str:
    """The hard sign in the word's case."""
    return "Ъ" if word.isupper() else "ъ"  # i18n: content — the hard sign: vocabulary


def old_form(text: str) -> str:
    """The text with a hard sign written to each word on a consonant: «Небываловъ-Вымыслов» → «…-Вымысловъ». A part
    with a doubt («Петров ?») is left as written."""
    if "?" in text:
        return text
    return "".join(part + _sign(part) if "new" in spelling(part) else part for part in _PARTS.split(text))


@dataclass(frozen=True)
class Mixed:
    """A name in two orthographies: the parts as written, their old form, the first word without its sign."""
    full: str
    old: str
    token: str


def mixed(parts: Sequence[tuple[str, bool]]) -> Mixed | None:
    """The finding of a name's parts — each its text and whether the book writes it — or None. A part not written by
    the book, or holding a doubt («?») anywhere, says nothing."""
    old = new = None
    for text, written in parts:
        if not written or "?" in text:
            continue
        for word in _PARTS.split(text):
            said = spelling(word)
            if "old" in said:
                old = old or word
            if "new" in said:
                new = new or word
    if old is None or new is None:
        return None
    return Mixed(full=" ".join(text for text, _ in parts),
                 old=" ".join(old_form(text) if written else text for text, written in parts), token=new)


# --- the source -----------------------------------------------------------------------------------------------

def _call_name(node: ast.AST) -> str | None:
    if not isinstance(node, ast.Call):
        return None
    if isinstance(node.func, ast.Name):
        return node.func.id
    return node.func.attr if isinstance(node.func, ast.Attribute) else None


def _arg(call: ast.Call, name: str, index: int) -> ast.expr | None:
    for kw in call.keywords:
        if kw.arg == name:
            return kw.value
    return call.args[index] if len(call.args) > index else None


def _before_reform(book: ast.Call, bindings: dict[str, ast.expr]) -> bool:
    """A set whose year, written as a number, is before the reform, and not a civil book. `civil=` is read as a
    literal or a constant the file binds; one the check cannot read keeps the book unread."""
    for kw in book.keywords:
        if kw.arg != "civil":
            continue
        flag = bindings.get(kw.value.id) if isinstance(kw.value, ast.Name) else kw.value
        if not isinstance(flag, ast.Constant) or flag.value is True:
            return False
    year = _arg(book, "year", SETS[_call_name(book) or ""])
    return isinstance(year, ast.Constant) and type(year.value) is int and year.value < REFORM_YEAR


def _in_book(person: ast.Call) -> bool:
    for kw in person.keywords:
        if kw.arg == "last_name_in_book" and isinstance(kw.value, ast.Constant) and kw.value.value is False:
            return False
    return True


def _written(person: ast.Call) -> list[tuple[ast.Constant, bool]]:
    """The string literals of the name's parts, each with whether the book writes it."""
    out: list[tuple[ast.Constant, bool]] = []
    for name, index in NAME_PARTS:
        value = _arg(person, name, index)
        if isinstance(value, ast.Constant) and isinstance(value.value, str) and value.value:
            out.append((value, name != "last_name_orig" or _in_book(person)))
    return out


def persons(tree: ast.AST) -> Iterator[tuple[ast.Call, list[tuple[ast.Constant, bool]], Mixed]]:
    """Each `person()` of a book before the reform whose name is in two orthographies: the call, its parts' literals
    and the finding."""
    bindings = module_bindings(tree)
    for book in shared_ast.walk(tree):
        if _call_name(book) not in SETS:
            continue
        assert isinstance(book, ast.Call)
        if not _before_reform(book, bindings):
            continue
        for node in shared_ast.walk(book):
            if _call_name(node) != "person":
                continue
            assert isinstance(node, ast.Call)
            literals = _written(node)
            found = mixed([(str(lit.value), written) for lit, written in literals])
            if found is not None:
                yield node, literals, found


def _collect(tree: ast.AST) -> list[dict[str, Any]]:
    return [as_dict(issue("NOR001", "mixed", node.lineno, level="warn", token=found.token,
                          full=found.full, old=found.old))
            for node, _, found in persons(tree)]


@dataclass(frozen=True)
class HardSign:
    """A literal of a finding to rewrite: the person's call (its line and column), where the literal stands (`ast`'s
    line and byte columns; -1 for the end of one that spans lines), its value and the new."""
    person: tuple[int, int]
    line: int
    col_offset: int
    end_col_offset: int
    old: str
    new: str


def hard_signs(tree: ast.AST) -> list[HardSign]:
    """The literals `dsllint --fix --hard-signs` rewrites: each written part of a finding that a hard sign changes."""
    out: list[HardSign] = []
    for node, literals, _ in persons(tree):
        for lit, written in literals:
            text = str(lit.value)
            if written and (new := old_form(text)) != text:
                assert lit.end_col_offset is not None and lit.end_lineno is not None
                out.append(HardSign((node.lineno, node.col_offset), lit.lineno, lit.col_offset, lit.end_col_offset if lit.end_lineno == lit.lineno
                                    else -1, text, new))
    return out


def check_file_structured(path: Path) -> list[dict[str, Any]]:
    try:
        tree = shared_ast.parse(Path(path).read_text(encoding="utf-8"))
    except SyntaxError:
        return []  # other linters report the syntax error
    return _collect(tree)


def check_file(path: Path) -> list[str]:
    return [f"{path}:{i['line']}: {i['message']}" for i in check_file_structured(path)]


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    for arg in sys.argv[1:]:
        for line in check_file(Path(arg)):
            print(line)
    return 0  # advisory: never fail the exit code


if __name__ == "__main__":
    sys.exit(main())
