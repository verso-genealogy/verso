"""An album's geometry, read from its stanza of `scans.toml` — never written.

`scans.toml` describes the photography of each дело: `[album."<title>"]` with where the writing begins and ends
(`top`, `bottom`), whether a frame is a spread (`frames`) and which frames of an album of spreads hold one page
(`single`), the turn the frames need on top of their own tag
(`rotate`, per frame `rotate_frames`), the push a faded hand needs (`enhance`), the first scan of an album named by
scan number and its leaf (`scan_folio`), which pages each frame holds once a person marked the album (`marking`,
`checked`, `selective`: `verso.core.scans.marking`), the printed form of the book when it is not the one its plugin
cuts by (`form`: a word the plugin knows — the core only carries it), and — in an album's own copy of
the file — the `village` directory whose `scans.toml` is the durable one. The windows (`[[album."…".box]]`: where
a record was found once) are read here and written only by the review page (Verso writes the file); the other keys
are the review page's too, and this module passes over them.

Which file and which album, as the tools have always chosen: the album directory's own `scans.toml` first, else the
village's (`--village`), else the one `--layout` names; the title given (exact, else the one album whose title
contains it), else the file's only album. `enhance` and `form` are asked of the album's own copy first and then of
the durable file its `village` points at, since a scratch copy of an album shadows the file Verso writes them into.

Pure: `tomllib`, no Pillow.
"""
from __future__ import annotations

import re
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from verso.core.messages import t
from verso.core.scans import marking as marks
from verso.core.scans.look import INKS, MAX_ENHANCE
from verso.core.scans.marking import Marking
from verso.core.scans.window import Box

__all__ = ["MAX_ANGLE", "ON_FRAME", "RecordWindow", "Stanza", "StanzaError", "Stanzas", "enhance_for", "for_album",
           "form_for", "normalize_record", "rotation", "same_album"]

# The file an album directory and a village directory each keep.
FILE = "scans.toml"

# Beyond this a slant is a frame lying crooked: `rotate_frames` turns it whole.
MAX_ANGLE = 45.0

# `RecordWindow.on` of a window in fractions of its whole frame as shot: a page of a spread is only a half of it.
ON_FRAME = "frame"


@dataclass(frozen=True)
class Stanza:
    """The geometry of one photographed дело, as the scan tools read it."""
    title: str
    # "side" — one leaf per file; "spread" — one frame holds both leaves, whatever its name says.
    frames: str = "side"
    top: float | None = None
    bottom: float | None = None
    # Degrees counter-clockwise, on top of the frame's own tag; a frame's own entry REPLACES the album's.
    rotate: int = 0
    rotate_frames: tuple[tuple[str, int], ...] = ()
    # 1 is plain autocontrast; above it the faded-hand push (`look.legible`).
    enhance: float = 1.0
    village: str = ""
    # Under `frames = "spread"`: the frames shot as one page, by the label of the page their name gives («90об»), as
    # `rotate_frames` names a page. The image tells it where the frames are at hand (`standing_frames`); where only
    # their names are — the review server's listing of a Disk — this is the only word.
    single: frozenset[str] = frozenset()
    # (first scan, its leaf) for an album whose files are named by SCAN number, one side a scan in reading order: the
    # plugin relabels its pages by leaf (`renumber_scans` of verso-ru). None: the names are what they say.
    scan_folio: tuple[int, str] | None = None
    # Which pages each frame holds, once a person marked the album (`verso.core.scans.marking`): where there is one,
    # the album's pages and turns are its, and `frames`, `single`, `rotate_frames` and `scan_folio` are passed over.
    marking: Marking | None = None
    # The printed form of the book, where it is not the one the plugin's column presets assume (`form = "…"`):
    # the word as written, which the plugin knows or refuses. "" — none declared.
    form: str = ""

    def rotation_for(self, label: str) -> int:
        """The turn for the page `label`: its own entry, else the album's. In a marked album, the turn of the frame
        whose `pages` hold it (`turn_of` asks by the frame's file, which a page on no marked frame needs)."""
        if self.marking is not None:
            frame = next((f for f in self.marking.frames if label in (f.pages or ())), None)
            return frame.turn if frame is not None and frame.turn is not None else self.rotate
        return dict(self.rotate_frames).get(label, self.rotate)

    def turn_of(self, label: str, file: str) -> int:
        """The turn for the page `label` of the frame `file`: a marked album's frame's own `turn`, else the album's;
        an album not marked turns by the page's label (`rotation_for`)."""
        if self.marking is None:
            return self.rotation_for(label)
        frame = self.marking.frame(file)
        return frame.turn if frame is not None and frame.turn is not None else self.rotate


