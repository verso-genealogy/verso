"""Whose a `#` note of a DSL file is: an AI's, marked `# ai:`, or the researcher's, unmarked.

A line `# ai: Фамилия отца смазана` — the `#`, one space, the mark `ai:`, then one space and the
text, or the mark alone for an empty line — is an AI's. Every other `#` line is the researcher's.
The mark is exact: `#ai:`, `# AI:`, `# ИИ:`, `# ai :` are the researcher's text, which dsllint
NTE002 points at. Every reader of the DSL's comments (`verso.ru.dsl.notes`, `verso.ru.dsl.source`,
`verso.ru.notes.stale_notes`) takes a comment's `#` off here, so none shows an AI's note as «ai: …».
"""
from __future__ import annotations

from typing import Literal

NoteKind = Literal["ai", "plain"]

#: The mark of an AI's note, right after the `#` and one space.
AI_MARK = "ai:"
_MARKED = "# " + AI_MARK


def unmark(comment: str) -> tuple[NoteKind, str]:
    """A `#` comment's kind and text: `# ai: Фамилия смазана` → `("ai", "Фамилия смазана")`,
    `# ai:` → `("ai", "")`, `# Сверено` → `("plain", "Сверено")`. The text is the comment with the
    `#` and the mark taken off, then one space: an indent past it stays (a Markdown list's)."""
    if comment.startswith(_MARKED) and (len(comment) == len(_MARKED) or comment[len(_MARKED)] == " "):
        return "ai", comment[len(_MARKED):].removeprefix(" ")
    return "plain", comment.removeprefix("#").removeprefix(" ")


def mark(comment: str) -> str:
    """A comment token written as an AI's: `# Фамилия` → `# ai: Фамилия`, a bare `#` → `# ai:` (no
    space after it), a marked one as it is. `unmark` gives the same text back.

    >>> mark("#   - отец")
    '# ai:   - отец'
    >>> unmark(mark("#   - отец")) == ("ai", unmark("#   - отец")[1])
    True
    """
    kind, text = unmark(comment)
    if kind == "ai":
        return comment
    return _MARKED + (" " + text if text else "")
