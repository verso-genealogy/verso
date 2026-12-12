"""An AI's notes and the researcher's: marking a DSL file's notes `# ai:`, and the list of the researcher's own.

**Marking** (`mark_source`, `verso notes mark-ai`): every line of every researcher's (unmarked) note the reader finds
(`verso.ru.dsl.notes.read_notes`) — a file's head, a group's heading, a note above a record or inside its call, one at
the end of a line — is written as an AI's: `# Фамилия смазана` → `# ai: Фамилия смазана`, a bare `#` → `# ai:`. Nothing
else moves: commented-out code, a tool's directive and the first lines' `#!` and coding cookie are no notes and stay
as written, an empty note (a bare `#` at a line's end) has nothing to mark, and no line is added or taken away. A mark
written wrong (`# AI:x`, `#ai:`) is put right, its text kept. A note the researcher's list holds stays his; a note
that holds a listed one and more lines beside it (a line added next to his) refuses the file, `listed`: which lines
are his is his to say. The file is written only when it proves itself: the same tree as before, the same comment
lines read as notes, the same text line by line, his notes as they were and every other now an AI's. Marking may join
an unmarked note to an AI's next to it — one note of the run, bound as the reader binds a run.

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
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from verso.ru.dsl.notes import PRAGMA, Note, read_notes
from verso.ru.notes.marks import mark, misspelled

_BOM = "\ufeff"
#: The longest note whose every run of lines is looked up in the list (`listed`): a longer one is not.
_SUB_RUNS = 80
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
    stat = path.stat()
    return _read(path, stat.st_mtime_ns, stat.st_size)


@cache
def _read(path: Path, _mtime: int, _size: int) -> frozenset[str]:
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
    """The researcher's (unmarked) notes his list does not hold; an empty one (a bare `#`) says nothing to hold."""
    return [n for n in notes if n["kind"] == "plain" and n["text"].strip() and note_hash(n["text"]) not in listed]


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
    list). Refused, the text left as it was, when a note holds a listed one and more (`listed`), or when the result
    does not prove itself (`lines`, `tree`, `notes`: see the module)."""
    bom = _BOM if source.startswith(_BOM) else ""
    text = source[len(bom):]
    before, _ = read_notes(text)
    todo = unlisted(before, keep)
    if not todo:
        return Marked(source, 0, 0)
    if keep and any(_holds_listed(n["text"], keep) for n in todo):
        return Marked(source, 0, 0, "listed")
    wanted: set[int] = set()
    for n in todo:
        wanted.update(range(n["lines"][0], n["lines"][1] + 1))
    lines = io.StringIO(text).readlines()       # split as tokenize splits, so its rows are these lines
    rewritten = 0
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type != tokenize.COMMENT or tok.start[0] not in wanted or PRAGMA.match(tok.string):
            continue
        row, col = tok.start
        old = tok.string.rstrip()
        new = mark(old)
        if new != old:
            line = lines[row - 1]
            lines[row - 1] = line[:col] + new + line[col + len(old):]
            rewritten += 1
    after = "".join(lines)
    why = _proof(text, after, before, todo)
    if why is not None:
        return Marked(source, 0, 0, why)
    return Marked(bom + after, len(todo), rewritten)


def _holds_listed(text: str, keep: Collection[str]) -> bool:
    """Whether a run of the note's lines, not all of them, is a note the list holds."""
    rows = text.split("\n")
    if len(rows) > _SUB_RUNS:
        return False
    return any(note_hash("\n".join(rows[i:j])) in keep
               for i in range(len(rows)) for j in range(i + 1, len(rows) + 1) if j - i < len(rows))


def _flat(notes: Iterable[Note]) -> list[str]:
    return [row for n in sorted(notes, key=lambda n: n["lines"]) for row in n["text"].split("\n")]


def _rows(notes: Iterable[Note]) -> set[int]:
    return {r for n in notes for r in range(n["lines"][0], n["lines"][1] + 1)}


def _proof(source: str, after: str, before: list[Note], todo: list[Note]) -> str | None:
    if after.count("\n") != source.count("\n"):
        return "lines"
    try:
        if ast.dump(ast.parse(after)) != ast.dump(ast.parse(source)):
            return "tree"
    except SyntaxError:
        return "tree"
    found = read_notes(after)[0]
    marked = {id(n) for n in todo}
    # The text line by line, a misspelled mark's put right on the lines marked; the same lines read as notes.
    want = _flat([{**n, "text": "\n".join(_fixed(r) for r in n["text"].split("\n"))} if id(n) in marked else n
                  for n in before])
    if _flat(found) != want or _rows(found) != _rows(before):
        return "notes"
    # His notes as they were; every line marked inside an AI's note (or an empty one, which says nothing: `#ai:`).
    def his(notes: Iterable[Note]) -> list[Note]:
        return [n for n in notes if n["kind"] == "plain" and n["text"].strip()]
    kept = Counter(note_hash(n["text"]) for n in his(before) if id(n) not in marked)
    if Counter(note_hash(n["text"]) for n in his(found)) != kept or _rows(his(found)) & _rows(todo):
        return "notes"
    return None


def _fixed(row: str) -> str:
    """A marked line's text: as it was, but past a mark written wrong (`AI:x` → `x`)."""
    wrong = misspelled("#" + row)       # `#` and the row are the comment, but for one space a misspelled mark has not
    return row if wrong is None else wrong
