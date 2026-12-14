"""Folio continuity of an album on disk: every side of its run of leaves present, none photographed twice, and —
given the archive's inventory — none outside the year's range. Exits 1 on any defect.

An album whose stanza of `scans.toml` (the directory's own) says `frames = "spread"` is checked as its frames hold
it: a frame named by its left leaf holds the facing recto too, unless it stands up as one page."""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

from verso.core.scans.marking import Problem
from verso.ru.messages import t
from verso.ru.scans.album import album_of, read_album
from verso.ru.scans.folio import check_pages, format_report
from verso.ru.scans.pages import AlbumPages

__all__ = ["HELP", "add_arguments", "run"]

HELP = "folio continuity of an album on disk"


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument("directory", metavar="DIR", help="an exported album: a directory of its frames")
    p.add_argument("--first", type=int, help="first folio the year should hold (the archive's inventory)")
    p.add_argument("--last", type=int, help="last folio the year should hold (the archive's inventory)")


def run(args: argparse.Namespace) -> int:
    directory = Path(args.directory)
    stanza = album_of(directory)
    album = read_album(directory, stanza)
    # An album read by position has no leaf to check: its frames are the names that did not read. A marked album's
    # frames not marked yet are the marking's to say (`_marking`), and its frames are numbered by its order, where a
    # repeat or a frame holding no leaf leaves a gap that is none.
    report = check_pages(() if album.by_position else album.pages, () if album.marked else album.unmarked,
                         expect_first=args.first, expect_last=args.last, spreads=album.spreads)
    if album.marked:
        report = replace(report, frame_gaps=())
    print(format_report(report, album=directory.name))
    if stanza is not None and stanza.frames == "spread" and not album.marked:
        print(t("scans.spread_album"))
    defects = _marking(album, stanza.marking.problems if stanza is not None and stanza.marking else ()) \
        if album.marked else False
    return 0 if report.ok and not defects else 1


def _marking(album: AlbumPages, problems: tuple[Problem, ...]) -> bool:
    """Say what the album's marking holds and what it lacks; whether a frame of it is wrong — gone, replaced, or a page
    two frames hold. A frame not marked yet, or added since, is the marking's to finish, not a defect; a value of the
    marking that does not read was dropped (`marking.problems`) and is named."""
    for problem in problems:
        print(t("scans.marking.problem", index=problem.index, key=problem.key, code=problem.code, file=problem.file))
    if album.checked:
        print(t("scans.marking.checked", frames=len(album.frames)))
    else:
        print(t("scans.marking.unchecked", frames=len(album.frames)))
    unmarked = tuple(name for name in album.unmarked if name not in set(album.new))
    if unmarked:
        print(t("scans.marking.unmarked", len=len(unmarked), join=_listed(unmarked)))
    if album.new:
        print(t("scans.marking.new", len=len(album.new), join=_listed(album.new)))
    if album.missing:
        print(t("scans.marking.missing", len=len(album.missing), join=_listed(album.missing)))
    if album.replaced:
        print(t("scans.marking.replaced", len=len(album.replaced), join=_listed(album.replaced)))
    if album.twice:
        print(t("scans.marking.twice", join=_listed(album.twice)))
    return bool(album.missing or album.replaced or album.twice)


def _listed(names: tuple[str, ...]) -> str:
    return ", ".join(names[:8]) + (" …" if len(names) > 8 else "")
