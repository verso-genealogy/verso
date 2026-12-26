"""Crop plans: what each image of a proofsheet is cut from — and `check`'s refusals and warnings on the way.

One `CropPlan` per IMAGE: a `record` crop with two remembered windows is two plans. A `record` crop is resolved in
the design's order (R1): the windows remembered in the village's `scans.toml` for (album, part, number, sex, year)
near the record's leaf; else, with `row = [N, M]` and a leaf, the even division of the writing area («угадано»); else
refused (C5). The album of a record is the one title of the year among the village's albums and the frames' directories
(R2, `album.album_candidates`), the village's title first. Geometry and windows come only from the village's durable
`scans.toml` (R3): the copy an export leaves in an album directory may be stale, and is never read.

The refusals: C2 an `r1` id not in the export, C3 the album unknown or ambiguous (or its stanza's `form` no printed
form a `column` crop knows), C4 its frames or a leaf missing
(with the export hint filled in), C5 no window and no row or box, C6 a row-guess at `reading` without `guess_ok`, C7 a
crop with a `role` in a `reading` question at `overview`; a crop key of the wrong value is C1. The warnings: W1 a
row-guess at overview, W2 an album taken by the year alone (no title or directory carries the record's шифр), W3 no
frames root to check the leaves against, W4 a hint template that does not fill. Every record-bound crop that is not a remembered window carries the filled
remember hint, for the manifest.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from verso.core.i18n import Message
from verso.core.proofsheet.spec import Crop, Finding, Spec
from verso.core.scans import stanza
from verso.core.scans.level import carry
from verso.core.scans.stanza import ON_FRAME, RecordWindow, Stanza, Stanzas, normalize_record
from verso.core.scans.window import Box, within
from verso.ru.messages import t
from verso.ru.proofsheet.album import album_candidates, album_dirs, durable_album, facing_label, windows_for
from verso.ru.proofsheet.records import PART, RecordIndex, RecordRef
from verso.ru.scans.album import find, read_album
from verso.ru.scans.folio import FRAME_PREFIX, VERSO_SUFFIX, Page
from verso.ru.scans.zoom import COLUMNS, DEFAULT_FORM, DEFAULT_TOP, FORMS, columns_of, row_band

__all__ = ["SCALES", "Context", "CropPlan", "plan"]

# R9: the hand-made sheets' rows, and the tier that reads a name.
SCALES: Mapping[str, float] = {"overview": 2.5, "reading": 4.0}
MARK_ROLES = ("current", "proposed", "other")
LAYOUTS = ("stack", "side")
_ROLLS = frozenset({"household", "listed"})
# The sex as a spec may write it: scans.toml's letters, or the id's.
_GENDERS = {"м": "м", "ж": "ж", "m": "м", "f": "ж"}  # i18n: content — the book's own words: мужской, женский
_SLASH = "∕"
_SPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class Context:
    """What a spec is planned against: the village (its durable `scans.toml` read into `stanzas`), the frames root
    (one directory per album; None: the leaves are not checked), the records export, and the two hint templates."""
    village: Path
    stanzas: Stanzas
    frames: Path | None = None
    records: RecordIndex | None = None
    export_hint: str | None = None
    remember_hint: str | None = None

    @classmethod
    def load(cls, village: Path, *, frames: Path | None = None, records: RecordIndex | None = None,
             export_hint: str | None = None, remember_hint: str | None = None) -> Context:
        """The context of `village`, its `scans.toml` read (StanzaError when it is no TOML)."""
        return cls(village, stanza.load(village / stanza.FILE), frames, records, export_hint, remember_hint)


@dataclass(frozen=True)
class CropPlan:
    """One image: of crop `crop`, the `index`-th image of `owner` (`q1`, `n1`, `q1.more1`).

    `folios` — the leaves it is cut from (two for a spread); `box` — the window, in fractions of the leaf — of the whole
    frame as shot, where the remembered `window` says so (`on`) — (a spread's
    band across both; None for a whole page), drawn at `angle`; `source` — `remembered`, `row-guess`, `box`,
    `column`, `spread` or `page`; `scale` — the zoom; `marks` — a page's outlines, their roles, the turn each box
    was drawn at (a remembered window's angle; 0 for a box given outright) and what it is a fraction of (the window's
    `on`; "" for a box given outright). `window` and `ref`
    are the remembered window and the record, `frames_dir` the album's frames and `pages` the leaves among them,
    `geometry` the village's stanza of the album. `hint` is the filled remember hint of a record-bound crop that is no
    remembered window; `where` is the crop's place in the spec (`q1.crop[2]`)."""
    owner: str
    index: int
    crop: Crop
    album: str | None
    folios: tuple[str, ...]
    box: Box | None
    angle: float
    source: str
    scale: float
    marks: tuple[tuple[Box, str, float, str], ...] = ()
    window: RecordWindow | None = None
    ref: RecordRef | None = None
    frames_dir: Path | None = None
    geometry: Stanza | None = None
    pages: tuple[Page, ...] = ()
    hint: str | None = None
    where: str = ""


