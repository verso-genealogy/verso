"""Mark an AI's `#` notes of the DSL, and keep the researcher's own (`verso.ru.dsl.ai_notes`).

    verso notes mark-ai [VILLAGE …] [--write]
    verso notes accept FILE [FILE …]

`mark-ai` writes every unmarked note of the villages' DSL files (every village of the workspace when none is named) as
an AI's, `# ai:` on each of its lines, but the notes the researcher's list holds. It says what it would mark, file by
file and village by village, and writes only with `--write`; a file that would not read back as the same tree and the
same notes is left as it is and named (exit 1). Run again, it marks nothing.

`accept` adds every unmarked note of the files named to the researcher's list (`[notes] researcher` of verso.toml): the
notes he wrote by hand, which dsllint NTE001 refuses otherwise where the corpus marks an AI's (`[notes] ai_marked`).
Only the researcher runs it — a session marks its notes instead.
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from verso.core import workspace
from verso.core.pipeline.load import dsl_files
from verso.ru.dsl.ai_notes import mark_source, note_hash, read_entries, read_list, unlisted, write_list
from verso.ru.dsl.notes import read_notes
from verso.ru.messages import t


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="verso notes", description=str(t("cli.notes.description")))
    sub = parser.add_subparsers(dest="command", required=True)
    mark = sub.add_parser("mark-ai", help=str(t("cli.notes.mark_help")))
    mark.add_argument("villages", nargs="*", help=str(t("cli.notes.help_village")))
    mark.add_argument("--write", action="store_true", help=str(t("cli.notes.help_write")))
    accept = sub.add_parser("accept", help=str(t("cli.notes.accept_help")))
    accept.add_argument("files", nargs="+", type=Path, help=str(t("cli.notes.help_file")))
    args = parser.parse_args(argv)
    ws = workspace.current()
    if args.command == "mark-ai":
        return _mark(ws, args.villages, write=args.write)
    return _accept(ws, args.files)


def _mark(ws: workspace.Workspace, villages: Sequence[str], *, write: bool) -> int:
    keep = read_list(ws.researcher_notes)
    refused = 0
    total_files = total_notes = total_lines = 0
    for village in villages or ws.villages:
        files = notes = lines = 0
        for path in dsl_files(ws.village_dir(village)):
            done = mark_source(path.read_text(encoding="utf-8"), keep)
            shown = path.relative_to(ws.root) if path.is_relative_to(ws.root) else path
            if done.refused is not None:
                refused += 1
                said = (t("cli.notes.refused_listed", file=str(shown)) if done.refused == "listed"
                        else t("cli.notes.refused", file=str(shown), why=done.refused))
                print(said, file=sys.stderr)
                continue
            if not done.changed:
                continue
            files, notes, lines = files + 1, notes + done.notes, lines + done.lines
            print(t("cli.notes.file", file=str(shown), notes=done.notes, lines=done.lines))
            if write:
                path.write_text(done.source, encoding="utf-8")
        print(t("cli.notes.village", village=village, files=files, notes=notes, lines=lines))
        total_files, total_notes, total_lines = total_files + files, total_notes + notes, total_lines + lines
    if write:
        print(t("cli.notes.total", files=total_files, notes=total_notes, lines=total_lines))
    else:
        print(t("cli.notes.total_dry", files=total_files, notes=total_notes, lines=total_lines))
    return 1 if refused else 0


def _accept(ws: workspace.Workspace, files: Sequence[Path]) -> int:
    path = ws.researcher_notes
    if path is None:
        print(t("cli.notes.no_list", config=str(ws.root / workspace.CONFIG)), file=sys.stderr)
        return 1
    entries = read_entries(path)
    added = 0
    for file in files:
        shown = file.resolve().relative_to(ws.root) if file.resolve().is_relative_to(ws.root) else file
        for note in unlisted(read_notes(file.read_text(encoding="utf-8"))[0], entries.keys()):
            key = note_hash(note["text"])
            if key not in entries:
                entries[key] = str(shown)
                added += 1
    write_list(path, entries)
    print(t("cli.notes.accepted", count=added, path=str(path)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
