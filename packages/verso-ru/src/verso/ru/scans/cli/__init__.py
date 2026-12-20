"""verso-ru's subcommands of `verso scans` (`verso.ru.plugin.SCANS`): each a module with `HELP`,
`add_arguments(parser)` and `run(args)`. The flags two of them share are here."""
from __future__ import annotations

import argparse

from pathlib import Path

from verso.core.scans import stanza
from verso.core.scans.level import MAX_ANGLE
from verso.core.scans.stanza import Stanza
from verso.ru.messages import t
from verso.ru.scans.zoom import FORMS, columns_of

__all__ = ["add_angle_flag", "add_enhance_flag", "add_form_flag", "add_frames_flag", "form_of"]


def add_frames_flag(p: argparse.ArgumentParser) -> None:
    p.add_argument("--frames", action="store_true", help=str(t("scans.help.frames")))


def add_enhance_flag(p: argparse.ArgumentParser) -> None:
    p.add_argument("--enhance", type=float, default=None, metavar="N",
                   help="push a faded hand: 1 = plain autocontrast (default; `zoom` "
                        "takes the album's `enhance` from scans.toml), "
                        "1.6–1.8 for a pale iron-gall ink")


def add_form_flag(p: argparse.ArgumentParser) -> None:
    p.add_argument("--form", choices=sorted(FORMS), default=None,
                   help=str(t("scans.help.form", forms=", ".join(sorted(FORMS)))))


def form_of(args: argparse.Namespace, directory: Path, *, read_path: Path | None, title: str | None,
            album: Stanza | None) -> str:
    """The printed form the album's columns are cut by: `--form`, else the album's stanza's `form` (its own copy,
    then the durable file: `stanza.form_for`), else the usual one (""). SystemExit, naming the forms there are, for a
    stanza's word the presets do not know. A caller's Namespace without `--form` (another program's parser) is the
    stanza's word alone."""
    form = getattr(args, "form", None)
    if form is None:
        form = stanza.form_for(directory, layout=getattr(args, "layout", None), village=getattr(args, "village", None),
                               read_path=read_path, title=title, album=album)
    try:
        columns_of(form)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    return form


def _angle(text: str) -> float | str:
    """`--angle`: degrees counter-clockwise within ±`MAX_ANGLE`, or `auto` — measured on the page."""
    if text == "auto":
        return text
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(str(t("scans.angle.bad", angle=text, limit=f"{MAX_ANGLE:g}"))) from None
    if not abs(value) <= MAX_ANGLE:
        raise argparse.ArgumentTypeError(str(t("scans.angle.bad", angle=text, limit=f"{MAX_ANGLE:g}")))
    return round(value, 2) + 0.0


def add_angle_flag(p: argparse.ArgumentParser, help_text: str) -> None:
    """`--angle DEG|auto`: the page turned level before a window is cut from it. Unset, nothing turns."""
    p.add_argument("--angle", type=_angle, metavar="DEG|auto", help=help_text)
