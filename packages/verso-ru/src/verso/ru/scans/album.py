"""An album's pages by лист — or, for an album that was never renamed, by frame — and each page's image.

An album on disk is read as every reader of an album reads it (`verso.ru.scans.pages`): by its marking, else by the
names of its frames — `<кадр>_<лист>.jpg` — else by frame index («кадр 12»), which verifies nothing, so the caller
says so (`note_frame_mode`). A page's image is its
frame turned upright — its own EXIF tag, then the album's declared turn — and cut to the half of a spread it lies on
(`verso.core.scans.image`).

Pillow is imported where it is used.
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from verso.core.scans import stanza
from verso.core.scans.image import (Shown, cut_half, image_names, open_upright, pil, show_half, turn_upright,
                                    turned_frame_size)
from verso.core.scans.stanza import Stanza
from verso.ru.messages import t
from verso.ru.scans.folio import FRAME_PREFIX, Page
from verso.ru.scans.pages import AlbumPages, album_pages

__all__ = ["album_of", "find", "load_pages", "note_frame_mode", "open_page", "page_named", "page_size", "read_album",
           "show_page", "spread_frames", "titled", "where"]


def album_of(directory: Path, *, layout: str | None = None, village: str | None = None,
             album_title: str | None = None) -> Stanza | None:
    """The album's stanza of `scans.toml`, chosen as `zoom` and `rows` choose it (`stanza.for_album`): the file
    `layout` names, else the album directory's own, else `village`'s; the title given, else the file's only album.
    None when no file or no album answers."""
    _, title, stanzas = stanza.for_album(directory, layout=layout, village=village, album_title=album_title)
    return stanzas.album(title) if title else None


def spread_frames(directory: Path, album: Stanza | None) -> Callable[[Page], bool] | None:
    """For an album whose stanza says `frames = "spread"` — its frames are spreads named by their left leaf — which
    of its frames hold one page: those the stanza declares `single`, and those that stand up (`standing_frames`);
    None for every other album, whose frames are what their names say."""
    if album is None or album.frames != "spread":
        return None
    return _one_page(standing_frames(directory, album.rotate), album.single)


def _one_page(standing: Callable[[Page], bool], single: Collection[str] = ()) -> Callable[[Page], bool]:
    """A frame holds one page when the stanza declares it `single` — by the label of the page its name gives — or
    when `standing` says its image stands up."""
    declared = frozenset(single)
    return lambda page: page.label in declared or standing(page)


def open_page(directory: Path, page: Page, rotate: int = 0) -> Any:
    """The frame this page is on, already reduced to the page.

    In albums of spreads one frame is a whole spread — `0241(131об-132).jpg` — so a window expressed in fractions of
    "the page" means nothing until the frame has been cut down to the half the page actually occupies. Every crop,
    contact sheet, spread and zoom goes through here for that reason; for albums where one frame is one side `half`
    is empty and this is just `open_upright`.

    `rotate` is this frame's declared turn (`Stanza.rotation_for`), applied BEFORE the half is cut: on a sideways
    frame the gutter runs horizontally, so splitting first would halve the wrong axis.
    """
    return cut_half(turn_upright(open_upright(directory / page.name), rotate), page.half)


def show_page(directory: Path, page: Page, rotate: int = 0) -> Shown:
    """The frame this page is on, reduced to the page as it is SHOWN: a page of a spread with the strip of its facing
    leaf by the gutter (`show_half`), the leaf `open_page` gives marked on it. What a reader or a model looks at a
    whole page on; a window in the leaf's fractions lands on it through `Shown`."""
    return show_half(turn_upright(open_upright(directory / page.name), rotate), page.half)


def page_size(directory: Path, page: Page, rotate: int = 0) -> tuple[int, int]:
    """`open_page(directory, page, rotate).size` from the frame's header alone: the size a window on the page is a
    fraction of. The same turn and the same cut of a spread's half, in the same arithmetic. Raises what Pillow raises
    for a file it cannot read."""
    return turned_frame_size(directory / page.name, rotate, page.half)


