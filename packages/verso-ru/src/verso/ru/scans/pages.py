"""An album's pages: the one calculation every reader of an album asks — `verso scans`, the review App and its
reader — so that they never disagree on which page a frame holds.

An album knows its pages one of three ways, in this order:

1. **its marking** (`marking` in its stanza, `verso.core.scans.marking`): the pages a person and the count gave each
   frame, in the album's order; a frame the marking does not list yet (`new`) or does not mark is read by its place;
2. **its frames' names** (`folio.parse_album`): `<кадр>_<лист>`, a spread's two leaves — and an archive's own
   `л.069об-070`, where the album has no stanza yet: one that has is read as it always was, by position, until it
   is marked, so the windows and turns hung on its «кадрN» stay where they are; under `frames = "spread"` a frame
   named by one leaf holds the facing side too, unless `single` names it or it stands up (`standing`); under
   `scan_folio` the scan numbers are relabelled by leaf (`renumber_scans`);
3. **their place** (`folio.frame_pages`): «кадрN» in the order of the files' names, when no name reads.

`count` turns a person's decisions — what a frame holds, the leaf it shows, pages typed outright — and the frames'
shapes into the pages each frame holds, from the anchors forward and back; `marked` writes them into the marking.
Pure: the shapes and the standing frames are the caller's, read from wherever its frames are.
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Protocol

from verso.core.scans.image import IMAGE_SUFFIXES
from verso.core.scans.marking import MarkedFrame, Marking, same_file
from verso.ru.scans.folio import (Page, expand_spreads, frame_pages, leaf_page, parse_album, parse_frame,
                                  renumber_scans)

__all__ = ["AlbumPages", "AlbumStanza", "Counted", "Frame", "album_pages", "bare_numbers", "count", "marked"]

_SUFFIXES = frozenset(IMAGE_SUFFIXES)


class AlbumStanza(Protocol):
    """What the calculation reads of an album's stanza: verso-core's `Stanza`, or a reader's own of the same keys."""

    @property
    def frames(self) -> str: ...

    @property
    def single(self) -> Collection[str]: ...

    @property
    def rotate(self) -> int: ...

    @property
    def rotate_frames(self) -> Sequence[tuple[str, int]]: ...

    @property
    def scan_folio(self) -> tuple[int, str] | None: ...

    @property
    def marking(self) -> Marking | None: ...


@dataclass(frozen=True)
class Frame:
    """One frame of an album, in the album's order (`index`, from 1).

    `pages`: what the frame holds, left to right — two for a spread, one for a page, one «кадрN» for a frame that
    holds no leaf or is not marked yet; none for a repeat, and none for a frame whose name does not read in an album
    read by its names (it is listed, unmarked, and has no label). `source`: `marking`, `names`, `position`, or "" —
    not marked. `kind`: `spread`, `page`, `none`, `repeat`, or "" when nothing says. `repeats`: the file a repeat
    repeats. `replaced`: the file's size is not the one the marking keeps.
    """
    name: str
    index: int
    pages: tuple[Page, ...]
    source: str
    kind: str = ""
    repeats: str = ""
    replaced: bool = False


@dataclass(frozen=True)
class AlbumPages:
    """An album's frames in its order and its pages in reading order.

    `by_position`: no name reads and there is no marking — every page is «кадрN», which verifies nothing.
    `marked`: the pages are the marking's; `checked`: a person said the marking is right. `spreads`: the album's
    frames hold spreads (`frames = "spread"`, or a spread among its marked frames). `new`: frames on disk that the
    marking does not list; `missing`: files the marking lists that are not on disk; `twice`: labels two marked frames
    both hold.
    """
    frames: tuple[Frame, ...]
    pages: tuple[Page, ...]
    by_position: bool = False
    marked: bool = False
    checked: bool = False
    spreads: bool = False
    new: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    twice: tuple[str, ...] = ()

    @property
    def unmarked(self) -> tuple[str, ...]:
        """The frames no name and no marking gives a page, in the album's order: read by their place, or not at all."""
        return tuple(f.name for f in self.frames if f.source in ("", "position"))

    @property
    def replaced(self) -> tuple[str, ...]:
        """The frames whose file is not the one the marking was made on: its size changed."""
        return tuple(f.name for f in self.frames if f.replaced)

    def frame_of(self, label: str) -> Frame | None:
        """The frame holding the page `label`, or None."""
        return next((f for f in self.frames if any(p.label == label for p in f.pages)), None)


