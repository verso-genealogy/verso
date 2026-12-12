"""The proofsheet tests' corpus: the mini workspace's records, exported by the library's own export, and albums of
drawn frames (`tests/scans_album.py`) to cut them from — all invented."""
from __future__ import annotations

import json
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import village_fixture
from tests.scans_album import _leaf, _save, draw_album
from verso.core.pipeline.records import export_village

BOOK = "Хлестаковка"
SHELFMARK = "755-473-169"
VILLAGE = "Маниловка"   # the directory; the book's parish is BOOK
BIRTHS = f"r1:{BOOK}/{SHELFMARK}/1900/birth"
ALBUM = "Хлестаковка 1900"   # the mini village's scans.toml: frame-numbered, windows for м2, м5 (кадр7, кадр8), м8 …

# An об-numbered album of `draw_album`'s leaves (1, 1об, 2, the spread 2об-3), its records exported by hand.
SOB = "Собакевичи"
SOB_ALBUM = "Собакевичи 1901"
SOB_SHELFMARK = "1-2-3"
SOB_BIRTHS = f"r1:{SOB}/{SOB_SHELFMARK}/1901/birth"


def export_mini(tmp: Path) -> Path:
    """The mini corpus copied under `tmp` and its village's records exported into `tmp/records`; the export root."""
    root = village_fixture.root(tmp)
    out = tmp / "records"
    export_village(root / VILLAGE, out)
    return out


def draw_frames(directory: Path, count: int = 10) -> Path:
    """`count` frames as a phone names them (`IMG_0001.jpg` …): an album never renamed, its pages кадр1…кадрN."""
    directory.mkdir(parents=True)
    for index in range(1, count + 1):
        _save(_leaf(100 + index, 5), directory / f"IMG_{index:04d}.jpg")
    return directory


@dataclass(frozen=True)
class World:
    village: Path   # the village directory, holding the durable scans.toml
    records: Path   # the records export's root
    frames: Path    # the frames root: one directory per album


def mini_world(tmp: Path, album_dir: str = ALBUM, frames: int = 10) -> World:
    """The mini village with its records exported beside it (`root/records`, the CLI's default) and the frames of
    its album «Хлестаковка 1900» drawn under `tmp/frames/<album_dir>` (`frames` of them, кадр1…)."""
    root = village_fixture.root(tmp)
    records = root / "records"
    export_village(root / VILLAGE, records)
    frames_root = tmp / "frames"
    draw_frames(frames_root / album_dir, frames)
    return World(root / VILLAGE, records, frames_root)


def sob_world(tmp: Path, windows: str = "", *, records: dict[str, str] | None = None) -> World:
    """The album «Собакевичи 1901» of `draw_album`'s об-numbered leaves under `tmp/frames`, the village
    `tmp/Собакевичи` whose scans.toml holds the album (`top = 0.12`) and `windows` (TOML of
    `[[album."Собакевичи 1901".box]]`), and a records export of `records` (id → its page)."""
    drawn = tmp / "drawn"
    draw_album(drawn)
    frames = tmp / "frames"
    frames.mkdir()
    album = frames / SOB_ALBUM
    shutil.move(drawn / "album", album)
    (album / "scans.toml").unlink()
    village = tmp / SOB
    village.mkdir()
    (village / "scans.toml").write_text(f'[album."{SOB_ALBUM}"]\ntop = 0.12\n\n{windows}', encoding="utf-8")
    out = tmp / "records"
    base = out / SOB
    (base / "1901").mkdir(parents=True)
    rows = [{"id": rid, "label": "x", "kind": "birth", "written": {"page": page}, "persons": []}
            for rid, page in (records or {}).items()]
    doc = {"schema": "records-v1", "documents": [{"id": "d", "pages": [{"page": None, "records": rows}]}]}
    (base / "1901" / "births.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    (base / "index.json").write_text(json.dumps({"schema": "records-v1", "files": {}, "skipped": {}}),
                                     encoding="utf-8")
    return World(village, out, frames)


def _own_json(own: str) -> str:
    """The R6 `own=` value, as page.js writes it: a JSON string whose every `"` inside is `\\u0022`, and U+0085,
    U+00A0, U+2028, U+2029 are `\\uXXXX` too."""
    text = json.dumps(own, ensure_ascii=False)[1:-1].replace('\\"', "\\u0022")
    for ch in "\u0085\u00a0\u2028\u2029":
        text = text.replace(ch, f"\\u{ord(ch):04x}")
    return f'"{text}"'


def block_for(data: dict[str, object], choices: Mapping[str, tuple[str | None, str | None]],
              copied: str = "2026-12-08T14:03:00+03:00") -> str:
    """The answers block of R6 for the page's data block and `choices` (target → (key, own)), as page.js writes it."""
    lines = [f"proofsheet-v1 {data['id']} {data['rev']} {data['hash']}", f"copied {copied}"]
    targets: list[str] = data["targets"]  # type: ignore[assignment]
    for target in targets:
        key, own = choices.get(target, (None, None))
        own = own if own is not None and own.strip() else None
        parts = ([key] if key else []) + ([f"own={_own_json(own)}"] if own is not None else [])
        lines.append(f"{target}: {' '.join(parts) if parts else '—'}")
    return "\n".join(lines)