@dataclass(frozen=True)
class _Album:
    """An album as found: its title (the village's), its frames (none without a frames root), and its geometry."""
    title: str
    directory: Path | None
    pages: tuple[Page, ...]
    by_frame: bool
    geometry: Stanza | None
    labels: tuple[str, ...]
    remembered: tuple[str, ...] = ()   # the leaves the album's windows lie on

    def page(self, label: str) -> Page | None:
        return find(self.pages, label)

    @property
    def top(self) -> float:
        return self.geometry.top if self.geometry and self.geometry.top is not None else DEFAULT_TOP

    @property
    def bottom(self) -> float:
        return self.geometry.bottom if self.geometry and self.geometry.bottom is not None else 1.0


class _Refused(Exception):
    """A crop that cannot be planned: its finding is already said."""


class _Keep(dict[str, str]):
    """A template's values; a placeholder the caller does not fill stays as written, and is noted."""

    def __init__(self, values: Mapping[str, str]) -> None:
        super().__init__(values)
        self.unknown: list[str] = []

    def __missing__(self, key: str) -> str:
        self.unknown.append(key)
        return "{" + key + "}"


def _fill(template: str, values: Mapping[str, object]) -> tuple[str, str | None]:
    """(the template filled, what could not be filled — None when all was). A template that does not read as one
    (a lone brace, `{0}`, `{a.b}`) is given back as written."""
    keep = _Keep({k: str(v) for k, v in values.items()})
    try:
        text = template.format_map(keep)
    except (ValueError, IndexError, AttributeError, KeyError) as error:
        return template, str(error) or type(error).__name__
    if keep.unknown:
        return text, ", ".join("{" + k + "}" for k in dict.fromkeys(keep.unknown))
    return text, None


def _own_leaf(page: str, labels: Sequence[str]) -> str:
    """The leaf of a record's page: a run «2об-3» is its first leaf, unless the album names the run itself."""
    return page if page in labels else page.split("-")[0].strip()


def _nospace(text: str) -> str:
    return _SPACE.sub("", text)


def _box_text(box: Box) -> str:
    return f"{box.x0:g} {box.y0:g} {box.x1:g} {box.y1:g}"


def _fractions(value: object, count: int) -> tuple[float, ...] | None:
    """`count` numbers, each pair ascending (x0 < x1, y0 < y1): a band's two from 0 to 1, a box's four as a page holds
    them (`window.within`: x may run `SPILL` past the leaf onto the strip by a spread's gutter); None for anything
    else."""
    if not isinstance(value, list) or len(value) != count:  # pyright: ignore[reportUnknownArgumentType]
        return None
    numbers: list[float] = []
    for item in value:  # pyright: ignore[reportUnknownVariableType]
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            return None
        numbers.append(float(item))
    if count == 4:
        return tuple(numbers) if within(*numbers) else None
    half = count // 2
    if not all(0 <= n <= 1 for n in numbers) or any(numbers[i] >= numbers[i + half] for i in range(half)):
        return None
    return tuple(numbers)


