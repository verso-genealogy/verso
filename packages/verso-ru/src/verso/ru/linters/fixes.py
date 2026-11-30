#!/usr/bin/env python3
"""In-place fixes for the mechanical DSL findings.

Two rules. An age whose fractions alone keep it from being read (AGE002 `fraction`:
«20 ¾», «20 1/2», «1/2») is written as it is read («20¾», «20½», «½»); the file
re-parses to the same tree but for those string constants, each now the age it
should be. The other is the one that costs a session every time a new
year is written: `single_line_calls` requires every `person(...)` to sit on one
line, an editor's auto-wrap breaks a dozen of them at once, and the repair is a
pure whitespace edit with no judgement in it at all. It has been done by hand
and by throwaway scripts more than once; here it is, in the linter that reports
it.

**Safety.** A fraction's rewrite is applied only when the file re-parses to the old
tree with just those ages changed. A join only when it re-parses to an IDENTICAL AST.
That is the whole guarantee: whitespace inside a call has no meaning, so if the
tree is unchanged the edit cannot have changed the records — and if anything
about the join is wrong, the comparison catches it and the file is left alone.
Calls carrying a `#` comment between their parentheses are skipped outright: a
comment would swallow the rest of the line, and no AST comparison would notice
because comments are not in the tree.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

import verso.ru.linters.checks.ages as ages
import verso.ru.linters.checks.single_line_calls as single_line_calls

# Whitespace that a join leaves behind on either side of a bracket or comma.
_AFTER_OPEN = re.compile(r"\(\s+")
_BEFORE_CLOSE = re.compile(r"\s+\)")
_BEFORE_COMMA = re.compile(r"\s+,")
# A wrap usually leaves a magic trailing comma behind; on one line it is noise.
# Removing it from a one-element TUPLE would change meaning, which is exactly
# what the AST comparison in fix_source() refuses to let through.
_TRAILING_COMMA = re.compile(r",\s*\)")
_RUNS = re.compile(r"[ \t]{2,}")


@dataclass(frozen=True)
class FixResult:
    path: Path
    joined: int
    skipped: tuple[str, ...]
    fractions: int = 0          # ages written with their fractions as they are read

    @property
    def changed(self) -> bool:
        return self.joined > 0 or self.fractions > 0


def _multiline_calls(source: str) -> list[tuple[int, int, str]]:
    """(start, end, name) of every wrapped single-line-only call, 1-based."""
    checker = single_line_calls.Checker(source)
    checker.visit(ast.parse(source))
    return sorted(checker.violations, key=lambda v: v[0])


def join_lines(chunk: list[str]) -> str:
    """Collapse the lines of one wrapped call into a single line.

    Indentation of the first line is kept — it positions the call inside the
    record — and everything after it becomes single spaces, tightened around
    the brackets and commas the wrap introduced.
    """
    indent = chunk[0][: len(chunk[0]) - len(chunk[0].lstrip())]
    body = " ".join(part.strip() for part in chunk if part.strip())
    body = _AFTER_OPEN.sub("(", body)
    body = _BEFORE_CLOSE.sub(")", body)
    body = _BEFORE_COMMA.sub(",", body)
    body = _TRAILING_COMMA.sub(")", body)
    return indent + _RUNS.sub(" ", body)


def fix_source(source: str) -> tuple[str, int, list[str]]:
    """Join every wrapped call in `source`. Returns (new source, joined, skipped)."""
    try:
        original_tree = ast.dump(ast.parse(source))
    except SyntaxError:
        return source, 0, ["SyntaxError — nothing rewritten"]

    lines = source.splitlines(keepends=True)
    skipped: list[str] = []
    joined = 0

    # Bottom-up: an earlier join would shift every line number after it.
    for start, end, name in reversed(_multiline_calls(source)):
        chunk = lines[start - 1:end]
        if any("#" in part for part in chunk):
            skipped.append(f"{name}() at line {start}: carries a comment")
            continue
        newline = "\n" if chunk[-1].endswith("\n") else ""
        lines[start - 1:end] = [join_lines([c.rstrip("\n") for c in chunk]) + newline]
        joined += 1

    if not joined:
        return source, 0, skipped

    candidate = "".join(lines)
    try:
        if ast.dump(ast.parse(candidate)) != original_tree:
            return source, 0, skipped + ["join changed the parse tree — nothing rewritten"]
    except SyntaxError:
        return source, 0, skipped + ["join produced invalid Python — nothing rewritten"]
    return candidate, joined, skipped


class _Rewritten(ast.NodeTransformer):
    """The tree with each string constant at the given places holding its new value."""

    def __init__(self, values: dict[tuple[int, int], str]):
        self.values = values

    def visit_Constant(self, node: ast.Constant) -> ast.Constant:
        value = self.values.get((node.lineno, node.col_offset))
        if value is not None and isinstance(node.value, str):
            return ast.copy_location(ast.Constant(value=value), node)
        return node


def fix_fractions(source: str) -> tuple[str, int, list[str]]:
    """Write every age whose fractions alone keep it from being read as it is read («20 ¾» → «20¾»). Returns (new
    source, rewritten, skipped). The new source must parse to the old tree with just those ages changed."""
    try:
        found = ages.fractions_of(source)
    except SyntaxError:
        return source, 0, ["SyntaxError — nothing rewritten"]
    if not found:
        return source, 0, []
    lines = source.splitlines(keepends=True)
    # Right to left on a line, so a rewrite never moves the column of the next one.
    for f in sorted(found, key=lambda f: (f.line, f.col), reverse=True):
        text = lines[f.line - 1]
        if text[f.col:f.col + len(f.src)] != f.src:
            return source, 0, [f"line {f.line}: the age is not where the check found it — nothing rewritten"]
        lines[f.line - 1] = text[:f.col] + f.new + text[f.col + len(f.src):]
    candidate = "".join(lines)
    expected = {(f.line, f.col_offset): ast.literal_eval(f.new) for f in found}
    try:
        if ast.dump(ast.parse(candidate)) != ast.dump(_Rewritten(expected).visit(ast.parse(source))):
            return source, 0, ["a fraction's rewrite changed the parse tree — nothing rewritten"]
    except SyntaxError:
        return source, 0, ["a fraction's rewrite produced invalid Python — nothing rewritten"]
    return candidate, len(found), []


def fix_file(path: Path, *, dry_run: bool = False) -> FixResult:
    # The file's own line endings, read and written as they are: a fix rewrites the lines it fixes, no other.
    with path.open(encoding="utf-8", newline="") as f:
        source = f.read()
    joined_source, joined, skipped = fix_source(source)
    new_source, fractions, fraction_skips = fix_fractions(joined_source)
    if (joined or fractions) and not dry_run:
        with path.open("w", encoding="utf-8", newline="") as f:
            f.write(new_source)
    skips = skipped + [s for s in fraction_skips if s not in skipped]    # an unparseable file, said once
    return FixResult(path=path, joined=joined, skipped=tuple(skips), fractions=fractions)


def run(paths: list[Path], *, dry_run: bool = False) -> tuple[list[FixResult], int]:
    """Fix each path. Returns (results, exit code) — non-zero only on a skip."""
    results = [fix_file(p, dry_run=dry_run) for p in paths if p.is_file()]
    skipped = sum(len(r.skipped) for r in results)
    return results, (1 if skipped else 0)


def format_report(results: list[FixResult], *, dry_run: bool = False) -> str:
    verb = "would join" if dry_run else "joined"
    rewrite = "would rewrite" if dry_run else "rewrote"
    changed = [r for r in results if r.changed]
    lines = []
    for r in changed:
        if r.joined:
            lines.append(f"{r.path}: {verb} {r.joined} wrapped call(s)")
        if r.fractions:
            lines.append(f"{r.path}: {rewrite} {r.fractions} age(s) with a fraction")
    for r in results:
        for reason in r.skipped:
            lines.append(f"{r.path}: SKIPPED {reason}")
    if not lines:
        return "dsllint --fix: nothing to join, no fraction to rewrite."
    joined = [r for r in changed if r.joined]
    if joined:
        lines.append(f"\ndsllint --fix: {verb} {sum(r.joined for r in joined)} call(s) in {len(joined)} file(s).")
    fractions = [r for r in changed if r.fractions]
    if fractions:
        lines.append(f"{'' if joined else chr(10)}dsllint --fix: {rewrite} {sum(r.fractions for r in fractions)} "
                     f"age(s) with a fraction in {len(fractions)} file(s).")
    return "\n".join(lines)
