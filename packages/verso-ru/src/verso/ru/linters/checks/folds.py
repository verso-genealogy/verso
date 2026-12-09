#!/usr/bin/env python3
"""PRS001 — a fold's mention that names no persona, or whose slug is not the record's.

A fold file (`<village>/persons/*.py`) names each persona by its `r1` id and the slug its record gives
(`mention(id, slug)`; `implied(record, role, pin)` for a person a record implies). The load refuses a fold that
does not resolve (`verso folds-check`); this rule says so in the editor, against the village's cached index
(`<workspace>/.verso/ids/<village>.json`, which `verso export-records` and `verso folds-index` write) — it runs
no DSL file. A cache older than any DSL file of the village gives one finding, «индекс устарел», and nothing is
checked against it; without a cache the rule is silent (a corpus's CI has none: `folds-check` is its check).

Run: python3 -m verso.ru.linters.checks.folds FILE [FILE...]
"""
import ast
import sys
from pathlib import Path
from typing import Any

from verso.core.folds.cache import read_index_cache, stale
from verso.ru.linters.checks import shared_ast
from verso.ru.linters.issue import as_dict, issue


def _literal(node: ast.expr) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def check_file_structured(path: Path) -> list[dict[str, Any]]:
    path = Path(path)
    if path.parent.name != "persons":
        return []
    try:
        tree = shared_ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        return []
    calls = [node for node in shared_ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id in ("mention", "implied") and len(node.args) >= 2]
    if not calls:
        return []
    village = path.parent.parent
    index = read_index_cache(village)
    if index is None:
        return []
    if stale(village):
        return [as_dict(issue("PRS001", "stale_cache", 1, level="error", village=village.name))]
    out: list[dict[str, Any]] = []
    for node in calls:
        args = [_literal(a) for a in node.args]
        assert isinstance(node.func, ast.Name)
        if node.func.id == "mention":
            id_, slug = args[0], args[1]
            if id_ is None or slug is None:
                continue
            entry = index.get(id_)
            if entry is None:
                out.append(as_dict(issue("PRS001", "unknown", node.lineno, level="error", token=id_, id=id_)))
            elif entry.slug != slug:
                out.append(as_dict(issue("PRS001", "stale", node.lineno, level="error", token=slug, id=id_,
                                         written=slug, found=entry.slug)))
        elif len(args) >= 3:
            record, role, pin = args[0], args[1], args[2]
            if record is None or role is None or pin is None:
                continue
            held = index.records.get(record)
            if held is None:
                out.append(as_dict(issue("PRS001", "unknown", node.lineno, level="error", token=record, id=record)))
            elif role not in held.implies:
                out.append(as_dict(issue("PRS001", "not_implied", node.lineno, level="error", token=role, id=record,
                                         role=role)))
            elif held.implies[role] != pin:
                out.append(as_dict(issue("PRS001", "stale", node.lineno, level="error", token=pin, id=record,
                                         written=pin, found=held.implies[role])))
    return out


def check_file(path: Path) -> list[str]:
    return [f"{path}:{d['line']}: {d['message']}" for d in check_file_structured(path)]


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    findings = [m for a in args for m in check_file(Path(a))]
    for m in findings:
        print(m)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