@dataclass(frozen=True)
class RecordWindow:
    """A window that was found once and is worth not finding again: where a record lies on a leaf."""
    album: str
    folio: str
    part: int
    # A plain number on a metric book, a letter-suffixed двор («1в») on a roll; see `normalize_record`.
    record: int | str
    box: Box
    # «м» / «ж», or "" when it does not matter: an entry that carries none matches either series.
    gender: str = ""
    note: str = ""
    # The record's year, for an album that holds several; none matches any year.
    year: int | None = None
    # Which of the record's windows on this leaf (a record split across columns); the first is 1.
    piece: int = 1
    # The fine turn of the frame the window was drawn on, in degrees counter-clockwise; `box` is in fractions of the
    # frame turned this way.
    angle: float = 0.0
    # What `box` is a fraction of: "" — the page's leaf (the frame turned as the album says, a spread cut to the page's
    # half); `ON_FRAME` — the whole frame as shot, its own orientation tag applied and the album's turn not. A window
    # over both pages of a spread is one of the frame, filed under the page it begins on.
    on: str = ""


def normalize_record(value: int | str) -> int | str:
    """The canonical form of a record number: a digits-only string is the int (`"56"` is `56`), a letter-suffixed
    двор stays a string."""
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return value


def same_album(stored: str, album: str) -> bool:
    """Whether a title `scans.toml` keeps names `album`: the same title, or the title before the шифр was appended
    to it. Stricter than `Stanzas.album`'s substring match on purpose: a shorter title is a substring of a roll's
    «… РС-7 (…)», and a roll's двор 5 would pick up the window of the metric book's birth № 5."""
    if stored == album:
        return True
    short, long = sorted((stored, album), key=len)
    return long.startswith(short) and long[len(short):].startswith(" (")


@dataclass(frozen=True)
class Stanzas:
    """The albums of one `scans.toml`, by title, and the record windows its albums remember, in file order."""
    albums: Mapping[str, Stanza]
    windows: tuple[RecordWindow, ...] = ()

    def remembered(self, *, album: str, part: int, record: int | str, gender: str = "",
                   year: int | None = None) -> tuple[RecordWindow, ...]:
        """The windows of (album, part, record), in file order. An unspecified gender or year on either side
        matches, so an entry written before the field existed keeps answering."""
        key = str(normalize_record(record))
        return tuple(w for w in self.windows
                     if same_album(w.album, album) and w.part == part
                     and str(normalize_record(w.record)) == key
                     and (not gender or not w.gender or w.gender == gender)
                     and (year is None or w.year is None or w.year == year))

    def album(self, title: str) -> Stanza | None:
        """Exact title, else the one album whose title contains it."""
        if title in self.albums:
            return self.albums[title]
        hits = [a for name, a in self.albums.items() if title in name]
        return hits[0] if len(hits) == 1 else None


EMPTY = Stanzas(albums={})


class StanzaError(ValueError):
    """A `scans.toml` that does not read as TOML: no stanza is guessed from it. `verso scans` says so and exits 2."""


def _enhance(body: Mapping[str, object]) -> float:
    """The stanza's push: a value of the wrong kind or out of range is dropped, and so is one beside an `ink` —
    two answers to one pale hand, of which the ink stands."""
    enhance, ink = body.get("enhance", 1.0), body.get("ink", "")
    if isinstance(enhance, bool) or not isinstance(enhance, (int, float)) or not 1 <= enhance <= MAX_ENHANCE:
        return 1.0
    if ink in INKS and enhance > 1:
        return 1.0
    return float(enhance)