def _sizes(files: Iterable[str] | Mapping[str, int | None]) -> dict[str, int | None]:
    """The album's frames, by name: its images alone — a `scans.toml` or a note beside them is no frame."""
    sizes = dict(files) if isinstance(files, Mapping) else dict.fromkeys(files)
    return {name: size for name, size in sizes.items() if f".{name.rpartition('.')[2].lower()}" in _SUFFIXES}


def _bare(name: str) -> bool:
    stem, dot, suffix = name.rpartition(".")
    return bool(dot) and f".{suffix.lower()}" in _SUFFIXES and stem.isdigit()


def bare_numbers(names: Iterable[str]) -> bool:
    """Whether every frame of an album is named by a bare number (`0001.jpg`): a scan counter, or a leaf's number —
    only a person can tell. The library reads them as leaves; an album's intake may ask."""
    names = list(names)
    return bool(names) and all(_bare(name) for name in names)


def _one_page(single: Collection[str], standing: Callable[[Page], bool] | None) -> Callable[[Page], bool]:
    declared = frozenset(single)
    return lambda page: page.label in declared or (standing is not None and standing(page))


def _by_position(sizes: Mapping[str, int | None]) -> AlbumPages:
    pages = frame_pages(sizes)
    return AlbumPages(frames=tuple(Frame(p.name, p.frame, (p,), "position") for p in pages), pages=tuple(pages),
                      by_position=True)


def _held_kind(held: Sequence[Page]) -> str:
    if len(held) == 2:
        return "spread"
    return "page" if held and held[0].is_folio else "none"


def _by_names(sizes: Mapping[str, int | None], album: AlbumStanza | None,
              standing: Callable[[Page], bool] | None, numbers_are_leaves: bool, archive: bool) -> AlbumPages:
    names = sorted(sizes)
    read = names if numbers_are_leaves else [n for n in names if not _bare(n)]
    pages, bad = parse_album(read, archive=archive)
    bad = sorted({*bad, *(n for n in names if n not in read)})
    spreads = album is not None and album.frames == "spread"
    if spreads and album is not None:
        pages = expand_spreads(pages, _one_page(album.single, standing))
    if album is not None and album.scan_folio is not None:
        try:
            pages = renumber_scans(pages, *album.scan_folio)
        except ValueError:      # a first leaf that names no leaf: the names are taken as they say
            pass
    if archive and not spreads:
        # An album of the archives' spreads (`л.069об-070`) is checked as one, as `frames = "spread"` is.
        spreads = any(p.half for p in pages if not parse_frame(p.name))
    if not pages:
        return _by_position(sizes)
    held: dict[str, list[Page]] = {}
    for page in pages:
        held.setdefault(page.name, []).append(page)
    # Every frame read: the album is in its pages' order, as it has always been. One that does not read has no place
    # among them, so the album is in its files' order, as one read by position is.
    order = names if bad else list(held)
    frames = tuple(Frame(name, index, tuple(held.get(name, ())), "names" if name in held else "",
                         _held_kind(held[name]) if name in held else "")
                   for index, name in enumerate(order, 1))
    return AlbumPages(frames=frames, pages=tuple(pages), spreads=spreads)


def _on_disk(sizes: Mapping[str, int | None], marking: Marking) -> tuple[list[str], list[str]]:
    """(the marked frames on disk in the marking's order, by their names on disk; those it does not list, by name)."""
    disk = {same_file(name): name for name in sizes}
    listed = [disk[same_file(f.file)] for f in marking.frames if same_file(f.file) in disk]
    return listed, sorted(name for name in sizes if marking.frame(name) is None)


