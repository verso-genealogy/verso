#!/usr/bin/env python3
"""AST-based linter (DWM001) for a record that writes a day and no month.

  [DWM001] A `birth()`, `christening()`, `death()`, `marriage()` or `divorce()` writes a day — of the
           birth, the christening, the death, the burial, the wedding, the divorce — and nothing gives
           that day its month: the record stands in no month section (`birth_month()`, `death_month()`,
           `marriage_month()`, `divorce_month()` and their `*_year` forms) and writes no month of its own
           (`b_month=`, `k_month=`, `d_month=`, `w_month=`). The DSL keeps the day, and every reader
           downstream says «the 25th, month not written».

This is a contradiction, not an omission: the book that wrote the day wrote its month too — at the
head of the month column of the leaf, or on an earlier leaf, where a month runs on over a page. The
shape that made it is a `page()` run opened without its month section: a reader carries the records of
a new leaf over and leaves the month behind on the last one — every record of that leaf then loses it.

**The month is resolved the way the DSL resolves it.** A section fills a record's month only where the
record writes none (`birth_month_year()`, `death_month_year()`, …); a christening in a birth section
takes the section's month, or the next one when it spills over. So a date has its month when the record
writes it or a section encloses the record — through any `page()` or `book()` between them. A section
whose month this check cannot read as a `Month.X` literal gives the month all the same, as far as this
check knows.

**A month the book does not write is declared, not left out**: `marriage_month(None, …)` (or
`birth_month(None, …)`, `death_month(None, …)`) says the reader looked and the book has no month —
the turn of two years written as one, a torn margin. Such a section is quiet. A day of `0` is the
corpus's spelling of an empty column, not a day, and is quiet too; so is a record bound to a name and
used elsewhere, whose section this check does not follow, and one that spreads `**kwargs`, which may
carry its month.

Advisory: each finding is set right against its scan, not by a fix.

Run:
    python3 -m verso.ru.linters.checks.day_without_month FILE [FILE...]
"""

import ast
import sys
from dataclasses import dataclass
from pathlib import Path

from verso.ru.linters.checks import shared_ast
from verso.ru.linters.issue import issue, line_text, says

#: A record's dates: the call → ((day parameter, its place), (month parameter, its place)), in the order the
#: message names them. Places are the positional slots of the DSL's signatures.
_DATES: dict[str, tuple[tuple[tuple[str, int], tuple[str, int]], ...]] = {
    "birth": ((("b_day", 2), ("b_month", 4)), (("k_day", 3), ("k_month", 5))),
    "christening": ((("k_day", 2), ("k_month", 3)),),
    "death": ((("d_day", 2), ("d_month", 4)), (("b_day", 3), ("b_month", 5))),
    "marriage": ((("w_day", 1), ("w_month", 2)),),
    "divorce": ((("d_day", 1), ("d_month", 2)),),
}

#: Month sections → the index of their first record argument.
_SECTIONS = {"birth_month": 1, "birth_month_year": 2, "death_month": 1, "death_month_year": 2,
             "marriage_month": 1, "marriage_month_year": 2, "divorce_month": 1}

#: The section a record belongs in, as the message names it.
_SECTION_OF = {"birth": "birth_month", "christening": "birth_month", "death": "death_month",
               "marriage": "marriage_month", "divorce": "divorce_month"}

#: Wrappers that pass records through → the index of their first record argument.
_WRAPPERS = {"page": 1, "book": 2}

#: The record sets: their records are read from here down.
_SETS = frozenset({"birth_records", "death_records", "marriage_records", "divorce_records"})


@dataclass(frozen=True)
class _Section:
    """What encloses a record: no section, a section that gives a month, or one that declares none."""
    encloses: bool = False
    declares_none: bool = False


_NONE = _Section()


def _func_name(node: ast.Call) -> str | None:
    return node.func.id if isinstance(node.func, ast.Name) else None


def _arg(node: ast.Call, name: str, index: int) -> ast.expr | None:
    for kw in node.keywords:
        if kw.arg == name:
            return kw.value
    return node.args[index] if len(node.args) > index else None


