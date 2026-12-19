#!/usr/bin/env python3
"""AST-based linter (REP001–REP004) for the repeats of a book's numbers, where the village cites them by their tags.

On only where the village's village.toml says `[records] r1_tags = true`, which `verso r1-rekey --write` sets.
A record's id (rule r1) is its book, its sex and its number. A book that gives one number twice cites each repeat
by the tag it states (`tag=`): the first of a group states none, every other its own. Without a tag a repeat is
counted (`~2`, `~3`), and the count moves when a record is put in before it — the id of one person becomes
another's. So, in a village that says so:

  [REP001] a repeat of a number with no tag: a group (one book, one sex, one number; the records without a number
           are a group of their own) holds more than one record that states none — said at the second and after.
  [REP002] one tag twice in a group — said at the second.
  [REP003] two record sets of one book in a file, neither tagged, or with one tag — said at the second.
  [REP004] a godparent the names' dictionary reads as of the other sex than the slot's (`god_parent1` a man,
           `god_parent2` a woman), with no `gender=`: the godparent's id takes the slot's sex. The quick fix
           writes the dictionary's.

Hard: `verso r1-rekey --write` writes every tag and every `gender=`, then switches the village on. A file is read
alone: the repeats of one book across files are `r1-rekey`'s to see. The sets and records read are those of
`verso.ru.dsl.describe` (births, deaths, marriages, census, name lists).

Run:
    python3 -m verso.ru.linters.checks.repeats FILE [FILE...]
"""

import ast
import sys
from collections import defaultdict
from pathlib import Path
from collections.abc import Mapping
from typing import Any

from verso.core import corpus_data
from verso.ru.dsl.describe import CONTAINER_FUNCS, KIND, signature
from verso.ru.linters.checks import shared_ast
from verso.ru.linters.checks.file_bindings import module_bindings
from verso.ru.linters.checks.genders import _person_gender
from verso.ru.linters.issue import Issue, as_dict, issue, line_text

#: A godparent's sex where `gender=` states none: the slot's, as the ids take it (`verso.ru.records.cite.SLOT_SEX`,
#: a tier beside this one; `tests/test_check_repeats.py` holds the two equal).
SLOT_SEX = {1: "MALE", 2: "FEMALE", 3: "MALE", 4: "FEMALE"}
#: The record's own number, where it is not `record_num` (`verso.ru.dsl.source`).
NUMBER_PARAM = {"household": "family_id", "listed_person": "number"}
#: What a set's book is read by, as its id cites it (`verso.ru.records.cite.book_key`): the arguments a record does not
#: override. Not the archive, nor the set's function (the record's kind says the numbering).
_BOOK_PARAMS = ("fund", "inventory", "case", "village", "year", "archive_suffix")
#: What a record (or its `page`) may override of its book.
_OWN_PARAMS = ("fund", "inventory", "case")


def _func(node: ast.Call) -> str | None:
    return node.func.id if isinstance(node.func, ast.Name) else None


def _bound(call: ast.Call, func: str, bindings: Mapping[str, ast.expr] | None = None) -> dict[str, ast.expr]:
    """The call's arguments by parameter: the positional ones by the signature's order, then the keywords; a name
    the file binds once at its top (`M = Gender.MALE`) read as what it binds (`file_bindings`)."""
    sig = signature(func)
    names = [p.name for p in sig.params] if sig is not None else []
    out: dict[str, ast.expr] = {}
    for i, arg in enumerate(call.args):
        if isinstance(arg, ast.Starred) or i >= len(names):
            break
        out[names[i]] = arg
    out.update({kw.arg: kw.value for kw in call.keywords if kw.arg is not None})
    if bindings:
        out = {k: bindings.get(v.id, v) if isinstance(v, ast.Name) else v for k, v in out.items()}
    return out


def _code(node: ast.expr | None) -> str | None:
    return None if node is None else ast.unparse(node)


def _literal(node: ast.expr | None) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    return None


def _tag(args: dict[str, ast.expr]) -> str | None:
    value = _literal(args.get("tag"))
    return value if isinstance(value, str) else None


def is_on(path: Path) -> bool:
    """The village of a DSL file (`<village>/<year>/<file>.py`) names its records by their tags."""
    try:
        return corpus_data.village(path.resolve().parent.parent).r1_tags
    except (OSError, ValueError):
        return False


class _Reader(shared_ast.Visitor):
    """The record sets of a file, each with its records: (set call, its book's code, [(record call, func,
    ancestors' own overrides)])."""

    def __init__(self, bindings: Mapping[str, ast.expr]) -> None:
        self.bindings = bindings
        self.sets: list[tuple[ast.Call, tuple[str | None, ...], list[tuple[ast.Call, str, tuple[str | None, ...]]]]] = []

    def visit_Call(self, node: ast.Call) -> None:
        func = _func(node)
        if func not in CONTAINER_FUNCS:
            return self.generic_visit(node)
        args = _bound(node, func, self.bindings)
        book = tuple(_code(args.get(p)) for p in _BOOK_PARAMS)
        records: list[tuple[ast.Call, str, tuple[str | None, ...]]] = []
        self.sets.append((node, book, records))
        self._records(node, records, (None, None, None))
        return None

    def _records(self, node: ast.AST, out: list[tuple[ast.Call, str, tuple[str | None, ...]]],
                 own: tuple[str | None, ...]) -> None:
        for child in shared_ast.children(node):
            here = own
            if isinstance(child, ast.Call):
                func = _func(child)
                if func == "page" or func in KIND:
                    kws = {kw.arg: self.bindings.get(kw.value.id, kw.value) if isinstance(kw.value, ast.Name)
                           else kw.value for kw in child.keywords if kw.arg is not None}
                    here = tuple(_code(kws.get(p)) or o for p, o in zip(_OWN_PARAMS, own, strict=True))
                if func in KIND:
                    out.append((child, func, here))
                    continue              # a record holds no record
            self._records(child, out, here)


