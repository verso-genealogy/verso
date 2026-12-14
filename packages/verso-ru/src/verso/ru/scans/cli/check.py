"""Folio continuity of an album on disk: every side of its run of leaves present, none photographed twice, and —
given the archive's inventory — none outside the year's range. Exits 1 on any defect.

An album whose stanza of `scans.toml` (the directory's own) says `frames = "spread"` is checked as its frames hold
it: a frame named by its left leaf holds the facing recto too, unless it stands up as one page."""
from __future__ import annotations

import argparse
from pathlib import Path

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
    album = read_album(directory, album_of(directory))
    # An album read by position has no leaf to check: its frames are the names that did not read. A marked album's
    # frames not marked yet are the marking's to say (`_marking`).
    report = check_pages(() if album.by_position else album.pages, () if album.marked else album.unmarked,
                         expect_first=args.first, expect_last=args.last, spreads=album.spreads)
    print(format_report(report, album=directory.name))
    if album.spreads and not album.marked:
        print(t("scans.spread_album"))
    defects = _marking(album) if album.marked else False
    return 0 if report.ok and not defects else 1


def _marking(album: AlbumPages) -> bool:
    """Say what the album's marking holds and what it lacks; whether a frame of it is wrong — gone, replaced, or a page
    two frames hold. A frame not marked yet, or added since, is the marking's to finish, not a defect."""
    print(t("scans.marking.checked" if album.checked else "scans.marking.unchecked", frames=len(album.frames)))
    new = set(album.new)
    lines = (("unmarked", [name for name in album.unmarked if name not in new]), ("new", album.new),
             ("missing", album.missing), ("replaced", album.replaced), ("twice", album.twice))
    for key, names in lines:
        if names:
            print(t(f"scans.marking.{key}", len=len(names), join=", ".join(names[:8]) + (" …" if len(names) > 8 else "")))
    return bool(album.missing or album.replaced or album.twice)
