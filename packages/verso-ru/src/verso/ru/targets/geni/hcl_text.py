"""The skeleton of a Terraform file's text: its comments blanked and its blocks' braces found, told from what a string,
a template (`"${join("/*", […])}"`) or a heredoc holds — enough to find a file's blocks without a parser."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

__all__ = ["Block", "Skeleton", "skeleton"]

_CODE = re.compile(r'(?P<comment>#[^\n]*|//[^\n]*|/\*(?:.*?\*/)?)'
                   r'|<<-?(?P<marker>[^\W\d][\w-]*)[^\S\n]*\n'
                   r'|(?P<quote>")|(?P<brace>[{}])', re.S)
_TEXT = re.compile(r'\\.|\$\$\{|%%\{|(?P<template>[$%]\{)|(?P<quote>")|(?P<line>\n)')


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
    quoted: list[int | None] = []             # inside a string: None for it, the braces open for a template in it
    began = at = 0                            # where the outermost string began
    unclosed: int | None = None
    while True:
        if quoted and quoted[-1] is None:
            m = _TEXT.search(text, at)
            if m is None or m["line"]:
                unclosed = began
                break
            if m["template"]:
                quoted.append(0)
            elif m["quote"]:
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
        elif m["marker"]:
            end = re.compile(rf"^[^\S\n]*{re.escape(m['marker'])}[^\S\n]*$", re.M).search(text, at)
            if end is None:
                unclosed = m.start()
                break
            at = end.end()
        elif m["quote"]:
            if not quoted:
                began = m.start()
            quoted.append(None)
        elif quoted:                          # a brace of a template
            depth = quoted[-1] or 0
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