# A label's leading zeros, as the file's name has them («090об» is л. 90об).
_ZEROS = re.compile(r"^0+(?=\d)")
_SPACE = re.compile(r"\s+")


def _single(raw: object) -> frozenset[str]:
    """The labels of the frames `single` declares, as a page's label is written (`12аоб`): lower case, no space, no
    leading zero — «090 Об» is 90об. Nothing for anything but a list, and no entry for an item that is no string."""
    if not isinstance(raw, list):
        return frozenset()
    labels = (_ZEROS.sub("", _SPACE.sub("", item).lower()) for item in raw if isinstance(item, str))
    return frozenset(label for label in labels if label)


def _form(raw: object) -> str:
    """`form = "…"` — the word, stripped; "" when there is none. A value of another kind is carried as TOML wrote it
    (`form = 1838` is "1838", `form = true` "true"), so the plugin refuses a slip as it refuses a word it does not
    know, rather than the stanza falling silent."""
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw.strip()
    if isinstance(raw, bool):
        return "true" if raw else "false"
    return str(raw)


def _scan_folio(raw: object) -> tuple[int, str] | None:
    """`scan_folio = [1597, "845"]` — the first scan and its leaf — or None for anything else."""
    if isinstance(raw, list) and len(raw) == 2:
        scan, folio = raw
        if (isinstance(scan, int) and not isinstance(scan, bool) and isinstance(folio, (str, int))
                and not isinstance(folio, bool)):
            return (scan, str(folio))
    return None


def parse(text: str) -> Stanzas:
    """The albums of the TOML `text`. An empty or album-less file is no album."""
    data = tomllib.loads(text)
    albums: dict[str, Stanza] = {}
    windows: list[RecordWindow] = []
    for title, body in (data.get("album") or {}).items():
        if not isinstance(body, dict):
            continue
        per_frame = body.get("rotate_frames")
        albums[title] = Stanza(
            title=title,
            frames=body.get("frames", "side"),
            top=body.get("top"),
            bottom=body.get("bottom"),
            rotate=int(body.get("rotate", 0)) % 360,
            rotate_frames=tuple((str(label), int(degrees) % 360) for label, degrees in per_frame.items())
            if isinstance(per_frame, dict) else (),
            enhance=_enhance(body),
            village=body.get("village", ""),
            single=_single(body.get("single")),
            scan_folio=_scan_folio(body.get("scan_folio")),
            marking=marks.read(body),
            form=_form(body.get("form")),
        )
        windows.extend(_windows(title, body.get("box")))
    return Stanzas(albums=albums, windows=tuple(windows))


def _windows(title: str, raw_boxes: object) -> list[RecordWindow]:
    """The album's remembered windows. One that is not a list of four, or whose `angle` is no real number or lies
    beyond `MAX_ANGLE`, is dropped. A window with no `folio`, `part` or `record`
    raises StanzaError (the App's reader raises too)."""
    found: list[RecordWindow] = []
    for raw in raw_boxes if isinstance(raw_boxes, list) else ():
        if not isinstance(raw, dict):
            raise StanzaError(str(t("scans.stanza.bad_window", album=title, error=repr(raw))))
        window = raw.get("box")
        if not (isinstance(window, list) and len(window) == 4):
            continue
        angle = raw.get("angle", 0)
        if not isinstance(angle, (int, float)) or isinstance(angle, bool) or abs(angle) > MAX_ANGLE:
            continue
        try:
            found.append(_window(title, raw, window, angle))
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise StanzaError(str(t("scans.stanza.bad_window", album=title, error=repr(error)))) from None
    return found


