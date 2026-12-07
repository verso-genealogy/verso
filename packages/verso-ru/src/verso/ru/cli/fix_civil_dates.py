"""fix-civil-dates: the dates a civil marriage act names, from the comments' fixed forms into the fields.

    verso fix-civil-dates FILE [FILE...] [--check]

A marriage of a book flagged `civil=True` whose `comment=` says «поздняя регистрация: брак 03.02.1905» gets
`marriage_date=EventDate(1905, Month.FEBRUARY, 3)`; one whose groom's or bride's `person(comment=)` says «р.
4.07.1897» (or whose own comment says «жених р. 4.07.1897») gets `groom_birth_date=` / `bride_birth_date=`. The
fragment leaves the comment; a comment left empty goes. The forms are `verso.ru.domain.civil_date_text`'s: a date it
does not read stays where it is, and a field already written is not written again. The new keywords stand where the
record's comment stood, or at the end of the call; `EventDate` and `Month` join the file's `from verso.ru.dsl import`.

«поздняя регистрация: рег. …, брак …» — a record dated by its wedding, the registration in the comment — is counted
and left: lifting it means moving the act to the set of its registration's year, and its id with it.

A directory argument stands for its `*.py` files. The guard, for each file: the Records JSON of the text before and
after must differ in the marriages' `comment`, `marriage_date`, `groom_birth_date`, `bride_birth_date` and the
spouses' `comment` and in nothing else, each date that entered a field must be the one its fragment said, and each
comment must be what is left of it once its fragments are gone — every other byte as written;
otherwise the file is left untouched and the command says why. `--check` does everything but the write; it exits 1
when something would move, 2 when a file was refused.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from verso.core.pipeline.load import build_text, record_types
from verso.core.records.encode import encode_namespace
from verso.core.records.ids import Ids
from verso.ru.cli.fix_parent_ages import _literal, _offsets, expand
from verso.ru.domain.civil_date_text import (
    BIRTH_FIELDS, BORN, DATED_BY_WEDDING, FORMS, LATE, MARRIAGE_DATE, ROLE_BORN, ROLES, read_person_comment,
    read_record_comment)
from verso.ru.domain.event_date import EventDate
from verso.ru.dsl.source import format_import
from verso.ru.linters.checks import civil_register, shared_ast
from verso.ru.linters.checks.divorces import as_code
from verso.ru.messages import t

FACADE = "verso.ru.dsl"
#: The fields a lift fills, in the order the keywords are written.
FIELDS = (MARRIAGE_DATE, *BIRTH_FIELDS.values())
#: Where `marriage()` takes the groom and the bride in its place (record_num, w_day, w_month, groom, bride).
_POSITIONS = {"groom": 3, "bride": 4}


@dataclass
class Outcome:
    """What one file came to: the text it would have, the acts and forms moved, why it was refused."""
    text: str
    changed: bool = False
    acts: int = 0
    forms: Counter[str] = field(default_factory=Counter)
    refused: str | None = None
    skipped: str | None = None


@dataclass
class _Edits:
    raw: bytes
    starts: list[int]
    edits: list[tuple[int, int, str]] = field(default_factory=list)

    def span(self, node: ast.AST) -> tuple[int, int]:
        lineno, col = node.lineno, node.col_offset  # pyright: ignore[reportAttributeAccessIssue]
        end_lineno, end_col = node.end_lineno, node.end_col_offset  # pyright: ignore[reportAttributeAccessIssue]
        assert end_lineno is not None and end_col is not None
        return self.starts[lineno - 1] + col, self.starts[end_lineno - 1] + end_col

    def replace(self, node: ast.AST, text: str) -> None:
        start, end = self.span(node)
        if not text:
            start, end = self._with_its_comma(start, end)
        self.edits.append((start, end, text))

    def _with_its_comma(self, start: int, end: int) -> tuple[int, int]:
        """A keyword that goes takes the comma that joined it: the one after it on its line (and the blanks after
        that), else the one before it, across lines; a line left blank goes whole."""
        raw = self.raw
        after = end
        while raw[after:after + 1] in (b" ", b"\t"):
            after += 1
        if raw[after:after + 1] == b",":
            end = after + 1
            while raw[end:end + 1] in (b" ", b"\t"):
                end += 1
        else:
            before = start
            while before > 0 and raw[before - 1:before] in (b" ", b"\t", b"\r", b"\n"):
                before -= 1
            if raw[before - 1:before] == b",":
                start = before - 1
        line_start = raw.rfind(b"\n", 0, start) + 1
        line_end = raw.find(b"\n", end)
        line_end = len(raw) if line_end < 0 else line_end
        if not raw[line_start:start].strip() and not raw[end:line_end].strip():
            start, end = line_start, min(line_end + 1, len(raw))
        return start, end

    def insert_after(self, node: ast.AST, text: str) -> None:
        _, end = self.span(node)
        self.edits.append((end, end, text))

    def apply(self) -> str:
        raw = self.raw
        for start, end, text in sorted(self.edits, key=lambda e: (e[0], e[1]), reverse=True):
            raw = raw[:start] + text.encode("utf-8") + raw[end:]
        return raw.decode("utf-8")


def _kwargs(call: ast.Call) -> dict[str, ast.keyword]:
    return {kw.arg: kw for kw in call.keywords if kw.arg is not None}


def _is_none(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def _str(node: ast.expr | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _spouse(call: ast.Call, role: str) -> ast.Call | None:
    kw = _kwargs(call).get(role)
    node = kw.value if kw is not None else (call.args[_POSITIONS[role]] if len(call.args) > _POSITIONS[role] else None)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "person":
        return node
    return None


def _comment_text(source: str, keyword: ast.keyword, left: str | None) -> str:
    if left is None:
        return ""
    written = ast.get_source_segment(source, keyword.value) or ""
    return f"comment={_literal(written, left)}"


def _plan_act(call: ast.Call, source: str, edits: _Edits) -> tuple[dict[str, EventDate], list[str], bool]:
    """Plan one act's lift: (the fields it fills, the forms, whether its comment holds a record dated by its
    wedding)."""
    kwargs = _kwargs(call)
    # A field written `=None` is empty, as ZGS009 reads it: the date takes that keyword's place.
    nones = {f: kwargs[f] for f in FIELDS if f in kwargs and _is_none(kwargs[f].value)}
    empty = tuple(f for f in FIELDS if f not in kwargs or f in nones)
    dates: dict[str, EventDate] = {}
    forms: list[str] = []
    own_keyword = kwargs.get("comment")
    own_left: str | None = None
    own_lifted = False
    dated_by_wedding = False
    if own_keyword is not None and (own := read_record_comment(_str(own_keyword.value), empty)) is not None:
        dated_by_wedding = own.dated_by_wedding
        dates.update(own.dates)
        forms.extend(own.forms)
        own_left = own.comment
        own_lifted = bool(own.dates)
    for role in ROLES:
        target = BIRTH_FIELDS[role]
        spouse = _spouse(call, "groom" if role == "groom" else "bride")
        if spouse is None or target not in empty or target in dates:
            continue
        keyword = _kwargs(spouse).get("comment")
        if keyword is None or (said := read_person_comment(_str(keyword.value))) is None:
            continue
        dates[target] = said.dates["birth"]
        forms.extend(said.forms)
        edits.replace(keyword, _comment_text(source, keyword, said.comment))
    if not dates:
        return dates, forms, dated_by_wedding
    for name, keyword in nones.items():
        if name in dates:
            edits.edits.append((*edits.span(keyword), f"{name}={as_code(dates[name])}"))
    new = [f"{name}={as_code(dates[name])}" for name in FIELDS if name in dates and name not in nones]
    if not new:
        if own_keyword is not None and own_lifted:
            edits.replace(own_keyword, _comment_text(source, own_keyword, own_left))
    elif own_keyword is not None and own_lifted:
        # The record's comment gave a date: the keywords stand where it stood, after what is left of it.
        kept = _comment_text(source, own_keyword, own_left)
        edits.edits.append((*edits.span(own_keyword), ", ".join(([kept] if kept else []) + new)))
    else:
        last = max([*call.args, *call.keywords], key=lambda n: (n.end_lineno or 0, n.end_col_offset or 0))
        edits.insert_after(last, ", " + ", ".join(new))
    return dates, forms, dated_by_wedding


def _imports(tree: ast.Module, edits: _Edits) -> str | None:
    """Add `EventDate` and `Month` to the file's `from verso.ru.dsl import`; why not, or None."""
    facade = [node for node in tree.body if isinstance(node, ast.ImportFrom) and node.module == FACADE]
    if len(facade) != 1:
        return str(t("cli.fix_civil_dates.no_facade"))
    [node] = facade
    if any(alias.asname for alias in node.names):
        return str(t("cli.fix_civil_dates.no_facade"))
    bound = {alias.asname or alias.name for n in tree.body if isinstance(n, ast.Import | ast.ImportFrom)
             for alias in n.names}
    names = {alias.name for alias in node.names}
    wanted = {"EventDate", "Month"} - bound
    if not wanted:
        return None
    start, end = edits.span(node)
    line = format_import(FACADE, names | wanted)
    if b"\r\n" in edits.raw:                  # the file's own line endings
        line = line.replace("\n", "\r\n")
    edits.edits.append((start, end, line))
    return None


