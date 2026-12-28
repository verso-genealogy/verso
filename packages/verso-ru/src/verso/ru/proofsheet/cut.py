"""Cutting a proofsheet's crops and building its page — `verso scans proofsheet build`.

`cut(plan, ctx)` cuts one image of a `CropPlan` through the scan tools' own pixel path (`verso.ru.scans.cutting`),
so a crop is the pixels `verso scans zoom` (its `--box`) or `verso scans spread` would cut from the same leaf: the leaf
opened with the album's quarter turn, the window turned by its angle, enlarged, greyscale and autocontrasted with the
enhance the village's durable stanza declares (`colour = true` keeps colour). A `page` is the whole leaf fit to
1100 px wide with each mark outlined in its role's colour. A crop that would be wider than 2400 px is cut at the
scale that makes it 2400 (R9), and the manifest says so.

`build(spec, ctx, out, source=…)` plans the spec (refusing on any refusal, nothing written), checks `out` — empty,
absent, or a former build (its marker `.proofsheet-build`) —, cuts every image in memory, and only then writes
`index.html`, `crops/<q|n><NN>-<MM>-<leaf>.jpg`, the contact sheets `contact-<K>.jpg`, `manifest.txt` and the spec's
file as `spec.toml`. A rebuild clears `crops/` and the contact sheets first, so a crop no longer planned does not
linger. Pillow is imported where it cuts.
"""
from __future__ import annotations

import re
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from verso.core.proofsheet.page import Image, Quote, QuoteKey, quote_key, render_page
from verso.core.proofsheet.spec import Finding, Spec
from verso.core.scans.image import Shown, turned_frame_size
from verso.core.scans.level import carry, turned_size
from verso.core.scans.sheets import fit_width, grid_sheets
from verso.core.scans.stanza import ON_FRAME
from verso.core.scans.window import SPILL, Box
from verso.ru.messages import t
from verso.ru.proofsheet.album import durable_album
from verso.ru.proofsheet.letters import letters_for
from verso.ru.proofsheet.plan import Context, CropPlan, plan
from verso.ru.scans import cutting
from verso.ru.scans.album import show_page
from verso.ru.scans.folio import FRAME_PREFIX

__all__ = ["MARKER", "MARK_COLOURS", "MAX_WIDTH", "PAGE_WIDTH", "QUALITY", "BuildRefused", "BuildResult",
           "CutError", "OutRefused", "WriteError", "build", "cut", "file_name"]

# R9: what any crop may be at most wide, what a whole leaf is fit to, and the JPEG quality of every file written.
MAX_WIDTH = 2400
PAGE_WIDTH = 1100
QUALITY = 88
# A build's directory says it is one: only such a directory, or an empty one, is cleared for a rebuild.
MARKER = ".proofsheet-build"
MARK_COLOURS: Mapping[str, tuple[int, int, int]] = {
    "current": (0xC0, 0x1E, 0x1E), "proposed": (0x14, 0x8C, 0x28), "other": (0x3A, 0x7B, 0xD5)}
# A leaf's label in a file name: the book's words in ASCII, anything else outside [a-z0-9-] dropped.
_LEAF_WORDS = (("об", "ob"), ("кадр", "frame"))  # i18n: content — the book's own words: об, кадр
_NOT_ASCII = re.compile(r"[^a-z0-9-]")
_LEAF = "л."  # i18n: content — the book's own words: лист
_INDENT = "    "


class BuildRefused(Exception):
    """The spec has refusals (`check`'s): nothing was cut or written."""

    def __init__(self, refusals: Sequence[Finding], warnings: Sequence[Finding]) -> None:
        super().__init__(f"{len(refusals)} refusals")
        self.refusals, self.warnings = tuple(refusals), tuple(warnings)


class OutRefused(Exception):
    """`--out` is a directory this command did not build: nothing in it was touched."""


class CutError(Exception):
    """An image could not be cut — its frames are not there, or Pillow cannot read one: nothing was written."""


class WriteError(Exception):
    """`out` could not be written (a file in the way, a full disk): the message says what the system said."""


@dataclass(frozen=True)
class BuildResult:
    """What a build wrote: the page's images by owner (`q1`, `n1`, `q1.more1`), the manifest, the contact sheets
    and their sizes, the page; and the warnings the plan gave."""
    images: Mapping[str, list[Image]]
    manifest: str
    contacts: list[Path]
    page: Path
    sizes: tuple[tuple[int, int], ...] = ()
    warnings: tuple[Finding, ...] = ()