def _window(title: str, raw: dict[str, Any], window: list[Any], angle: float) -> RecordWindow:
    raw_record = raw["record"]
    return RecordWindow(
        album=title, folio=str(raw["folio"]), part=int(raw["part"]),
        record=normalize_record(raw_record) if isinstance(raw_record, str) else int(raw_record),
        box=Box(float(window[0]), float(window[1]), float(window[2]), float(window[3])),
        gender=str(raw.get("gender", "") or ""),
        note=raw.get("note", ""),
        year=raw["year"] if isinstance(raw.get("year"), int) else None,
        piece=raw["piece"] if isinstance(raw.get("piece"), int) else 1,
        angle=float(angle),
        on=ON_FRAME if raw.get("on") == ON_FRAME else "",
    )


def load(path: Path) -> Stanzas:
    """The albums of the file at `path`; none when there is no file. StanzaError when it is no TOML."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return EMPTY
    try:
        return parse(text)
    except tomllib.TOMLDecodeError as error:
        raise StanzaError(str(t("scans.stanza.not_toml", path=path, error=error))) from None


def find_file(directory: Path, village: Path | None = None) -> Path | None:
    """The album's own `scans.toml`, else the village's: a scratch copy of an album is read before the durable
    file, so it can be tried without touching the village's."""
    local = directory / FILE
    if local.exists():
        return local
    if village is not None and (village / FILE).exists():
        return village / FILE
    return None


def for_album(directory: Path, *, layout: str | None = None, village: str | None = None,
              album_title: str | None = None) -> tuple[Path | None, str | None, Stanzas]:
    """(the file read, the album's title, the file's albums) for the album in `directory`: `layout` names the file
    outright, else the album's own, else `village`'s; the title as given (the album's full title when it names
    one), else the file's only album."""
    path = Path(layout) if layout else find_file(directory, Path(village) if village else None)
    if path is None:
        return None, album_title, EMPTY
    stanzas = load(path)
    title = album_title
    if title is None and len(stanzas.albums) == 1:
        title = next(iter(stanzas.albums))
    elif title is not None:
        found = stanzas.album(title)
        title = found.title if found else title
    return path, title, stanzas


def rotation(directory: Path, *, layout: str | None = None, village: str | None = None,
             album_title: str | None = None) -> Callable[[str], int]:
    """Page label → declared turn, for the album in `directory`; 0 for every page without a stanza."""
    _, title, stanzas = for_album(directory, layout=layout, village=village, album_title=album_title)
    album = stanzas.album(title) if title else None
    return album.rotation_for if album else (lambda label: 0)


def durable_file(*, layout: str | None, village: str | None, album_village: str, album_dir: Path,
                 read_path: Path | None) -> Path:
    """The `scans.toml` that holds the album for good: `layout`, then `village`'s, then the village the album's
    own copy points at, and only then the file read — the album's own copy, when it is itself the durable one."""
    if layout:
        return Path(layout)
    if village:
        return Path(village) / FILE
    if album_village:
        return Path(album_village) / FILE
    return read_path if read_path is not None else album_dir / FILE


def enhance_for(directory: Path, *, layout: str | None, village: str | None, read_path: Path | None,
                title: str | None, album: Stanza | None) -> float:
    """The push the album's stanza declares for a faded hand: the album's own copy first, then the durable file
    (`durable_file`), which the copy shadows; 1 when neither says."""
    if album is not None and album.enhance > 1:
        return album.enhance
    durable = durable_file(layout=layout, village=village, album_village=(album.village if album else ""),
                           album_dir=directory, read_path=read_path)
    if title is None or durable == read_path:
        return 1.0
    kept = load(durable).album(title)
    return kept.enhance if kept else 1.0


def form_for(directory: Path, *, layout: str | None, village: str | None, read_path: Path | None,
             title: str | None, album: Stanza | None) -> str:
    """The printed form the album's stanza declares: the album's own copy first, then the durable file
    (`durable_file`), which the copy shadows — a copy exported before the form was declared says none; "" when
    neither says."""
    if album is not None and album.form:
        return album.form
    durable = durable_file(layout=layout, village=village, album_village=(album.village if album else ""),
                           album_dir=directory, read_path=read_path)
    if title is None or durable == read_path:
        return ""
    kept = load(durable).album(title)
    return kept.form if kept else ""