def _by_marking(sizes: Mapping[str, int | None], marking: Marking) -> AlbumPages:
    listed, new = _on_disk(sizes, marking)
    order = listed + new
    frames: list[Frame] = []
    for index, name in enumerate(order, 1):
        entry = marking.frame(name)
        size = sizes[name]
        replaced = entry is not None and entry.size is not None and size is not None and entry.size != size
        by_place = (Page(0, "", False, index, name),)
        if entry is None:
            frames.append(Frame(name, index, by_place, "", replaced=replaced))
        elif entry.kind == "repeat":
            repeats = next((n for n in order if entry.of and same_file(n) == same_file(entry.of)), entry.of) \
                if entry.of else (order[index - 2] if index > 1 else "")
            frames.append(Frame(name, index, (), "marking", "repeat", repeats, replaced))
        elif entry.kind == "none" or entry.pages == ():
            frames.append(Frame(name, index, by_place, "marking", "none", replaced=replaced))
        else:
            labels = entry.pages or ()
            halves = ("L", "R") if len(labels) == 2 else ("",)
            held = [leaf_page(label, frame=index, name=name, half=half)
                    for label, half in zip(labels, halves, strict=False)]
            if labels and all(page is not None for page in held):
                pages = tuple(page for page in held if page is not None)
                frames.append(Frame(name, index, pages, "marking", "spread" if len(pages) == 2 else "page",
                                    replaced=replaced))
            else:       # not counted yet, or a label that names no leaf: read by its place until it is
                frames.append(Frame(name, index, by_place, "", entry.kind, replaced=replaced))
    pages = sorted(page for frame in frames for page in frame.pages)
    seen: dict[str, int] = {}
    for page in pages:
        if page.is_folio:
            seen[page.label] = seen.get(page.label, 0) + 1
    return AlbumPages(frames=tuple(frames), pages=tuple(pages), marked=True, checked=marking.checked,
                      spreads=any(f.kind == "spread" for f in frames), new=tuple(new),
                      missing=tuple(f.file for f in marking.frames
                                    if same_file(f.file) not in {same_file(n) for n in sizes}),
                      twice=tuple(label for label, times in seen.items() if times > 1))


def album_pages(files: Iterable[str] | Mapping[str, int | None], album: AlbumStanza | None = None, *,
                standing: Callable[[Page], bool] | None = None, force_frames: bool = False,
                numbers_are_leaves: bool = True, archive: bool | None = None) -> AlbumPages:
    """The pages of the album whose frames are `files` — their names, or their names and sizes in bytes (a size
    tells a file replaced since the marking) — as its stanza `album` says to read them.

    `standing`: under `frames = "spread"`, which frames stand up as one page — the caller reads the shapes, from
    wherever its frames are (`album.standing_frames` on disk). `force_frames`: number every frame by its place,
    whatever its name or the marking says. `numbers_are_leaves`: False when a person said the bare numbers of the
    names (`0001.jpg`) count scans, not leaves — they give no page then. `archive`: read the archives' own names
    (`folio.parse_frame`); None — where the album has no stanza.
    """
    sizes = _sizes(files)
    if force_frames:
        return _by_position(sizes)
    if album is not None and album.marking is not None:
        return _by_marking(sizes, album.marking)
    return _by_names(sizes, album, standing, numbers_are_leaves, album is None if archive is None else archive)


# The count.

Side = tuple[int, str, bool]       # a leaf's number, its letter, whether the side is its об


def _side(label: str) -> Side | None:
    page = leaf_page(label, frame=0, name="")
    return page.key if page is not None else None


def _label(side: Side) -> str:
    return Page(side[0], side[1], side[2], 0, "").label


def _after(side: Side) -> Side:
    """The side after this one: a recto's об, an об's next leaf's recto — the plain one: a count never invents a
    letter, so the leaf after 46а is 47."""
    number, letter, verso = side
    return (number + 1, "", False) if verso else (number, letter, True)


