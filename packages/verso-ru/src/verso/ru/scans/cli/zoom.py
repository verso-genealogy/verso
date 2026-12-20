"""One record at reading zoom — the SECOND tier: a window named by its part's column and its row, or given outright,
cut from the page and enlarged, `zoom_<лист>_<tag>.jpg`.

Reading is two-tier and the second tier is not optional: the part crop is enough to LOCATE a record and not always
enough to READ a name. Two surnames one letter apart can turn on that letter at 8×. That crop used to be cut by
hand, four numbers at a time; `--col` and `--row` name the window instead, so the band cannot land on the
neighbouring record. The album's stanza of `scans.toml` gives the writing's `top` and `bottom`, the frame's turn and
the faded hand's `enhance`, and the book's printed form (`form`, else `--form`: whose column presets `--col` names);
a window remembered there is the review page's (Verso), not this command's.

`run` is two steps a caller may take apart: `locate` finds the album's stanza and the page `--folio` names (a
`Target`), `cut` cuts the window from it and says what it wrote. A program that knows a window of its own — the
review page's own command, which reads one remembered in `scans.toml` with the turn it was drawn at —
hands `cut` that window and angle, and the crop, its file and its line are this command's.

`--angle DEG|auto` cuts a slanted record level (`auto` measures the writing inside the window): the window, named on
the page as it lies, is carried to the page turned by the angle around its middle (`verso.core.scans.level.carry`)
and cut from it, as many pixels wide and high. The line it writes says the turn and the window on the turned page.
"""
from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from verso.core.scans import stanza
from verso.core.scans.image import Shown
from verso.core.scans.level import carry, slant
from verso.core.scans.stanza import Stanza
from verso.core.scans.window import SPILL, Box
from verso.ru.messages import t
from verso.ru.scans import cutting
from verso.ru.scans.album import find, read_album, show_page
from verso.ru.scans.cli import add_angle_flag, add_enhance_flag, add_form_flag, add_frames_flag, form_of
from verso.ru.scans.folio import FRAME_PREFIX, Page
from verso.ru.scans.zoom import COLUMNS, DEFAULT_PAD, DEFAULT_TOP, FORMS, resolve

__all__ = ["HELP", "Target", "add_arguments", "cut", "locate", "run"]

HELP = "one record at reading zoom — the SECOND tier"


def add_arguments(p: argparse.ArgumentParser) -> None:
    columns = sorted({name for parts in FORMS.values() for windows in parts.values() for name in windows})
    p.add_argument("directory", metavar="DIR")
    p.add_argument("--folio", required=True, help=str(t("scans.help.folio")))
    p.add_argument("--part", type=int, choices=sorted(COLUMNS), help=str(t("scans.help.zoom_part")))
    p.add_argument("--col", choices=columns, metavar="COLUMN",
                   help=f"the column to crop, per --part: {', '.join(columns)}")
    p.add_argument("--row", type=int, nargs=2, metavar=("N", "OF"),
                   help="record N of OF on this page — an even division of the "
                        "writing area, padded")
    p.add_argument("--box", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
                   help="name the window outright, in leaf FRACTIONS; overrides "
                        "--col/--row")
    p.add_argument("--layout", help="path to scans.toml (default: the album's "
                                    "own, else --village's)")
    p.add_argument("--village", help="village directory holding the durable "
                                     "scans.toml")
    p.add_argument("--album-title", help="which album's section to use, when "
                                         "scans.toml holds more than one")
    p.add_argument("--scale", type=float, default=6.0,
                   help="zoom (default 6× — the tier that reads a name)")
    p.add_argument("--top", type=float, default=DEFAULT_TOP,
                   help=f"where the writing area begins (default {DEFAULT_TOP:g})")
    p.add_argument("--pad", type=float, default=DEFAULT_PAD,
                   help=f"grow a --row band on each side (default {DEFAULT_PAD:g})")
    p.add_argument("--colour", action="store_true",
                   help="keep colour (default is greyscale + autocontrast)")
    add_enhance_flag(p)
    add_frames_flag(p)
    add_form_flag(p)
    p.add_argument("--tag", default="a", help="suffix for the output filename")
    p.add_argument("--out")
    add_angle_flag(p, str(t("scans.angle.help_zoom")))


@dataclass(frozen=True)
class Target:
    """What `--folio` names in the album: the page, how the album numbers its pages, and the stanza read for it — the
    file, the album's title and its geometry — with the push its faded hand takes (`enhance`, and whether it came from
    the stanza rather than `--enhance`) and the printed form its columns are cut by (`form_of`: "" the usual one)."""
    directory: Path
    page: Page
    by_frame: bool
    layout: Path | None
    title: str | None
    album: Stanza | None
    enhance: float
    from_stanza: bool
    form: str = ""


