"""An album's marking: which pages each of its frames holds, as its stanza of `scans.toml` keeps it.

A marked album lists its frames in their order, one line each, keyed by the frame's file name and size — never by a
page, so a page that moves leaves the line where it is:

```toml
[album."Births 1890"]
checked = true          # a person went through the ribbon and said it is right
selective = true        # frames were shot here and there: a jump between anchors is expected
marking = [
  { file = "IMG_0001.jpg", size = 2480133, kind = "none", pages = [] },
  { file = "IMG_0002.jpg", size = 2511020, anchor = "8", pages = ["7ob", "8"] },
  { file = "IMG_0003.jpg", size = 2500111, pages = ["8ob", "9"] },
  { file = "IMG_0004.jpg", size = 2493310, kind = "repeat", pages = [] },
  { file = "IMG_0005.jpg", size = 2490087, kind = "page", manual = ["88ob"], turn = 180, pages = ["88ob"] },
  { file = "IMG_0006.jpg", size = 2470001 },
]
```

(`ob` above stands for the plugin's word for a verso.) A frame's keys are the person's decisions and the count's
answer:

- `kind`: what the frame holds — `spread` (two pages), `page` (one), `none` (not a leaf: a cover, a blank, an
  inventory) or `repeat` (a second shot of a frame before it, `of`, else the one just before: not counted). Absent,
  the frame's shape decides.
- `anchor`: the leaf the frame is counted from — on a spread the number in the corner of its right page, on a page
  its leaf and side.
- `manual`: the frame's pages typed outright, uncounted (a reverse binding).
- `turn`: degrees counter-clockwise on top of the file's own tag; it replaces the album's `rotate` for this frame.
- `pages`: the frame's pages as the count resolved them, left to right — what every reader of the album takes. A frame
  without `pages` is not marked yet: no anchor reaches it; it is read by its place («frame N»).

The plugin reads the labels (`verso.ru.scans.pages`): this module keeps them as written, lower case, without spaces
and leading zeros, as `single` does. Pure: no Pillow, no TOML parser beyond what the caller read.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property

__all__ = ["KEYS", "KINDS", "TURNS", "MarkedFrame", "Marking", "Problem", "label", "problems", "read", "render",
           "render_frame", "same_file"]

KINDS = ("spread", "page", "none", "repeat")
TURNS = (0, 90, 180, 270)
# A frame's keys, in the order a line writes them.
KEYS = ("file", "size", "kind", "anchor", "manual", "of", "turn", "pages")

_ZEROS = re.compile(r"^0+(?=\d)")
_SPACE = re.compile(r"\s+")


def same_file(name: str) -> str:
    """A file's name as the marking compares it: NFC. A Mac's disk may give «й» decomposed where the App wrote it
    whole, and the two are one file."""
    return unicodedata.normalize("NFC", name)


def label(raw: str) -> str:
    """A page's label as the marking keeps it: lower case, no space, no leading zero («090 Ob» is 90ob)."""
    return _ZEROS.sub("", _SPACE.sub("", raw).lower())


@dataclass(frozen=True)
class MarkedFrame:
    """One frame of a marked album: its file, the person's decisions, and the pages the count resolved."""
    file: str
    size: int | None = None
    kind: str = ""
    anchor: str = ""
    manual: tuple[str, ...] = ()
    of: str = ""
    turn: int | None = None
    # None: not marked yet (no `pages` key); () — a frame holding no page (`none`, `repeat`).
    pages: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Problem:
    """What does not read in a stanza's marking. `index` is the entry's place in `marking` (from 1; 0 for the
    stanza's own keys), `key` the key at fault, `code` what is wrong with it:

    `not_a_list` (`marking` is no list), `not_a_table` (an entry is no inline table), `no_file`, `twice` (a file listed
    again: the later entry is dropped), `unknown_key`, `bad_value` (a value of the wrong kind or out of range: dropped),
    `unused` (an `anchor` or `manual` on a frame that holds no page, `of` on one that repeats nothing), `of_unknown`
    (`of` names no frame listed before it).
    """
    index: int
    key: str
    code: str
    file: str = ""


@dataclass(frozen=True)
class Marking:
    """A marked album's frames in their order, and the album's two switches. `problems`: what `read` dropped from
    the stanza (`problems`), kept for whoever shows the album; it is not part of what the marking is."""
    frames: tuple[MarkedFrame, ...] = ()
    checked: bool = False
    selective: bool = False
    problems: tuple[Problem, ...] = field(default=(), compare=False)

    @cached_property
    def _by_file(self) -> dict[str, MarkedFrame]:
        return {same_file(f.file): f for f in reversed(self.frames)}

    def frame(self, file: str) -> MarkedFrame | None:
        """The entry of the frame `file` (`same_file`), or None."""
        return self._by_file.get(same_file(file))


def _labels(raw: object) -> tuple[str, ...] | None:
    if not isinstance(raw, list) or not all(isinstance(item, str) and label(item) for item in raw):
        return None
    return tuple(label(item) for item in raw)


