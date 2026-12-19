"""The index of a village's personas, cached for the IDE: `<workspace>/.verso/ids/<village>.json`.

A fold file's rule (PRS001) checks each `mention(…)` against the village's records while the author types, and
building the index runs every DSL file of the village. So the export of the records (`verso export-records`) and
`verso folds-index` write it here, and the rule reads it: an id and its slug, whether its record is admitted and
whether it is a person, and what each record implies. A cache older than any DSL file of the village is stale, and
the rule says so rather than check against it. `.verso/` is a cache: a corpus ignores it (`.gitignore`), and
nothing that judges a corpus's output reads it.
"""
from __future__ import annotations

import json
from pathlib import Path

from verso.core import workspace
from verso.core.folds.index import Entry, IdIndex, RecordEntry

CACHE_DIR = Path(".verso") / "ids"


def cache_path(village_dir: str | Path) -> Path:
    """Where a village's index is cached: under its workspace's root, else beside the village."""
    village = Path(village_dir)
    try:
        root = workspace.current().root
    except workspace.WorkspaceError:
        root = village.parent
    return root / CACHE_DIR / f"{village.name}.json"


def write_index_cache(village_dir: str | Path, index: IdIndex) -> Path:
    """Write a village's index to its cache; the path written."""
    path = cache_path(village_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {"village": Path(village_dir).name,
           "personas": {k: [e.slug, e.admitted, e.person] for k, e in index.items()},
           "records": {k: {"admitted": r.admitted, **({"implies": dict(r.implies)} if r.implies else {})}
                       for k, r in index.records.items()}}
    path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return path


def stale(village_dir: str | Path) -> bool:
    """Whether the village's cache is older than one of its DSL files or its village.toml (whose `[records]
    r1_tags` names the personas), or missing."""
    path = cache_path(village_dir)
    if not path.is_file():
        return True
    written = path.stat().st_mtime_ns
    village = Path(village_dir)
    config = village / "village.toml"
    files = [*village.glob("[0-9][0-9][0-9][0-9]/*.py"), *([config] if config.is_file() else [])]
    return any(p.stat().st_mtime_ns > written for p in files)


def read_index_cache(village_dir: str | Path) -> IdIndex | None:
    """A village's cached index, None when it has none."""
    path = cache_path(village_dir)
    if not path.is_file():
        return None
    doc = json.loads(path.read_text(encoding="utf-8"))
    personas = {k: Entry(v[0], bool(v[1]), bool(v[2])) for k, v in doc["personas"].items()}
    records = {k: RecordEntry(bool(v.get("admitted", True)), dict(v.get("implies", {})))
               for k, v in doc["records"].items()}
    return IdIndex(personas, records)