def plan(source: str) -> tuple[str, int, Counter[str]]:
    """(the text with the dates lifted, the acts it touched, the forms by count; `dated_by_wedding` counts the acts
    left as they are)."""
    tree = shared_ast.parse(source)
    assert isinstance(tree, ast.Module)
    edits = _Edits(source.encode("utf-8"), _offsets(source.encode("utf-8")))
    forms: Counter[str] = Counter()
    acts = 0
    for call in civil_register.civil_marriages(tree):
        dates, said, dated_by_wedding = _plan_act(call, source, edits)
        if dated_by_wedding:
            forms[DATED_BY_WEDDING] += 1
        if dates:
            acts += 1
            forms.update(said)
    if acts:
        refusal = _imports(tree, edits)
        if refusal is not None:
            raise ValueError(refusal)
    return edits.apply(), acts, forms


def _encoded(path: Path, text: str) -> dict[str, Any]:
    namespace = build_text(path, text)
    sets = {name: value for name, value in namespace.items() if isinstance(value, record_types())}
    doc = encode_namespace(sets, village=path.parent.parent.name, file=path.name, sha256="0" * 64, ids=Ids())
    return json.loads(json.dumps(doc, ensure_ascii=False))


def _marriages(doc: dict[str, Any]) -> list[dict[str, Any]]:
    return [record for node in doc.get("documents", ()) for run in node.get("pages", ())
            for record in run["records"] if record.get("kind") == "marriage"]


