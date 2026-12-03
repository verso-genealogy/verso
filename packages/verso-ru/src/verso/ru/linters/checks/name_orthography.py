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

A finding is known by the person it is about (`identity`: the record as its call cites it — the function, the number
it writes, the sex — and the parameter the person stands in), not by the name's text; a record renumbered, or its sex
corrected, is cited anew: the name half fixed, or a letter
of it corrected, is the same finding to an edit's check and to the advisory baseline; a new name in two orthographies
is a new one. A person whose name the scan writes so says `orthography_note="так в подлиннике"` (any words): the check
reads it and is silent, as the facts checks are on `calendar_note=`.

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
from verso.ru.dsl.describe import Signature, signature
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

#: The keyword of `person()` that says the scan writes the name in two orthographies: the check is silent on it.
NOTE = "orthography_note"

#: The parameters a record's call is cited by, the first it has: its number, a household's id.
_NUMBERS = ("record_num", "number", "family_id")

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


def _noted(person: ast.Call, bindings: dict[str, ast.expr]) -> bool:
    """Whether the person says its name is written so in the scan: `orthography_note=` anything but None or "", by
    keyword or by place, a literal or a constant the file binds; a value the check cannot read is taken for a note."""
    note = next((arg for name, arg in _bound(person, signature("person")) if name == NOTE), None)
    if isinstance(note, ast.Name):
        note = bindings.get(note.id, note)
    return note is not None and not (isinstance(note, ast.Constant) and note.value in (None, ""))


def _bound(call: ast.Call, sig: Signature | None) -> Iterator[tuple[str | None, ast.expr]]:
    """Each argument of the call with the parameter it binds to; None for one of `*varargs`, or of a call the DSL does
    not describe."""
    for i, arg in enumerate(call.args):
        if isinstance(arg, ast.Starred) or sig is None:
            yield None, arg
        else:
            yield (p.name if (p := sig.positional_param(i)) else None), arg
    for kw in call.keywords:
        yield kw.arg, kw.value


def _head(call: ast.Call, sig: Signature | None) -> str | None:
    """A record's call as it is cited: its function, the number it writes («?» where it writes none, or none the
    check can read) and the sex where it writes one — «birth 8 male», «member 3»; None for a call that numbers
    nothing. A record renumbered, or its sex corrected, is cited anew: its persons' findings are new ones."""
    if sig is None or not any(sig.param(n) for n in _NUMBERS):
        return None
    bound = {name: arg for name, arg in _bound(call, sig) if name}
    number = next((bound[n] for n in _NUMBERS if n in bound), None)
    written = number.value if isinstance(number, ast.Constant) else None
    words = [sig.func, "?" if written is None else str(written)]
    if isinstance(sex := bound.get("gender"), ast.Attribute):
        words.append(sex.attr.lower())
    return " ".join(words)


def _identities(node: ast.AST, record: tuple[str, ...] = (), role: tuple[str, ...] = ()
                ) -> Iterator[tuple[ast.Call, dict[str, str]]]:
    """Each `person()` under `node` with what its finding is known by: the record's calls that cite it («household 12 /
    member 3») and the person's place in the innermost — the parameters it stands in («father», «relatives/person»;
    not its place in a list, which moves when a relative is added before it: two in one list are told apart by
    their count). Neither moves with a line, a record inserted elsewhere, or the name's text."""
    if isinstance(node, ast.Call):
        name = _call_name(node)
        if name == "person":
            yield node, {"record": " / ".join(record), "role": "/".join(role)}
            return
        sig = signature(name) if name else None
        if (head := _head(node, sig)) is not None:
            record, role = (*record, head), ()
        for param, arg in _bound(node, sig):
            yield from _identities(arg, record, (*role, param) if param else role)
        return
    for child in shared_ast.children(node):
        yield from _identities(child, record, role)


def _written(person: ast.Call) -> list[tuple[ast.Constant, bool]]:
    """The string literals of the name's parts, each with whether the book writes it."""
    out: list[tuple[ast.Constant, bool]] = []
    for name, index in NAME_PARTS:
        value = _arg(person, name, index)
        if isinstance(value, ast.Constant) and isinstance(value.value, str) and value.value:
            out.append((value, name != "last_name_orig" or _in_book(person)))
    return out


def persons(tree: ast.AST) -> Iterator[tuple[ast.Call, list[tuple[ast.Constant, bool]], Mixed, dict[str, str]]]:
    """Each `person()` of a book before the reform whose name is in two orthographies and says nothing of it
    (`orthography_note=`): the call, its parts' literals, the finding and what it is known by (`_identities`)."""
    bindings = module_bindings(tree)
    for book in shared_ast.walk(tree):
        if _call_name(book) not in SETS:
            continue
        assert isinstance(book, ast.Call)
        if not _before_reform(book, bindings):
            continue
        known = {id(call): identity for call, identity in _identities(book)}
        for node in shared_ast.walk(book):
            if _call_name(node) != "person":
                continue
            assert isinstance(node, ast.Call)
            if _noted(node, bindings):
                continue
            literals = _written(node)
            found = mixed([(str(lit.value), written) for lit, written in literals])
            if found is not None:
                yield node, literals, found, known.get(id(node), {"record": "", "role": ""})


def _collect(tree: ast.AST) -> list[dict[str, Any]]:
    return [as_dict(issue("NOR001", "mixed", node.lineno, level="warn", token=found.token, identity=identity,
                          full=found.full, old=found.old))
            for node, _, found, identity in persons(tree)]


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
    for node, literals, _, _ in persons(tree):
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
