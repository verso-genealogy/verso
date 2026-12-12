"""The proofsheet tests' corpus: the mini workspace's records, exported by the library's own export."""
from __future__ import annotations

from pathlib import Path

import village_fixture
from verso.core.pipeline.records import export_village

BOOK = "Хлестаковка"
SHELFMARK = "755-473-169"
VILLAGE = "Маниловка"   # the directory; the book's parish is BOOK
BIRTHS = f"r1:{BOOK}/{SHELFMARK}/1900/birth"


def export_mini(tmp: Path) -> Path:
    """The mini corpus copied under `tmp` and its village's records exported into `tmp/records`; the export root."""
    root = village_fixture.root(tmp)
    out = tmp / "records"
    export_village(root / VILLAGE, out)
    return out
