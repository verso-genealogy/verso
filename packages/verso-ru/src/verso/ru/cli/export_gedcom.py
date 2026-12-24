"""export-gedcom: a village's records as a GEDCOM file.

    python -m verso.ru.cli.export_gedcom (--village Горюхино | --records DIR) --standard 5.5.1|7 --out FILE
        [--drafts] [--names modern|written] [--patronymic both|givn|tag] [--ai-notes]

`--village` reads the workspace's records export (`records/` at its root, or `VERSO_RECORDS`) and refuses a stale
one (exit 2); `--records` reads any folder of records JSON, with or without an `index.json`, of one
village. No DSL file is executed. The file is checked before it is written: one the check refuses is not
written (exit 1); an input the command cannot take — files of two villages or of another village than
`--village` names, a file that is not records-v1 or that the codec cannot read, an empty folder, a DSL file the
export skipped (unless `--allow-skipped`) — is exit 2. Prints one line, the counts of what was written; the
check's warnings go to stderr, one line a kind.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, cast

from verso.core.pipeline import records
from verso.core.pipeline.records import StaleRecords
from verso.core.records import SCHEMA_ID, FormatError
from verso.ru.gedcom import GedcomOptions, InputRefused, project, write_checked
from verso.ru.messages import t

_STANDARDS = ("5.5.1", "7")
_NAMES = ("modern", "written")
_PATRONYMICS = ("both", "givn", "tag")


class _Refused(Exception):
    """An input the command cannot take: its message is what the user reads."""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=str(t("cli.export_gedcom.description")))
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--village", help=str(t("cli.export_gedcom.help_village")))
    where.add_argument("--records", help=str(t("cli.export_gedcom.help_records")))
    ap.add_argument("--standard", required=True, choices=_STANDARDS, help=str(t("cli.export_gedcom.help_standard")))
    ap.add_argument("--drafts", action="store_true", help=str(t("cli.export_gedcom.help_drafts")))
    ap.add_argument("--names", choices=_NAMES, default="modern", help=str(t("cli.export_gedcom.help_names")))
    ap.add_argument("--patronymic", choices=_PATRONYMICS,
                    help=str(t("cli.export_gedcom.help_patronymic")))
    ap.add_argument("--ai-notes", action="store_true", help=str(t("cli.export_gedcom.help_ai_notes")))
    ap.add_argument("--allow-skipped", action="store_true", help=str(t("cli.export_gedcom.help_allow_skipped")))
    ap.add_argument("--out", required=True, help=str(t("cli.export_gedcom.help_out")))
    args = ap.parse_args(argv)
    options = GedcomOptions.parse({"standard": args.standard, "drafts": "true" if args.drafts else "false",
                                   "names": args.names, "ai_notes": "true" if args.ai_notes else "false",
                                   **({"patronymic": args.patronymic} if args.patronymic else {})})
    try:
        village, files, skipped = _from_village(Path(args.village)) if args.village else _from_folder(Path(args.records))
    except (_Refused, StaleRecords) as exc:  # a stale or missing export is an input refused, not an invalid file
        print(exc, file=sys.stderr)
        return 2
    for path, reason in sorted(skipped.items()):  # a DSL file that did not import: its records are not in the file
        print(t("cli.export_gedcom.skipped_file", path=path, reason=reason or t("cli.export_gedcom.no_reason")),
              file=sys.stderr)
    if skipped and not args.allow_skipped:
        print(t("cli.export_gedcom.skipped_refused", count=len(skipped)), file=sys.stderr)
        return 2
    try:
        projected = project(files, village=village, options=options)
    except (InputRefused, FormatError) as exc:  # the files are not what the command was told: nothing is written
        print(exc, file=sys.stderr)
        return 2
    data, checked = write_checked(projected)
    for kind, count, line in checked.kinds():  # one line a kind: a village has tens of thousands of one
        print(t("cli.export_gedcom.warnings", kind=kind, count=count, line=line), file=sys.stderr)
    if not checked.valid:
        for problem in checked.problems:
            print(t("cli.export_gedcom.problem", text=problem), file=sys.stderr)
        return 1
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    gedcom = projected.gedcom
    print(t("cli.export_gedcom.done", indi=len(gedcom.individuals), fam=len(gedcom.families),
            sour=len(gedcom.sources), left_out=projected.left_out, clergy=projected.clergy))
    return 0


def _from_village(village_dir: Path) -> tuple[str, list[tuple[str, dict[str, Any]]], dict[str, str]]:
    """The workspace's export of one village; a stale one stops the program (`StaleRecords`)."""
    root = records.root()
    if root is None:
        from verso.core.workspace import current
        root = current().root / "records"
    files, skipped = records.read_files(village_dir, root)
    return village_dir.name, files, skipped


def _from_folder(folder: Path) -> tuple[str, list[tuple[str, dict[str, Any]]], dict[str, str]]:
    """Every records-v1 file under `folder` (`index.json` is no file of records, but names the DSL files that did
    not import; `persons.json`, the folds, is none either: `records.NOT_RECORDS`); all of one village."""
    if not folder.is_dir():
        raise _Refused(str(t("cli.export_gedcom.no_folder", folder=folder)))
    files: list[tuple[str, dict[str, Any]]] = []
    skipped: dict[str, str] = {}
    for path in sorted(folder.rglob("*.json")):
        rel = path.relative_to(folder).as_posix()
        if path.name != records.INDEX and not records.holds_records(path):    # the folds, unread
            continue
        try:
            node = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise _Refused(str(t("cli.export_gedcom.unreadable", rel=rel, error=type(exc).__name__))) from exc
        if not records.holds_records(path):                                      # the index: what it skipped
            named = cast("dict[str, Any]", node).get("skipped") if isinstance(node, dict) else None
            if isinstance(named, dict):
                skipped.update({str(k): str(v) for k, v in cast("dict[str, Any]", named).items()})
            continue
        if not isinstance(node, dict) or cast("dict[str, Any]", node).get("schema") != SCHEMA_ID:
            raise _Refused(str(t("cli.export_gedcom.foreign", rel=rel, schema=SCHEMA_ID)))
        files.append((rel, cast("dict[str, Any]", node)))
    if not files:
        raise _Refused(str(t("cli.export_gedcom.empty", folder=folder)))
    villages = sorted({str(node.get("village")) for _, node in files})
    if len(villages) > 1:
        raise _Refused(str(t("cli.export_gedcom.many_villages", villages=", ".join(villages))))
    return villages[0], files, skipped


if __name__ == "__main__":
    sys.exit(main())
