"""The skeleton of a Terraform file's text: its comments blanked and its blocks' braces found, told from what a string,
a template (`"${join("/*", […])}"`) or a heredoc holds — enough to find a file's blocks without a parser."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

__all__ = ["IDENTIFIER", "Block", "Skeleton", "skeleton"]

#: An HCL identifier, as `verso.core.targets.geni.address` reads a label: its letters with the marks that join them.
IDENTIFIER = r"[^\W\d](?:[A-Za-z0-9_-]|[^\x00-\x7f\s])*"

_CODE = re.compile(r'(?P<comment>#[^\n]*|//[^\n]*|/\*(?:.*?\*/)?)'
                   rf'|<<-?(?P<marker>{IDENTIFIER})[^\S\n]*\n'
                   r'|(?P<quote>")|(?P<brace>[{}])', re.S)
_TEXT = re.compile(r'\\.|\$\$\{|%%\{|(?P<template>[$%]\{)|(?P<end>")|(?P<line>\n)')


def _heredoc(marker: str) -> re.Pattern[str]:
    """`_TEXT` of a heredoc: it has no escape but the templates', and ends at a line of its marker alone."""
    return re.compile(rf"\$\$\{{|%%\{{|(?P<template>[$%]\{{)|(?P<end>^[^\S\n]*{re.escape(marker)}[^\S\n]*$)|(?P<line>(?!))",
                      re.M)


@dataclass
class Block:
    """A `{ … }` of the file: where it opens and closes (the braces' own offsets), and those directly inside it."""
    start: int
    end: int = -1
    inner: list[Block] = field(default_factory=list["Block"])


@dataclass
class Skeleton:
    """`text`, its comments blanked, a character for a character; its outermost `blocks`; `unclosed`, where the first
    comment, string, heredoc or block never closed begins (Terraform reads no such file), None when all are."""
    text: str
    blocks: list[Block]
    unclosed: int | None = None


def skeleton(text: str) -> Skeleton:
    comments: list[tuple[int, int]] = []
    blocks: list[Block] = []
    opened: list[Block] = []                  # the file's blocks open here
    # Inside a string or a heredoc, outermost first: how its text ends or opens a template; of a template, the braces
    # open in it.
    quoted: list[re.Pattern[str] | int] = []
    began = at = 0                            # where the outermost of them began
    unclosed: int | None = None
    while True:
        if quoted and isinstance(inside := quoted[-1], re.Pattern):
            m = inside.search(text, at)
            if m is None or m["line"]:
                unclosed = began
                break
            if m["template"]:
                quoted.append(0)
            elif m["end"]:
                quoted.pop()
            at = m.end()
            continue
        m = _CODE.search(text, at)
        if m is None:
            unclosed = began if quoted else opened[0].start if opened else None
            break
        at = m.end()
        if m["comment"]:
            if m["comment"] == "/*":
                unclosed = m.start()
                break
            if not quoted:
                comments.append(m.span())
        elif m["marker"] or m["quote"]:
            if not quoted:
                began = m.start()
            quoted.append(_heredoc(m["marker"]) if m["marker"] else _TEXT)
        elif quoted and isinstance(depth := quoted[-1], int):      # a brace of a template
            if m["brace"] == "{":
                quoted[-1] = depth + 1
            elif depth:
                quoted[-1] = depth - 1
            else:
                quoted.pop()
        elif m["brace"] == "{":
            block = Block(m.start())
            (opened[-1].inner if opened else blocks).append(block)
            opened.append(block)
        elif opened:
            opened.pop().end = m.start()
    out: list[str] = []
    done = 0
    for start, end in comments:
        out += [text[done:start], " " * (end - start)]
        done = end
    return Skeleton("".join([*out, text[done:]]), [b for b in blocks if b.end >= 0], unclosed)