def locate(args: argparse.Namespace) -> Target:
    """The album's stanza and the page `--folio` names; SystemExit, saying how a page is written, when there is none."""
    directory = Path(args.directory)
    layout_path, album_title, stanzas = stanza.for_album(directory, layout=args.layout, village=args.village,
                                                         album_title=args.album_title)
    album = stanzas.album(album_title) if album_title else None
    enhance = args.enhance
    from_stanza = enhance is None
    if enhance is None:
        enhance = stanza.enhance_for(directory, layout=args.layout, village=args.village, read_path=layout_path,
                                     title=album_title, album=album)
    form = form_of(args, directory, read_path=layout_path, title=album_title, album=album)
    found = read_album(directory, album, force_frames=args.frames)
    pages, by_frame = list(found.pages), found.by_position

    wanted = args.folio
    if by_frame and wanted.isdigit():
        # Under frame numbering «12» means кадр 12, not л. 12 — and the reader who just ran `headers` has frame
        # numbers in front of them.
        wanted = f"{FRAME_PREFIX}{int(wanted)}"
    page = find(pages, wanted)
    if page is None:
        where = ("A frame is named «кадр 12», or just «12» in this mode." if by_frame  # i18n: content — the book's own words: лист, ч., об, счётъ, кадр, the sex codes
                 else "An об page is written «420об», its recto «421».")  # i18n: content — the book's own words: лист, ч., об, счётъ, кадр, the sex codes
        raise SystemExit(f"no page {args.folio} in {directory}. {where}")
    return Target(directory=directory, page=page, by_frame=by_frame, layout=layout_path, title=album_title,
                  album=album, enhance=enhance, from_stanza=from_stanza, form=form)


def cut(args: argparse.Namespace, target: Target, *, box: Sequence[float] | None = None, angle: float = 0.0) -> Box:
    """The window cut from `target`'s page, enlarged and made legible, written (`--out`, else `zoom_<лист>_<tag>.jpg`
    beside the frames) and said; the window, resolved. `box` — fractions of the page turned by `angle` degrees
    counter-clockwise — stands for `--box` (a caller's own window: one remembered with the turn it was drawn at);
    without it `--box`, else `--col`/`--row`, name the window, on the page as it lies. SystemExit when the window does
    not read."""
    page = target.page
    window = _window(args, target, box)

    enhance = target.enhance
    crop = cutting.window_image(_upright(target), window, angle=angle, scale=args.scale, grey=not args.colour,
                                enhance=enhance)

    out = Path(args.out) if args.out else target.directory / f"zoom_{page.label}_{args.tag}.jpg"
    crop.save(out, quality=93)
    named = f", ч.{args.part} {args.col}" if args.col else ""  # i18n: content — the book's own words: лист, ч., об, счётъ, кадр, the sex codes
    if args.col and target.form:
        named += f" ({target.form})"
    rowed = f", row {args.row[0]}/{args.row[1]}" if args.row else ""
    where = page.label if target.by_frame else f"л. {page.label}"  # i18n: content — the book's own words: лист, ч., об, счётъ, кадр, the sex codes
    pushed = (str(t("scans.zoom.from_stanza", enhance=f"{enhance:g}"))
              if target.from_stanza and enhance > 1 and not args.colour else "")
    turned = str(t("scans.angle.turned", angle=f"{angle:g}")) if angle else ""
    print(f"{out}: {where} — {window}{turned}{named}{rowed} at {args.scale:g}×{pushed}")
    if args.row:
        print("⚠ Rows are an EVEN division of the writing area; records are not "
              "equal height (a monthly total eats a row). If the band missed, "
              "widen with --pad or name the band outright with --box.")
    return window


def _window(args: argparse.Namespace, target: Target, box: Sequence[float] | None = None) -> Box:
    """The window `box`, else `--box`, else `--col`/`--row` name; SystemExit when it does not read."""
    album = target.album
    try:
        return resolve(part=args.part, column=args.col, row=args.row,
                       box=box if box is not None else args.box,
                       top=(album.top if album and album.top is not None
                            and args.top == DEFAULT_TOP else args.top),
                       bottom=(album.bottom if album and album.bottom is not None
                               else 1.0),
                       pad=args.pad, form=target.form)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None


def _upright(target: Target) -> Shown:
    """`target`'s page as it lies and is shown, the album's quarter turn of it applied."""
    album, page = target.album, target.page
    return show_page(target.directory, page, album.turn_of(page.label, page.name) if album else 0)


def run(args: argparse.Namespace) -> int:
    target = locate(args)
    if args.angle is None:
        cut(args, target)
        return 0
    window = _window(args, target)
    named = (window.x0, window.y0, window.x1, window.y1)
    upright = _upright(target).leaf()
    # The slant is measured on the leaf: of a window running past it, the part on the leaf.
    on_leaf = (max(0.0, window.x0), window.y0, min(1.0, window.x1), window.y1)
    angle = slant(upright, on_leaf) if args.angle == "auto" else args.angle
    if not angle:
        cut(args, target)
        return 0
    width, height = upright.size
    spill = SPILL if window.x0 < 0 or window.x1 > 1 else 0.0       # a window inside the leaf is held to it, as ever
    cut(args, target, box=carry(named, width, height, 0.0, angle, spill=spill), angle=angle)
    return 0