def _entry(index: int, raw: object, seen: set[str], found: list[Problem]) -> MarkedFrame | None:
    """One entry of `marking`, its bad values dropped and each named in `found`; None for one that names no frame."""
    if not isinstance(raw, dict):
        found.append(Problem(index, "", "not_a_table"))
        return None
    file = raw.get("file")
    if not isinstance(file, str) or not file.strip():
        found.append(Problem(index, "file", "no_file"))
        return None
    if same_file(file) in seen:
        found.append(Problem(index, "file", "twice", file))
        return None
    seen.add(same_file(file))

    def bad(key: str) -> None:
        found.append(Problem(index, key, "bad_value", file))

    found.extend(Problem(index, str(key), "unknown_key", file) for key in raw if key not in KEYS)
    size = raw.get("size")
    if size is not None and (isinstance(size, bool) or not isinstance(size, int) or size < 0):
        bad("size")
        size = None
    kind = raw.get("kind", "")
    if kind not in ("", *KINDS):
        bad("kind")
        kind = ""
    anchor = raw.get("anchor", "")
    if not isinstance(anchor, str):
        bad("anchor")
        anchor = ""
    manual = _labels(raw.get("manual", []))
    if manual is None or len(manual) > 2:
        bad("manual")
        manual = ()
    of = raw.get("of", "")
    if not isinstance(of, str):
        bad("of")
        of = ""
    turn = raw.get("turn")
    if turn is not None and (isinstance(turn, bool) or not isinstance(turn, int) or turn % 360 not in TURNS):
        bad("turn")
        turn = None
    pages = _labels(raw["pages"]) if "pages" in raw else None
    if "pages" in raw and (pages is None or len(pages) > 2):
        bad("pages")
        pages = None
    if kind in ("none", "repeat"):
        found.extend(Problem(index, key, "unused", file) for key in ("anchor", "manual") if raw.get(key))
        if pages:
            found.append(Problem(index, "pages", "unused", file))
    if kind == "page" and (len(manual) > 1 or (pages is not None and len(pages) > 1)):
        found.append(Problem(index, "pages" if pages is not None and len(pages) > 1 else "manual", "bad_value", file))
    if of and kind != "repeat":
        found.append(Problem(index, "of", "unused", file))
    return MarkedFrame(file=file, size=size, kind=kind, anchor=label(anchor), manual=manual, of=of,
                       turn=turn % 360 if turn is not None else None, pages=pages)


def _read(body: Mapping[str, object]) -> tuple[Marking | None, list[Problem]]:
    found: list[Problem] = []
    switches = {}
    for key in ("checked", "selective"):
        value = body.get(key, False)
        if not isinstance(value, bool):
            found.append(Problem(0, key, "bad_value"))
            value = False
        switches[key] = value
    if "marking" not in body:
        return None, found
    raw = body["marking"]
    if not isinstance(raw, list):
        # Not a marking at all: the album is read as if it had none, and says why.
        found.append(Problem(0, "marking", "not_a_list"))
        return None, found
    seen: set[str] = set()
    frames: list[MarkedFrame] = []
    for index, item in enumerate(raw, 1):
        frame = _entry(index, item, seen, found)
        if frame is None:
            continue
        if frame.of and frame.kind == "repeat" and same_file(frame.of) not in {same_file(f.file) for f in frames}:
            found.append(Problem(index, "of", "of_unknown", frame.file))
            frame = MarkedFrame(frame.file, frame.size, frame.kind, frame.anchor, frame.manual, "", frame.turn,
                                frame.pages)
        frames.append(frame)
    return Marking(frames=tuple(frames), checked=switches["checked"], selective=switches["selective"],
                   problems=tuple(found)), found


def read(body: Mapping[str, object]) -> Marking | None:
    """The marking of the album whose stanza is `body` (its TOML table); None when it has no `marking` key. A value
    that does not read is dropped — an entry that names no file, or a file again, whole — and `problems` says which:
    a typo must not stop the album from answering."""
    return _read(body)[0]


def problems(body: Mapping[str, object]) -> tuple[Problem, ...]:
    """What `read` dropped from the stanza `body`, in the file's order."""
    return tuple(_read(body)[1])


def _quote(text: str) -> str:
    """A TOML basic string: JSON's escapes are TOML's, and DEL, which JSON leaves bare and TOML refuses, escaped."""
    return json.dumps(text, ensure_ascii=False).replace("\x7f", "\\u007f")


def _list(labels: Sequence[str]) -> str:
    return "[" + ", ".join(_quote(item) for item in labels) + "]"


def render_frame(frame: MarkedFrame) -> str:
    """The frame's line in `marking`: an inline table, its keys in `KEYS`' order, a default left out."""
    parts = [f"file = {_quote(frame.file)}"]
    if frame.size is not None:
        parts.append(f"size = {frame.size}")
    if frame.kind:
        parts.append(f"kind = {_quote(frame.kind)}")
    if frame.anchor:
        parts.append(f"anchor = {_quote(frame.anchor)}")
    if frame.manual:
        parts.append(f"manual = {_list(frame.manual)}")
    if frame.of:
        parts.append(f"of = {_quote(frame.of)}")
    if frame.turn is not None:
        parts.append(f"turn = {frame.turn}")
    if frame.pages is not None:
        parts.append(f"pages = {_list(frame.pages)}")
    return "{ " + ", ".join(parts) + " }"


def render(marking: Marking) -> list[str]:
    """The stanza's lines of `marking`: the switches that are on, then `marking = [`, a line a frame, `]`. `read`
    gives `marking` back from them."""
    lines = [f"{key} = true" for key, on in (("checked", marking.checked), ("selective", marking.selective)) if on]
    lines.append("marking = [")
    lines.extend(f"  {render_frame(frame)}," for frame in marking.frames)
    lines.append("]")
    return lines