def _before(side: Side) -> Side | None:
    """The side before this one; None before лист 1. The leaf before a lettered one is its plain one (46 before
    46а), before a plain one the plain one before it."""
    number, letter, verso = side
    if verso:
        return (number, letter, False)
    if letter:
        return (number, "", True)
    return (number - 1, "", True) if number > 1 else None


@dataclass(frozen=True)
class Counted:
    """What the count gives a frame: its `kind`, its `pages` left to right (None: no anchor reaches it — it stays
    «кадрN»; () for a frame that holds no leaf), and where they come from (`source`): `manual` (typed outright),
    `anchor`, `names` (the file's name), `counted` (from the frame before or after), or "" (`none`, `repeat`, or not
    reached).

    `hints` say what a person may want to look at, and decide nothing: `shape` — nothing said what the frame holds,
    so it is taken as the album's frames are (`frames`); `recto` — a spread that would begin on a recto; `jump` — the
    frame's pages do not follow the frame counted before it (expected in a `selective` album, and not said there);
    `twice` — another frame holds one of its pages too; `label` — its anchor or a page typed outright names no leaf
    (`обложка`), or a spread is anchored on лист 1 (its left page is the cover's inside): the frame is not counted,
    and the count does not pass through it.
    """
    file: str
    kind: str
    pages: tuple[str, ...] | None
    source: str = ""
    hints: tuple[str, ...] = ()


def _shape_kind(shape: Callable[[str], tuple[int, int] | None] | None, file: str, turn: int) -> str:
    size = shape(file) if shape is not None else None
    if size is None:
        return ""
    width, height = size
    if turn % 180 == 90:
        width, height = height, width
    if width == height:
        return ""
    return "spread" if width > height else "page"


@dataclass
class _Slot:
    file: str
    kind: str
    pages: tuple[str, ...] | None = None
    source: str = ""
    hints: list[str] | None = None
    # A person's word the count cannot read (`label`): the frame is not counted, and nothing is counted through it.
    stuck: bool = False

    def hint(self, word: str) -> None:
        self.hints = [*(self.hints or []), word] if word not in (self.hints or []) else self.hints


def _ordered(sizes: Mapping[str, int | None], album: AlbumStanza | None,
             guessed: AlbumPages) -> list[str]:
    marking = album.marking if album is not None else None
    if marking is None:
        return [f.name for f in guessed.frames]
    listed, new = _on_disk(sizes, marking)
    return listed + new