def _said(record: dict[str, Any]) -> tuple[dict[str, EventDate], dict[str, str | None]]:
    """The dates a marriage's comments say, as the reader reads them, and each comment as it must read once they
    are lifted — `comment` the record's, a role the spouse's (the guard's own reading of the text before)."""
    written = record.get("written", {})
    empty = tuple(f for f in FIELDS if written.get(f) is None)
    comments: dict[str, str | None] = {"comment": written.get("comment")}
    dates: dict[str, EventDate] = {}
    if (own := read_record_comment(written.get("comment"), empty)) is not None:
        dates.update(own.dates)
        comments["comment"] = own.comment
    for persona in record.get("persons", ()):
        role = persona.get("role", "")
        if role not in ROLES:
            continue
        comments[role] = persona.get("written", {}).get("comment")
        target = BIRTH_FIELDS[role]
        if target in empty and target not in dates:
            if (said := read_person_comment(comments[role])) is not None:
                dates[target] = said.dates["birth"]
                comments[role] = said.comment
    return dates, comments


def _comments(record: dict[str, Any]) -> dict[str, str | None]:
    out: dict[str, str | None] = {"comment": record.get("written", {}).get("comment")}
    for persona in record.get("persons", ()):
        if persona.get("role") in ROLES:
            out[persona["role"]] = persona.get("written", {}).get("comment")
    return out


def _as_written(date: EventDate) -> dict[str, Any]:
    value: dict[str, Any] = {"year": date.year}
    if date.month is not None:
        value["month"] = date.month.name.lower()
        if date.day is not None:
            value["day"] = date.day
    return value


def guard(path: Path, before: str, after: str) -> str | None:
    """Why `after` may not replace `before`, or None."""
    try:
        old = _encoded(path, before)
    except Exception as exc:    # a text that does not build is a refusal, whatever it raised
        return str(t("cli.fix_civil_dates.guard_build", side=t("cli.fix_civil_dates.side_before"),
                     error=f"{type(exc).__name__}: {exc}"))
    try:
        new = _encoded(path, after)
    except Exception as exc:
        return str(t("cli.fix_civil_dates.guard_build", side=t("cli.fix_civil_dates.side_after"),
                     error=f"{type(exc).__name__}: {exc}"))
    for was, now in zip(_marriages(old), _marriages(new), strict=False):
        written = now.get("written", {})
        dates, comments = _said(was)
        for name in FIELDS:
            if was.get("written", {}).get(name) is not None:
                continue
            if name in dates and written.get(name) != _as_written(dates[name]):
                return str(t("cli.fix_civil_dates.guard_date", id=was["id"], key=name))
            if written.get(name) is not None and name not in dates:
                return str(t("cli.fix_civil_dates.guard_date", id=was["id"], key=name))
        # A comment reads as the reader says it must: the lifted fragments gone, and not a byte else.
        if _comments(now) != comments:
            return str(t("cli.fix_civil_dates.guard_comment", id=was["id"]))
    for doc in (old, new):
        for record in _marriages(doc):
            for key in ("comment", *FIELDS):
                record.get("written", {}).pop(key, None)
            for persona in record.get("persons", ()):
                if persona.get("role") in ROLES:
                    persona.get("written", {}).pop("comment", None)
    if old != new:
        what = next((was["id"] for was, now in zip(_marriages(old), _marriages(new), strict=False) if was != now), "?")
        return str(t("cli.fix_civil_dates.guard_differs", id=what))
    return None


