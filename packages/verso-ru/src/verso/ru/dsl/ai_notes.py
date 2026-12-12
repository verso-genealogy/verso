"""An AI's notes and the researcher's: marking a DSL file's notes `# ai:`, and the list of the researcher's own.

**Marking** (`mark_source`, `verso notes mark-ai`): every line of every researcher's (unmarked) note the reader finds
(`verso.ru.dsl.notes.read_notes`) — a file's head, a group's heading, a note above a record or inside its call, one at
the end of a line — is written as an AI's: `# Фамилия смазана` → `# ai: Фамилия смазана`, a bare `#` → `# ai:`. Nothing
else moves: commented-out code, a tool's directive and the first lines' `#!` and coding cookie are no notes and stay
as written, and no line is added or taken away. A note the researcher's list holds stays his. The file is written
only when it proves itself: the same tree as before, and the same notes — text, anchor and lines — each now an AI's.

**The researcher's list** (`[notes] researcher` of verso.toml, `verso notes accept`): where a corpus marks an AI's
notes (`[notes] ai_marked = true`), an unmarked note is the researcher's only when his list holds it — else dsllint
NTE001 refuses it, so a session that forgets the mark fails the corpus's checks. The list holds a note by the sha256 of
its text (`note_hash`), so a record moved or renumbered keeps its notes; a file of the list is
`<sha256>\\t<file it was accepted from>`, `#` lines and blank lines read as nothing. A session never accepts a note.
"""
from __future__ import annotations

import ast
import hashlib
import io
import tokenize
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from verso.ru.dsl.notes import Note, read_notes
from verso.ru.notes.marks import mark

_PRAGMA_STARTS = ("type:", "noqa", "pyright:", "fmt:")
_HEADER = """\
# The researcher's own `#` notes of the DSL (verso.toml [notes] researcher), by the sha256 of their text.
# Where the corpus marks an AI's notes `# ai:` ([notes] ai_marked), an unmarked note is the researcher's only when
# this list holds it (dsllint NTE001). Written by `verso notes accept FILE…`, which only the researcher runs.
"""


def note_hash(text: str) -> str:
    """The sha256 a note is listed by: its text with each line's trailing blanks and the blank lines around it taken off."""
    lines = [line.rstrip() for line in text.splitlines()]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def read_list(path: Path | None) -> frozenset[str]:
    """The note hashes the researcher's list holds; none when there is no list or no file yet."""
    if path is None or not path.is_file():
        return frozenset()
    return _read(path, path.stat().st_mtime_ns)


@cache
def _read(path: Path, _mtime: int) -> frozenset[str]:
    out: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            out.add(line.split("\t", 1)[0].strip())
    return frozenset(out)


def write_list(path: Path, entries: Mapping[str, str]) -> None:
    """The list written whole: `entries` maps a note's hash to the file it was accepted from."""
    rows = sorted(entries.items(), key=lambda kv: (kv[1], kv[0]))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_HEADER + "".join(f"{h}\t{f}\n" for h, f in rows), encoding="utf-8")


def read_entries(path: Path) -> dict[str, str]:
    """The list's rows as `{hash: file}`."""
    out: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                h, _, f = line.partition("\t")
                out[h.strip()] = f.strip()
    return out


def unlisted(notes: Iterable[Note], listed: Collection[str]) -> list[Note]:
    """The researcher's (unmarked) notes his list does not hold."""
    return [n for n in notes if n["kind"] == "plain" and note_hash(n["text"]) not in listed]


@dataclass(frozen=True)
class Marked:
    """A file's text with its researcher's notes marked as an AI's."""
    source: str
    notes: int                  # notes marked
    lines: int                  # comment lines rewritten
    refused: str | None = None  # why the file stays as written, if it does (`source` is then the old text)

    @property
    def changed(self) -> bool:
        return self.refused is None and self.lines > 0


def mark_source(source: str, keep: Collection[str] = ()) -> Marked:
    """Every unmarked note of a DSL file written as an AI's, but those whose hash `keep` holds (the researcher's
    list). Refused, the text left as it was, when the result is not the same tree or does not read back as the same
    notes, each now an AI's."""
    before, _ = read_notes(source)
    todo = unlisted(before, keep)
    if not todo:
        return Marked(source, 0, 0)
    wanted: set[int] = set()
    for n in todo:
        wanted.update(range(n["lines"][0], n["lines"][1] + 1))
    lines = source.splitlines(keepends=True)
    rewritten = 0
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type != tokenize.COMMENT or tok.start[0] not in wanted:
            continue
        if tok.string[1:].lstrip().startswith(_PRAGMA_STARTS):
            continue
        row, col = tok.start
        line = lines[row - 1]
        new = mark(tok.string.rstrip())
        if new != tok.string:
            lines[row - 1] = line[:col] + new + line[col + len(tok.string):]
            rewritten += 1
    after = "".join(lines)
    why = _proof(source, after, before, todo)
    if why is not None:
        return Marked(source, 0, 0, why)
    return Marked(after, len(todo), rewritten)


def _proof(source: str, after: str, before: list[Note], todo: list[Note]) -> str | None:
    if after.count("\n") != source.count("\n"):
        return "lines"
    try:
        if ast.dump(ast.parse(after)) != ast.dump(ast.parse(source)):
            return "tree"
    except SyntaxError:
        return "tree"
    marked = {id(n) for n in todo}
    expected = [(n["text"], n["anchor"], n["lines"], "ai" if id(n) in marked else n["kind"]) for n in before]
    found = [(n["text"], n["anchor"], n["lines"], n["kind"]) for n in read_notes(after)[0]]
    return None if found == expected else "notes"
