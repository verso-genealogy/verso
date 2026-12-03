"""The order of a village's books: a year's files as the plugin's DSL lists them (`plugins.dsl().globs`).

A name of the file alone — no DSL file is read or run — so a reader of records JSON (the GEDCOM projection, the App's
records adapter) takes the books in the export's order without importing the DSL's loader (`verso.core.pipeline.load`,
which re-exports it).
"""
from __future__ import annotations

import fnmatch
from pathlib import Path

from verso.core import plugins


def book_order(path: Path) -> tuple[str, int, str]:
    """A year's files in the order of the DSL's globs (`plugins.dsl().globs` — for the
    Russian books, as the metric book holds them: births, marriages, deaths, then the rest,
    in the order village.db takes them in); a file no glob names comes last."""
    rel = f"{path.parent.name}/{path.name}"
    globs = plugins.dsl().globs
    kind = next((k for k, pattern in enumerate(globs) if fnmatch.fnmatch(rel, pattern)), len(globs))
    return path.parent.name, kind, path.name