def _ascii_leaf(label: str) -> str:
    text = label.lower()
    for word, ascii_ in _LEAF_WORDS:
        text = text.replace(word, ascii_)
    return _NOT_ASCII.sub("", text).strip("-")


def file_name(plan: CropPlan, *, place: int | None = None, before: int = 0) -> str:
    """`<q|n><NN>-<MM>-<leaf>.jpg` (R8): `NN` the question's or note's place in the spec (by default the number of
    its id), `MM` the image's place within it — `before` images come first: a `more` block's go on after the
    question's own —, `leaf` the leaves in ASCII, a spread's two joined by `-`."""
    owner = plan.owner.split(".", 1)[0]
    letter = owner[:1]
    nn = place if place is not None else int(owner[1:])
    leaf = "-".join(part for part in (_ascii_leaf(f) for f in plan.folios) if part) or "leaf"
    return f"{letter}{nn:02d}-{before + plan.index:02d}-{leaf}.jpg"


def _capped(image: Any) -> tuple[Any, int | None]:
    """`image`, scaled down to `MAX_WIDTH` when wider — a guard: the scale is capped before the cut —; and the
    width it had then (None when it was not)."""
    if image.width <= MAX_WIDTH:
        return image, None
    from PIL import Image as PILImage
    height = max(1, round(image.height * MAX_WIDTH / image.width))
    return image.resize((MAX_WIDTH, height), PILImage.Resampling.LANCZOS), image.width


def _window_scale(page: Shown, box: Box, angle: float, scale: float) -> tuple[float, int | None]:
    """(the scale to cut `box` at so the crop is at most `MAX_WIDTH` wide, the width `scale` would have given when
    that is wider — None when it is not), measured on the leaf turned by `angle` as `window_image` turns it."""
    tw, th = turned_size(page.width, page.image.height, angle)
    x0, _, x1, _ = box.pixels(tw, th)
    width = max(1, x1 - x0)
    would = int(width * scale)
    if would <= MAX_WIDTH:
        return scale, None
    # Half a pixel over: int() of the product lands on MAX_WIDTH itself, not one short of it.
    return min(scale, (MAX_WIDTH + 0.5) / width), would


def _band_scale(leaves: Sequence[Shown], scale: float, side: bool) -> tuple[float, int | None]:
    """The same for `band_image`: its widest page as shown stacked, or the pages side by side with their gaps."""
    gaps = cutting.GAP * (len(leaves) - 1) if side else 0
    widths = [leaf.image.width for leaf in leaves]
    would = (sum(int(w * scale) for w in widths) if side else max(int(w * scale) for w in widths)) + gaps
    if would <= MAX_WIDTH:
        return scale, None
    if side:
        return min(scale, (MAX_WIDTH - gaps) / sum(widths)), would
    return min(scale, (MAX_WIDTH + 0.5) / max(widths)), would


