"""Cutting a proofsheet's crops and building its page — `verso scans proofsheet build`.

`cut(plan, ctx)` cuts one image of a `CropPlan` through the scan tools' own pixel path (`verso.ru.scans.cutting`),
so a crop is the pixels `verso scans zoom` (its `--box`) or `verso scans spread` would cut from the same leaf: the leaf
opened with the album's quarter turn, the window turned by its angle, enlarged, greyscale and autocontrasted with the
enhance the village's durable stanza declares (`colour = true` keeps colour). A `page` is the whole leaf fit to
1100 px wide with each mark outlined in its role's colour. Anything wider than 2400 px is scaled down to 2400 (R9).

`build(spec, ctx, out)` plans the spec (refusing on any refusal, nothing written), checks `out` — empty, absent, or
a former build (its marker `.proofsheet-build`) — and writes `index.html`, `crops/<q|n><NN>-<MM>-<leaf>.jpg`, the
contact sheets `contact-<K>.jpg`, `manifest.txt` and, given the spec's file, `spec.toml`. A rebuild clears `crops/`
and the contact sheets first, so a crop no longer planned does not linger. Pillow is imported where it cuts.
"""
from __future__ import annotations

import re
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from verso.core.proofsheet.page import Image, Quote, render_page
from verso.core.proofsheet.spec import Finding, Spec
from verso.core.scans.sheets import fit_width, grid_sheets
from verso.core.scans.window import Box
from verso.ru.messages import t
from verso.ru.proofsheet.album import durable_album
from verso.ru.proofsheet.plan import Context, CropPlan, plan
from verso.ru.scans import cutting
from verso.ru.scans.album import open_page
from verso.ru.scans.folio import FRAME_PREFIX

__all__ = ["MARKER", "MARK_COLOURS", "MAX_WIDTH", "PAGE_WIDTH", "QUALITY", "BuildRefused", "BuildResult",
           "OutRefused", "build", "cut", "file_name"]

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
    """`image`, scaled down to `MAX_WIDTH` when wider; and the width it had then (None when it was not)."""
    if image.width <= MAX_WIDTH:
        return image, None
    from PIL import Image as PILImage
    height = max(1, round(image.height * MAX_WIDTH / image.width))
    return image.resize((MAX_WIDTH, height), PILImage.Resampling.LANCZOS), image.width


def _page(leaf: Any, marks: Sequence[tuple[Box, str]], *, grey: bool, enhance: float) -> Any:
    """The whole leaf fit to `PAGE_WIDTH`, made legible, each mark outlined in its role's colour."""
    from PIL import ImageDraw

    from verso.core.scans.look import legible
    image = legible(fit_width(leaf, PAGE_WIDTH), grey=grey, enhance=enhance).convert("RGB")
    width = max(3, image.width // 300)
    draw = ImageDraw.Draw(image)
    for box, role in marks:
        draw.rectangle(box.pixels(image.width, image.height), outline=MARK_COLOURS[role], width=width)
    return image


def _cut(plan: CropPlan, ctx: Context) -> tuple[Any, int | None]:
    if plan.frames_dir is None or not plan.pages or len(plan.pages) != len(plan.folios):
        raise ValueError(f"{plan.where}: no frames to cut from")
    geometry = plan.geometry or (durable_album(ctx.stanzas, plan.album) if plan.album else None)
    # The durable stanza's push, as `zoom` takes it when no --enhance is given (`stanza.enhance_for`).
    enhance = geometry.enhance if geometry is not None and geometry.enhance > 1 else 1.0
    grey = not plan.crop.colour
    leaves = [open_page(plan.frames_dir, page, geometry.rotation_for(page.label) if geometry else 0)
              for page in plan.pages]
    if plan.source == "page" or plan.box is None:
        return _page(leaves[0], plan.marks, grey=grey, enhance=enhance), None
    if plan.crop.kind == "spread":
        image = cutting.band_image(leaves, plan.box.y0, plan.box.y1, scale=plan.scale, enhance=enhance,
                                   side=plan.crop.params.get("layout") == "side", grey=grey)
    else:
        image = cutting.window_image(leaves[0], plan.box, angle=plan.angle, scale=plan.scale, grey=grey,
                                     enhance=enhance)
    return _capped(image)


def cut(plan: CropPlan, ctx: Context) -> Any:
    """The image of `plan`, cut from its album's frames, at most `MAX_WIDTH` wide. ValueError for a plan with no
    frames (planned without `--frames`)."""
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


def _quotes(spec: Spec, ctx: Context) -> dict[str, Quote]:
    """Each quoted id's quote, kept to the roles of the first fact quoting it."""
    quotes: dict[str, Quote] = {}
    if ctx.records is None:
        return quotes
    for q in spec.questions:
        for fact in q.facts:
            for rid in fact.quote:
                if rid not in quotes:
                    quotes[rid] = ctx.records.quote([rid], fact.roles)
    return quotes


def build(spec: Spec, ctx: Context, out: Path, *, source: Path | None = None) -> BuildResult:
    """Cut every image of `spec`, write the page, the contact sheets and the manifest into `out` (and `source`, the
    spec's file, as `spec.toml`). BuildRefused when the plan has refusals, OutRefused when `out` is a directory no
    build made — in both cases before anything is written."""
    plans, refusals, warnings = plan(spec, ctx)
    if refusals:
        raise BuildRefused(refusals, warnings)
    _check_out(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).write_text(f"{spec.id} r{spec.rev} {spec.hash}\n", encoding="utf-8")
    crops = out / "crops"
    if crops.exists():
        shutil.rmtree(crops)
    for old in out.glob("contact-*.jpg"):
        old.unlink()
    crops.mkdir()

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
        image.save(crops / name, quality=QUALITY)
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
        lines.append("  ".join((p.owner, f"#{p.index}", p.crop.kind, record, f"«{p.album}»", _leaves(p), source_text,
                                f"{image.width}×{image.height}", name)))
        if was is not None:
            lines.append(_INDENT + str(t("proofsheet.cut.capped", width=was, cap=MAX_WIDTH)))
        if p.hint:
            lines.append(_INDENT + str(t("proofsheet.cut.remember", hint=p.hint)))

    contacts: list[Path] = []
    sizes: list[tuple[int, int]] = []
    for k, sheet in enumerate(grid_sheets(cut_images), 1):
        path = out / f"contact-{k}.jpg"
        sheet.save(path, quality=QUALITY)
        contacts.append(path)
        sizes.append((sheet.width, sheet.height))
    page = out / "index.html"
    page.write_text(render_page(spec, images, _quotes(spec, ctx)), encoding="utf-8")
    if source is not None:
        shutil.copyfile(source, out / "spec.toml")
    manifest = "\n".join(lines) + "\n"
    (out / "manifest.txt").write_text(manifest, encoding="utf-8")
    return BuildResult(images=images, manifest=manifest, contacts=contacts, page=page, sizes=tuple(sizes),
                       warnings=tuple(warnings))
