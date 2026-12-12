"""The album of a record, its frames directory and its remembered windows.

Ported from the App's `crops` (`album_candidates`, `facing_label`, `reverse_label`, `near_labels`, `shown_boxes`),
reduced: the candidates are over the titles of the village's `scans.toml` and the frames root's directories.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from verso.core.scans.stanza import RecordWindow, Stanza, Stanzas, same_album
from verso.ru.proofsheet.records import RecordRef

# A roll is photographed as its own album beside the metric book of the same year.
_ROLL_TITLE = re.compile(r"\b(РС|ИР)\b|ревиз|исповед", re.IGNORECASE)  # i18n: content — the book's own words: РС, ИР, об
_SHELFMARK = re.compile(r"\d+-\d+-\d+")
_VERSO = re.compile(r"^(\d+)\s*об$")  # i18n: content — the book's own words: РС, ИР, об
_RECTO = re.compile(r"^(\d+)$")
# On disk a `/` of a title is the division slash (the App's scan-cache layout).
_SLASH = "∕"


def is_roll(title: str) -> bool:
    """Whether the album is a revision or confession roll, not a metric book."""
    return _ROLL_TITLE.search(title) is not None


def album_candidates(titles: Sequence[str], *, year: int | None, shelfmark: str | None, roll: bool) -> list[str]:
    """The titles among `titles` that can hold a record of `year` from the дело `shelfmark`, best first.

    The year is a whole number of the title outside its parenthesis (the шифр may hold digits); a given shelfmark
    picks the titles containing it (spaces aside), else the titles carrying no шифр at all; then the record's own
    kind: a roll for a census, the other for a metric book. Titles naming one album (`same_album`) are one.
    """
    if year is None:
        return []
    pattern = re.compile(rf"(?<!\d){year}(?!\d)")
    hits = [t for t in titles if pattern.search(re.sub(r"\([^)]*\)", "", t))]
    if shelfmark:
        ref = re.sub(r"\s+", "", shelfmark)
        with_ref = [t for t in hits if ref in re.sub(r"\s+", "", t)]
        hits = with_ref or [t for t in hits if not _SHELFMARK.search(t)]
    same_kind = [t for t in hits if is_roll(t) == roll]
    return _distinct(same_kind or hits)


def _distinct(titles: Sequence[str]) -> list[str]:
    kept: list[str] = []
    for title in titles:
        if not any(same_album(k, title) for k in kept):
            kept.append(title)
    return kept


def facing_label(label: str, labels: Sequence[str]) -> str | None:
    """The other side of the spread: 341об faces 342, 342 faces 341об."""
    if m := _VERSO.match(label):
        other = str(int(m.group(1)) + 1)
    elif m := _RECTO.match(label):
        other = f"{int(m.group(1)) - 1}об"  # i18n: content — the book's own words: РС, ИР, об
    else:
        return None
    return other if other in labels else None


def reverse_label(label: str, labels: Sequence[str]) -> str | None:
    """The other side of the same leaf: 530 is backed by 530об."""
    if m := _VERSO.match(label):
        other = m.group(1)
    elif m := _RECTO.match(label):
        other = f"{m.group(1)}об"  # i18n: content — the book's own words: РС, ИР, об
    else:
        return None
    return other if other in labels else None


def near_labels(own: str, labels: Sequence[str]) -> set[str]:
    """Where a record of leaf `own` may be read: both sides of its leaf and the page each side faces."""
    sides = {own} | ({r} if (r := reverse_label(own, labels)) else set())
    return sides | {f for side in sides if (f := facing_label(side, labels))}


def _near(page: str | None, labels: Sequence[str]) -> set[str] | None:
    """The leaves a record of `page` may be read on; None when it names no лист the album has."""
    if not page:
        return None
    own = page if page in labels else page.split("-")[0].strip()
    return near_labels(own, labels) if own in labels else None


def album_dirs(frames: Path, title: str) -> list[Path]:
    """The directories under `frames` that hold the frames of album `title` (by `same_album`), by name."""
    if not frames.is_dir():
        return []
    want = title.replace("/", _SLASH)
    return sorted((p for p in frames.iterdir() if p.is_dir() and same_album(p.name, want)), key=lambda p: p.name)


def album_dir(frames: Path, title: str) -> Path | None:
    """The one directory of the album's frames; none, or two (the caller names them: `album_dirs`) → None."""
    found = album_dirs(frames, title)
    return found[0] if len(found) == 1 else None


def durable_album(stanzas: Stanzas, title: str) -> Stanza | None:
    """The village's stanza of the album, by `same_album` (the exact title first) — never `Stanzas.album`'s substring."""
    if title in stanzas.albums:
        return stanzas.albums[title]
    for name, stanza in stanzas.albums.items():
        if same_album(name, title):
            return stanza
    return None


def windows_for(stanzas: Stanzas, *, album: str, labels: Sequence[str], ref: RecordRef) -> list[RecordWindow]:
    """The remembered windows that show a record: those on its own leaf or a page facing it, and any carrying its
    year wherever they lie; with no лист, all of its key. Only folios the album has; by (leaf order, piece)."""
    if ref.number is None:
        return []
    found = [w for w in stanzas.remembered(album=album, part=ref.part, record=ref.number, gender=ref.gender,
                                           year=ref.year) if w.folio in labels]
    near = _near(ref.page, labels)
    if near is not None:
        found = [w for w in found if w.folio in near or (ref.year is not None and w.year == ref.year)]
    order = {label: i for i, label in enumerate(labels)}
    return sorted(found, key=lambda w: (order[w.folio], w.piece))