type _Key = tuple[tuple[str | None, ...], tuple[str | None, ...], str, str | None, str | None]


def _groups(reader: _Reader) -> dict[_Key, list[tuple[ast.Call, dict[str, ast.expr]]]]:
    """A file's records by their group: the book (its set's, and what the record or its page overrides), the
    numbering (a christening's is a birth's), the sex, the number."""
    groups: dict[_Key, list[tuple[ast.Call, dict[str, ast.expr]]]] = defaultdict(list)
    for _, book, records in reader.sets:
        for call, func, own in records:
            args = _bound(call, func, reader.bindings)
            number = _literal(args.get(NUMBER_PARAM.get(func, "record_num")))
            sex = _code(args.get("gender")) if KIND[func] in ("births", "deaths") else None
            # No number and an empty one are one (`entry_token`: "" either way).
            groups[(book, own, KIND[func], sex, None if number in (None, "") else str(number))].append((call, args))
    return groups


def _with_gender(src: str, call: ast.Call, sex: str) -> dict[str, Any] | None:
    """The quick fix writing `gender=` into a one-line `person(…)`: None where the call spans lines."""
    if call.end_lineno != call.lineno or call.end_col_offset is None:
        return None
    line = src.splitlines()[call.lineno - 1]
    old = line[call.col_offset:call.end_col_offset]
    if not old.endswith(")"):
        return None
    inner = old[:-1].rstrip()
    sep = "" if inner.endswith("(") else ", "
    new = f"{inner}{sep}gender=Gender.{sex})"
    return {"type": "replace_kwarg", "old": old, "new": new, "col": call.col_offset}


def _godparents(src: str, reader: _Reader) -> list[Issue]:
    out: list[Issue] = []
    for _, _, records in reader.sets:
        for call, func, _ in records:
            if KIND[func] != "births":
                continue
            args = _bound(call, func, reader.bindings)
            for slot, default in SLOT_SEX.items():
                person = args.get(f"god_parent{slot}")
                if not isinstance(person, ast.Call) or _func(person) != "person":
                    continue
                if any(kw.arg == "gender" for kw in person.keywords):
                    continue
                sex = _person_gender(person)
                if sex is None or sex.name == default:
                    continue
                name = _literal(person.args[0]) if person.args else None
                fix = _with_gender(src, person, sex.name)
                out.append(issue("REP004", sex.name.lower(), person.lineno, level="error", token=name, slot=slot,
                                 name=str(name), col=person.col_offset if fix else None,
                                 end_col=person.end_col_offset if fix else None, fix=fix))
    return out


def _issues(path: Path) -> list[Issue]:
    if not is_on(path):
        return []
    src = path.read_text(encoding="utf-8")
    try:
        tree = shared_ast.parse(src)
    except SyntaxError as e:
        return [issue("SYN002", "detail", e.lineno or 1, level="error", detail=e.msg)]
    reader = _Reader(module_bindings(tree))
    reader.visit(tree)
    found: list[Issue] = []
    for (_, _, _, _, number), members in _groups(reader).items():
        untagged = [call for call, args in members if _tag(args) is None]
        for call in untagged[1:]:
            found.append(issue("REP001", "untagged", call.lineno, level="error", token=number, number=number)
                         if number is not None else issue("REP001", "numberless", call.lineno, level="error"))
        seen: set[str] = set()
        for call, args in members:
            tag = _tag(args)
            if tag is None:
                continue
            if tag in seen:
                found.append(issue("REP002", "same", call.lineno, level="error", token=tag, tag=tag))
            seen.add(tag)
    books: dict[tuple[object, ...], set[str | None]] = defaultdict(set)
    for call, book, _ in reader.sets:
        tag = _tag(_bound(call, str(_func(call)), reader.bindings))
        book = (_func(call), *book)             # a document is of its kind: a book's births and its deaths are two
        if tag in books[book]:
            found.append(issue("REP003", "same", call.lineno, level="error", token=tag, tag=tag) if tag is not None
                         else issue("REP003", "untagged", call.lineno, level="error"))
        books[book].add(tag)
    found.extend(_godparents(src, reader))
    return sorted(found, key=lambda i: i.line or 0)


def check_file(path: Path) -> list[str]:
    return [line_text(path, i) for i in _issues(path)]


def check_file_structured(path: Path) -> list[dict[str, object]]:
    return [as_dict(i) for i in _issues(path)]


def main() -> int:
    found = [line for arg in sys.argv[1:] for line in check_file(Path(arg))]
    print("\n".join(found)) if found else None
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
