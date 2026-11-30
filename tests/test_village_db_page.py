"""docs/reference/village-db.md describes the tables `verso all-persons` writes: every table, every column, its
type and order, as `CREATE_TABLES` declares them — and the full-text index's columns as `verso.ru.search`."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest

from verso.ru.cli.all_persons import CREATE_TABLES
from verso.ru.search import FTS_TABLE, SEARCH_COLUMNS

PAGE = Path(__file__).resolve().parent.parent / "docs" / "reference" / "village-db.md"
PAGES = (PAGE, PAGE.with_name("village-db.ru.md"))


def _page_tables(page: Path = PAGE) -> dict[str, list[tuple[str, str]]]:
    """{table: [(column, type), …]} from the page's `### \\`table\\`` sections."""
    tables: dict[str, list[tuple[str, str]]] = {}
    current: list[tuple[str, str]] | None = None
    for line in page.read_text(encoding="utf-8").splitlines():
        heading = re.fullmatch(r"### `(\w+)`", line)
        if heading:
            current = tables.setdefault(heading.group(1), [])
        elif line.startswith("## "):
            current = None
        elif current is not None and (row := re.match(r"\| `(\w+)` \| (\w+) \|", line)):
            current.append((row.group(1), row.group(2)))
    return tables


def _schema() -> dict[str, list[tuple[str, str]]]:
    conn = sqlite3.connect(":memory:")
    conn.executescript(CREATE_TABLES)
    names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                                        "AND name NOT LIKE 'sqlite_%' ORDER BY rowid")]
    return {name: [(c[1], c[2]) for c in conn.execute(f"PRAGMA table_info({name})")] for name in names}


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_the_page_names_every_table_and_column_the_schema_does(page: Path):
    assert _page_tables(page) == _schema()


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_the_page_names_the_indexed_columns(page: Path):
    text = page.read_text(encoding="utf-8")
    assert f"`{FTS_TABLE}`" in text
    assert ", ".join(f"`{c}`" for c in SEARCH_COLUMNS) in " ".join(text.split())


def test_the_help_lists_the_same_tables_and_points_at_the_page():
    from verso.ru.cli.all_persons import REFERENCE, schema_summary
    summary = schema_summary()
    for table, columns in _schema().items():
        assert f"  {table}: {', '.join(c for c, _ in columns)}" in summary.splitlines()
    assert ", ".join(SEARCH_COLUMNS) in summary
    assert REFERENCE.endswith("docs/reference/" + PAGE.name)
