"""folds-reslug: a slug the records no longer give, rewritten — a reading correction a person has confirmed.

    verso folds-reslug --village Горюхино          # list «было → стало», change nothing
    verso folds-reslug --village Горюхино --yes    # rewrite exactly the listed slugs

A slug guards its mention's id: when a corrected reading renames a folded persona, the load refuses the fold with
«метка устарела». This lists each such slug — the file and line, the id, the slug written and the slug the record
gives — and with `--yes` rewrites those literals in place, nothing else of the file (libcst). A mention whose id
names no persona is never touched: that is a mistyped id, for its author to correct. An id that a shift made name
another persona looks the same as a corrected reading: check each listed pair against its record before `--yes`.
`dsl-fix` never rewrites a slug.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from verso.core.folds.index import IdIndex
from verso.core.folds.load import read_folds
from verso.core.folds.model import Implied, Mention, Site
from verso.core.pipeline.folds import village_index
from verso.ru.messages import t


@dataclass(frozen=True)
class Stale:
    site: Site | None
    id: str          # the persona's id, or the record's for an implied mention
    role: str | None  # an implied mention's role
    written: str
    found: str


def stale_slugs(village: Path, index: IdIndex | None = None) -> list[Stale]:
    """The slugs of a village's folds that the records no longer give, for ids that still name something."""
    folds, _ = read_folds(village)
    index = index if index is not None else village_index(village)
    mentions = [m for p in folds.persons for m in p.mentions]
    mentions += [m for d in folds.different for m in d.items if isinstance(m, Mention)]
    out: list[Stale] = []
    for m in mentions:
        if isinstance(m, Mention):
            entry = index.get(m.id)
            if entry is not None and entry.slug and entry.slug != m.slug:
                out.append(Stale(m.site, m.id, None, m.slug, entry.slug))
        elif isinstance(m, Implied):  # pyright: ignore[reportUnnecessaryIsInstance]
            record = index.records.get(m.record)
            found = record.implies.get(m.role) if record is not None else None
            if found and found != m.pin:
                out.append(Stale(m.site, m.record, m.role, m.pin, found))
    return out


def rewrite(path: Path, stale: list[Stale]) -> int:
    """Rewrite the listed slugs of one fold file in place; how many literals changed."""
    import libcst as cst

    wanted = {(s.id, s.role, s.written): s.found for s in stale}
    changed = 0

    class Reslug(cst.CSTTransformer):
        def leave_Call(self, original_node: cst.Call, updated_node: cst.Call) -> cst.Call:  # noqa: ARG002 — libcst's hook
            nonlocal changed
            func = updated_node.func
            if not isinstance(func, cst.Name) or func.value not in ("mention", "implied"):
                return updated_node
            values = [a.value.evaluated_value if isinstance(a.value, cst.SimpleString) else None
                      for a in updated_node.args]
            if func.value == "mention" and len(values) >= 2:
                key, at = (values[0], None, values[1]), 1
            elif func.value == "implied" and len(values) >= 3:
                key, at = (values[0], values[1], values[2]), 2
            else:
                return updated_node
            found = wanted.get(key)  # type: ignore[arg-type]
            if found is None:
                return updated_node
            changed += 1
            args = list(updated_node.args)
            args[at] = args[at].with_changes(value=cst.SimpleString(_quoted(found)))
            return updated_node.with_changes(args=args)

    module = cst.parse_module(path.read_text(encoding="utf-8"))
    path.write_text(module.visit(Reslug()).code, encoding="utf-8")
    return changed


def _quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso folds-reslug", description=str(t("folds.cli.reslug_description")))
    ap.add_argument("--village", required=True, help=str(t("folds.cli.help_village")))
    ap.add_argument("--yes", action="store_true", help=str(t("folds.cli.help_yes")))
    args = ap.parse_args(argv)
    village = Path(args.village)
    found = stale_slugs(village)
    for s in found:
        shown = s.id if s.role is None else f"{s.id} {s.role}"
        print(t("folds.cli.reslug_line", site=s.site or village.name, id=shown, written=s.written, found=s.found))
    if not found:
        print(t("folds.cli.reslug_none", village=village.name))
        return 0
    if not args.yes:
        print(t("folds.cli.reslug_ask", count=len(found)), file=sys.stderr)
        return 0
    by_file: dict[str, list[Stale]] = {}
    for s in found:
        if s.site is not None:
            by_file.setdefault(s.site.path, []).append(s)
    total = sum(rewrite(village / file, items) for file, items in sorted(by_file.items()))
    print(t("folds.cli.reslug_done", count=total))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