def _page(page: Shown, marks: Sequence[tuple[Box, str, float]], *, grey: bool, enhance: float) -> Any:
    """The whole page as shown — a page of a spread with the strip by its gutter — fit to `PAGE_WIDTH`, made legible,
    each mark outlined in its role's colour where it lies on the leaf — a box drawn on the leaf turned by its angle (a
    remembered window's) carried onto the leaf as it lies."""
    from PIL import ImageDraw

    from verso.core.scans.look import legible
    image = legible(fit_width(page.image, PAGE_WIDTH), grey=grey, enhance=enhance).convert("RGB")
    width = max(3, image.width // 300)
    draw = ImageDraw.Draw(image)
    for box, role, angle in marks:
        drawn = box
        if angle:
            spill = SPILL if box.x0 < 0 or box.x1 > 1 else 0.0         # a mark inside the leaf is held to it, as ever
            drawn = Box(*carry((box.x0, box.y0, box.x1, box.y1), page.width, page.image.height, angle, 0.0,
                               spill=spill))
        drawn = Box(page.fraction(drawn.x0), drawn.y0, page.fraction(drawn.x1), drawn.y1)
        draw.rectangle(drawn.pixels(image.width, image.height), outline=MARK_COLOURS[role], width=width)
    return image


def _on_leaf(box: Box, angle: float, *, leaf: int, half: str, turn: int, frame: tuple[int, int]) -> Box:
    """The window `box` of a whole frame as shot, drawn at `angle`, as it lies on the page `half` of it: level, in
    fractions of the leaf, `leaf` px wide on the frame turned by the album's `turn`, `frame` px. It may run past the
    leaf, onto the facing page."""
    width, height = frame
    box = box.turned(turn)
    x0, y0, x1, y1 = carry((box.x0, box.y0, box.x1, box.y1), width, height, angle, 0.0)
    left = width - leaf if half == "R" else 0
    return Box((x0 * width - left) / leaf, y0, (x1 * width - left) / leaf, y1)


_WINDOWS = frozenset({"remembered", "row-guess", "box", "column"})


def _cut(plan: CropPlan, ctx: Context) -> tuple[Any, int | None]:
    """The image of `plan` and the width it was capped from (None when it was not). CutError when its frames are
    not there or do not read; ValueError for a source no kind plans."""
    if plan.source not in _WINDOWS | {"spread", "page"}:
        raise ValueError(f"{plan.where}: unknown source {plan.source!r}")
    if plan.frames_dir is None or not plan.pages or len(plan.pages) != len(plan.folios):
        raise CutError(str(t("proofsheet.cut.no_frames", where=plan.where)))
    geometry = plan.geometry or (durable_album(ctx.stanzas, plan.album) if plan.album else None)
    # The durable stanza's push, as `zoom` takes it when no --enhance is given (`stanza.enhance_for`).
    enhance = geometry.enhance if geometry is not None and geometry.enhance > 1 else 1.0
    grey = not plan.crop.colour
    pages, turns = plan.pages, [geometry.turn_of(page.label, page.name) if geometry else 0 for page in plan.pages]
    box, marks = plan.box, [(drawn, role, angle) for drawn, role, angle, _ in plan.marks]
    if plan.source == "remembered" and box is not None and plan.window is not None and plan.window.on == ON_FRAME:
        # Cut from the whole frame, turned as the album says: a window over a spread's two pages is whole on it alone.
        pages, box = tuple(replace(page, half="") for page in pages), box.turned(turns[0])
    try:
        leaves = [show_page(plan.frames_dir, page, turn) for page, turn in zip(pages, turns, strict=True)]
        if any(on == ON_FRAME for *_, on in plan.marks):
            frame = turned_frame_size(plan.frames_dir / pages[0].name, turns[0])
            marks = [(_on_leaf(drawn, angle, leaf=leaves[0].width, half=pages[0].half, turn=turns[0], frame=frame), role,
                      0.0) if on == ON_FRAME else (drawn, role, angle) for drawn, role, angle, on in plan.marks]
    except OSError as error:
        raise CutError(str(t("proofsheet.cut.unreadable", where=plan.where, album=plan.album or "",
                             folio="|".join(plan.folios), error=str(error)))) from None
    if plan.source == "page":
        return _page(leaves[0], marks, grey=grey, enhance=enhance), None
    if box is None:
        raise ValueError(f"{plan.where}: no window to cut")
    if plan.source == "spread":
        side = plan.crop.params.get("layout") == "side"
        scale, would = _band_scale(leaves, plan.scale, side)
        image = cutting.band_image(leaves, box.y0, box.y1, scale=scale, enhance=enhance, side=side,
                                   grey=grey)
    else:
        scale, would = _window_scale(leaves[0], box, plan.angle, plan.scale)
        image = cutting.window_image(leaves[0], box, angle=plan.angle, scale=scale, grey=grey, enhance=enhance)
    if image.mode not in ("L", "RGB"):   # an RGBA or 16-bit frame: JPEG takes neither
        image = image.convert("RGB")
    image, was = _capped(image)
    return image, would if would is not None else was


def cut(plan: CropPlan, ctx: Context) -> Any:
    """The image of `plan`, cut from its album's frames, at most `MAX_WIDTH` wide. CutError when the frames are not
    there (a plan made without `--frames`) or Pillow cannot read one."""
    return _cut(plan, ctx)[0]


def _leaves(plan: CropPlan) -> str:
    joined = "|".join(plan.folios)
    return joined if all(f.startswith(FRAME_PREFIX) for f in plan.folios) else f"{_LEAF} {joined}"


def _check_out(out: Path) -> None:
    """OutRefused unless `out` is absent, empty, or a former build."""
    if not out.exists():
        return
    if not out.is_dir() or (any(out.iterdir()) and not (out / MARKER).is_file()):
        raise OutRefused(str(t("proofsheet.cut.out_foreign", out=str(out), marker=MARKER)))


def _quotes(spec: Spec, ctx: Context) -> dict[QuoteKey, tuple[Quote, ...]]:
    """Each quoting fact's quotes, one a record in the fact's order, kept to the fact's roles."""
    quotes: dict[QuoteKey, tuple[Quote, ...]] = {}
    if ctx.records is None:
        return quotes
    for q in spec.questions:
        for fact in q.facts:
            if fact.quote and quote_key(fact) not in quotes:
                quotes[quote_key(fact)] = tuple(ctx.records.quote([rid], fact.roles) for rid in fact.quote)
    return quotes


def build(spec: Spec, ctx: Context, out: Path, *, source: Path) -> BuildResult:
    """Cut every image of `spec`, then write the page, the crops, the contact sheets, the manifest and `source`
    (the spec's file) as `spec.toml` into `out`. Before anything is written: BuildRefused when the plan has
    refusals, OutRefused when `out` is a directory no build made, CutError when an image cannot be cut — every
    image is cut in memory first, so a failed build leaves `out` as it was."""
    plans, refusals, warnings = plan(spec, ctx)
    if refusals:
        raise BuildRefused(refusals, warnings)
    _check_out(out)

    places = {q.id: i for i, q in enumerate(spec.questions, 1)}
    counted: dict[str, int] = {}   # images numbered so far, by question or note
    starts: dict[str, int] = {}    # where each owner's numbering starts
    per_crop: dict[str, int] = {}
    for p in plans:
        per_crop[p.where] = per_crop.get(p.where, 0) + 1
    pieces: dict[str, int] = {}
    images: dict[str, list[Image]] = {}
    cut_images: list[tuple[str, Any]] = []
    lines = [f"{spec.id} r{spec.rev} {spec.hash}"]
    for p in plans:
        base = p.owner.split(".", 1)[0]
        if p.owner not in starts:
            starts[p.owner] = counted.get(base, 0)
        counted[base] = counted.get(base, 0) + 1
        pieces[p.where] = pieces.get(p.where, 0) + 1
        name = file_name(p, place=places.get(base), before=starts[p.owner])
        image, was = _cut(p, ctx)
        cut_images.append((name, image))
        caption = p.crop.caption
        if per_crop[p.where] > 1:
            caption = f"{caption} ({pieces[p.where]}/{per_crop[p.where]})"
        images.setdefault(p.owner, []).append(Image(file=f"crops/{name}", caption=caption, source=p.source,
                                                    role=p.crop.role, collapsed=p.crop.collapsed, group=p.crop.group))
        source_text = p.source
        if p.source == "remembered":
            piece = p.crop.params.get("piece")
            source_text = f"remembered piece {piece if isinstance(piece, int) else pieces[p.where]}"
        record = p.ref.id if p.ref is not None and p.ref.id else "—"
        lines.append("  ".join((p.owner, f"#{starts[p.owner] + p.index}", p.crop.kind, record, f"«{p.album}»",
                                _leaves(p), source_text, f"{image.width}×{image.height}", name)))
        if was is not None:
            lines.append(_INDENT + str(t("proofsheet.cut.capped", width=was, cap=MAX_WIDTH)))
        if p.hint:
            lines.append(_INDENT + str(t("proofsheet.cut.remember", hint=p.hint)))
    sheets = grid_sheets(cut_images)
    html = render_page(spec, images, _quotes(spec, ctx), letters_for(spec, plans, ctx.records))
    manifest = "\n".join(lines) + "\n"

    try:
        _write(out, spec, source, cut_images, sheets, html, manifest)
    except OSError as error:
        raise WriteError(str(t("proofsheet.cut.write_failed", out=str(out), error=str(error)))) from None
    contacts = [out / f"contact-{k}.jpg" for k in range(1, len(sheets) + 1)]
    page = out / "index.html"
    return BuildResult(images=images, manifest=manifest, contacts=contacts, page=page,
                       sizes=tuple((sheet.width, sheet.height) for sheet in sheets), warnings=tuple(warnings))


def _write(out: Path, spec: Spec, source: Path, cut_images: Sequence[tuple[str, Any]], sheets: Sequence[Any],
           html: str, manifest: str) -> None:
    """Everything cut and rendered goes to `out`: its marker first, then the crops and sheets, the page, the spec."""
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).write_text(f"{spec.id} r{spec.rev} {spec.hash}\n", encoding="utf-8")
    crops = out / "crops"
    if crops.exists():
        shutil.rmtree(crops)
    for old in out.glob("contact-*.jpg"):
        old.unlink()
    crops.mkdir()
    for name, image in cut_images:
        image.save(crops / name, quality=QUALITY)
    for k, sheet in enumerate(sheets, 1):
        sheet.save(out / f"contact-{k}.jpg", quality=QUALITY)
    (out / "index.html").write_text(html, encoding="utf-8")
    kept = out / "spec.toml"   # a build of the build's own spec.toml: the copy is already there
    if not (kept.exists() and source.resolve() == kept.resolve()):
        shutil.copyfile(source, kept)
    (out / "manifest.txt").write_text(manifest, encoding="utf-8")
