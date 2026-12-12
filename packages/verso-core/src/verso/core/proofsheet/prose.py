"""Prose of a proofsheet: escaped text with exactly two marks, `**bold**` and `` `code` ``."""
from __future__ import annotations

import html
import re

_CODE = re.compile(r"`([^`\n]+)`")
_BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)


def _marks(text: str) -> str:
    """Escape `text` and give its `**…**` the bold mark; the `code` spans take no other mark."""
    out: list[str] = []
    last = 0
    for m in _CODE.finditer(text):
        out.append(_BOLD.sub(r"<b>\1</b>", html.escape(text[last:m.start()], quote=True)))
        out.append(f"<code>{html.escape(m.group(1), quote=True)}</code>")
        last = m.end()
    out.append(_BOLD.sub(r"<b>\1</b>", html.escape(text[last:], quote=True)))
    return "".join(out)


def inline(text: str) -> str:
    """`text` on one line: escaped, with the two marks and no paragraph."""
    return _marks(text.strip())


def prose(text: str) -> str:
    """HTML of `text`: a blank line makes a paragraph; nothing but the two marks is markup."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text.replace("\r\n", "\n")) if p.strip()]
    return "".join(f"<p>{_marks(p)}</p>" for p in paragraphs)