def count(files: Iterable[str] | Mapping[str, int | None], album: AlbumStanza | None = None, *,
          shape: Callable[[str], tuple[int, int] | None] | None = None,
          numbers_are_leaves: bool = True) -> tuple[Counted, ...]:
    """Each frame's pages from the person's decisions in `album`'s marking, counted from the anchors.

    `shape`: a frame's width and height as it stands upright by its own tag (None: not known — a HEIC, a header not
    read yet), turned here by the frame's `turn` (else the album's `rotate`). The frames are in the marking's order,
    a frame it does not list after them by name; with no marking, in the order the names give (`album_pages`).

    What a frame holds is the person's word (`kind`), else what its pages typed outright are, else what its name
    says (the archives' own names read too), else its shape — a spread lies, a page stands —, else what the album's
    frames are. Its pages are, in that
    order: typed outright; the anchor's (on a spread, the anchor is its right page); the name's — every frame's first
    guess, so an album named by its leaves comes out counted; else counted on from the nearest frame before it whose
    pages are known — a spread takes two sides, a page one, `none` and `repeat` none — or, before the first, back from
    the nearest after it. A count never goes below лист 1 and never invents a letter.
    """
    sizes = _sizes(files)
    marking = album.marking if album is not None else None
    rotate = album.rotate if album is not None else 0
    default = "spread" if album is not None and album.frames == "spread" else "page"

    def standing(page: Page) -> bool:
        entry = marking.frame(page.name) if marking is not None else None
        turn = entry.turn if entry is not None and entry.turn is not None else rotate
        return _shape_kind(shape, page.name, turn) == "page"

    guessed = album_pages(sizes, _names_only(album), standing=standing, numbers_are_leaves=numbers_are_leaves,
                          archive=True)
    guesses = {f.name: f for f in guessed.frames if f.source == "names"}
    slots: list[_Slot] = []
    for file in _ordered(sizes, album, guessed):
        entry = marking.frame(file) if marking is not None else None
        guess = guesses.get(file)
        decided = entry.kind if entry is not None else ""
        if decided in ("none", "repeat"):
            slots.append(_Slot(file, decided, ()))
            continue
        if entry is not None and entry.manual:
            slot = _Slot(file, decided or ("spread" if len(entry.manual) == 2 else "page"), entry.manual, "manual")
            if _sides(entry.manual) is None:     # a label that names no leaf: no reader could find the page
                slot.pages, slot.source, slot.stuck = None, "", True
                slot.hint("label")
            slots.append(slot)
            continue
        turn = entry.turn if entry is not None and entry.turn is not None else rotate
        # A name read as a cover (`001_обложка`) says the frame holds no leaf — unless a person anchored it, or the
        # «cover» is a phone's time (`20240101_093001`): a name of digits says nothing of the frame.
        guessed_kind = guess.kind if guess is not None else ""
        if guessed_kind == "none" and ((entry is not None and entry.anchor) or _timestamp(file)):
            guessed_kind = ""
        slot = _Slot(file, decided or guessed_kind or _shape_kind(shape, file, turn))
        if not slot.kind:
            slot.kind = default
            slot.hint("shape")
        if slot.kind in ("none", "repeat"):
            slot.pages, slot.source = (), ""
        elif entry is not None and entry.anchor:
            right = _side(entry.anchor)
            left = _before(right) if right is not None and slot.kind == "spread" else right
            if right is None or left is None:
                # A label that names no leaf, or a spread whose right page is лист 1 — its left is the cover's
                # inside, no page: not counted; a person types its pages or calls it a page.
                slot.stuck = True
                slot.hint("label")
            else:
                slot.pages = (_label(left), _label(right)) if slot.kind == "spread" else (_label(right),)
                slot.source = "anchor"
                if slot.kind == "spread" and not left[2]:
                    slot.hint("recto")
        named = guess is not None and len(guess.pages) == (2 if slot.kind == "spread" else 1) \
            and all(p.is_folio for p in guess.pages)
        if not slot.source and not slot.stuck and slot.kind not in ("none", "repeat") and guess is not None and named:
            slot.pages, slot.source = tuple(p.label for p in guess.pages), "names"
        slots.append(slot)
    _forward(slots, selective=marking.selective if marking is not None else False)
    _backward(slots)
    _twice(slots)
    return tuple(Counted(s.file, s.kind, s.pages, s.source, tuple(s.hints or ())) for s in slots)


def _names_only(album: AlbumStanza | None) -> AlbumStanza | None:
    """`album` read as if it had no marking: what its names give."""
    if album is None or album.marking is None:
        return album
    return _Names(album.frames, album.single, album.rotate, album.rotate_frames, album.scan_folio)


@dataclass(frozen=True)
class _Names:
    frames: str
    single: Collection[str]
    rotate: int
    rotate_frames: Sequence[tuple[str, int]]
    scan_folio: tuple[int, str] | None
    marking: Marking | None = None


def _sides(pages: tuple[str, ...] | None) -> list[Side] | None:
    if not pages:
        return None
    sides = [_side(label) for label in pages]
    return [s for s in sides if s is not None] if all(s is not None for s in sides) else None