def _is_number(value: object) -> bool:
    return (isinstance(value, int) and not isinstance(value, bool) and value >= 1) or (
        isinstance(value, str) and bool(value.strip()))


class _Planner:
    def __init__(self, spec: Spec, ctx: Context) -> None:
        self.spec, self.ctx = spec, ctx
        self.plans: list[CropPlan] = []
        self.refusals: list[Finding] = []
        self.warnings: list[Finding] = []
        self._warned: set[tuple[str, str]] = set()
        self._hint_noted: set[str] = set()

    # ------------------------------------------------------------------------------------------------ findings

    def refuse(self, code: str, where: str, message: Message) -> _Refused:
        self.refusals.append(Finding(code, where, message))
        return _Refused()

    def warn(self, code: str, where: str, message: Message) -> None:
        self.warnings.append(Finding(code, where, message))

    def bad_value(self, where: str, key: str, value: object) -> _Refused:
        return self.refuse("C1", f"{where}.{key}", t("proofsheet.plan.bad_value", key=key, value=repr(value)))

    # ------------------------------------------------------------------------------------------------ the spec

    def run(self) -> None:
        if self.ctx.frames is None:
            self.warn("W3", "frames", t("proofsheet.plan.no_frames"))
        for i, note in enumerate(self.spec.notes, 1):
            self.crops(f"n{i}", f"n{i}", note.crops, reading=False)
        for q in self.spec.questions:
            for i, fact in enumerate(q.facts, 1):
                for id_ in fact.quote:
                    if self.ctx.records is None or self.ctx.records.get(id_) is None:
                        self.refuse("C2", f"{q.id}.fact[{i}]", t("proofsheet.records.unknown", id=id_))
            reading = q.kind == "reading"
            self.crops(q.id, q.id, q.crops, reading=reading)
            for k, more in enumerate(q.more, 1):
                self.crops(f"{q.id}.more{k}", f"{q.id}.more[{k}]", more.crops, reading=reading)

    def crops(self, owner: str, where: str, crops: Sequence[Crop], *, reading: bool) -> None:
        index = 0
        for j, crop in enumerate(crops, 1):
            at = f"{where}.crop[{j}]"
            if reading and crop.role is not None and crop.kind != "page" and crop.scale == "overview" \
                    and crop.zoom is None:
                self.refuse("C7", at, t("proofsheet.plan.role_overview"))
            try:
                images = self.crop(crop, at)
            except _Refused:
                continue
            for image in images:
                index += 1
                self.plans.append(replace(image, owner=owner, index=index))

    def crop(self, crop: Crop, where: str) -> list[CropPlan]:
        handler = {"record": self.record, "box": self.box, "spread": self.spread, "column": self.column,
                   "page": self.page}[crop.kind]
        return handler(crop, where)

    def scale(self, crop: Crop) -> float:
        return crop.zoom if crop.zoom is not None else SCALES[crop.scale]

    def made(self, crop: Crop, where: str, album: _Album, folios: tuple[str, ...], *, source: str,
             box: Box | None = None, angle: float = 0.0, scale: float | None = None,
             marks: tuple[tuple[Box, str, float, str], ...] = (), window: RecordWindow | None = None, ref: RecordRef | None = None,
             hint: str | None = None) -> CropPlan:
        pages = tuple(p for label in folios if (p := album.page(label)) is not None)
        return CropPlan(owner="", index=0, crop=crop, album=album.title, folios=folios, box=box, angle=angle,
                        source=source, scale=self.scale(crop) if scale is None else scale, marks=marks, window=window,
                        ref=ref, frames_dir=album.directory, geometry=album.geometry, pages=pages, hint=hint,
                        where=where)

    # ------------------------------------------------------------------------------------------------ the record

    def ref(self, crop: Crop, where: str) -> RecordRef | None:
        """The record a crop names — by `r1` id, outright values winning — or None when it names none."""
        p = crop.params
        for key in ("record", "album", "folio", "record_kind"):
            if key in p and not (isinstance(p[key], str) and p[key]):
                raise self.bad_value(where, key, p[key])
        for key in ("number", "household"):
            if key in p and not _is_number(p[key]):
                raise self.bad_value(where, key, p[key])
        if "year" in p and (isinstance(p["year"], bool) or not isinstance(p["year"], int)):
            raise self.bad_value(where, "year", p["year"])
        if "gender" in p and p["gender"] not in _GENDERS:
            raise self.bad_value(where, "gender", p["gender"])
        if "record_kind" in p and p["record_kind"] not in PART:
            raise self.bad_value(where, "record_kind", p["record_kind"])
        base: RecordRef | None = None
        if "record" in p:
            rid = str(p["record"])
            base = self.ctx.records.get(rid) if self.ctx.records is not None else None
            if base is None:
                raise self.refuse("C2", where, t("proofsheet.records.unknown", id=rid))
        number: object = p.get("household", p.get("number"))
        if base is None and number is None:
            return None
        kind = str(p.get("record_kind") or ("household" if "household" in p else base.kind if base else "birth"))
        if number is None and base is not None:
            number = base.number
        return RecordRef(
            id=base.id if base else "", village=base.village if base else "",
            shelfmark=base.shelfmark if base else "",
            year=p["year"] if isinstance(p.get("year"), int) else (base.year if base else None),  # pyright: ignore[reportArgumentType]
            kind=kind, part=PART.get(kind, 1),
            number=normalize_record(number) if isinstance(number, (int, str)) else None,
            gender=_GENDERS[str(p["gender"])] if "gender" in p else (base.gender if base else ""),
            page=str(p["folio"]) if "folio" in p else (base.page if base else None),
            person=base.person if base else None)

    def hint(self, album: _Album, folio: str, ref: RecordRef, box: Box) -> str | None:
        if not self.ctx.remember_hint:
            return None
        return self.filled("remember_hint", self.ctx.remember_hint, {
            "album": album.title, "folio": folio, "part": ref.part,
            "record": "" if ref.number is None else ref.number, "gender": ref.gender, "box": _box_text(box),
            "village": self.ctx.village, "frames": album.directory or ""})

    def filled(self, flag: str, template: str, values: Mapping[str, object]) -> str:
        """`template` filled; W4, once a flag, when something in it could not be."""
        text, problem = _fill(template, values)
        if problem is not None and flag not in self._hint_noted:
            self._hint_noted.add(flag)
            self.warn("W4", flag, t("proofsheet.plan.hint_unfilled", flag="--" + flag.replace("_", "-"),
                                    template=template, problem=problem))
        return text

    # ------------------------------------------------------------------------------------------------ the album

    def titles(self) -> list[str]:
        """The candidate titles: the village's albums first, then the frames root's directories."""
        titles = list(self.ctx.stanzas.albums)
        frames = self.ctx.frames
        if frames is not None and frames.is_dir():
            titles += sorted(p.name.replace(_SLASH, "/") for p in frames.iterdir() if p.is_dir())
        return titles

    def title(self, crop: Crop, ref: RecordRef | None, where: str) -> str:
        named = crop.params.get("album")
        if isinstance(named, str):
            return named
        if ref is not None:
            titles = self.titles()
            found = album_candidates(titles, year=ref.year, shelfmark=ref.shelfmark or None,
                                     roll=ref.kind in _ROLLS)
            if len(found) == 1:
                self.by_year(found[0], ref, where)
                return found[0]
            if self.spec.album:
                return self.spec.album
            if found:
                raise self.refuse("C3", where, t("proofsheet.plan.album_ambiguous", year=ref.year,
                                                 albums=", ".join(found)))
            if ref.year is None:
                raise self.refuse("C3", where, t("proofsheet.plan.album_none_undated",
                                                 albums=", ".join(titles) or "—"))
            raise self.refuse("C3", where, t("proofsheet.plan.album_none", year=ref.year,
                                             albums=", ".join(titles) or "—"))
        if self.spec.album:
            return self.spec.album
        raise self.refuse("C3", where, t("proofsheet.plan.no_album"))

    def by_year(self, title: str, ref: RecordRef, where: str) -> None:
        """W2, once an album: the record's шифр is on no title or frames directory of the album it was given."""
        if not ref.shelfmark:
            return
        mark = _nospace(ref.shelfmark)
        names = [title] + [d.name for d in (album_dirs(self.ctx.frames, title) if self.ctx.frames else [])]
        if any(mark in _nospace(name) for name in names) or (title, mark) in self._warned:
            return
        self._warned.add((title, mark))
        self.warn("W2", where, t("proofsheet.plan.by_year", album=title, shelfmark=ref.shelfmark))

    def album(self, title: str, where: str) -> _Album:
        geometry = durable_album(self.ctx.stanzas, title)
        shown = geometry.title if geometry else title
        frames = self.ctx.frames
        dirs = album_dirs(frames, title) if frames is not None else []
        if frames is not None and not dirs and shown != title:
            dirs = album_dirs(frames, shown)
        if geometry is None and not dirs:
            raise self.refuse("C3", where, t("proofsheet.plan.album_unknown", album=title,
                                             file=str(self.ctx.village / stanza.FILE),
                                             albums=", ".join(self.titles()) or "—"))
        remembered = tuple(dict.fromkeys(w.folio for w in self.ctx.stanzas.windows if w.album == shown))
        if frames is None:
            return _Album(shown, None, (), False, geometry, remembered, remembered)
        if len(dirs) > 1:
            raise self.refuse("C4", where, t("proofsheet.plan.frames_dirs", album=shown,
                                             dirs=", ".join(d.name for d in dirs)))
        if not dirs:
            raise self.refuse("C4", where, t("proofsheet.plan.no_frames_dir", album=shown, frames=str(frames),
                                             hint=self.export_hint(shown)))
        found = read_album(dirs[0], geometry)
        pages, by_frame = list(found.pages), found.by_position
        return _Album(shown, dirs[0], tuple(pages), by_frame, geometry, tuple(p.label for p in pages), remembered)

    def export_hint(self, title: str, directory: Path | None = None) -> str:
        """The filled export hint: `{dir}` is the album's frames directory when there is one (an export into it
        completes it), else the frames root's directory of the title."""
        if not self.ctx.export_hint or self.ctx.frames is None:
            return ""
        filled = self.filled("export_hint", self.ctx.export_hint, {
            "album": title, "village": self.ctx.village,
            "dir": directory if directory is not None else self.ctx.frames / title.replace("/", _SLASH)})
        return str(t("proofsheet.plan.export", hint=filled))

    def folio(self, album: _Album, label: str, where: str) -> str:
        """The leaf `label` names, checked against the frames: under frame numbering «7» is кадр7."""
        if album.by_frame and label.isdigit():
            label = f"{FRAME_PREFIX}{int(label)}"
        if album.directory is not None and album.page(label) is None:
            raise self.refuse("C4", where, t("proofsheet.plan.no_leaf", album=album.title, folio=label,
                                             dir=str(album.directory), hint=self.export_hint(album.title, album.directory)))
        return label

    def leaf_of(self, crop: Crop, ref: RecordRef | None, album: _Album, where: str) -> str:
        """The leaf a crop is on: its `folio`, else its record's own."""
        if "folio" in crop.params:
            return self.folio(album, str(crop.params["folio"]), where)
        if ref is not None and ref.page:
            return self.folio(album, _own_leaf(ref.page, album.labels), where)
        raise self.refuse("C1", f"{where}.folio", t("proofsheet.plan.missing", key="folio"))

    # ------------------------------------------------------------------------------------------------ the kinds

    def record(self, crop: Crop, where: str) -> list[CropPlan]:
        p = crop.params
        row = p.get("row")
        if row is not None and not (isinstance(row, list) and len(row) == 2  # pyright: ignore[reportUnknownArgumentType]
                                    and all(isinstance(n, int) and not isinstance(n, bool) for n in row)  # pyright: ignore[reportUnknownVariableType]
                                    and 1 <= row[0] <= row[1]):
            raise self.bad_value(where, "row", row)
        piece = p.get("piece")
        if piece is not None and (isinstance(piece, bool) or not isinstance(piece, int) or piece < 1):
            raise self.bad_value(where, "piece", piece)
        if "guess_ok" in p and not isinstance(p["guess_ok"], bool):
            raise self.bad_value(where, "guess_ok", p["guess_ok"])
        ref = self.ref(crop, where)
        if ref is None:
            raise self.refuse("C5", where, t("proofsheet.plan.no_record"))
        album = self.album(self.title(crop, ref, where), where)
        if "folio" in p:
            ref = replace(ref, page=self.folio(album, str(p["folio"]), where))
        windows = windows_for(self.ctx.stanzas, album=album.title, ref=ref,
                              labels=album.labels + tuple(f for f in album.remembered if f not in album.labels))
        if windows and piece is not None:
            if piece > len(windows):
                raise self.refuse("C5", where, t("proofsheet.plan.no_piece", piece=piece, count=len(windows)))
            windows = [windows[piece - 1]]
        self.missing_leaf(album, windows, where)
        if windows:
            return [self.made(crop, where, album, (w.folio,), box=w.box, angle=w.angle, source="remembered",
                              window=w, ref=ref) for w in windows]
        if row is None:
            raise self.refuse("C5", where, t("proofsheet.plan.no_window"))
        if not ref.page:
            raise self.refuse("C5", where, t("proofsheet.plan.no_leaf_for_row"))
        folio = self.leaf_of(crop, ref, album, where) if "folio" not in p else ref.page
        y0, y1 = row_band(int(row[0]), int(row[1]), top=album.top, bottom=album.bottom)  # pyright: ignore[reportUnknownArgumentType]
        box = Box(0.0, y0, 1.0, y1)
        hint = self.hint(album, folio, ref, box)
        remember = str(t("proofsheet.plan.remember", hint=hint)) if hint else ""
        if self.scale(crop) >= SCALES["reading"]:
            if not p.get("guess_ok"):
                raise self.refuse("C6", where, t("proofsheet.plan.guess_reading", hint=remember))
        else:
            self.warn("W1", where, t("proofsheet.plan.guess_overview", hint=remember))
        return [self.made(crop, where, album, (folio,), box=box, source="row-guess", ref=ref, hint=hint)]

    def missing_leaf(self, album: _Album, windows: Sequence[RecordWindow], where: str) -> None:
        """C4 when a window chosen to show the record is remembered on a leaf the frames lack."""
        if album.directory is None:
            return
        lost = [w.folio for w in windows if w.folio not in album.labels]
        if lost:
            raise self.refuse("C4", where, t("proofsheet.plan.no_leaf", album=album.title, folio=lost[0],
                                             dir=str(album.directory), hint=self.export_hint(album.title, album.directory)))

    def box(self, crop: Crop, where: str) -> list[CropPlan]:
        p = crop.params
        box = _fractions(p.get("box"), 4)
        if box is None:
            if "box" not in p:
                raise self.refuse("C1", f"{where}.box", t("proofsheet.plan.missing", key="box"))
            raise self.bad_value(where, "box", p["box"])
        angle = p.get("angle", 0)
        if isinstance(angle, bool) or not isinstance(angle, (int, float)) or abs(angle) > stanza.MAX_ANGLE:
            raise self.bad_value(where, "angle", angle)
        ref = self.ref(crop, where)
        album = self.album(self.title(crop, ref, where), where)
        folio = self.leaf_of(crop, ref, album, where)
        window = Box(*box)
        hint = self.hint(album, folio, ref, window) if ref is not None else None
        return [self.made(crop, where, album, (folio,), box=window, angle=float(angle), source="box", ref=ref,
                          hint=hint)]

    def spread(self, crop: Crop, where: str) -> list[CropPlan]:
        p = crop.params
        band = _fractions(p.get("band"), 2) if "band" in p else None
        if "band" in p and band is None:
            raise self.bad_value(where, "band", p["band"])
        if "layout" in p and p["layout"] not in LAYOUTS:
            raise self.bad_value(where, "layout", p["layout"])
        ref = self.ref(crop, where)
        album = self.album(self.title(crop, ref, where), where)
        verso, recto = self.sides(crop, ref, album, where)
        window: RecordWindow | None = None
        if band is None:
            if ref is not None:
                shown = windows_for(self.ctx.stanzas, album=album.title,
                                    labels=tuple(dict.fromkeys((*album.labels, verso, recto))),
                                    ref=replace(ref, page=verso))
                window = next((w for w in shown if w.folio == verso), None) or next(
                    (w for w in shown if w.folio == recto), None)
            if window is None:
                raise self.refuse("C5", where, t("proofsheet.plan.no_window"))
            band = self.band_of(window, album)
        box = Box(0.0, band[0], 1.0, band[1])
        on_recto = ref is not None and ref.page is not None and _own_leaf(ref.page, album.labels) == recto
        hint = self.hint(album, recto if on_recto else verso, ref, box) if ref is not None and window is None else None
        return [self.made(crop, where, album, (verso, recto), box=box, source="spread", window=window, ref=ref,
                          hint=hint)]

    def band_of(self, window: RecordWindow, album: _Album) -> tuple[float, float]:
        """The heights of a remembered window on its leaf: its own, and one of the whole frame's (`ON_FRAME`) as they lie
        once the album has turned the frame. A slanted one of a spread is laid level by its usual shape, 4 : 3: the
        frame is not opened to plan, and at a leaf's usual slant another shape moves the band by thousandths."""
        if window.on != ON_FRAME:
            return window.box.y0, window.box.y1
        page = album.page(window.folio)
        turn = 0
        if album.geometry is not None:
            turn = album.geometry.turn_of(page.label, page.name) if page is not None else album.geometry.rotation_for(
                window.folio)
        box = window.box.turned(turn)
        if not window.angle or page is None or not page.half:
            return box.y0, box.y1
        _, y0, _, y1 = carry((box.x0, box.y0, box.x1, box.y1), 4000, 3000, window.angle, 0.0)
        return y0, y1

    def sides(self, crop: Crop, ref: RecordRef | None, album: _Album, where: str) -> tuple[str, str]:
        """(the об leaf, the recto facing it) of a spread: an outright `folio` names the об leaf (as `--folio`
        of `verso scans spread`: «2» is 2об); a record's page is its own leaf, and a bare recto is the right half of the
        spread its facing об leaf opens."""
        if "folio" in crop.params:
            named = str(crop.params["folio"])
            named = named if named.endswith(VERSO_SUFFIX) else named + VERSO_SUFFIX
        elif ref is not None and ref.page:
            named = _own_leaf(ref.page, album.labels)
        else:
            raise self.refuse("C1", f"{where}.folio", t("proofsheet.plan.missing", key="folio"))
        own = self.folio(album, named, where)
        other = self.facing(own, album)
        if other is None:
            raise self.refuse("C4", where, t("proofsheet.plan.no_recto", album=album.title, folio=own,
                                             hint=self.export_hint(album.title, album.directory)))
        return (own, other) if own.endswith(VERSO_SUFFIX) else (other, own)

    def facing(self, label: str, album: _Album) -> str | None:
        """The other side of the spread `label` lies in; without frames, by the numbering alone."""
        if album.directory is not None:
            return facing_label(label, album.labels)
        stem = label[:-len(VERSO_SUFFIX)] if label.endswith(VERSO_SUFFIX) else label
        if not stem.isdigit():
            return None
        return str(int(stem) + 1) if label.endswith(VERSO_SUFFIX) else f"{int(stem) - 1}{VERSO_SUFFIX}"

    def column(self, crop: Crop, where: str) -> list[CropPlan]:
        p = crop.params
        part, col = p.get("part"), p.get("col")
        if part is None or col is None:
            raise self.refuse("C1", f"{where}.{'part' if part is None else 'col'}",
                              t("proofsheet.plan.missing", key="part" if part is None else "col"))
        if isinstance(part, bool) or not isinstance(part, int) or part not in COLUMNS:
            raise self.refuse("C1", f"{where}.part", t("proofsheet.plan.bad_part", part=repr(part),
                                                       parts=", ".join(map(str, sorted(COLUMNS)))))
        # The columns are the presets of the book's printed form, as the village's stanza declares it (`form`): read
        # before the album is looked up, without refusing, so an album with none is refused as it always was.
        given = p.get("album")
        named = given if isinstance(given, str) and given else self.spec.album
        declared = durable_album(self.ctx.stanzas, named) if named else None
        form = declared.form if declared is not None else ""
        forms = FORMS.get(form or DEFAULT_FORM)
        words = forms[part] if forms is not None else {w for parts in FORMS.values() for w in parts[part]}
        if not isinstance(col, str) or col not in words:
            raise self.refuse("C1", f"{where}.col", t("proofsheet.plan.bad_column", col=repr(col), part=part,
                                                      columns=", ".join(sorted(words))))
        if "album" in p and not (isinstance(p["album"], str) and p["album"]):
            raise self.bad_value(where, "album", p["album"])
        album = self.album(self.title(crop, None, where), where)
        try:
            columns = columns_of(form)[part]
        except ValueError:
            raise self.refuse("C3", where, t("proofsheet.plan.unknown_form", album=album.title, form=repr(form),
                                             forms=", ".join(sorted(FORMS)))) from None
        folio = self.leaf_of(crop, None, album, where)
        x0, x1 = columns[col]
        return [self.made(crop, where, album, (folio,), box=Box(x0, album.top, x1, album.bottom), source="column")]

    def page(self, crop: Crop, where: str) -> list[CropPlan]:
        p = crop.params
        if "album" in p and not (isinstance(p["album"], str) and p["album"]):
            raise self.bad_value(where, "album", p["album"])
        album = self.album(self.title(crop, None, where), where)
        folio = self.leaf_of(crop, None, album, where)
        raw = p.get("marks", [])
        if not isinstance(raw, list):
            raise self.bad_value(where, "marks", raw)
        marks: list[tuple[Box, str, float, str]] = []
        for k, mark in enumerate(raw, 1):  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
            at = f"{where}.marks[{k}]"
            if not isinstance(mark, dict) or set(mark) - {"record", "box", "role"} or ("record" in mark) == (  # pyright: ignore[reportUnknownArgumentType]
                    "box" in mark) or mark.get("role") not in MARK_ROLES:  # pyright: ignore[reportUnknownMemberType]
                raise self.refuse("C1", at, t("proofsheet.plan.bad_mark", roles=", ".join(MARK_ROLES)))
            role = str(mark["role"])  # pyright: ignore[reportUnknownArgumentType]
            if "box" in mark:
                box = _fractions(mark["box"], 4)
                if box is None:
                    raise self.bad_value(at, "box", mark["box"])
                marks.append((Box(*box), role, 0.0, ""))
                continue
            rid = mark["record"]  # pyright: ignore[reportUnknownVariableType]
            ref = self.ctx.records.get(str(rid)) if self.ctx.records is not None else None  # pyright: ignore[reportUnknownArgumentType]
            if ref is None:
                raise self.refuse("C2", at, t("proofsheet.records.unknown", id=str(rid)))  # pyright: ignore[reportUnknownArgumentType]
            on_page = [w for w in windows_for(self.ctx.stanzas, album=album.title, labels=tuple(dict.fromkeys((*album.labels, folio))),
                                              ref=ref) if w.folio == folio]
            if not on_page:
                raise self.refuse("C5", at, t("proofsheet.plan.mark_no_window", id=str(rid), folio=folio))  # pyright: ignore[reportUnknownArgumentType]
            marks.extend((w.box, role, w.angle, w.on) for w in on_page)
        return [self.made(crop, where, album, (folio,), source="page", scale=1.0, marks=tuple(marks))]


def plan(spec: Spec, ctx: Context) -> tuple[list[CropPlan], list[Finding], list[Finding]]:
    """(the plans, one per image, in page order; the refusals; the warnings) of `spec` against `ctx`."""
    planner = _Planner(spec, ctx)
    planner.run()
    return planner.plans, planner.refusals, planner.warnings

