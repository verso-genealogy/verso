"""Whose a `#` note is: NTE001 (an unmarked note where the corpus marks an AI's) and NTE002 (a mark misspelled).

**NTE001** — hard, and on only where the workspace says `[notes] ai_marked = true`: there an AI's note is written
`# ai: …` (`verso.ru.notes.marks`), and an unmarked one is the researcher's only when his list holds it (`[notes]
researcher`, `verso notes accept`; `verso.ru.dsl.ai_notes`). A session that writes a note without the mark fails the
corpus's checks here. Hard, so no baseline can hold it: the corpus starts at zero (`verso notes mark-ai`), and the
only ways out are the mark and the researcher's list. Its params name no position — a note moved with its record is
no new finding.

**NTE002** — advisory, on every corpus: a comment that reads as the mark misspelled — `#ai:`, `# AI:`, `# ИИ:`,
`# ai :`, `# ai:text` — is a researcher's note to the reader, which is surely not what its writer meant. It reads the
raw comments, not the notes, so a misspelled mark over a line of code (`#ai: birth(3)`, which the notes reader takes
for commented-out code) is caught too.
"""
from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path
from typing import Any

from verso.ru.dsl.ai_notes import read_list, unlisted
from verso.ru.dsl.notes import read_notes
from verso.ru.linters.issue import Issue, as_dict, issue, line_text
from verso.ru.notes.marks import unmark

# `#`, blanks, «ai» or «ИИ» in any case, blanks, `:` — the mark, written right or not.
_LIKE_MARK = re.compile(r"#\s*(?:ai|ии)\s*:", re.IGNORECASE)  # i18n: content


def _corpus_marks() -> tuple[bool, Path | None]:
    """Whether the workspace marks an AI's notes, and the researcher's list; no workspace marks none."""
    from verso.core import workspace
    try:
        ws = workspace.current()
    except workspace.WorkspaceError:
        return False, None
    return ws.notes_ai_marked, ws.researcher_notes


def _unmarked(path: Path) -> list[Issue]:
    marked, listed = _corpus_marks()
    if not marked:
        return []
    notes, _ = read_notes(path.read_text(encoding="utf-8"))
    return [issue("NTE001", "unmarked", n["lines"][0], level="error") for n in unlisted(notes, read_list(listed))]


def _misspelled(path: Path) -> list[Issue]:
    out: list[Issue] = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline))
    except (tokenize.TokenError, SyntaxError):
        return out
    for tok in tokens:
        if tok.type != tokenize.COMMENT:
            continue
        found = _LIKE_MARK.match(tok.string)
        if found is not None and unmark(tok.string)[0] != "ai":
            written = found.group(0)
            out.append(issue("NTE002", "misspelled", tok.start[0], token=written, col=tok.start[1],
                             end_col=tok.start[1] + len(written), written=written))
    return out


def check_file(path: Path) -> list[str]:
    return [line_text(path, i) for i in _unmarked(path)]


def check_file_structured(path: Path) -> list[dict[str, Any]]:
    return [as_dict(i) for i in _unmarked(path)]


def check_file_advisory(path: Path) -> list[str]:
    return [line_text(path, i) for i in _misspelled(path)]


def check_file_advisory_structured(path: Path) -> list[dict[str, Any]]:
    return [as_dict(i) for i in _misspelled(path)]