def _forward(slots: list[_Slot], *, selective: bool) -> None:
    last: Side | None = None
    for slot in slots:
        if slot.kind in ("none", "repeat"):
            continue
        if slot.source or slot.stuck:
            sides = _sides(slot.pages)
            if sides is not None and last is not None and sides[0] != _after(last) and not selective:
                slot.hint("jump")
            last = sides[-1] if sides is not None else None
            continue
        if last is None:
            continue
        first = _after(last)
        taken = [first, _after(first)] if slot.kind == "spread" else [first]
        if slot.kind == "spread" and not first[2]:
            slot.hint("recto")
        slot.pages, slot.source = tuple(_label(s) for s in taken), "counted"
        last = taken[-1]


def _backward(slots: list[_Slot]) -> None:
    following: Side | None = None
    for slot in reversed(slots):
        if slot.kind in ("none", "repeat"):
            continue
        if slot.source or slot.stuck:
            sides = _sides(slot.pages)
            following = sides[0] if sides is not None else None
            continue
        if following is None:
            continue
        right = _before(following)
        left = _before(right) if right is not None and slot.kind == "spread" else right
        if right is None or left is None:
            following = None
            continue
        taken = [left, right] if slot.kind == "spread" else [right]
        if slot.kind == "spread" and not left[2]:
            slot.hint("recto")
        slot.pages, slot.source = tuple(_label(s) for s in taken), "counted"
        following = taken[0]


def _timestamp(name: str) -> bool:
    """`20240101_093001.jpg`: a phone's day and time, which `folio` reads as a frame and a cover."""
    stem = name.rpartition(".")[0]
    head, _, tail = stem.partition("_")
    return head.isdigit() and len(head) >= 8 and bool(tail) and tail.replace("_", "").isdigit()


def _twice(slots: list[_Slot]) -> None:
    holders: dict[str, int] = {}
    for slot in slots:
        for label in slot.pages or ():
            holders[label] = holders.get(label, 0) + 1
    for slot in slots:
        if any(holders[label] > 1 for label in slot.pages or ()):
            slot.hint("twice")


def marked(files: Iterable[str] | Mapping[str, int | None], album: AlbumStanza | None,
           counted: Sequence[Counted]) -> Marking:
    """The album's marking with the count written in: every frame counted, in its order, with its size and the pages
    the count gave it (none where no anchor reached it), the person's decisions as they were.

    An album marked for the first time takes its declared turns and single frames into the marking: a frame whose
    page `rotate_frames` names turns as it says, and under `frames = "spread"` a frame `single` names holds one page.
    """
    sizes = _sizes(files)
    old = album.marking if album is not None else None
    # Marked the first time: the labels the album had before, which its `rotate_frames` and `single` name.
    before = {f.name: tuple(p.label for p in f.pages) for f in album_pages(sizes, album).frames} \
        if old is None and album is not None else {}
    written: dict[str, MarkedFrame] = {}
    for item in counted:
        entry = old.frame(item.file) if old is not None else None
        if entry is None:
            entry = _first(item.file, before.get(item.file, ()), album) if album is not None and old is None \
                else MarkedFrame(item.file)
        size = sizes.get(item.file)
        written[same_file(item.file)] = replace(entry, size=size if size is not None else entry.size,
                                                pages=item.pages)
    # A frame the marking lists that is not on disk now — a listing cut short, a file renamed for a while — keeps
    # its line as it was: a person's decisions are not lost to a frame that is away.
    frames = [written.pop(same_file(f.file), f) for f in old.frames] if old is not None else []
    frames.extend(written.values())
    return Marking(frames=tuple(frames), checked=old.checked if old is not None else False,
                   selective=old.selective if old is not None else False)


def _first(file: str, labels: tuple[str, ...], album: AlbumStanza) -> MarkedFrame:
    """A frame's entry when its album is marked the first time, from the `labels` its frame had before — by its name,
    or «кадрN» by its place: the turn `rotate_frames` gave one of them, and one page where `single` names it."""
    turns = dict(album.rotate_frames)
    turn = next((turns[label] for label in labels if label in turns), None)
    single = album.frames == "spread" and len(labels) == 1 and labels[0] in album.single
    return MarkedFrame(file, kind="page" if single else "", turn=turn)