def standing_frames(directory: Path, turn: int = 0) -> Callable[[Page], bool]:
    """Which frames of an album of spreads hold one page: those whose image stands up — taller than wide as the
    reader sees it, after the file's own orientation tag and the album's declared `turn`. A spread lies on its side.

    Only the image's header is read. Without Pillow, or for a file it cannot read, nothing is known and the frame is
    taken at its name.
    """
    from verso.core.scans.image import upright_size
    try:
        pil()
    except SystemExit:
        return lambda page: False
    sideways = turn % 180 == 90
    known: dict[str, bool] = {}

    def standing(page: Page) -> bool:
        if page.name not in known:
            try:
                width, height = upright_size(directory / page.name)
            except Exception:
                known[page.name] = False
            else:
                if sideways:
                    width, height = height, width
                known[page.name] = height > width
        return known[page.name]

    return standing


def read_album(directory: Path, album: Stanza | None, *, force_frames: bool = False) -> AlbumPages:
    """The pages of the album on disk in `directory` whose stanza is `album` (`pages.album_pages`): its frames' names
    and sizes, and under `frames = "spread"` which of them stand up (`standing_frames`, turned by the album's
    `rotate`)."""
    names = image_names(directory)
    files = {name: _size(directory / name) for name in names}
    standing = standing_frames(directory, album.rotate) if album is not None and album.frames == "spread" \
        and album.marking is None and not force_frames else None
    return album_pages(files, album, standing=standing, force_frames=force_frames)


def _size(path: Path) -> int | None:
    try:
        return path.stat().st_size
    except OSError:
        return None


@dataclass(frozen=True)
class _Declared:
    """What `load_pages`' flags say of an album: the keys of a stanza it reads (`pages.AlbumStanza`)."""
    frames: str
    single: Collection[str]
    rotate: int
    rotate_frames: tuple[tuple[str, int], ...] = ()
    scan_folio: tuple[int, str] | None = None
    marking: None = None


def load_pages(directory: Path, *, force_frames: bool = False, expand: bool = False,
               turn: int = 0, single: Collection[str] = ()) -> tuple[list[Page], bool]:
    """(pages in reading order, whether the frame-index fallback was used) — `read_album`'s pages of an album read by
    its names, the stanza's keys given as flags.

    Falling back silently would be wrong — the fallback verifies nothing — so the caller prints a note
    (`note_frame_mode`); refusing outright would be worse, because it is what made the tools unusable on albums that
    sit in a library as the phone named them. `expand`: the album's frames are spreads named by one leaf
    (`frames = "spread"`), and a frame standing up among them is one page, whatever its name says — as is one whose
    label the stanza's `single` names.
    """
    found = album_pages(image_names(directory), _Declared("spread" if expand else "side", single, turn),
                        standing=standing_frames(directory, turn) if expand else None, force_frames=force_frames)
    return list(found.pages), found.by_position


def note_frame_mode(directory: Path, count: int) -> None:
    """Say that `directory`'s `count` pages are numbered by position."""
    print(t("scans.frames_by_position", directory=directory, count=count))


def find(pages: Sequence[Page], label: str) -> Page | None:
    """The page labelled `label`, or None."""
    for page in pages:
        if page.label == label:
            return page
    return None


def page_named(directory: Path, pages: Sequence[Page], by_frame: bool, folio: str) -> Page:
    """The page `--folio` names — under frame numbering a plain «12» is кадр 12 — or SystemExit."""
    wanted = f"{FRAME_PREFIX}{int(folio)}" if by_frame and folio.isdigit() else folio
    page = find(pages, wanted)
    if page is None:
        raise SystemExit(t("scans.rows.no_page", folio=folio, directory=directory))
    return page


def where(page: Page, by_frame: bool) -> str:
    """How a report names a page: «л. 120об», or its frame («кадр12»)."""
    return page.label if by_frame else f"л. {page.label}"  # i18n: content — the book's own words: лист, ч., об, счётъ, кадр, the sex codes


def titled(place: str, part: int) -> str:
    """A ruler's title: the page and the part, «л. 120об · ч.1»."""
    return f"{place} · ч.{part}"  # i18n: content — the book's own words: лист, ч., об, счётъ, кадр, the sex codes
