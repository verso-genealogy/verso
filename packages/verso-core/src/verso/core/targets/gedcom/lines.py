"""GEDCOM lines and their text rules, shared by both writers."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

Standard = Literal["5.5.1", "7"]

#: 5.5.1: a line is at most 255 characters with its terminator, so 254 from the level to the last character.
LIMIT_551 = 254
_CONTROLS = re.compile("[\x00-\x09\x0b-\x1f]")


@dataclass
class _Line:
    level: int
    tag: str
    value: str
    xref: str
    raw: bool


@dataclass
class Lines:
    _items: list[_Line] = field(default_factory=list)

    def add(self, level: int, tag: str, value: str = "", *, xref: str = "", raw: bool = False) -> None:
        """Append a line. `raw` = the value is syntax (a pointer, a 5.5.1 date escape), not text:
        it is neither escaped nor split."""
        self._items.append(_Line(level, tag, value, xref, raw))

    def __len__(self) -> int:
        return len(self._items)

    def render(self, standard: Standard) -> str:
        out: list[str] = []
        for ln in self._items:
            head = f"{ln.level} " + (f"{ln.xref} " if ln.xref else "") + ln.tag
            if ln.raw:
                out.append(head + (f" {ln.value}" if ln.value else ""))
                continue
            text = _CONTROLS.sub("�", ln.value.replace("\r\n", "\n").replace("\r", "\n"))
            for n, part in enumerate(text.split("\n")):
                lead = head if n == 0 else f"{ln.level + 1} CONT"
                out.extend(_physical(lead, part, ln.level + 1, standard))
        return "".join(x + "\n" for x in out)


def _physical(lead: str, text: str, sub_level: int, standard: Standard) -> list[str]:
    if standard == "7":
        if text.startswith("@"):
            text = "@" + text
        return [lead + (f" {text}" if text else "")]
    units = ["@@" if c == "@" else c for c in text]
    result: list[str] = []
    prefix = lead + " "
    pos = 0
    while True:
        room = LIMIT_551 - len(prefix)
        taken, width = 0, 0
        while pos + taken < len(units) and width + len(units[pos + taken]) <= room:
            width += len(units[pos + taken])
            taken += 1
        end = pos + taken
        if end < len(units):
            end = _split(units, pos, end)
        chunk = "".join(units[pos:end])
        result.append(prefix + chunk if chunk else prefix.rstrip(" "))
        pos = end
        if pos >= len(units):
            break
        prefix = f"{sub_level} CONC "
    return result


def _split(units: list[str], pos: int, end: int) -> int:
    """Where a line full at `end` is cut: the last point with no space on either side of it — a reader trims a
    space that ends a line and may drop one that begins a `CONC`. Text with no such point (spaces between single
    letters) is cut where it is full."""
    for at in range(end, pos, -1):
        if units[at - 1] != " " and units[at] != " ":
            return at
    return end
