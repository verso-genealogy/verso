"""A village's `Identity`, built after its records load: the index of its personas, then its folds.

A reader that has walked the village already (`discover_records(ids=…)`, the records export) hands its DSL
namespaces and its `RecordIds`, so nothing is loaded or counted twice; one that has not lets this module walk
the village (`village_modules`, the ratchet's admission included). A village without `persons/` gets the
trivial identity, and its folds are never read. With `VERSO_RECORDS` the folds are the export's `persons.json`
(`verso.core.pipeline.records.read_persons`), as the records are: a stale one stops the program.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path

from verso.core import corpus_data
from verso.core.folds.identity import Identity
from verso.core.folds.index import IdIndex, build_index
from verso.core.folds.load import check_folds, fold_files, load_folds
from verso.core.folds.model import FoldErrors
from verso.core.pipeline import records
from verso.core.pipeline.load import village_modules
from verso.core.records.ids import RecordIds


def village_index(village_dir: str | Path, *, namespaces: Iterable[Mapping[str, object]] | None = None,
                  ids: RecordIds | None = None) -> IdIndex:
    """The index of a village's personas: of the namespaces given (counted by `ids`), else of its DSL files — named
    as the village names them (`[records] r1_tags`)."""
    if namespaces is None:
        namespaces = [vars(module) for _, module in village_modules(village_dir)]
        ids = None
    return build_index(namespaces, ids, roles_by_sex=corpus_data.village(Path(village_dir)).r1_tags)


def village_identity(village_dir: str | Path, *, namespaces: Iterable[Mapping[str, object]] | None = None,
                     ids: RecordIds | None = None, index: IdIndex | None = None) -> Identity:
    """The village's identity: its folds (`persons/*.py`) over its records' index, the trivial one without
    folds. Raises `FoldErrors` for a fold that does not resolve."""
    root = Path(village_dir)
    if index is None:
        index = village_index(root, namespaces=namespaces, ids=ids)
    if records.root() is not None:          # The folds from the export (persons.json), as the records are
        folds = records.read_persons(root)
        if folds is None:
            return Identity.trivial(index, root.name)
        errors = check_folds(folds, index)
        if errors:
            raise FoldErrors(errors)
        return Identity(folds, index)
    if not fold_files(root):
        return Identity.trivial(index, root.name)
    return Identity(load_folds(root, index), index)