def fix_file(path: Path, *, check: bool = False) -> Outcome:
    """Lift the dates of one file; write it unless `check`, the guard refuses, or nothing moved."""
    with path.open(encoding="utf-8", newline="") as handle:      # line endings are the file's own
        source = handle.read()
    try:
        text, acts, forms = plan(source)
    except SyntaxError as exc:
        return Outcome(source, skipped=str(t("cli.fix_civil_dates.unparsable", error=f"{type(exc).__name__}: {exc}")))
    except ValueError as exc:
        return Outcome(source, refused=str(exc))
    if not acts:
        return Outcome(source, forms=forms)
    refusal = guard(path, source, text)
    if refusal is not None:
        return Outcome(source, acts=acts, forms=forms, refused=refusal)
    if not check:
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    return Outcome(text, changed=True, acts=acts, forms=forms)


def _form_words() -> dict[str, str]:
    return {LATE: str(t("cli.fix_civil_dates.form.late")), BORN: str(t("cli.fix_civil_dates.form.born")),
            ROLE_BORN: str(t("cli.fix_civil_dates.form.role_born")),
            DATED_BY_WEDDING: str(t("cli.fix_civil_dates.form.dated_by_wedding"))}


def _forms_said(forms: Counter[str]) -> str:
    words = _form_words()
    return ", ".join(f"{words[form]}: {forms[form]}" for form in (*FORMS, DATED_BY_WEDDING) if forms[form])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso fix-civil-dates", description=str(t("cli.fix_civil_dates.description")))
    ap.add_argument("files", nargs="+", type=Path, help=str(t("cli.fix_civil_dates.help_files")))
    ap.add_argument("--check", action="store_true", help=str(t("cli.fix_civil_dates.help_check")))
    args = ap.parse_args(argv)
    total: Counter[str] = Counter()
    files = acts = refused = 0
    paths, skipped = expand(args.files)
    for path, why in skipped:
        print(t("cli.fix_civil_dates.skipped", path=path, why=why), file=sys.stderr)
    for path in paths:
        outcome = fix_file(path, check=args.check)
        if outcome.skipped is not None:
            skipped.append((path, outcome.skipped))
            print(t("cli.fix_civil_dates.skipped", path=path, why=outcome.skipped), file=sys.stderr)
            continue
        total[DATED_BY_WEDDING] += outcome.forms[DATED_BY_WEDDING]
        if outcome.refused is not None:
            refused += 1
            print(t("cli.fix_civil_dates.refused", path=path, why=outcome.refused), file=sys.stderr)
        elif outcome.changed:
            files += 1
            acts += outcome.acts
            total.update({form: n for form, n in outcome.forms.items() if form != DATED_BY_WEDDING})
            print(t("cli.fix_civil_dates.file", path=path, acts=outcome.acts, forms=_forms_said(outcome.forms)))
        elif outcome.forms[DATED_BY_WEDDING]:
            print(t("cli.fix_civil_dates.file", path=path, acts=0, forms=_forms_said(outcome.forms)))
    print(t("cli.fix_civil_dates.total_check", files=files, acts=acts, refused=refused, skipped=len(skipped))
          if args.check else t("cli.fix_civil_dates.total", files=files, acts=acts, refused=refused,
                               skipped=len(skipped)))
    words = _form_words()
    for form in (*FORMS, DATED_BY_WEDDING):
        if total[form]:
            print(f"  {words[form]}: {total[form]}")
    if refused or skipped:
        return 2
    return 1 if args.check and acts else 0


if __name__ == "__main__":
    sys.exit(main())