def _is_none(node: ast.expr | None) -> bool:
    return node is None or (isinstance(node, ast.Constant) and node.value is None)


def _day(node: ast.expr | None) -> int | None:
    """A written day, or None: a day of 0 is an empty column, an expression is no day this check reads."""
    if isinstance(node, ast.Constant) and type(node.value) is int and node.value:
        return node.value
    return None


def _unmonthed(record: ast.Call, name: str) -> list[tuple[str, int, str]]:
    """(day parameter, day, month parameter) of each date that writes a day and no month."""
    out: list[tuple[str, int, str]] = []
    for (day_name, day_at), (month_name, month_at) in _DATES[name]:
        day = _day(_arg(record, day_name, day_at))
        if day is not None and _is_none(_arg(record, month_name, month_at)):
            out.append((day_name, day, month_name))
    return out


def _finding(record: ast.Call, name: str, section: _Section) -> dict[str, object] | None:
    if section.encloses or section.declares_none:
        return None
    if any(kw.arg is None for kw in record.keywords):    # `**kwargs` may carry the month
        return None
    dates = _unmonthed(record, name)
    if not dates:
        return None
    days = ", ".join(f"{day_name}={day}" for day_name, day, _ in dates)
    months = ", ".join(f"{month_name}=" for _, _, month_name in dates)
    block = _SECTION_OF[name]
    variant = "divorce" if name == "divorce" else "record"
    return {"level": "warn", "line": record.lineno,
            **says("DWM001", variant, token=str(dates[0][1]), days=days, months=months, section=block)}


def _descend(node: ast.expr, section: _Section, found: list[dict[str, object]]) -> None:
    """Every record under `node`, with the section that encloses it. A record is read where it stands as an
    argument of a set, a `page()` or a section; a name, a comprehension or another call is not followed."""
    if isinstance(node, ast.Starred):
        _descend(node.value, section, found)
        return
    if isinstance(node, (ast.List, ast.Tuple)):
        for element in node.elts:
            _descend(element, section, found)
        return
    if not isinstance(node, ast.Call):
        return
    name = _func_name(node)
    if name in _DATES:
        finding = _finding(node, name, section)
        if finding is not None:
            found.append(finding)
        return
    if name in _SECTIONS:
        month = _arg(node, "month", 0)
        written = month is not None
        inner = _Section(encloses=written and not _is_none(month), declares_none=written and _is_none(month))
        first = _SECTIONS[name] - sum(1 for kw in node.keywords if kw.arg in ("month", "year"))
        for arg in node.args[max(first, 0):]:
            _descend(arg, inner, found)
        return
    if name in _WRAPPERS:
        for arg in node.args[_WRAPPERS[name]:]:
            _descend(arg, section, found)
        return
    if name in _SETS:
        for arg in node.args:
            _descend(arg, section, found)


def _collect(tree: ast.AST) -> list[dict[str, object]]:
    found: list[dict[str, object]] = []
    for node in shared_ast.walk(tree):
        if isinstance(node, ast.Call) and _func_name(node) in _SETS:
            _descend(node, _NONE, found)
    return sorted(found, key=lambda i: int(str(i["line"])))


def check_file(path: Path) -> list[str]:
    src = Path(path).read_text(encoding="utf-8")
    try:
        tree = shared_ast.parse(src)
    except SyntaxError as e:
        return [line_text(path, issue("SYN002", "detail", e.lineno or 1, level="error", detail=e.msg))]
    return [f"{path}:{i['line']}: {i['message']}" for i in _collect(tree)]


def check_file_structured(path: Path) -> list[dict[str, object]]:
    src = Path(path).read_text(encoding="utf-8")
    try:
        tree = shared_ast.parse(src)
    except SyntaxError:
        return []  # other linters report the syntax error as an error
    return [{"level": i.get("level", "warn"), "line": i["line"], "message": i["message"]} for i in _collect(tree)]


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    all_errors: list[str] = []
    for arg in sys.argv[1:]:
        all_errors.extend(check_file(Path(arg)))
    for e in all_errors:
        print(e)
    return 1 if all_errors else 0


if __name__ == "__main__":
    sys.exit(main())
