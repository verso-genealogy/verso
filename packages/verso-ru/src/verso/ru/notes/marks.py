"""Whose a `#` note of a DSL file is: an AI's, marked `# ai:`, or the researcher's, unmarked.

A line `# ai: Фамилия отца смазана` — the `#`, one space, the mark `ai:`, then one space and the
text, or the mark alone for an empty line — is an AI's. Every other `#` line is the researcher's.
The mark is exact: `#ai:`, `# AI:`, `# ИИ:`, `# ai :` are the researcher's text, which dsllint
NTE002 points at. Every reader of the DSL's comments (`verso.ru.dsl.notes`, `verso.ru.dsl.source`,
`verso.ru.notes.stale_notes`) takes a comment's `#` off here, so none shows an AI's note as «ai: …».
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Literal

NoteKind = Literal["ai", "plain"]

#: The mark of an AI's note, right after the `#` and one space.
AI_MARK = "ai:"
_MARKED = "# " + AI_MARK
#: `#`, blanks, «ai» or «ИИ» in any case, blanks, `:` — the mark, written right or not (dsllint NTE002 reads it).
LIKE_MARK = re.compile(r"#\s*(?:ai|ии)\s*:", re.IGNORECASE)  # i18n: content


def unmark(comment: str) -> tuple[NoteKind, str]:
    """A `#` comment's kind and text: `# ai: Фамилия смазана` → `("ai", "Фамилия смазана")`,
    `# ai:` → `("ai", "")`, `# Сверено` → `("plain", "Сверено")`. The text is the comment with the
    `#` and the mark taken off, then one space: an indent past it stays (a Markdown list's)."""
    if comment.startswith(_MARKED) and (len(comment) == len(_MARKED) or comment[len(_MARKED)] == " "):
        return "ai", comment[len(_MARKED):].removeprefix(" ")
    return "plain", comment.removeprefix("#").removeprefix(" ")


def line_text(comment: str) -> tuple[NoteKind, str]:
    """A comment as the line readers (`verso.ru.dsl.source`, `verso.ru.notes.stale_notes`) give it: its kind, and the
    text stripped — every `#` of an unmarked one taken off, as they always took them (`## Книга` → `Книга`).

    >>> line_text("## Метрическая книга"), line_text("# ai:   отец")
    (('plain', 'Метрическая книга'), ('ai', 'отец'))
    """
    kind, text = unmark(comment)
    return kind, (text if kind == "ai" else comment.lstrip("#")).strip()


def misspelled(comment: str) -> str | None:
    """The text after a mark written wrong — `# ai:x`, `#ai: x`, `# AI: x`, `# ИИ: x` → `x` — or None: a comment
    that is no misspelled mark (the mark itself, or no mark at all)."""
    found = LIKE_MARK.match(comment)
    if found is None or unmark(comment)[0] == "ai":
        return None
    return comment[found.end():].removeprefix(" ")


def mark(comment: str) -> str:
    """A comment token written as an AI's: `# Фамилия` → `# ai: Фамилия`, a bare `#` → `# ai:` (no
    space after it), a marked one as it is, a misspelled mark put right (`# AI:x` → `# ai: x`). `unmark` gives the same
    text back, the misspelled mark's text past it.

    >>> mark("#   - отец")
    '# ai:   - отец'
    >>> unmark(mark("#   - отец")) == ("ai", unmark("#   - отец")[1])
    True
    >>> mark("# AI:смазано"), mark("#ai:")
    ('# ai: смазано', '# ai:')
    """
    kind, text = unmark(comment)
    if kind == "ai":
        return comment
    wrong = misspelled(comment)
    if wrong is not None:
        text = wrong
    return _MARKED + (" " + text if text else "")


def run_kinds(comments: Sequence[str]) -> list[NoteKind]:
    """The kind of each line of a run of whole-line `#` comments on consecutive lines: a line's own, but an empty line
    (`#`, `# ai:`, blanks) takes the kind of the non-empty line above it in the run — of the one below at the run's top —
    and a run of empty lines alone is the researcher's. The readers cut a run where this changes.

    >>> run_kinds(["# ai: Первая", "#", "# ai: вторая", "# своя", "# ai:"])
    ['ai', 'ai', 'ai', 'plain', 'plain']
    """
    own: list[NoteKind | None] = []
    for c in comments:
        kind, text = unmark(c)
        own.append(kind if text.strip() else None)
    known: list[NoteKind] = [k for k in own if k is not None]
    last: NoteKind = known[0] if known else "plain"
    out: list[NoteKind] = []
    for k in own:
        last = k if k is not None else last
        out.append(last)
    return out
